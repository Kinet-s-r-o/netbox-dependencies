from django.urls import path

from netbox.api.routers import NetBoxRouter

from . import views

router = NetBoxRouter()
router.register('dependencies', views.DependencyViewSet)
router.register('maps', views.CustomMapViewSet)
router.register('peers', views.PeerLinkViewSet)

urlpatterns = [
    path('impact/', views.ImpactAPIView.as_view(), name='impact'),
    path('map/', views.MapDataAPIView.as_view(), name='map'),
    path('overview/', views.OverviewAPIView.as_view(), name='overview'),
    path('topology/', views.TopologyAPIView.as_view(), name='topology'),
    path('topology/search/', views.TopologySearchAPIView.as_view(), name='topology_search'),
    path('topology/<int:device_id>/', views.TopologyDeviceAPIView.as_view(), name='topology_device'),
    path('map-copy/', views.MapCopyAPIView.as_view(), name='map_copy'),
    path('maps/<int:pk>/hidden-clouds/', views.MapHiddenCloudsAPIView.as_view(), name='map_hidden_clouds'),
    path('device-labels/', views.DeviceLabelAPIView.as_view(), name='device_labels'),
    path('shapes/', views.ShapesAPIView.as_view(), name='shapes'),
    path('shapes/<int:pk>/', views.ShapeAPIView.as_view(), name='shape'),
    path('shape-links/', views.ShapeLinksAPIView.as_view(), name='shape_links'),
    path('shape-links/<int:pk>/', views.ShapeLinkAPIView.as_view(), name='shape_link'),
    path('outages/', views.OutagesAPIView.as_view(), name='outages'),
    path('status/states/', views.StatesAPIView.as_view(), name='status_states'),
    path('status/targets/', views.StatusTargetsAPIView.as_view(), name='status_targets'),
    path('status/report/', views.StatusReportAPIView.as_view(), name='status_report'),
] + router.urls
