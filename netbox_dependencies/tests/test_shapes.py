"""Shapes drawn by hand on a map (device that is not monitored, note, link to another map) and their lines."""
import json

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client

from netbox_dependencies.graph_data import build_graph
from django.utils import timezone

from dcim.models import Region, Site
from netbox_dependencies.models import CustomMap, Dependency, DeviceStatus, MapShape, NodePosition, ShapeLink
from netbox_dependencies.tests.base import Base
from users.models import ObjectPermission

API = '/api/plugins/dependencies'


class ShapeTests(Base):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_superuser('sh', 'sh@example.com', 'x'))
        self.dep('core', 'sw1')
        self.site = self.devs['core'].site_id
        self.scope = f'site:{self.site}'

    def send(self, method, url, body=None, client=None):
        return getattr(client or self.client, method)(url, data=json.dumps(body) if body is not None else None, content_type='application/json')

    def shape(self, **kwargs):
        fields = {'scope': self.scope, 'kind': 'note', 'text': 'UPS 850', 'color': 'yellow'}
        fields.update(kwargs)
        return MapShape.objects.create(**fields)

    def nodes(self, **kwargs):
        return {n['data']['id']: n['data'] for n in build_graph(**kwargs)['nodes']}

    # ---- creating, changing, deleting
    def test_create_returns_the_graph_node(self):
        r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'device', 'text': 'optika\nZTE vlan194', 'color': 'olive', 'icon': 'cloud'})
        self.assertEqual(r.status_code, 201)
        node = r.json()['node']
        shape = MapShape.objects.get()
        self.assertEqual((node['id'], node['sid'], node['skind'], node['color'], node['label']), (f's{shape.pk}', shape.pk, 'device', 'olive', 'optika'))
        self.assertTrue(node['shape'])
        self.assertFalse(node['cloud'])                          # "cloud" is a location of another map, not a hand-drawn shape
        self.assertIsNotNone(shape.created_by)

    def test_a_plain_cloud_is_a_drawing_only(self):
        r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'cloud', 'text': 'opt. prevodnik 1', 'color': 'yellow',
                                                 'target': 'all'})
        self.assertEqual(r.status_code, 201)
        node = r.json()['node']
        shape = MapShape.objects.get()
        self.assertEqual((node['skind'], node['label'], shape.target), ('cloud', 'opt. prevodnik 1', ''))
        self.assertTrue(node['shape'])
        self.assertFalse(node['cloud'])                          # not a location of another map
        self.assertNotIn('map_url', node)                        # it opens nothing
        link = self.send('post', f'{API}/shape-links/', {'shape': shape.pk, 'device': self.devs['core'].pk})
        self.assertEqual(link.status_code, 201)
        self.assertIn(shape.node_key, self.nodes(site_id=self.site))

    def test_validation(self):
        base = {'scope': self.scope, 'kind': 'note', 'text': 'x', 'color': 'yellow'}
        for change in ({'scope': 'nowhere'}, {'scope': 'site:abc'}, {'kind': 'tower'}, {'color': 'pink'}, {'text': '   '}, {'text': 'x' * 501},
                       {'kind': 'device', 'icon': 'rocket'}):
            r = self.send('post', f'{API}/shapes/', {**base, **change})
            self.assertEqual(r.status_code, 400, change)
        self.assertEqual(MapShape.objects.count(), 0)
        ok = self.send('post', f'{API}/shapes/', {**base, 'kind': 'device', 'icon': 'router'})
        self.assertEqual(ok.status_code, 201)

    def test_patch_changes_text_colour_kind_but_not_the_map(self):
        shape = self.shape()
        r = self.send('patch', f'{API}/shapes/{shape.pk}/', {'text': 'UPS 1000', 'color': 'red', 'kind': 'device', 'icon': 'ups'})
        self.assertEqual(r.status_code, 200)
        shape.refresh_from_db()
        self.assertEqual((shape.text, shape.color, shape.kind, shape.icon), ('UPS 1000', 'red', 'device', 'ups'))
        self.assertEqual(r.json()['node']['label'], 'UPS 1000')
        self.assertEqual(self.send('patch', f'{API}/shapes/{shape.pk}/', {'scope': 'all'}).status_code, 400)
        self.assertEqual(self.send('patch', f'{API}/shapes/99999/', {'text': 'x'}).status_code, 404)

    def test_delete_removes_lines_and_the_saved_position(self):
        shape, other = self.shape(), self.shape(text='other')
        ShapeLink.objects.create(shape=shape, device=self.devs['core'])
        ShapeLink.objects.create(shape=other, other_shape=shape)
        NodePosition.objects.create(node=shape.node_key, scope=self.scope, x=1, y=2)
        r = self.send('delete', f'{API}/shapes/{shape.pk}/')
        self.assertEqual((r.status_code, len(r.json()['links'])), (200, 2))
        self.assertFalse(MapShape.objects.filter(pk=shape.pk).exists())
        self.assertEqual(ShapeLink.objects.count(), 0)
        self.assertFalse(NodePosition.objects.filter(node=shape.node_key).exists())
        self.assertTrue(MapShape.objects.filter(pk=other.pk).exists())

    # ---- lines
    def test_link_to_a_device_and_to_another_shape(self):
        a, b = self.shape(), self.shape(text='b')
        r = self.send('post', f'{API}/shape-links/', {'shape': a.pk, 'device': self.devs['core'].pk, 'medium': 'radio', 'label': '17 GHz'})
        self.assertEqual(r.status_code, 201)
        edge = r.json()['edge']
        self.assertEqual((edge['source'], edge['target'], edge['medium'], edge['elabel']), (f's{a.pk}', f'd{self.devs["core"].pk}', 'radio', '17 GHz'))
        self.assertTrue(edge['slink'] and edge['peer'])           # drawn like a peer link: no arrow, not part of the dependencies
        r = self.send('post', f'{API}/shape-links/', {'shape': a.pk, 'other_shape': b.pk})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['edge']['target'], f's{b.pk}')

    def test_link_validation(self):
        a, b = self.shape(), self.shape(text='b')
        elsewhere = self.shape(text='c', scope='all')
        core = self.devs['core'].pk
        bad = [
            {'shape': a.pk},                                          # nothing to link to
            {'shape': a.pk, 'device': core, 'other_shape': b.pk},     # two ends
            {'shape': a.pk, 'other_shape': a.pk},                     # itself
            {'shape': a.pk, 'other_shape': elsewhere.pk},             # another map
            {'shape': a.pk, 'device': 999999},                        # unknown device
            {'shape': a.pk, 'device': core, 'medium': 'pigeon'},
        ]
        for body in bad:
            self.assertEqual(self.send('post', f'{API}/shape-links/', body).status_code, 400, body)
        self.send('post', f'{API}/shape-links/', {'shape': a.pk, 'device': core})
        self.assertEqual(self.send('post', f'{API}/shape-links/', {'shape': a.pk, 'device': core}).status_code, 400)      # duplicate
        self.send('post', f'{API}/shape-links/', {'shape': a.pk, 'other_shape': b.pk})
        self.assertEqual(self.send('post', f'{API}/shape-links/', {'shape': b.pk, 'other_shape': a.pk}).status_code, 400)  # the same pair reversed
        self.assertEqual(ShapeLink.objects.count(), 2)

    def test_patch_and_delete_a_line_but_the_ends_stay(self):
        a = self.shape()
        link = ShapeLink.objects.create(shape=a, device=self.devs['core'])
        r = self.send('patch', f'{API}/shape-links/{link.pk}/', {'medium': 'optical', 'label': 'vlan 194'})
        self.assertEqual((r.status_code, r.json()['edge']['medium'], r.json()['edge']['elabel']), (200, 'optical', 'vlan 194'))
        self.assertEqual(self.send('patch', f'{API}/shape-links/{link.pk}/', {'device': self.devs['sw1'].pk}).status_code, 400)
        self.assertEqual(self.send('delete', f'{API}/shape-links/{link.pk}/').status_code, 200)
        self.assertEqual(ShapeLink.objects.count(), 0)

    def test_deleting_a_device_removes_its_lines_not_the_shape(self):
        a = self.shape()
        ShapeLink.objects.create(shape=a, device=self.devs['x'])
        self.devs['x'].delete()
        self.assertEqual(ShapeLink.objects.count(), 0)
        self.assertTrue(MapShape.objects.filter(pk=a.pk).exists())

    # ---- the graph
    def test_graph_shows_the_shapes_of_its_own_map_only(self):
        mine = self.shape(text='mine')
        self.shape(text='elsewhere', scope='site:999999')
        self.shape(text='everywhere', scope='all')
        self.assertIn(f's{mine.pk}', self.nodes(site_id=self.site))
        self.assertEqual({n['label'] for n in self.nodes(site_id=self.site).values() if n.get('shape')}, {'mine'})
        self.assertEqual({n['label'] for n in self.nodes().values() if n.get('shape')}, {'everywhere'})
        custom = CustomMap.objects.create(name='m')
        self.shape(text='on a custom map', scope=f'map:{custom.pk}')
        self.assertEqual({n['label'] for n in self.nodes(map_id=custom.pk).values() if n.get('shape')}, {'on a custom map'})
        # the branch of one device is about dependencies: no shapes
        self.assertEqual({n['label'] for n in self.nodes(device_id=self.devs['core'].pk).values() if n.get('shape')}, set())
        self.assertFalse(build_graph(device_id=self.devs['core'].pk)['shapes_enabled'])
        self.assertTrue(build_graph(site_id=self.site)['shapes_enabled'])

    def test_a_shape_does_not_change_the_dependencies_or_the_device_count(self):
        before = build_graph(site_id=self.site)
        a = self.shape()
        ShapeLink.objects.create(shape=a, device=self.devs['core'])
        after = build_graph(site_id=self.site)
        self.assertEqual(len([e for e in after['edges'] if not e['data'].get('slink')]), len(before['edges']))
        self.assertEqual(Dependency.objects.count(), 1)
        self.assertEqual([n['data']['label'] for n in after['nodes'] if not n['data'].get('shape')],
                         [n['data']['label'] for n in before['nodes']])

    def test_lines_are_drawn_only_when_both_ends_are_on_the_map(self):
        a, b = self.shape(), self.shape(text='b')
        ShapeLink.objects.create(shape=a, device=self.devs['core'])
        ShapeLink.objects.create(shape=a, other_shape=b)
        outside = ShapeLink.objects.create(shape=a, device=self.devs['x'])           # 'x' has no dependency: not on the map
        edges = {e['data']['id']: e['data'] for e in build_graph(site_id=self.site)['edges'] if e['data'].get('slink')}
        self.assertEqual(len(edges), 2)
        self.assertNotIn(f'l{outside.pk}', edges)

    def test_the_page_carries_what_the_dialogs_need(self):
        self.shape()
        page = self.client.get(f'/plugins/dependencies/graph/?site={self.site}').content.decode()
        for needle in ('"shape_api": "/api/plugins/dependencies/shapes/"', '"shape_link_api": "/api/plugins/dependencies/shape-links/"',
                       '"shape_options":', '"shapes_enabled": true', 'id="dep-add-shape"', 'id="dep-leg-shapes"'):
            self.assertIn(needle, page)
        options = build_graph(site_id=self.site)['shape_options']
        self.assertEqual({k['value'] for k in options['kinds']}, {'device', 'note', 'cloud', 'map'})
        for color in options['colors']:
            self.assertEqual(set(color['light']), {'fill', 'line', 'text'})
            self.assertEqual(set(color['dark']), {'fill', 'line', 'text'})

    # ---- a shape that opens another map
    def test_map_shape_opens_a_map_and_shows_its_state(self):
        other = CustomMap.objects.create(name='Core ring')
        other.devices.set([self.devs['core'], self.devs['sw1']])
        r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'map', 'target': f'map:{other.pk}', 'text': ''})
        self.assertEqual(r.status_code, 201, r.content)
        node = r.json()['node']
        self.assertEqual((node['skind'], node['label'], node['target'], node['map_url']), ('map', 'Core ring', f'map:{other.pk}', f'/plugins/dependencies/graph/?map={other.pk}'))
        self.assertEqual((node['info'], node['state'], node['members']), ('2 devices', 'none', sorted([self.devs['core'].pk, self.devs['sw1'].pk])))
        self.assertFalse(node['cloud'])
        self.assertFalse(node['external'])                       # a tap in the edit mode must not leave the page
        now = timezone.now()
        DeviceStatus.objects.create(device=self.devs['core'], state='down', source='icmp', last_checked=now, last_changed=now)
        DeviceStatus.objects.create(device=self.devs['sw1'], state='up', source='icmp', last_checked=now, last_changed=now)
        node = self.nodes(site_id=self.site)[f's{MapShape.objects.get().pk}']
        self.assertEqual((node['state'], node['info']), ('down', '2 devices · 1 down'))

    def test_map_shape_can_open_a_site_a_region_and_all(self):
        region = Region.objects.create(name='North', slug='north')
        other_site = Site.objects.create(name='Far', slug='far', region=region)
        self.devs['x'].site = other_site
        self.devs['x'].save()
        self.dep('core', 'x')
        for target, name, count in ((f'site:{other_site.pk}', 'Far', 1), (f'region:{region.pk}', 'North', 1), ('all', 'All dependencies', 3)):
            r = self.send('post', f'{API}/shapes/', {'scope': 'all' if target != 'all' else self.scope, 'kind': 'map', 'target': target, 'text': ' '})
            self.assertEqual(r.status_code, 201, (target, r.content))
            self.assertEqual((r.json()['node']['label'], len(r.json()['node']['members'])), (name, count), target)

    def test_map_shape_needs_an_existing_other_map(self):
        for bad in ({}, {'target': ''}, {'target': 'site:99999'}, {'target': 'region:99999'}, {'target': 'map:99999'}, {'target': 'nowhere'},
                    {'target': self.scope}):
            r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'map', **bad})
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn('target', r.json(), bad)
        self.assertEqual(MapShape.objects.count(), 0)

    def test_the_text_of_a_map_shape_can_be_its_own_and_the_target_is_dropped_by_other_kinds(self):
        other = CustomMap.objects.create(name='Core ring')
        r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'map', 'target': f'map:{other.pk}', 'text': 'Optical ring'})
        shape = MapShape.objects.get()
        self.assertEqual((r.json()['node']['label'], shape.text), ('Optical ring', 'Optical ring'))
        r = self.send('patch', f'{API}/shapes/{shape.pk}/', {'kind': 'note'})
        shape.refresh_from_db()
        self.assertEqual((r.status_code, shape.kind, shape.target), (200, 'note', ''))
        self.assertNotIn('map_url', r.json()['node'])
        r = self.send('post', f'{API}/shapes/', {'scope': self.scope, 'kind': 'note', 'text': 'x', 'target': 'all'})
        self.assertEqual(MapShape.objects.get(pk=r.json()['id']).target, '')

    def test_a_deleted_target_leaves_a_shape_that_says_so(self):
        other = CustomMap.objects.create(name='Gone soon')
        shape = self.shape(kind='map', target=f'map:{other.pk}', text='Gone soon')
        other.delete()
        node = self.nodes(site_id=self.site)[shape.node_key]
        self.assertEqual((node['map_url'], node['info'], node['members']), ('', 'map not found', []))

    def test_the_dialog_offers_the_maps(self):
        other = CustomMap.objects.create(name='Core ring')
        region = Region.objects.create(name='North', slug='north')
        groups = {g['label']: g['items'] for g in build_graph(site_id=self.site)['shape_options']['targets']}
        self.assertEqual(set(groups), {'Whole graph', 'Custom maps', 'Regions', 'Locations'})
        self.assertIn({'value': f'map:{other.pk}', 'label': 'Core ring'}, groups['Custom maps'])
        self.assertIn({'value': f'region:{region.pk}', 'label': 'North'}, groups['Regions'])
        self.assertIn({'value': f'site:{self.site}', 'label': 'S'}, groups['Locations'])

    # ---- layout and permissions
    def test_the_layout_can_hold_the_position_of_a_shape(self):
        shape = self.shape()
        r = self.send('post', '/plugins/dependencies/graph/layout/', {'scope': self.scope, 'positions': {shape.node_key: [10, 20]}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(build_graph(site_id=self.site)['positions'][shape.node_key], [10.0, 20.0])
        self.assertEqual(self.send('post', '/plugins/dependencies/graph/layout/', {'scope': self.scope, 'positions': {'q1': [1, 2]}}).status_code, 400)

    def test_permissions_follow_the_dependency_permissions(self):
        shape = self.shape()
        user = get_user_model().objects.create_user('ro', 'ro@example.com', 'x')
        permission = ObjectPermission.objects.create(name='read', actions=['view'])
        permission.object_types.set([ContentType.objects.get_for_model(Dependency)])
        permission.users.add(user)
        viewer = Client()
        viewer.force_login(user)
        body = {'scope': self.scope, 'kind': 'note', 'text': 'x'}
        self.assertEqual(self.send('post', f'{API}/shapes/', body, viewer).status_code, 403)
        self.assertEqual(self.send('patch', f'{API}/shapes/{shape.pk}/', {'text': 'y'}, viewer).status_code, 403)
        self.assertEqual(self.send('delete', f'{API}/shapes/{shape.pk}/', None, viewer).status_code, 403)
        self.assertEqual(self.send('post', f'{API}/shape-links/', {'shape': shape.pk, 'device': self.devs['core'].pk}, viewer).status_code, 403)
        self.assertTrue(MapShape.objects.filter(pk=shape.pk, text='UPS 850').exists())
