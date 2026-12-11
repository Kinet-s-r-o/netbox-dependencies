"""Data for the visual graph (Cytoscape.js): maps per location / region.

Map (scope):
  * 'all'        — all dependencies,
  * 'site:<id>'  — devices of the given location,
  * 'region:<id>' — devices of all locations in the region and its sub-regions.
Devices outside the map that are linked to it are shown as "clouds" (one per location)
(external) — a click opens the map of their location.
"""
from collections import Counter, defaultdict

from django.db import transaction
from django.db.models import Q
from django.urls import reverse

from dcim.models import Device, Region, Site

from .choices import ShapeColorChoices, ShapeKindChoices
from .icons import RULES as ICON_RULES, graph_icons
from .layout import compose
from .models import CustomMap, Dependency, DeviceLabel, DeviceStatus, MapShape, NodePosition, PeerLink, ShapeLink, TopologyDevice
from .status import down_device_ids, suppressed_info


def scope_key(site_id=None, region_id=None):
    if site_id:
        return f'site:{site_id}'
    if region_id:
        return f'region:{region_id}'
    return 'all'


class TargetResolver:
    """Resolves the target of a map shape ('all', 'site:<id>', 'region:<id>', 'map:<id>') to its name, its address and the state of the devices
    on that map. The lookups shared by several shapes are done once."""

    def __init__(self):
        self._graph = None
        self._down = None
        self._regions = None

    def graph(self):
        """{device id: (site id, region id)} of the devices that are in the graph at all."""
        if self._graph is None:
            ids = ({i for pair in Dependency.objects.values_list('upstream_id', 'downstream_id') for i in pair}
                   | set(TopologyDevice.objects.values_list('device_id', flat=True))
                   | {i for pair in PeerLink.objects.values_list('device_a_id', 'device_b_id') for i in pair})
            self._graph = {pk: (site, region) for pk, site, region in
                           Device.objects.filter(pk__in=ids).values_list('pk', 'site_id', 'site__region_id')}
        return self._graph

    def regions(self):
        if self._regions is None:
            self._regions = _region_maps()
        return self._regions

    def down(self):
        if self._down is None:
            self._down = down_device_ids()
        return self._down

    def resolve(self, target):
        """{'name', 'url', 'ids', 'state', 'info'} of the target map, or None when it does not exist (any more)."""
        kind, _, raw = (target or '').partition(':')
        pk = int(raw) if raw.isdigit() else None
        graph = self.graph()
        if target == 'all':
            name, url, ids = 'All dependencies', graph_url(), set(graph)
        elif kind == 'site' and pk:
            site = Site.objects.filter(pk=pk).first()
            if not site:
                return None
            name, url, ids = site.name, graph_url(site=pk), {d for d, (s, _r) in graph.items() if s == pk}
        elif kind == 'region' and pk:
            regions, children = self.regions()
            if pk not in regions:
                return None
            tree = _region_subtree(pk, children)
            name, url, ids = regions[pk]['name'], graph_url(region=pk), {d for d, (_s, r) in graph.items() if r in tree}
        elif kind == 'map' and pk:
            custom = CustomMap.objects.filter(pk=pk).first()
            if not custom:
                return None
            name, url, ids = custom.name, graph_url(map=pk), set(custom.devices.values_list('pk', flat=True))
        else:
            return None
        states = dict(DeviceStatus.objects.filter(device_id__in=ids).values_list('device_id', 'state'))
        down = self.down()
        member_states = ['down' if pk in down else ('unknown' if states.get(pk) == 'down' else states.get(pk, 'none')) for pk in ids]
        down_count = member_states.count('down')
        state = ('down' if down_count else 'none' if not ids else 'up' if all(s == 'up' for s in member_states)
                 else 'unknown' if any(s == 'unknown' for s in member_states) else 'none')
        info = f"{len(ids)} {'device' if len(ids) == 1 else 'devices'}" + (f' · {down_count} down' if down_count else '')
        return {'name': name, 'url': url, 'ids': sorted(ids), 'state': state, 'info': info}


