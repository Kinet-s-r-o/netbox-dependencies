from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from dcim.models import Device, Site
from netbox.api.viewsets import NetBoxModelViewSet
from users.models import Token

from ..filtersets import CustomMapFilterSet, DependencyFilterSet, PeerLinkFilterSet
from ..impact import get_impact
from ..geomap import build_map
from ..overview import build_overview
from ..graph_data import copy_to_custom_map, device_in_scope, graph_url, shape_edge, shape_node, single_node
from ..models import CustomMap, Dependency, DeviceLabel, DeviceStatus, MapShape, PeerLink, PollerHeartbeat, ShapeLink, TopologyDevice
from ..status import (
    analyze_outages,
    apply_icmp_report,
    poll_targets,
    poller_config,
    poller_settings,
    stale_sources,
    status_snapshot,
    suppressed_info,
    zabbix_covered_device_ids,
)
from .serializers import CustomMapSerializer, DependencySerializer, PeerLinkSerializer, ShapeLinkSerializer, ShapeSerializer


MAX_ROOT_CAUSES = 200
MAX_EXPLAINED = 500


def _limit(request, default, maximum):
    """?limit=N (1..maximum); an invalid value = default."""
    try:
        return max(1, min(int(request.query_params.get('limit', default)), maximum))
    except ValueError:
        return default


class CanChangeDependency(BasePermission):
    """change_dependency (POST would otherwise require add_dependency) and, with a token, a write-enabled token."""

    def has_permission(self, request, view):
        if isinstance(request.auth, Token) and not request.auth.write_enabled:
            return False
        return bool(request.user and request.user.is_authenticated and
                    request.user.has_perm('netbox_dependencies.change_dependency'))


class DependencyViewSet(NetBoxModelViewSet):
    queryset = Dependency.objects.select_related('upstream', 'downstream').prefetch_related('tags')
    serializer_class = DependencySerializer
    filterset_class = DependencyFilterSet

    @action(detail=True, methods=['post'], url_path='reverse', permission_classes=[CanChangeDependency])
    def reverse_direction(self, request, pk=None):
        """POST /api/plugins/dependencies/dependencies/<id>/reverse/ - swap upstream and downstream of the dependency
        (the same object). 400 when the reversed link would create a cycle."""
        dependency = get_object_or_404(
            Dependency.objects.restrict(request.user, 'change').select_related('upstream', 'downstream'), pk=pk)
        try:
            with transaction.atomic():
                dependency.reverse_direction()
        except DjangoValidationError as err:
            raise ValidationError({'detail': ' '.join(err.messages)})
        return Response(self.get_serializer(dependency).data)


class PeerLinkViewSet(NetBoxModelViewSet):
    queryset = PeerLink.objects.select_related('device_a', 'device_b').prefetch_related('tags')
    serializer_class = PeerLinkSerializer
    filterset_class = PeerLinkFilterSet


class MapDataAPIView(APIView):
    """GET /api/plugins/dependencies/map/ - the sites of the topology with their GPS position, live state and the links between sites
    (everything aggregated per site; used by the geographic map)."""

    queryset = Dependency.objects.none()

    def get(self, request):
        return Response(build_map())


class OverviewAPIView(APIView):
    """GET /api/plugins/dependencies/overview/?region=<id> - the clouds (regions / sites) of the graph with their live state and the
    merged links between them (the default view of the dependency graph)."""

    queryset = Dependency.objects.none()

    def get(self, request):
        region = request.query_params.get('region', '')
        return Response(build_overview(int(region) if region.isdigit() else None))


