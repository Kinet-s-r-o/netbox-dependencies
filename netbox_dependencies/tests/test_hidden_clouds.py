"""Hiding the cloud of another location on a custom map: only the drawing changes, the links stay."""
import json

from django.contrib.auth import get_user_model
from django.test import Client

from dcim.models import Device, Site
from netbox_dependencies.graph_data import build_graph, copy_to_custom_map
from netbox_dependencies.models import CustomMap, Dependency, PeerLink
from netbox_dependencies.tests.base import Base


class HiddenCloudTests(Base):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_superuser('hc', 'hc@example.com', 'x'))
        self.core = self.devs['core']
        self.far_site = Site.objects.create(name='Far', slug='far')
        self.far, self.far2 = (Device.objects.create(name=name, site=self.far_site, device_type=self.core.device_type, role=self.core.role)
                               for name in ('far', 'far2'))
        Dependency.objects.create(upstream=self.far, downstream=self.core)
        PeerLink.objects.create(device_a=self.core, device_b=self.far2)
        self.map = CustomMap.objects.create(name='Mine')
        self.map.devices.set([self.core])

    def hide(self, hidden=True, site=None, client=None):
        return (client or self.client).patch(f'/api/plugins/dependencies/maps/{self.map.pk}/hidden-clouds/',
                                             data=json.dumps({'site': site or self.far_site.pk, 'hidden': hidden}),
                                             content_type='application/json')

    def drawn(self, **params):
        graph = build_graph(**(params or {'map_id': self.map.pk}))
        return {n['data']['id'] for n in graph['nodes']}, graph

    def test_a_hidden_cloud_is_not_drawn_and_the_links_stay(self):
        cloud, core = f'x{self.far_site.pk}', f'd{self.core.pk}'
        self.assertEqual(self.drawn()[0], {core, cloud})
        self.assertEqual(self.hide().json(), {'hidden_sites': [self.far_site.pk]})
        nodes, graph = self.drawn()
        self.assertEqual((nodes, graph['edges'], graph['remote_map']), ({core}, [], {}))
        self.assertEqual(graph['hidden_clouds'], [{'id': self.far_site.pk, 'name': 'Far'}])
        self.assertEqual((Dependency.objects.count(), PeerLink.objects.count()), (1, 1))
        self.assertIn(cloud, self.drawn(site_id=self.core.site_id)[0])          # the map of the location is not touched
        self.assertEqual(self.hide(False).json(), {'hidden_sites': []})
        self.assertEqual(self.drawn()[0], {core, cloud})

    def test_a_member_of_a_hidden_location_is_drawn_with_its_links(self):
        self.hide()
        self.map.devices.add(self.far)
        nodes, graph = self.drawn()
        self.assertEqual(nodes, {f'd{self.core.pk}', f'd{self.far.pk}'})        # far2 stays hidden with its cloud
        self.assertEqual([(e['data']['source'], e['data']['target']) for e in graph['edges']], [(f'd{self.far.pk}', f'd{self.core.pk}')])

    def test_a_copy_of_the_map_keeps_the_hidden_clouds(self):
        self.hide()
        new = copy_to_custom_map(f'map:{self.map.pk}', 'Mine 2')
        self.assertEqual(list(CustomMap.objects.get(pk=new['id']).hidden_sites.all()), [self.far_site])

    def test_bad_input_and_a_user_who_may_not_change_maps(self):
        self.assertEqual(self.hide(site=999999).status_code, 400)
        self.assertEqual(self.hide(hidden='yes').status_code, 400)
        viewer = Client()
        viewer.force_login(get_user_model().objects.create_user('viewer', password='x'))
        self.assertEqual(self.hide(client=viewer).status_code, 403)
        self.assertEqual(list(self.map.hidden_sites.all()), [])