def target_options(resolver=None):
    """The maps a map shape can open, in groups for a drop-down."""
    resolver = resolver or TargetResolver()
    regions, _children = resolver.regions()
    sites = {s for s, _r in resolver.graph().values()}
    groups = [
        ('Whole graph', [{'value': 'all', 'label': 'All dependencies'}]),
        ('Custom maps', [{'value': f'map:{m.pk}', 'label': m.name} for m in CustomMap.objects.order_by('name')]),
        ('Regions', sorted(({'value': f'region:{rid}', 'label': ' › '.join(r['name'] for r in _region_chain(rid, regions))} for rid in regions),
                           key=lambda o: o['label'].lower())),
        ('Locations', [{'value': f'site:{s.pk}', 'label': s.name} for s in Site.objects.filter(pk__in=sites).order_by('name')]),
    ]
    return [{'label': label, 'items': items} for label, items in groups if items]


def shape_options(resolver=None):
    """What the graph needs to offer the shapes in its dialogs: the kinds, the colours (with the real colours for both themes), the
    icons a device shape can have and the maps a map shape can open."""
    return {
        'targets': target_options(resolver),
        'kinds': [{'value': value, 'label': label} for value, label, *_ in ShapeKindChoices.CHOICES],
        'colors': [{'value': value, 'label': label, **ShapeColorChoices.PALETTE[value]}
                   for value, label, *_ in ShapeColorChoices.CHOICES],
        'icons': [{'value': 'cloud', 'label': 'Cloud'}] + [{'value': key, 'label': label} for key, label, _pattern in ICON_RULES],
    }


def shape_node(shape, resolver=None):
    """The node of a shape (a device that is not monitored, a note, a cloud, a link to a map) - also returned by the API when one is added or changed.
    A map shape also carries what the graph draws on its cloud: the state of the target map, its address and the devices to follow live."""
    lines = [line for line in shape.text.splitlines() if line.strip()]
    node = {
        'id': shape.node_key,
        'shape': True,
        'sid': shape.pk,
        'skind': shape.kind,
        'label': lines[0].strip() if lines else shape.get_kind_display(),
        'text': shape.text,
        'color': shape.color,
        'icon': shape.icon,
        'external': False,
        'cloud': False,
        'focus': False,
    }
    if shape.kind == ShapeKindChoices.MAP:
        found = (resolver or TargetResolver()).resolve(shape.target)
        node.update({
            'target': shape.target,
            'map_url': found['url'] if found else '',
            'members': found['ids'] if found else [],
            'state': found['state'] if found else 'none',
            'info': found['info'] if found else 'map not found',
            'target_name': found['name'] if found else '',
        })
    return node


def shape_edge(link):
    """The line of a shape link: no arrow (it is drawn like a peer link) and no effect on outages."""
    other = f'd{link.device_id}' if link.device_id else f's{link.other_shape_id}'
    return {
        'id': f'l{link.pk}',
        'slink': True,
        'peer': True,
        'source': f's{link.shape_id}',
        'target': other,
        'pk': link.pk,
        'type': 'link',
        'medium': link.medium,
        'description': '',
        'elabel': link.label,
        'label_text': link.label,
        'url': '',
        'edit_url': '',
    }


def _closure(start, adjacency):
    seen, stack = set(), [start]
    while stack:
        for nxt in adjacency.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _region_maps():
    regions = {r['id']: r for r in Region.objects.values('id', 'name', 'parent_id')}
    children = defaultdict(list)
    for r in regions.values():
        children[r['parent_id']].append(r['id'])
    return regions, children


def _region_subtree(region_id, children):
    ids, stack = set(), [region_id]
    while stack:
        rid = stack.pop()
        if rid in ids:
            continue
        ids.add(rid)
        stack.extend(children.get(rid, ()))
    return ids


def _region_chain(region_id, regions):
    chain = []
    while region_id:
        r = regions[region_id]
        chain.append(r)
        region_id = r['parent_id']
    return list(reversed(chain))