class TopologySearchAPIView(APIView):
    """GET /api/plugins/dependencies/topology/search/?q=<text>[&topology=1] - devices by name, IP or site: to add to the topology from
    the graph, or (topology=1) only the devices already in the topology, for the search in the sidebar of the graph."""

    queryset = Dependency.objects.none()

    def get(self, request):
        text = (request.query_params.get('q') or '').strip()
        if len(text) < 2:
            return Response({'results': []})
        devices = Device.objects.restrict(request.user, 'view').filter(
            Q(name__icontains=text) | Q(site__name__icontains=text) | Q(primary_ip4__address__startswith=text)
            | Q(primary_ip6__address__startswith=text)
        )
        if request.query_params.get('topology') == '1':
            devices = devices.filter(
                Q(upstream_dependencies__isnull=False) | Q(downstream_dependencies__isnull=False) | Q(dependency_topology__isnull=False)
                | Q(peer_links_a__isnull=False) | Q(peer_links_b__isnull=False)
            ).distinct()
        devices = devices.select_related('site', 'role', 'device_type', 'primary_ip4', 'primary_ip6').order_by('name')[:15]
        on_map = set(Dependency.objects.filter(Q(upstream__in=devices) | Q(downstream__in=devices)).values_list('upstream_id', flat=True))
        on_map |= set(Dependency.objects.filter(Q(upstream__in=devices) | Q(downstream__in=devices)).values_list('downstream_id', flat=True))
        on_map |= set(TopologyDevice.objects.filter(device__in=devices).values_list('device_id', flat=True))
        for first, second in PeerLink.objects.filter(Q(device_a__in=devices) | Q(device_b__in=devices)).values_list('device_a_id', 'device_b_id'):
            on_map |= {first, second}
        return Response({'results': [
            {'id': d.pk, 'name': d.name, 'site': d.site.name, 'site_id': d.site_id, 'role': d.role.name if d.role else '',
             'model': d.device_type.model if d.device_type_id else '', 'on_map': d.pk in on_map,
             'ip': str((d.primary_ip4 or d.primary_ip6).address.ip) if (d.primary_ip4 or d.primary_ip6) else '',
             'graph_url': graph_url(site=d.site_id, focus=d.pk)}
            for d in devices
        ]})


class TopologyAPIView(APIView):
    """POST /api/plugins/dependencies/topology/  {"device": <id>, "scope": "site:3"}

    Puts a device into the topology (it is then on the maps of its location even without a dependency) and returns its graph node.
    When `scope` is a custom map (`map:<id>`) and the user may change it, the device is added to the map as well.
    Requires the add permission on dependencies."""

    queryset = Dependency.objects.none()

    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        device = Device.objects.restrict(request.user, 'view').filter(pk=body.get('device') if isinstance(body.get('device'), int) else 0).first()
        if not device:
            return Response({'detail': 'Unknown device.'}, status=400)
        scope = str(body.get('scope') or 'all')
        _row, created = TopologyDevice.objects.get_or_create(device=device, defaults={'created_by': request.user})
        added_to_map = False
        if scope.startswith('map:') and scope.split(':')[1].isdigit() and request.user.has_perm('netbox_dependencies.change_custommap'):
            custom = CustomMap.objects.filter(pk=int(scope.split(':')[1])).first()
            if custom:
                custom.devices.add(device)
                added_to_map = True
        return Response({
            'created': created, 'added_to_map': added_to_map, 'in_scope': device_in_scope(device, scope),
            'site': {'id': device.site_id, 'name': device.site.name}, 'node': single_node(device, custom=added_to_map),
        }, status=201 if created else 200)


class TopologyDeviceAPIView(APIView):
    """DELETE /api/plugins/dependencies/topology/<device id>/ - takes a device out of the topology again (a device that still has
    dependencies stays on the maps because of them). With `?scope=map:<id>` it only takes the device off that custom map (the map is changed:
    needs the change permission on custom maps) and leaves the topology, the other maps and the status polling alone.
    Requires the delete permission on dependencies."""

    queryset = Dependency.objects.none()

    def delete(self, request, device_id):
        scope = request.query_params.get('scope') or ''
        if scope.startswith('map:') and scope.split(':')[1].isdigit():
            if not request.user.has_perm('netbox_dependencies.change_custommap'):
                return Response({'detail': 'Missing change_custommap permission.'}, status=403)
            custom = get_object_or_404(CustomMap, pk=int(scope.split(':')[1]))
            removed = custom.devices.filter(pk=device_id).exists()
            custom.devices.remove(device_id)
        else:
            removed = bool(TopologyDevice.objects.filter(device_id=device_id).delete()[0])
        still_linked = Dependency.objects.filter(Q(upstream_id=device_id) | Q(downstream_id=device_id)).exists()
        return Response({'removed': bool(removed), 'still_linked': still_linked})


def _invalid(serializer):
    """400 with the validation errors ({field: [messages]}), which the graph shows as they are."""
    return Response(serializer.errors, status=400)


