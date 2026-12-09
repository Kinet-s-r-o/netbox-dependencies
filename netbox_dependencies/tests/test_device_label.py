"""The name of a device on the custom maps (the NetBox name stays on the other maps)."""
import json

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client

from netbox_dependencies.graph_data import build_graph
from netbox_dependencies.models import CustomMap, DeviceLabel
from netbox_dependencies.tests.base import Base
from users.models import ObjectPermission

API = '/api/plugins/dependencies'


class DeviceLabelTests(Base):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_superuser('dl', 'dl@example.com', 'x'))
        self.dep('core', 'sw1')
        self.core = self.devs['core']
        self.custom = CustomMap.objects.create(name='Ring')
        self.custom.devices.set([self.core, self.devs['sw1']])

    def send(self, body, client=None):
        return (client or self.client).post(f'{API}/device-labels/', data=json.dumps(body), content_type='application/json')

    def node(self, **kwargs):
        return next(n['data'] for n in build_graph(**kwargs)['nodes'] if n['data'].get('devid') == self.core.pk)

    def test_the_custom_map_shows_the_name_and_the_other_maps_keep_the_netbox_name(self):
        r = self.send({'device': self.core.pk, 'name': '  Optika   Nitra '})
        self.assertEqual((r.status_code, r.json()['label'], r.json()['devname']), (200, 'Optika Nitra', 'core'))
        custom = self.node(map_id=self.custom.pk)
        self.assertEqual((custom['label'], custom['devname'], custom['renamed']), ('Optika Nitra', 'core', True))
        for kwargs in ({}, {'site_id': self.core.site_id}):
            other = self.node(**kwargs)
            self.assertEqual((other['label'], other['renamed']), ('core', False))

    def test_an_empty_name_or_the_netbox_name_takes_it_back(self):
        self.send({'device': self.core.pk, 'name': 'Optika'})
        r = self.send({'device': self.core.pk, 'name': ''})
        self.assertEqual((r.json()['name'], r.json()['label']), ('', 'core'))
        self.assertFalse(DeviceLabel.objects.exists())
        self.send({'device': self.core.pk, 'name': 'Optika'})
        self.send({'device': self.core.pk, 'name': 'core'})
        self.assertFalse(DeviceLabel.objects.exists())
        self.assertEqual(self.node(map_id=self.custom.pk)['label'], 'core')

    def test_a_second_save_changes_the_name_and_the_device_in_netbox_is_not_touched(self):
        self.send({'device': self.core.pk, 'name': 'One'})
        self.send({'device': self.core.pk, 'name': 'Two'})
        self.assertEqual(list(DeviceLabel.objects.values_list('name', flat=True)), ['Two'])
        self.core.refresh_from_db()
        self.assertEqual(self.core.name, 'core')

    def test_bad_input(self):
        self.assertEqual(self.send({'device': self.core.pk, 'name': 'x' * 61}).status_code, 400)
        self.assertEqual(self.send({'device': 0, 'name': 'x'}).status_code, 400)
        self.assertEqual(self.send({'name': 'x'}).status_code, 400)
        self.assertFalse(DeviceLabel.objects.exists())

    def test_adding_a_device_to_a_custom_map_returns_its_name_there(self):
        DeviceLabel.objects.create(device=self.devs['sw1'], name='Switch A')
        self.custom.devices.remove(self.devs['sw1'])
        r = self.client.post(f'{API}/topology/', data=json.dumps({'device': self.devs['sw1'].pk, 'scope': f'map:{self.custom.pk}'}),
                             content_type='application/json')
        self.assertEqual(r.json()['node']['label'], 'Switch A')
        r = self.client.post(f'{API}/topology/', data=json.dumps({'device': self.devs['sw1'].pk, 'scope': 'all'}), content_type='application/json')
        self.assertEqual(r.json()['node']['label'], 'sw1')

    def test_the_api_url_is_in_the_graph_of_a_custom_map_only(self):
        self.assertTrue(build_graph(map_id=self.custom.pk)['device_label_api'])
        self.assertFalse(build_graph()['device_label_api'])

    def test_it_needs_the_add_permission(self):
        viewer = Client()
        user = get_user_model().objects.create_user('ro', 'ro@example.com', 'x')
        permission = ObjectPermission.objects.create(name='read', actions=['view'])
        permission.users.add(user)
        permission.object_types.add(ContentType.objects.get_by_natural_key('dcim', 'device'))
        viewer.force_login(user)
        self.assertEqual(self.send({'device': self.core.pk, 'name': 'x'}, viewer).status_code, 403)

    def test_a_deleted_device_takes_its_name_with_it(self):
        DeviceLabel.objects.create(device=self.devs['sw1'], name='Switch A')
        self.devs['sw1'].delete()
        self.assertFalse(DeviceLabel.objects.exists())