def _layout_from_children(key, node_ids, regions, region_children):
    """The layout of a map without a layout of its own, taken over from its sub-maps: a region from its sub-regions and the
    sites directly in it, the "All" map from the top-level regions and the sites without a region. A sub-region that has no
    layout either is composed from its own sub-maps. Returns {} when nothing below has a layout."""
    saved = defaultdict(dict)
    for scope, node, x, y in NodePosition.objects.filter(node__startswith='d').values_list('scope', 'node', 'x', 'y'):
        saved[scope][node] = (x, y)
    sites = list(Site.objects.values('id', 'name', 'region_id'))
    wanted = set(node_ids)

    def children(scope):
        if scope == 'all':
            regs = [r for r in regions.values() if r['parent_id'] is None]
            leaf = [s for s in sites if s['region_id'] is None]
        else:
            rid = int(scope.split(':')[1])
            regs = [regions[c] for c in region_children.get(rid, ())]
            leaf = [s for s in sites if s['region_id'] == rid]
        named = [(r['name'].lower(), f"region:{r['id']}") for r in regs] + [(s['name'].lower(), f"site:{s['id']}") for s in leaf]
        return [scope_ for _name, scope_ in sorted(named)]

    def layout_of(scope):
        own = {n: p for n, p in saved.get(scope, {}).items() if n in wanted}
        if own or scope.startswith('site:'):
            return own
        return compose([layout_of(c) for c in children(scope)], node_ids, leftovers=False)

    return compose([layout_of(c) for c in children(key)], node_ids)


def custom_names():
    """{device id: its name on the custom maps}"""
    return dict(DeviceLabel.objects.values_list('device_id', 'name'))


def single_node(device, custom=False):
    """The node data of one device, as the graph would build it (used when a device is added from the graph); `custom`: on a custom map."""
    device = Device.objects.select_related(
        'site__region', 'role', 'device_type', 'primary_ip4', 'primary_ip6', 'location', 'tenant').get(pk=device.pk)
    pk = device.pk
    ups = Counter({pk: Dependency.objects.filter(downstream_id=pk).count()})
    downs = Counter({pk: Dependency.objects.filter(upstream_id=pk).count()})
    rows = {r[0]: r[1:] for r in DeviceStatus.objects.filter(device_id=pk).values_list(
        'device_id', 'state', 'source', 'detail', 'last_changed')}
    states = {k: row[0] for k, row in rows.items()}
    topology = set(TopologyDevice.objects.filter(device_id=pk).values_list('device_id', flat=True))
    peers = Counter({pk: PeerLink.objects.filter(Q(device_a_id=pk) | Q(device_b_id=pk)).count()})
    return node_data(device, ups, downs, states, rows, suppressed_info(), topology, peer_count=peers,
                     names=custom_names() if custom else None)


def copy_to_custom_map(scope, name, user=None):
    """A new custom map made from a map: the devices on it (without the clouds of other locations, which a custom map draws by itself),
    their layout as it is drawn now and the shapes with their lines. `scope` is 'site:<id>', 'region:<id>' or 'map:<id>' (a custom map is
    duplicated). The copy is a fixed list of devices: devices that come to the original later do not appear in it. Raises ValueError with
    a message for the user."""
    kind, _, raw = (scope or '').partition(':')
    params = {'site': 'site_id', 'region': 'region_id', 'map': 'map_id'}
    if kind not in params or not raw.isdigit():
        raise ValueError('This map cannot be copied.')
    pk = int(raw)
    exists = {'site': Site, 'region': Region, 'map': CustomMap}[kind].objects.filter(pk=pk).exists()
    if not exists:
        raise ValueError('The map does not exist any more.')
    name = ' '.join((name or '').split())
    if not name or len(name) > 100:
        raise ValueError('The name must have 1 to 100 characters.')
    if CustomMap.objects.filter(name=name).exists():
        raise ValueError('A custom map with this name exists already.')

    graph = build_graph(**{params[kind]: pk})
    member_ids = [n['data']['devid'] for n in graph['nodes']
                  if n['data'].get('devid') and not n['data'].get('shape') and not n['data'].get('cloud')]
    with transaction.atomic():
        new = CustomMap.objects.create(name=name, owner=user if user and user.is_authenticated else None)
        new.devices.set(member_ids)
        if kind == 'map':
            new.hidden_sites.set(CustomMap.objects.get(pk=pk).hidden_sites.all())
        new_scope, members = f'map:{new.pk}', set(member_ids)
        shape_ids = {}
        for shape in MapShape.objects.filter(scope=scope).order_by('pk'):
            shape_ids[shape.pk] = MapShape.objects.create(
                scope=new_scope, kind=shape.kind, text=shape.text, color=shape.color, icon=shape.icon, target=shape.target,
                created_by=user if user and user.is_authenticated else None).pk
        links = 0
        for link in ShapeLink.objects.filter(shape_id__in=shape_ids).order_by('pk'):
            if link.other_shape_id:
                if link.other_shape_id not in shape_ids:
                    continue
                ShapeLink.objects.create(shape_id=shape_ids[link.shape_id], other_shape_id=shape_ids[link.other_shape_id],
                                         medium=link.medium, label=link.label)
            elif link.device_id in members:
                ShapeLink.objects.create(shape_id=shape_ids[link.shape_id], device_id=link.device_id, medium=link.medium, label=link.label)
            else:
                continue
            links += 1
        rows = []
        for node, (x, y) in graph['positions'].items():
            if node.startswith('d') and node[1:].isdigit() and int(node[1:]) in members or node.startswith('x'):
                rows.append(NodePosition(node=node, scope=new_scope, x=x, y=y))
            elif node.startswith('s') and node[1:].isdigit() and int(node[1:]) in shape_ids:
                rows.append(NodePosition(node=f's{shape_ids[int(node[1:])]}', scope=new_scope, x=x, y=y))
        NodePosition.objects.bulk_create(rows)
    return {'id': new.pk, 'name': new.name, 'url': graph_url(map=new.pk), 'devices': len(members), 'shapes': len(shape_ids), 'lines': links}