class DeviceLabelAPIView(APIView):
    """POST /api/plugins/dependencies/device-labels/  {"device": 12, "name": "Optika - Nitra"}

    Sets the name of a device on the custom maps (the NetBox name is not changed); an empty name takes it back. Returns the name that the
    maps show. Needs the add permission on dependencies, like drawing a link."""

    queryset = Dependency.objects.none()

    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        device = Device.objects.restrict(request.user, 'view').filter(pk=body.get('device') if isinstance(body.get('device'), int) else 0).first()
        if not device:
            return Response({'device': ['Unknown device.']}, status=400)
        name = ' '.join(str(body.get('name') or '').split())
        if len(name) > 60:
            return Response({'name': ['At most 60 characters.']}, status=400)
        if name and name != device.name:
            DeviceLabel.objects.update_or_create(device=device, defaults={'name': name})
        else:
            DeviceLabel.objects.filter(device=device).delete()
            name = ''
        return Response({'device': device.pk, 'name': name, 'label': name or device.name or f'#{device.pk}', 'devname': device.name or f'#{device.pk}'})


class MapCopyAPIView(APIView):
    """POST /api/plugins/dependencies/map-copy/  {"scope": "site:3", "name": "Banska Bystrica - plan"}

    Makes a new custom map from a map (a location, a region or a custom map): its devices, their layout and the shapes with their lines.
    Returns {id, name, url, devices, shapes, lines}. Needs the add permission on custom maps."""

    queryset = CustomMap.objects.none()

    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        try:
            return Response(copy_to_custom_map(str(body.get('scope') or ''), str(body.get('name') or ''), request.user), status=201)
        except ValueError as exc:
            return Response({'name' if 'name' in str(exc) else 'scope': [str(exc)]}, status=400)


class MapHiddenCloudsAPIView(APIView):
    """PATCH /api/plugins/dependencies/maps/<id>/hidden-clouds/  {"site": 3, "hidden": true}

    Hides the cloud of a location on a custom map (or shows it again with "hidden": false). Only the drawing of this map changes: the
    dependencies and peer links stay. Needs the change permission on the custom map."""

    queryset = CustomMap.objects.none()

    def patch(self, request, pk):
        custom = get_object_or_404(CustomMap.objects.restrict(request.user, 'change'), pk=pk)
        body = request.data if isinstance(request.data, dict) else {}
        site = Site.objects.filter(pk=body.get('site') if isinstance(body.get('site'), int) else 0).first()
        if not site:
            return Response({'site': ['Unknown location.']}, status=400)
        if not isinstance(body.get('hidden'), bool):
            return Response({'hidden': ['true or false.']}, status=400)
        if body['hidden']:
            custom.hidden_sites.add(site)
        else:
            custom.hidden_sites.remove(site)
        return Response({'hidden_sites': sorted(custom.hidden_sites.values_list('pk', flat=True))})


class ShapesAPIView(APIView):
    """POST /api/plugins/dependencies/shapes/  {"scope": "site:3", "kind": "device", "text": "optika", "color": "yellow", "icon": "cloud"}
    or {"scope": "map:2", "kind": "map", "target": "site:3"} (a cloud that opens another map)

    Adds a shape (a device that is not monitored, a note or a link to another map) to a map and returns its graph node. Shapes have no status and no
    effect on outages. Needs the add permission on dependencies, like drawing a link."""

    queryset = Dependency.objects.none()

    def post(self, request):
        serializer = ShapeSerializer(data=request.data)
        if not serializer.is_valid():
            return _invalid(serializer)
        shape = serializer.save(created_by=request.user)
        return Response({**serializer.data, 'node': shape_node(shape)}, status=201)


class ShapeAPIView(APIView):
    """PATCH /api/plugins/dependencies/shapes/<id>/ changes a shape (change permission), DELETE removes it with its lines (delete permission)."""

    queryset = Dependency.objects.none()

    def patch(self, request, pk):
        shape = get_object_or_404(MapShape, pk=pk)
        serializer = ShapeSerializer(shape, data=request.data, partial=True)
        if not serializer.is_valid():
            return _invalid(serializer)
        shape = serializer.save()
        return Response({**serializer.data, 'node': shape_node(shape)})

    def delete(self, request, pk):
        shape = get_object_or_404(MapShape, pk=pk)
        links = list(ShapeLink.objects.filter(Q(shape=shape) | Q(other_shape=shape)).values_list('pk', flat=True))
        shape.delete()
        return Response({'deleted': True, 'links': links})


