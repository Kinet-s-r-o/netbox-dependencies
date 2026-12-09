"""Copying a map (location, region or custom map) into a new custom map."""
import json

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client

from dcim.models import Device, Region, Site
from netbox_dependencies.graph_data import build_graph
from netbox_dependencies.models import CustomMap, Dependency, MapShape, NodePosition, ShapeLink
from netbox_dependencies.tests.base import Base
from users.models import ObjectPermission

API = '/api/plugins/dependencies'


class CopyMapTests(Base):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_superuser('cp', 'cp@example.com', 'x'))
        self.dep('core', 'sw1')
        self.core, self.sw1 = self.devs['core'], self.devs['sw1']
        self.scope = f'site:{self.core.site_id}'

    def copy(self, scope=None, name='Copy', client=None):
        return (client or self.client).post(f'{API}/map-copy/', data=json.dumps({'scope': scope or self.scope, 'name': name}),
                                            content_type='application/json')

    def test_a_location_becomes_a_custom_map_with_its_devices_layout_and_shapes(self):
        NodePosition.objects.create(node=f'd{self.core.pk}', scope=self.scope, x=10, y=20)
        NodePosition.objects.create(node=f'd{self.sw1.pk}', scope=self.scope, x=30, y=40)
        note = MapShape.objects.create(scope=self.scope, kind='note', text='UPS 850', color='yellow')
        optic = MapShape.objects.create(scope=self.scope, kind='device', text='optika', icon='cloud')
        NodePosition.objects.create(node=note.node_key, scope=self.scope, x=50, y=60)
        ShapeLink.objects.create(shape=optic, device=self.core, medium='fiber', label='17 GHz')
        ShapeLink.objects.create(shape=optic, other_shape=note)
        r = self.copy()
        self.assertEqual((r.status_code, r.json()['devices'], r.json()['shapes'], r.json()['lines']), (201, 2, 2, 2))
        new = CustomMap.objects.get(name='Copy')
        self.assertEqual(r.json()['url'], f'/plugins/dependencies/graph/?map={new.pk}')
        self.assertEqual(set(new.devices.values_list('name', flat=True)), {'core', 'sw1'})
        self.assertEqual(new.owner.username, 'cp')
        pos = {p.node: (p.x, p.y) for p in NodePosition.objects.filter(scope=f'map:{new.pk}')}
        self.assertEqual((pos[f'd{self.core.pk}'], pos[f'd{self.sw1.pk}']), ((10, 20), (30, 40)))
        copied = {s.text: s for s in MapShape.objects.filter(scope=f'map:{new.pk}')}
        self.assertEqual(set(copied), {'UPS 850', 'optika'})
        self.assertEqual(pos[copied['UPS 850'].node_key], (50, 60))
        self.assertEqual({(l.medium, l.label) for l in ShapeLink.objects.filter(shape=copied['optika'])}, {('fiber', '17 GHz'), ('unspecified', '')})
        self.assertEqual(ShapeLink.objects.get(shape=copied['optika'], other_shape__isnull=False).other_shape, copied['UPS 850'])
        # the original keeps everything it had
        self.assertEqual(MapShape.objects.filter(scope=self.scope).count(), 2)
        self.assertEqual(ShapeLink.objects.filter(shape__scope=self.scope).count(), 2)
        self.assertEqual(NodePosition.objects.filter(scope=self.scope).count(), 3)
        # the new map is an ordinary custom map: its graph shows the devices and the shapes
        graph = build_graph(map_id=new.pk)
        self.assertEqual({n['data']['label'] for n in graph['nodes'] if n['data'].get('devid') and not n['data'].get('cloud')}, {'core', 'sw1'})
        self.assertEqual(len([n for n in graph['nodes'] if n['data'].get('shape')]), 2)

    def far_device(self, region=None):
        site = Site.objects.create(name='Far', slug='far', region=region)
        return Device.objects.create(name='far', site=site, device_type=self.core.device_type, role=self.core.role)

    def test_devices_of_other_locations_are_not_members(self):
        far = self.far_device()
        Dependency.objects.create(upstream=self.core, downstream=far)
        self.copy()
        self.assertEqual(set(CustomMap.objects.get(name='Copy').devices.values_list('name', flat=True)), {'core', 'sw1'})
        # the copy draws the other location as a cloud by itself
        graph = build_graph(map_id=CustomMap.objects.get(name='Copy').pk)
        self.assertEqual([n['data']['id'] for n in graph['nodes'] if n['data'].get('cloud')], [f'x{far.site_id}'])

    def test_a_custom_map_can_be_duplicated(self):
        source = CustomMap.objects.create(name='Ring')
        source.devices.set([self.core])
        MapShape.objects.create(scope=f'map:{source.pk}', kind='note', text='x', color='blue')
        r = self.copy(scope=f'map:{source.pk}', name='Ring 2')
        self.assertEqual((r.status_code, r.json()['devices'], r.json()['shapes']), (201, 1, 1))
        self.assertEqual(MapShape.objects.filter(scope=f'map:{source.pk}').count(), 1)

    def test_a_region_is_copied_with_the_devices_of_all_its_locations(self):
        region = Region.objects.create(name='North', slug='north')
        Site.objects.filter(pk=self.core.site_id).update(region=region)
        far = self.far_device(region=region)
        Dependency.objects.create(upstream=self.core, downstream=far)
        r = self.copy(scope=f'region:{region.pk}')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(set(CustomMap.objects.get(name='Copy').devices.values_list('name', flat=True)), {'core', 'sw1', 'far'})

    def test_deleting_a_custom_map_takes_its_shapes_and_lines_with_it(self):
        self.copy()
        new = CustomMap.objects.get(name='Copy')
        shape = MapShape.objects.create(scope=f'map:{new.pk}', kind='note', text='x', color='blue')
        other = MapShape.objects.create(scope=f'map:{new.pk}', kind='note', text='y', color='blue')
        ShapeLink.objects.create(shape=shape, other_shape=other)
        NodePosition.objects.create(node=shape.node_key, scope=f'map:{new.pk}', x=1, y=2)
        keep = MapShape.objects.create(scope=self.scope, kind='note', text='stays', color='blue')
        new.delete()
        self.assertEqual(list(MapShape.objects.values_list('pk', flat=True)), [keep.pk])
        self.assertFalse(ShapeLink.objects.exists())
        self.assertFalse(NodePosition.objects.filter(scope__startswith='map:').exists())

    def test_bad_input(self):
        self.assertEqual(self.copy(scope='all').status_code, 400)
        self.assertEqual(self.copy(scope='site:999999').status_code, 400)
        self.assertEqual(self.copy(name='   ').status_code, 400)
        self.assertEqual(self.copy(name='x' * 101).status_code, 400)
        self.assertEqual(self.copy().status_code, 201)
        self.assertEqual(self.copy().status_code, 400)                     # the name is taken already
        self.assertEqual(CustomMap.objects.count(), 1)

    def test_it_needs_the_permission_to_add_custom_maps(self):
        user = get_user_model().objects.create_user('ro', 'ro@example.com', 'x')
        permission = ObjectPermission.objects.create(name='read', actions=['view'])
        permission.object_types.set([ContentType.objects.get_for_model(Dependency)])
        permission.users.add(user)
        viewer = Client()
        viewer.force_login(user)
        self.assertEqual(self.copy(client=viewer).status_code, 403)
        self.assertFalse(CustomMap.objects.exists())

    def test_the_button_is_offered_on_a_location_and_not_on_the_clouds_a_branch_or_all(self):
        def context(url):
            return self.client.get(url).context['graph']
        self.assertEqual(context(f'/plugins/dependencies/graph/?site={self.core.site_id}')['copy_scope'], self.scope)
        self.assertEqual(context(f'/plugins/dependencies/graph/?branch={self.core.pk}')['copy_scope'], '')
        self.assertEqual(context('/plugins/dependencies/graph/?home=1')['copy_scope'], '')
        self.assertEqual(context('/plugins/dependencies/graph/?view=devices')['copy_scope'], '')