def device_in_scope(device, scope):
    """Does the map `scope` ('all', 'site:<id>', 'region:<id>', 'map:<id>') show this device?"""
    if scope.startswith('site:'):
        return device.site_id == int(scope.split(':')[1])
    if scope.startswith('region:'):
        regions, children = _region_maps()
        return device.site.region_id in _region_subtree(int(scope.split(':')[1]), children)
    if scope.startswith('map:'):
        return CustomMap.objects.filter(pk=int(scope.split(':')[1]), devices=device).exists()
    return True


def graph_url(**params):
    base = reverse('plugins:netbox_dependencies:graph')
    query = '&'.join(f'{k}={v}' for k, v in params.items() if v)
    return f'{base}?{query}' if query else base


def node_data(d, upstream_count, downstream_count, states, status_rows, suppressed, topology_ids,
              device_id=None, focus_id=None, peer_count=None, names=None):
    """The data of one device node of the graph (also returned by the API when a device is added from the graph)."""
    pk = d.pk
    return {
        'id': f'd{pk}',
        'suppressed': suppressed.get(pk),
        'devid': pk,
        'label': (names or {}).get(pk) or d.name or f'#{pk}',      # the name on a custom map, if the device has one
        'devname': d.name or f'#{pk}',                              # the name in NetBox
        'renamed': bool((names or {}).get(pk)),
        'site': d.site.name,
        'site_id': d.site_id,
        'site_geo': d.site.latitude is not None and d.site.longitude is not None,   # the site has a pin on the geographic map
        'role': d.role.name if d.role else '',
        'dtype': d.device_type.model if d.device_type_id else '',
        'ip': str((d.primary_ip4 or d.primary_ip6).address.ip) if (d.primary_ip4 or d.primary_ip6) else '',
        'location': d.location.name if d.location_id else '',
        'tenant': d.tenant.name if d.tenant_id else '',
        'serial': d.serial or '',
        'description': d.description or '',
        'comments': (d.comments or '')[:1000],
        'comments_more': len(d.comments or '') > 1000,
        'ups': upstream_count[pk],
        'downs': downstream_count[pk],
        'peers': peer_count[pk] if peer_count else 0,
        'state': states.get(pk, 'none'),
        'source': status_rows[pk][1] if pk in status_rows else '',
        'detail': status_rows[pk][2] if pk in status_rows else '',
        'since': status_rows[pk][3].isoformat() if pk in status_rows else '',
        'external': False,
        'cloud': False,
        'topo': pk in topology_ids,
        'focus': pk in (device_id, focus_id),
        'url': d.get_absolute_url(),
    }