class ShapeLinksAPIView(APIView):
    """POST /api/plugins/dependencies/shape-links/  {"shape": 5, "device": 12 | "other_shape": 6, "medium": "radio", "label": "17 GHz"}

    Draws a line from a shape to a device or to another shape of the same map."""

    queryset = Dependency.objects.none()

    def post(self, request):
        serializer = ShapeLinkSerializer(data=request.data)
        if not serializer.is_valid():
            return _invalid(serializer)
        link = serializer.save()
        return Response({'id': link.pk, 'edge': shape_edge(link)}, status=201)


class ShapeLinkAPIView(APIView):
    """PATCH /api/plugins/dependencies/shape-links/<id>/ changes the medium or the label, DELETE removes the line."""

    queryset = Dependency.objects.none()

    def patch(self, request, pk):
        link = get_object_or_404(ShapeLink, pk=pk)
        serializer = ShapeLinkSerializer(link, data=request.data, partial=True)
        if not serializer.is_valid():
            return _invalid(serializer)
        link = serializer.save()
        return Response({'id': link.pk, 'edge': shape_edge(link)})

    def delete(self, request, pk):
        get_object_or_404(ShapeLink, pk=pk).delete()
        return Response({'deleted': True})


class CustomMapViewSet(NetBoxModelViewSet):
    queryset = CustomMap.objects.select_related('owner').prefetch_related('devices', 'tags')
    serializer_class = CustomMapSerializer
    filterset_class = CustomMapFilterSet


class ImpactAPIView(APIView):
    """GET /api/plugins/dependencies/impact/?device=<id>&device=<id>

    Returns the devices affected by an outage of the given devices."""

    queryset = Dependency.objects.none()  # permission handling v NetBoxe

    def get(self, request):
        ids = request.query_params.getlist('device')
        try:
            ids = [int(i) for i in ids]
        except ValueError:
            return Response({'detail': 'device must be an integer ID.'}, status=400)
        if not ids:
            return Response({'detail': 'At least one device parameter is required.'}, status=400)
        failed = Device.objects.restrict(request.user, 'view').filter(pk__in=ids)
        rows, summary = get_impact(failed.values_list('pk', flat=True))
        limit = _limit(request, default=1000, maximum=5000)
        return Response({
            'failed': [{'id': d.pk, 'name': d.name} for d in failed],
            'summary': summary,
            'affected_total': len(rows),
            'truncated': len(rows) > limit,
            'affected': [
                {
                    'id': r['device'].pk,
                    'name': r['device'].name,
                    'site': r['device'].site.name if r['device'].site else None,
                    'state': r['state'],
                    'depth': r['depth'],
                }
                for r in rows[:limit]
            ],
        })


class StatusTargetsAPIView(APIView):
    """GET /api/plugins/dependencies/status/targets/

    The devices the ICMP poller should ping (active, with a primary IP, without an active host in Zabbix and
    without the exclusion tag) and the poller settings configured in the UI, so the poller needs no restart to
    pick up a change. `?poller=<name>` selects the registered poller (its scope and overrides); `?in_graph=1|0` overrides
    the "only devices in the dependency tree" setting."""

    queryset = DeviceStatus.objects.none()

    def get(self, request):
        cfg = poller_config()
        flag = request.query_params.get('in_graph')
        only_in_graph = None if flag is None else flag in ('1', 'true', 'True')
        name = request.query_params.get('poller')
        settings, _entry = poller_settings(name, cfg)
        if not settings['enabled']:
            return Response({'count': 0, 'targets': [], 'settings': settings})
        visible = set(Device.objects.restrict(request.user, 'view').values_list('pk', flat=True))
        targets = [{'id': d.pk, 'name': d.name, 'ip': ip}
                   for d, ip in poll_targets(cfg, only_in_graph, poller=name) if d.pk in visible]
        return Response({'count': len(targets), 'targets': targets, 'settings': settings})


