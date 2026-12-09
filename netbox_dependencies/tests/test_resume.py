"""The graph continues on the last map when it is opened from the menu, and the forms it links to come back to the map."""
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import Client

from netbox_dependencies.models import CustomMap
from netbox_dependencies.tests.base import Base

GRAPH = '/plugins/dependencies/graph/'


class ResumeGraphTests(Base):
    def setUp(self):
        self.client = Client()
        self.client.force_login(get_user_model().objects.create_superuser('rs', 'rs@example.com', 'x'))
        self.dep('core', 'sw1')
        self.site = self.devs['core'].site_id

    def test_the_menu_link_continues_on_the_last_map(self):
        self.client.get(f'{GRAPH}?site={self.site}')
        response = self.client.get(GRAPH)
        self.assertRedirects(response, f'{GRAPH}?site={self.site}', fetch_redirect_response=False)
        self.assertIn('Continuing on', ' '.join(str(m) for m in get_messages(response.wsgi_request)))

    def test_a_custom_map_is_remembered_too_and_the_extra_parameters_are_not(self):
        custom = CustomMap.objects.create(name='Ring')
        self.client.get(f'{GRAPH}?map={custom.pk}&force=1')
        self.assertRedirects(self.client.get(GRAPH), f'{GRAPH}?map={custom.pk}', fetch_redirect_response=False)

    def test_a_click_inside_the_graph_and_home_open_the_overview(self):
        self.client.get(f'{GRAPH}?site={self.site}')
        inside = self.client.get(GRAPH, HTTP_REFERER=f'http://testserver{GRAPH}?site={self.site}')
        self.assertEqual(inside.status_code, 200)
        self.assertEqual(self.client.get(GRAPH).status_code, 200)               # the overview is what it was left on now
        self.client.get(f'{GRAPH}?site={self.site}')
        self.assertEqual(self.client.get(f'{GRAPH}?home=1').status_code, 200)
        self.assertEqual(self.client.get(GRAPH).status_code, 200)

    def test_a_branch_or_a_notification_link_is_not_a_place_to_come_back_to(self):
        self.client.get(f'{GRAPH}?site={self.site}')
        self.client.get(f'{GRAPH}?branch={self.devs["core"].pk}')
        self.client.get(f'{GRAPH}?focus={self.devs["core"].pk}&impact=1')
        self.assertRedirects(self.client.get(GRAPH), f'{GRAPH}?site={self.site}', fetch_redirect_response=False)

    def test_a_map_that_is_gone_opens_the_overview(self):
        custom = CustomMap.objects.create(name='Gone')
        self.client.get(f'{GRAPH}?map={custom.pk}')
        custom.delete()
        self.assertEqual(self.client.get(GRAPH).status_code, 200)

    def test_a_forged_cookie_does_nothing(self):
        self.client.cookies['dep_graph_last'] = 'site=abc&region=x&view=evil&next=http://evil.example'
        self.assertEqual(self.client.get(GRAPH).status_code, 200)

    def test_the_edit_link_of_a_custom_map_comes_back_to_the_map(self):
        custom = CustomMap.objects.create(name='Ring')
        page = self.client.get(f'{GRAPH}?map={custom.pk}').content.decode()
        self.assertIn(f'?return_url=%2Fplugins%2Fdependencies%2Fgraph%2F%3Fmap%3D{custom.pk}', page)