def _merge_cloud_links(graph_edges):
    """Several links between the same device and the same cloud (or the same cloud and device) are drawn as one line "N links";
    a click on it lists them. A single link, and links in the opposite directions, stay as they are."""
    groups = defaultdict(list)
    for edge in graph_edges:
        d = edge['data']
        if d['source'].startswith('x') or d['target'].startswith('x'):
            groups[(d['source'], d['target'], d['peer'])].append(edge)
    merged_ids, merged = set(), []
    for (source, target, peer), members in groups.items():
        if len(members) < 2:
            continue
        rows = [m['data'] for m in members]
        merged_ids |= {r['id'] for r in rows}
        merged.append({'data': {
            'id': f"m:{source}>{target}:{int(peer)}", 'merged': True, 'peer': peer, 'source': source, 'target': target,
            'count': len(rows), 'elabel': f'{len(rows)} links', 'description': '', 'pk': 0,
            'medium': Counter(r['medium'] for r in rows).most_common(1)[0][0],
            'type': Counter(r['type'] for r in rows).most_common(1)[0][0],
            'items': [{k: r[k] for k in ('pk', 'peer', 'type', 'medium', 'description', 'url', 'edit_url',
                                         'from_id', 'to_id', 'from_name', 'to_name')} for r in rows],
        }})
    return [e for e in graph_edges if e['data']['id'] not in merged_ids] + merged