class StatusReportAPIView(APIView):
    """POST /api/plugins/dependencies/status/report/

    Body: {"results": [{"device": 12, "reachable": true, "detail": "rtt 3 ms"}, ...],
           "poller": {"name": "poller-1", "cycle_seconds": 4.2, "targets": 120, "reachable": 118, "unreachable": 2,
                      "paused": false, "version": "1.4.0"}}      ("poller" is optional: the heartbeat of the poller)
    Requires the change permission on device status."""

    queryset = DeviceStatus.objects.none()

    @staticmethod
    def _heartbeat(info):
        """Records the heartbeat of a poller; malformed values are ignored rather than rejected."""
        def number(key, cast, default=0):
            try:
                return cast(info.get(key, default))
            except (TypeError, ValueError):
                return default
        name = str(info.get('name') or 'poller')[:100]
        now = timezone.now()
        heartbeat, _ = PollerHeartbeat.objects.get_or_create(name=name, defaults={'first_seen': now, 'last_seen': now})
        heartbeat.last_seen = now
        heartbeat.cycle_seconds = number('cycle_seconds', float, None)
        heartbeat.targets = max(0, number('targets', int))
        heartbeat.reachable = max(0, number('reachable', int))
        heartbeat.unreachable = max(0, number('unreachable', int))
        heartbeat.paused = bool(info.get('paused'))
        heartbeat.version = str(info.get('version') or '')[:40]
        heartbeat.save()

    def post(self, request):
        if not request.user.has_perm('netbox_dependencies.change_devicestatus'):
            return Response({'detail': 'Missing change_devicestatus permission.'}, status=403)
        body = request.data if isinstance(request.data, dict) else {}
        results = body.get('results', [] if isinstance(body.get('poller'), dict) else None)
        if not isinstance(results, list):
            return Response({'detail': '"results" must be a list.'}, status=400)
        cfg = poller_config()
        covered = zabbix_covered_device_ids()
        ids = [r['device'] for r in results if isinstance(r, dict) and isinstance(r.get('device'), int)]
        known = set(Device.objects.filter(pk__in=ids).values_list('pk', flat=True))
        updated = changed = skipped = 0
        for r in results:
            if not isinstance(r, dict) or r.get('device') not in known or 'reachable' not in r:
                skipped += 1
                continue
            if r['device'] in covered:
                skipped += 1  # the device is monitored by Zabbix — it is the source of truth
                continue
            updated += 1
            if apply_icmp_report(r['device'], bool(r['reachable']), str(r.get('detail') or ''), cfg):
                changed += 1
        if isinstance(body.get('poller'), dict):
            self._heartbeat(body['poller'])
        return Response({'updated': updated, 'changed': changed, 'skipped': skipped})


class OutagesAPIView(APIView):
    """GET /api/plugins/dependencies/outages/ — current outages (root causes + impact)."""

    queryset = DeviceStatus.objects.none()

    def get(self, request):
        outages, explained = analyze_outages()
        return Response({
            'root_causes_total': len(outages),
            'explained_total': len(explained),
            'truncated': len(outages) > MAX_ROOT_CAUSES or len(explained) > MAX_EXPLAINED,
            'root_causes': [
                {
                    'id': o['device'].pk,
                    'name': o['device'].name,
                    'since': o['status'].last_changed,
                    'source': o['status'].source,
                    'detail': o['status'].detail,
                    'down_count': o['down_count'],
                }
                for o in outages[:MAX_ROOT_CAUSES]
            ],
            'explained': [
                {'id': e['device'].pk, 'name': e['device'].name,
                 'caused_by': [c.name for c in e['caused_by']]}
                for e in explained[:MAX_EXPLAINED]
            ],
            # devices that are out of the analysis right now (see Dependencies -> Suppressed devices)
            'suppressed': [{'device': pk, **info} for pk, info in suppressed_info().items()],
        })


class StatesAPIView(APIView):
    """GET /api/plugins/dependencies/status/states/ — current state of all devices
    and the root causes of outages (for the live refresh of the graph)."""

    queryset = DeviceStatus.objects.none()

    def get(self, request):
        states, roots = status_snapshot()
        return Response({'updated': timezone.now(), 'states': states, 'roots': roots, 'suppressed': suppressed_info(),
                         'stale_sources': stale_sources()})