def build_graph(site_id=None, region_id=None, device_id=None, focus_id=None, map_id=None):
    """Returns a dict with nodes, edges, navigation items and saved positions."""
    custom = CustomMap.objects.filter(pk=map_id).first() if map_id else None
    key = f'map:{custom.pk}' if custom else scope_key(site_id, region_id)
    all_edges = list(Dependency.objects.select_related('upstream', 'downstream'))
    regions, region_children = _region_maps()

    edges = all_edges
    if device_id:  # only the branch of the device: ancestors + descendants
        up, down = defaultdict(set), defaultdict(set)
        for e in all_edges:
            down[e.upstream_id].add(e.downstream_id)
            up[e.downstream_id].add(e.upstream_id)
        keep = {device_id} | _closure(device_id, up) | _closure(device_id, down)
        edges = [e for e in all_edges if e.upstream_id in keep and e.downstream_id in keep]

    # devices put into the topology from the graph are on the maps of their location even without a dependency
    topology_ids = set() if device_id else set(TopologyDevice.objects.values_list('device_id', flat=True))
    ids = {e.upstream_id for e in edges} | {e.downstream_id for e in edges}
    ids |= topology_ids
    all_peers = list(PeerLink.objects.all())
    if device_id:     # a branch shows the peer links between the devices of the branch only
        peer_links = [p for p in all_peers if p.device_a_id in ids and p.device_b_id in ids]
    else:
        peer_links = all_peers
        ids |= {p.device_a_id for p in peer_links} | {p.device_b_id for p in peer_links}
    members = set(custom.devices.values_list('pk', flat=True)) if custom else None
    if members:
        ids |= members          # members of a custom map are shown even without dependencies
    devices = {
        d.pk: d for d in Device.objects.filter(pk__in=ids).select_related(
            'site__region', 'role', 'device_type', 'primary_ip4', 'primary_ip6', 'location', 'tenant')
    }

    in_scope = set(ids)
    if site_id:
        in_scope = {pk for pk, d in devices.items() if d.site_id == site_id}
    elif region_id:
        rids = _region_subtree(region_id, region_children)
        in_scope = {pk for pk, d in devices.items() if d.site.region_id in rids}
    elif members is not None:
        in_scope = members

    edges = [e for e in edges if e.upstream_id in in_scope or e.downstream_id in in_scope]
    ids = {e.upstream_id for e in edges} | {e.downstream_id for e in edges}
    if members:
        ids |= members
    ids |= topology_ids & in_scope
    peer_links = [p for p in peer_links if p.device_a_id in in_scope or p.device_b_id in in_scope]
    ids |= {p.device_a_id for p in peer_links} | {p.device_b_id for p in peer_links}
    external = ids - in_scope
    hidden_sites = list(custom.hidden_sites.order_by('name')) if custom else []
    if hidden_sites:      # clouds hidden on this custom map: no cloud and no lines to it (members of such a location are drawn as usual)
        hidden_ids = {site.pk for site in hidden_sites}
        concealed = {pk for pk in external if devices[pk].site_id in hidden_ids}
        edges = [e for e in edges if e.upstream_id not in concealed and e.downstream_id not in concealed]
        peer_links = [p for p in peer_links if p.device_a_id not in concealed and p.device_b_id not in concealed]
        ids -= concealed
        external -= concealed
    status_rows = {
        r[0]: r[1:] for r in DeviceStatus.objects.filter(device_id__in=ids).values_list(
            'device_id', 'state', 'source', 'detail', 'last_changed')
    }
    states = {pk: row[0] for pk, row in status_rows.items()}
    upstream_count, downstream_count = Counter(), Counter()   # counts in the whole graph, not only on the map
    for e in all_edges:
        downstream_count[e.upstream_id] += 1
        upstream_count[e.downstream_id] += 1

    peer_count = Counter()
    for p in all_peers:
        peer_count[p.device_a_id] += 1
        peer_count[p.device_b_id] += 1
    suppressed = suppressed_info()
    names = custom_names() if custom else None
    nodes = []
    for pk in sorted(ids - external, key=lambda i: (devices[i].name or '').lower()):
        d = devices[pk]
        nodes.append({'data': node_data(d, upstream_count, downstream_count, states, status_rows, suppressed,
                                         topology_ids, device_id, focus_id, peer_count, names)})

    # devices from other locations are merged into one cloud per location
    clouds = defaultdict(list)
    for pk in external:
        clouds[devices[pk].site_id].append(pk)
    remote_map = {}  # id of a remote device -> id of its cloud (for the outage simulation)
    for site_pk, members in sorted(clouds.items(), key=lambda kv: devices[kv[1][0]].site.name.lower()):
        site = devices[members[0]].site
        member_states = [states.get(m, 'none') for m in members]
        down_count = member_states.count('down')
        cloud_state = (
            'down' if down_count
            else 'up' if all(s == 'up' for s in member_states)
            else 'unknown' if any(s == 'unknown' for s in member_states)
            else 'none'
        )
        for m in members:
            remote_map[m] = f'x{site_pk}'
        nodes.append({'data': {
            'id': f'x{site_pk}',
            'label': site.name,
            'info': f'{len(members)} linked' + (f' · {down_count} down' if down_count else ''),
            'member_list': [[m, devices[m].name or f'#{m}'] for m in sorted(members, key=lambda i: (devices[i].name or '').lower())][:40],
            'site': site.name,
            'state': cloud_state,
            'external': True,
            'cloud': True,
            'focus': False,
            'map_url': graph_url(site=site_pk, focus=members[0] if len(members) == 1 else None),
        }})

    def endpoint(device_pk):
        return f'x{devices[device_pk].site_id}' if device_pk in external else f'd{device_pk}'

    graph_edges = []
    for e in edges:
        remote = None
        if e.upstream_id in external:
            remote = devices[e.upstream_id].name
        elif e.downstream_id in external:
            remote = devices[e.downstream_id].name
        graph_edges.append({'data': {
            'id': f'e{e.pk}',
            'peer': False,
            'source': endpoint(e.upstream_id),
            'target': endpoint(e.downstream_id),
            'pk': e.pk,
            'type': e.dependency_type,
            'medium': e.medium,
            'description': e.description,
            'elabel': remote or '',
            'url': e.get_absolute_url(),
            'edit_url': f'{e.get_absolute_url()}edit/',
            'from_id': e.upstream_id, 'to_id': e.downstream_id,
            'from_name': devices[e.upstream_id].name, 'to_name': devices[e.downstream_id].name,
        }})

    for p in peer_links:
        remote = None
        if p.device_a_id in external:
            remote = devices[p.device_a_id].name
        elif p.device_b_id in external:
            remote = devices[p.device_b_id].name
        graph_edges.append({'data': {
            'id': f'p{p.pk}',
            'peer': True,
            'source': endpoint(p.device_a_id),
            'target': endpoint(p.device_b_id),
            'pk': p.pk,
            'type': 'peer',
            'medium': p.medium,
            'description': p.description,
            'elabel': remote or '',
            'url': p.get_absolute_url(),
            'edit_url': reverse('plugins:netbox_dependencies:peerlink_edit', args=[p.pk]),
            'from_id': p.device_a_id, 'to_id': p.device_b_id,
            'from_name': devices[p.device_a_id].name, 'to_name': devices[p.device_b_id].name,
        }})
    graph_edges = _merge_cloud_links(graph_edges)

    # shapes drawn on this map (not on the branch of one device) and their lines
    shapes = [] if device_id else list(MapShape.objects.filter(scope=key))
    shape_ids = {sh.pk for sh in shapes}
    shown_devices = ids - external
    resolver = TargetResolver()
    for shape in shapes:
        nodes.append({'data': shape_node(shape, resolver)})
    if shapes:
        for link in ShapeLink.objects.filter(shape__in=shapes):
            if (link.device_id in shown_devices) if link.device_id else (link.other_shape_id in shape_ids):
                graph_edges.append({'data': shape_edge(link)})

    # navigation: parent locations + neighbouring maps
    crumbs = [{'name': 'All', 'url': graph_url()}]
    title = 'All dependencies'
    if site_id:
        site = Site.objects.select_related('region').filter(pk=site_id).first()
        if site:
            title = site.name
            if site.region_id:
                crumbs += [{'name': r['name'], 'url': graph_url(region=r['id'])}
                           for r in _region_chain(site.region_id, regions)]
    elif custom:
        title = custom.name
        crumbs.append({'name': 'Custom maps', 'url': reverse('plugins:netbox_dependencies:custommap_list')})
    elif region_id and region_id in regions:
        chain = _region_chain(region_id, regions)
        title = regions[region_id]['name']
        crumbs += [{'name': r['name'], 'url': graph_url(region=r['id'])} for r in chain[:-1]]

    neighbours = Counter()
    for e in edges:
        for pk in (e.upstream_id, e.downstream_id):
            if pk in external:
                neighbours[devices[pk].site_id] += 1
    neighbour_sites = {s.pk: s for s in Site.objects.filter(pk__in=neighbours.keys())}
    neighbour_list = sorted(
        ({'name': neighbour_sites[sid].name, 'links': n, 'url': graph_url(site=sid)}
         for sid, n in neighbours.items()),
        key=lambda x: (-x['links'], x['name']),
    )

    positions = {p.node: [p.x, p.y] for p in NodePosition.objects.filter(scope=key)}
    inherited, inherited_from = False, ''
    if not positions and not custom and (key == 'all' or key.startswith('region:')):
        # a parent map without a layout of its own takes over the layouts of its sub-maps, side by side
        positions = _layout_from_children(key, [n['data']['id'] for n in nodes], regions, region_children)
        inherited, inherited_from = bool(positions), 'children'
    if not positions and key != 'all':
        # the map has no layout of its own -> start from the layout of the "All" map
        positions = {p.node: [p.x, p.y] for p in NodePosition.objects.filter(scope='all', node__startswith='d')}
        inherited, inherited_from = bool(positions), 'all'
    return {
        'nodes': nodes,
        'edges': graph_edges,
        'scope': key,
        'title': title,
        'crumbs': crumbs,
        'neighbours': neighbour_list,
        'positions': positions,
        'inherited': inherited,
        'inherited_from': inherited_from,
        'custom_map': {
            'id': custom.pk, 'name': custom.name,
            'edit_url': reverse('plugins:netbox_dependencies:custommap_edit', args=[custom.pk]),
        } if custom else None,
        'remote_map': remote_map,
        'hidden_clouds': [{'id': site.pk, 'name': site.name} for site in hidden_sites],
        'hidden_clouds_api': reverse('plugins-api:netbox_dependencies-api:map_hidden_clouds', args=[custom.pk]) if custom else '',
        'impact_url': reverse('plugins-api:netbox_dependencies-api:impact'),
        'states_url': reverse('plugins-api:netbox_dependencies-api:status_states'),
        'dependency_api': reverse('plugins-api:netbox_dependencies-api:dependency-list'),
        'peer_api': reverse('plugins-api:netbox_dependencies-api:peerlink-list'),
        'topology_url': reverse('plugins-api:netbox_dependencies-api:topology'),
        'device_label_api': reverse('plugins-api:netbox_dependencies-api:device_labels') if custom else '',
        'live_url': reverse('plugins:netbox_dependencies:live'),
        'search_url': reverse('plugins-api:netbox_dependencies-api:topology_search'),
        'icons': graph_icons(),
        'layout_url': reverse('plugins:netbox_dependencies:graph_layout'),
        'shapes_enabled': not device_id,
        'shape_api': reverse('plugins-api:netbox_dependencies-api:shapes'),
        'shape_link_api': reverse('plugins-api:netbox_dependencies-api:shape_links'),
        'shape_options': shape_options(resolver),
    }


def _walk_sites(nodes):
    for node in nodes:
        if node['kind'] == 'site':
            yield node
        yield from _walk_sites(node['children'])


def build_sidebar(site_id=None, region_id=None, map_id=None):
    """Tree Region -> Region -> Location with the number of devices in the graph and the number of outages.
    Empty branches are omitted."""
    edges = Dependency.objects.values_list('upstream_id', 'downstream_id')
    device_ids = ({i for pair in edges for i in pair} | set(TopologyDevice.objects.values_list('device_id', flat=True))
                  | {i for pair in PeerLink.objects.values_list('device_a_id', 'device_b_id') for i in pair})
    down = down_device_ids() & device_ids
    per_site = Counter()
    per_site_down = Counter()
    for pk, site_pk in Device.objects.filter(pk__in=device_ids).values_list('pk', 'site_id'):
        per_site[site_pk] += 1
        if pk in down:
            per_site_down[site_pk] += 1

    regions, region_children = _region_maps()
    sites_by_region = defaultdict(list)
    for s in Site.objects.filter(pk__in=per_site.keys()).values('id', 'name', 'region_id'):
        sites_by_region[s['region_id']].append(s)

    def site_node(s):
        return {
            'kind': 'site', 'id': s['id'], 'name': s['name'],
            'count': per_site[s['id']], 'down': per_site_down[s['id']],
            'url': graph_url(site=s['id']), 'active': s['id'] == site_id, 'open': s['id'] == site_id,
            'children': [], 'region_id': s['region_id'],
        }

    def region_node(rid):
        kids = [region_node(c) for c in sorted(region_children.get(rid, ()), key=lambda c: regions[c]['name'])]
        kids = [k for k in kids if k]
        sites = [site_node(s) for s in sorted(sites_by_region.get(rid, ()), key=lambda s: s['name'])]
        children = kids + sites
        if not children:
            return None
        return {
            'kind': 'region', 'id': rid, 'name': regions[rid]['name'],
            'count': sum(c['count'] for c in children), 'down': sum(c['down'] for c in children),
            'url': graph_url(region=rid), 'active': rid == region_id,
            'open': rid == region_id or any(c['open'] for c in children), 'children': children,
        }

    top = [region_node(r) for r in sorted(region_children.get(None, ()), key=lambda r: regions[r]['name'])]
    tree = [n for n in top if n]
    unassigned = [site_node(s) for s in sorted(sites_by_region.get(None, ()), key=lambda s: s['name'])]
    if unassigned:
        tree.append({
            'kind': 'group', 'id': 0, 'name': 'No region',
            'count': sum(c['count'] for c in unassigned), 'down': sum(c['down'] for c in unassigned),
            'url': None, 'active': False, 'open': any(c['open'] for c in unassigned), 'children': unassigned,
        })
    all_down = down_device_ids()
    members = defaultdict(set)
    for map_pk, device_pk in CustomMap.devices.through.objects.values_list('custommap_id', 'device_id'):
        members[map_pk].add(device_pk)
    custom = [
        {'id': m.pk, 'name': m.name, 'count': len(members[m.pk]), 'down': len(members[m.pk] & all_down),
         'url': graph_url(map=m.pk), 'active': m.pk == map_id}
        for m in CustomMap.objects.order_by('name')
    ]
    # where devices are down right now, so that nobody has to open the tree to find the red numbers: locations (with their region) and custom maps
    outages = []
    for node in [n for n in _walk_sites(tree)]:
        if node['down']:
            chain = _region_chain(node['region_id'], regions) if node['region_id'] else []
            outages.append({'name': node['name'], 'path': ' › '.join(r['name'] for r in chain), 'down': node['down'], 'url': node['url'],
                            'active': node['active'], 'kind': 'site'})
    outages += [{'name': m['name'], 'path': 'Custom map', 'down': m['down'], 'url': m['url'], 'active': m['active'], 'kind': 'map'}
                for m in custom if m['down']]
    outages.sort(key=lambda o: (-o['down'], o['name'].lower()))
    return {
        'tree': tree,
        'custom': custom,
        'outages': outages,
        'total': len(device_ids),
        'total_down': len(down),
    }
