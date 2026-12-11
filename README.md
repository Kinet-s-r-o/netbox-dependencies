# NetBox Dependencies

A [NetBox](https://github.com/netbox-community/netbox) plugin that models **which device depends on which**
and answers the question *"if this device fails, what else goes down?"* — on a graph, in a tree, and
live, with optional notifications to Microsoft Teams, Slack or any webhook.

![Dependency graph with a live outage](docs/images/graph.png)

<details><summary>Dark theme</summary>

![Dependency graph, dark theme](docs/images/graph-dark.png)

</details>

*Screenshots use fictional demo data.*

## Features

- **Dependencies** between devices: upstream → downstream, link medium (Ethernet, optical, radio, VPN / tunnel, LTE / 5G, satellite).
  Cycles, self-references and duplicates are rejected. REST API included.
- **Export and import as CSV:** *All dependencies → Export → Re-importable CSV* downloads the (filtered) list in exactly the columns the *Import*
  page reads (`upstream,downstream,dependency_type,medium,description,tags`; devices by name). Edit it in a spreadsheet or
  import it into another NetBox. Import adds links and rejects duplicates; it does not update existing ones.
- **Interactive graph** (Cytoscape.js) per site, region or custom map; other locations appear as clouds that open
  their own map. Search, filters, role icons, PNG export, minimap. Click a link for its details (medium, type, description). Hover a device for its description and notes. *Filters → Link style* switches between curved and straight arrows (remembered per browser). Layouts are saved automatically; a region (or *All*) that has no layout of its own is composed from the layouts of its sub-locations, side by side.
- **One line per cloud:** several links between the same device and the same cloud (another location) are drawn as one thicker line labelled
  *N links*; click it for the list of the links (with *Open*, *Edit* and, in edit mode, *Delete* for each). Links to a cloud are always straight.
- **Clouds on custom maps:** a cloud is drawn because devices of the map are linked to devices of that location, which are not on the map. Add such
  a device to the map and it is drawn with its existing links (no need to delete or draw them again). To leave a location out of the picture, *Hide on
  this map* (right-click the cloud); *Hidden* above the map shows it again. Deleting a link is something else: the dependency is removed from all maps.
- **Clouds, level by level:** the graph opens as **clouds** - one per region (kraj, okres, obec, ... - any depth of NetBox regions) and per site that
  sits directly in the open region (sites without a region are on the top level). A cloud shows the number of sites and devices below it, turns red
  when something in it is down and is linked to the other clouds by one merged line per pair (click a line to list its links). Click a cloud to open
  the level below it - a region its sub-regions and sites, a site its devices. The *Devices* switch (above the graph) shows all devices of the open
  map at once, as before. Opening a site, a custom map, a branch or a link from a notification shows devices straight away. Clouds are not editable;
  you can drag them and the arrangement is remembered in your browser.
- **Edit the topology in the graph:** the *Edit* button switches on an edit mode. *Add device* searches NetBox and puts a device on the maps of its
  location (it stays in the topology until you remove it); drag from the dot under a device to the device that **depends on it** to create a
  dependency (a small dialog asks for the type and medium); click a link and *Delete link* to remove it. Every step has an *Undo*.
- **Peer links:** two **equal** devices (for example two aggregation switches cabled together, each with its own uplink) are linked with a peer link:
  a plain line without an arrow that has **no effect on the outage analysis**, so there is no need to decide which one is the parent.
  Hold *Shift* when you release the dragged arrow, or choose *Peer (equal)* in the dialog; peer links are also managed under *Dependencies →
  Peer links* and shown in the tree. A pair is either a dependency or a peer link.
- **Shapes (documenting things that are not monitored):** in edit mode *Add shape* puts four kinds of drawn objects on a map, like the labels of an
  old network map: a **device** (not monitored: a grey card with a dashed outline, an optional icon, a name and details; it has no status), a
  **note** (a coloured label with free text, for example a battery or a reminder), a **cloud** (a plain cloud with your own text, without an
  outline - a converter, a foreign network, a provider's link; it opens nothing and has no status) and a **map** (a cloud that opens another map - a custom map, a location, a region or the whole graph - and shows its
  state: it turns red when something on that map is down and counts its devices, like the submaps of The Dude; a custom map can mix such
  clouds with its devices). Eight colours for the light and the dark theme (a map cloud takes the colour of its state). Click a shape in edit mode to change its colour from the bar above it or to *Edit* / *Delete* it, with *Undo*. Shapes can be linked with a
  plain line (medium and a label such as *17 GHz*) to devices or to each other by dragging from their dot; they have **no effect on the outage
  analysis**, are never counted as devices and are shown only on the map where they were drawn (a site, a region, *All* or a custom map).
- **Selecting several items:** *Select* (above the graph) turns the drag on empty space into a selection rectangle (Ctrl+click adds one item);
  the selected items move together and, in the edit mode, a bar offers to remove them from the map after a confirmation (shapes and
  devices without links). In the edit mode *Snap* (in the bar on the map) puts dropped devices and shapes on a grid. Esc leaves the selection.
- **Copy a map into a custom map:** the *⋯* menu above the map of a location, a region or a custom map (*Copy to a custom map*) makes a new custom map from it - its
  devices, the layout as drawn now and the shapes with their lines - to change as you like (the original is not touched, devices that come to
  it later are not added). With a custom map it duplicates the map.
- **Device cards:** each card is filled with the colour of its state (green up, red down, grey unknown or not monitored, violet in a simulation),
  with the name in large text and an icon of the role.
- **Hover cards:** pointing at a device, a link or a cloud shows a card at the pointer at once instead of the slow browser tooltip - a device: names,
  role, the coloured state with how long and from which source, IP, site, number of links, description; a link: the two ends, type, medium,
  description and whether it is affected; a cloud: how many linked devices are up / down and which; a *Map* cloud: the state counts of that map. The
  cards look like the popup of a click (state box, facts in two columns, description). Nothing on touch screens, where a tap opens the details.
- **IP on the cards:** the *IP* button above the graph shows the primary IP address of a device under its name instead of its type (a device
  without an IP keeps its type); the choice is remembered in the browser.
- **Own name of a device on custom maps:** in the edit mode of a custom map *Rename* gives a device a name that all custom maps show on its
  card (the NetBox name is shown under it in the detail and the search finds both). The maps of locations, regions and *All*, the other pages and
  NetBox itself keep the NetBox name, and the device in NetBox is not changed. An empty name takes it back; the change has *Undo*.
- **Geographic map:** the sites of the topology on a free [OpenStreetMap](https://www.openstreetmap.org/) map by the GPS coordinates stored in NetBox
  (*Dependencies → Geographic map*): a marker per site coloured by its live state (devices, number down, pulsing root causes), a line between every
  two sites that are linked (styled by medium, red when the upstream end is down), a popup with the outages of the site and a link to its graph.
  Sites without coordinates are listed under the map.
- **Reverse a dependency** without deleting it: right-click a link in the graph (or *Reverse* in its popup), *Reverse direction* on the
  dependency page, or *Reverse selected* in the list. Upstream and downstream swap places on the same object (type, medium, description and
  tags stay); refused when it would create a cycle. API:
  `POST /api/plugins/dependencies/dependencies/<id>/reverse/`.
- **Find a device:** the filter above the locations in the graph also finds devices of the topology by name or IP and opens the map of their site with the device selected.
- **Left panel:** a list of outages on top, and a search that finds locations, maps and devices (arrows + Enter, Esc to clear, `f` to focus).
- **Back where you were:** *Edit* of a link or of a custom map returns to the map after *Cancel* / *Save*, and the menu link *Dependency graph*
  continues on the map you left last (*Open the overview* in the notice, or *All* in the breadcrumb, shows the overview).
- **Right-click menu of a device** (a long-press on a touch screen): *Highlight dependents* shows everything below it; *Add dependent…* / *Add parent…*
  lets you click the other device and draw the link without switching the edit mode on; *Rename…* and *Remove from map* (custom maps) work the same
  way; *Open in NetBox* and *Copy IP address*. The edit items appear only where you may change things. A location cloud and a *Map* cloud offer *Open map*.
- **Outage simulation** on its own page (*Dependencies → Outage simulation*) and in the graph opened from a notification: everything a failure would take down.
- **Add dependencies from the graph:** click a device and use *Add dependents* (this device is the upstream one) or *Add parent* (this device depends on others);
  the add page opens with the device filled in and returns to the graph afterwards.
- **Live status** from two sources: the [Zabbix](#zabbix-optional) sync and a built-in **ICMP poller** for devices
  that are not monitored elsewhere.
- **Suppressing devices:** take a device out of the outage analysis for a while — for example a backup unit that is switched off, or a device in
  planned maintenance (*Dependencies → Suppressed devices*, or *Suppress…* in the device popup of the graph). While suppressed it is treated as up:
  no root cause, no notification, nothing down below it (optionally the devices below it are ignored too). It ends at a chosen time or when you resume it.
- **Root-cause analysis**: a live outage is split into *root causes* and devices that are merely *explained* by an upstream failure.
- **Notifications** to any number of destinations (Teams, Slack, generic JSON webhook): one message per root-cause outage,
  one when it ends.
- Tree view, device tab "Dependencies", pagination and limits for large networks.

![Dependency tree](docs/images/tree.png)

![Outage simulation](docs/images/impact.png)

## Compatibility

Developed and tested with **NetBox v4.6.x** (`min_version = 4.6.0`), Python 3.12+.
Other NetBox versions are not tested.

## Installation

You need NetBox **4.6** (with PostgreSQL and Redis, as always) and a running NetBox **worker** (`rqworker`) — the worker runs the job
that refreshes the device status every minute. The plugin has no Python dependencies besides NetBox itself.

Pick the way you run NetBox: [with netbox-docker](#with-netbox-docker) or [a classic installation](#classic-installation-systemd-virtualenv).
Afterwards continue with [First steps](#first-steps).

### With netbox-docker

1. **Put the Dockerfile next to your `docker-compose.yml`.** Copy [examples/Dockerfile-Plugins](examples/Dockerfile-Plugins) into the
   netbox-docker folder. It installs the plugin from the release wheel (the NetBox image has no `git`). Open the file and set the version in
   both places of the URL to the one shown on the [Releases](https://github.com/Kinet-s-r-o/netbox-dependencies/releases/latest) page.
2. **Use that image** for the three NetBox services — add this to `docker-compose.override.yml`:

   ```yaml
   services:
     netbox:
       image: netbox-with-dependencies:latest
       build: {context: ., dockerfile: Dockerfile-Plugins}
       pull_policy: never
     netbox-worker:
       image: netbox-with-dependencies:latest
       pull_policy: never
     netbox-housekeeping:
       image: netbox-with-dependencies:latest
       pull_policy: never
   ```
3. **Enable the plugin** in `configuration/plugins.py` (keep the plugins you already have in the list):

   ```python
   PLUGINS = ['netbox_dependencies']

   PLUGINS_CONFIG = {
       'netbox_dependencies': {
           # everything here is optional — see "Configuration" below
           'public_url': 'https://netbox.example.com',     # the address of your NetBox, used for buttons in Teams / Slack messages
       },
   }
   ```
4. **Build and start:** `docker compose build && docker compose up -d`. The migrations run automatically when the container starts.

### Classic installation (systemd, virtualenv)

1. **Install the package** into the NetBox virtualenv. Use the wheel from the
   [latest release](https://github.com/Kinet-s-r-o/netbox-dependencies/releases/latest) — the version appears twice in the URL, use the one shown there:

   ```bash
   /opt/netbox/venv/bin/pip install https://github.com/Kinet-s-r-o/netbox-dependencies/releases/download/v1.22.0/netbox_dependencies-1.22.0-py3-none-any.whl
   ```

   To keep it across NetBox upgrades add the same URL as a line to `local_requirements.txt` in the NetBox directory.
2. **Enable it** in `configuration.py` — the same `PLUGINS` / `PLUGINS_CONFIG` as in step 3 above.
3. **Migrate and restart** NetBox *and* the worker:

   ```bash
   /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py migrate
   sudo systemctl restart netbox netbox-rq
   ```

### Check that it works

Log in: the menu **Dependencies** is in the sidebar. Superusers see everything; for other users grant object permissions on
*Dependencies → dependency / custom map / notification settings / poller settings* (view, and add / change / delete for editors).
If the menu is missing, see [Troubleshooting](#troubleshooting).

### First steps

1. **Add dependencies:** *Dependencies → Add dependencies* (pick the parent and several children at once), or import a CSV
   (*All dependencies → Import*; columns `upstream,downstream,dependency_type,medium,description,tags`).
2. **Open the graph** (*Dependencies → Dependency graph*): maps per site and region; right-click a device to highlight what depends on it.
3. **Get a live status** — at least one of:
   - the [ICMP poller](#icmp-poller) (a small container that pings the devices) — works for any device with a primary IP;
   - the [Zabbix](#zabbix-optional) integration, if you use Zabbix and the `netbox_zabbix_status` plugin (nothing to configure).
4. **Notifications (optional):** *Dependencies → Configuration → Notifications* → add a Teams / Slack / webhook destination and press *Test*.

### Upgrading

Install the newer wheel (new version in the URL), run `migrate`, restart NetBox and the worker, and — if you run the poller — change the poller
poller to the same version (change the `#v…` and the tag in its `build:` / `image:` lines and run `docker compose up -d --build dependencies-poller`). Read the [changelog](CHANGELOG.md) first.

### Uninstalling

To remove the data too, run `manage.py migrate netbox_dependencies zero` **first**; then remove `netbox_dependencies` from `PLUGINS`, restart,
and `pip uninstall netbox-dependencies`. Without the first step the tables (`netbox_dependencies_*`) simply stay in the database.

## Configuration

All keys of `PLUGINS_CONFIG['netbox_dependencies']` are optional:

| Key | Default | Meaning |
|---|---|---|
| `fail_threshold` | `3` | default for "failed rounds before DOWN" (change it later on the ICMP poller page) |
| `status_stale_after` | `600` | default for "a status older than this is unknown" (also editable on the poller page) |
| `zabbix_stale_after` | `900` | the same for the Zabbix snapshot |
| `zabbix_down_patterns` | see `__init__.py` | regexes; a Zabbix problem whose name matches means "unavailable" |
| `zabbix_sync_interval` | `1` | minutes between status syncs |
| `graph_max_nodes` | `1500` | larger graphs are not drawn (pick a site / map instead); `0` = no limit |
| `notifications_enabled`, `notification_delay_seconds`, `notify_recovery`, `public_url` | `True`, `120`, `True`, `''` | initial defaults for notifications; they can be changed in the UI afterwards |
| `notification_retention_days` | `90` | delete notification records this many days after the outage ended; `0` = keep |
| `map_tile_url`, `map_attribution`, `map_max_zoom` | OpenStreetMap, its attribution, `19` | background tiles of the geographic map; empty URL = no background |
| `map_layers` | `None` | the backgrounds offered in the layer switch: `None` = Street (the settings above), Terrain (OpenTopoMap) and Satellite (Esri); or your own list of `{'name', 'url', 'attribution', 'max_zoom', 'dark'}`; `[]` = no background |
| `map_default_center`, `map_default_zoom` | `[48.7, 19.5]`, `7` | the view when no site has coordinates yet |

## Geographic map

*Dependencies → Geographic map* (and the *Map* button in the graph) places every site that has devices in the topology on a map, using the **latitude and
longitude of the site** in NetBox. Sites without coordinates are listed below the map with a link to edit them. The state is refreshed every 30 seconds.

The background is **OpenStreetMap**, loaded by the browser (the Leaflet library itself is bundled with the plugin). Notes:

- The public OpenStreetMap tile server is meant for light use (see its [tile usage policy](https://operations.osmfoundation.org/policies/tiles/)); the
  attribution is shown on the map. For heavy use, or a network without internet access, run your own tile server and set
  `map_tile_url` (for example `https://tiles.example.com/{z}/{x}/{y}.png`) and `map_attribution` in `PLUGINS_CONFIG`.
  An empty `map_tile_url` shows only the sites and the links on a plain background.
- The layer switch (top right of the map) changes between Street, Terrain and Satellite; the choice is remembered in the browser. The Terrain and Satellite
  servers are public services with their own usage terms - replace them with `map_layers` if they do not fit your use.
- Sites that are close to each other on the screen are grouped into one larger pin (number of sites, red when any of them is down); a click zooms in,
  and the grouping follows the zoom. The position and zoom of the map are remembered in the browser, so the map opens where you left it.
- *Site names* shows the name of every site to the right of its pin (otherwise the name appears on hover); the choice is remembered in the browser.
- If you set a Content-Security-Policy in NetBox, allow the tile server in `img-src`.
- The tiles are requested by the browser, so the tile server sees which area is being viewed.
- NetBox stores coordinates for sites only, so all devices of a site are one marker; open the map of the site for the devices.

## ICMP poller

Devices that are not monitored in Zabbix can be pinged by a small separate container. At the start of every round it downloads the
list of targets **and its settings** from NetBox, pings the targets in parallel and reports raw results plus a heartbeat; the decision "DOWN"
(failure threshold) is made by the plugin.

Setting it up takes three steps and no Docker build. The poller needs its own NetBox user and API token — the plugin creates both for you:

1. **Create the user, the token and the environment file.** Run the command where NetBox runs. `--netbox-url` is the address of NetBox *as the
   poller container will see it* (with netbox-docker `http://netbox:8080`; otherwise your NetBox URL, for example `https://netbox.example.com`).

   With netbox-docker (run in the netbox-docker folder):

   ```bash
   docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py dependencies_setup_poller \
       --name netbox-poller --netbox-url http://netbox:8080 --write /tmp/dependencies-poller.env
   docker compose cp netbox:/tmp/dependencies-poller.env ./dependencies-poller.env
   docker compose exec netbox rm /tmp/dependencies-poller.env
   ```

   Without Docker:

   ```bash
   /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py dependencies_setup_poller \
       --name netbox-poller --netbox-url https://netbox.example.com --write dependencies-poller.env
   ```

   The command creates a dedicated user `dependencies-poller` (no password, not a superuser) that may only read devices and report device
   status, makes an API token for it and writes `dependencies-poller.env` (file mode 600, never overwritten). The token is shown only once; keep
   the file private and out of git. Add `--allowed-ip 10.0.0.5/32` to accept the token only from the poller's address, or run the command with
   `--rotate` later to replace the token.
2. **Add the service** to your compose file (next to the file from step 1; for netbox-docker `docker-compose.override.yml`). Use the same version
   as the plugin (`#v1.22.0` below). Docker builds the small image straight from this repository, so no registry or account is needed:

   ```yaml
   services:
     dependencies-poller:
       build: https://github.com/Kinet-s-r-o/netbox-dependencies.git#v1.22.0:poller
       image: netbox-dependencies-poller:1.22.0
       restart: unless-stopped
       env_file: dependencies-poller.env
       cap_drop: [ALL]
       cap_add: [NET_RAW]            # raw ICMP sockets, nothing else
       read_only: true
       security_opt: ["no-new-privileges:true"]
   ```

   A prebuilt image is published with every release as `ghcr.io/kinet-s-r-o/netbox-dependencies-poller:<version>` — you can use
   `image: ghcr.io/kinet-s-r-o/netbox-dependencies-poller:1.22.0` instead of the two lines `build:` and `image:` (it works once the package is public).
   If `docker compose build` stops with `failed to execute bake`, run it with `COMPOSE_BAKE=false`.
3. **Start it:** `docker compose up -d --build dependencies-poller` (the first start builds the image, about a minute) and look at `docker compose logs -f dependencies-poller` — after a round it prints
   `polled N devices`. The poller then appears under *Dependencies → Configuration → ICMP poller*.

Container environment variables: `NETBOX_URL`, `NETBOX_TOKEN`, `POLLER_NAME` (shown in NetBox; default the container's host name) and
`VERIFY_SSL` (1). `POLL_INTERVAL` (60), `PING_COUNT` (3), `PING_TIMEOUT` (1) and `PING_CONCURRENCY` (500) are only fallbacks until NetBox answers.

![ICMP poller page](docs/images/poller.png)

Everything else is managed in **Dependencies → Configuration → ICMP poller**, and a change applies in the poller's next round (no restart):

- **Is it alive?** One row per poller: status, last report, how long the last round took, how many devices it was assigned and how many are
  up / down. A poller that reports but is not registered shows as *auto-detected*.
- **Add / edit pollers** (*Add poller*, the pencil, *Register*): a description, enabled or not, a **scope** (sites) and its own interval,
  packets, timeout and concurrency (empty = the shared value). The *name* must equal the container's `POLLER_NAME`.
  A poller with sites pings only the devices of those sites and every other poller skips them, so one poller per network never pings a
  device twice. Pollers without sites share everything that nobody claims. NetBox does not start the container — it only manages it.
- **Shared settings:** enabled / paused, interval, packets per device, timeout, devices pinged at once, only devices that have a dependency,
  failed rounds before DOWN, how long a status stays valid.
- **Exclusion tag:** devices carrying this NetBox tag (default `no-ping`) are never pinged.
- **Silent-poller alert:** if a poller has not reported for the configured time (default 5 minutes) a message goes to the notification
  destinations, and another one when it is back. Use *forget* for a poller that was removed on purpose; a poller switched off in NetBox
  does not alert.

### Sizing

A *round* is the time to ping every device once; it should finish well within the interval. The worst case (every device is down, so every
packet waits for its timeout) is `ceil(devices / at once) × (packets × timeout + (packets − 1) × 0.2 s)`; devices that answer are done in
milliseconds, so real rounds are usually much shorter. The ICMP poller page shows this estimate per poller, warns when it exceeds the interval
and offers recommended profiles (*Use* fills the form, nothing is saved until *Save*):

| Profile | For | Interval | Packets × timeout | At once | Down device noticed after |
|---|---|---|---|---|---|
| Small network | up to ~200 devices | 60 s | 3 × 1.0 s | 200 | ~3 min (3 failed rounds) |
| Medium network | 200 – 1000 | 60 s | 2 × 1.0 s | 500 | ~3 min |
| Large network | 1000 – 5000 | 120 s | 2 × 0.8 s | 1000 | ~6 min |
| Fast detection | up to ~500, reliable network | 30 s | 2 × 0.5 s | 500 | ~1 min (2 failed rounds) |
| Slow links (radio, VPN, satellite) | any | 120 s | 4 × 2.0 s | 200 | ~6 min |

If a round is slower than the interval, rounds follow each other without a pause and a status older than its validity turns to *unknown*.
Fixes, in order: raise *devices pinged at once* (the page suggests a value), lower packets or timeout, lengthen the interval (and the validity),
or split the network: register several pollers and give each its own sites.

## Zabbix (optional)

Zabbix is optional. If you already monitor devices in Zabbix, the separate NetBox plugin
[netbox-zabbix-status](https://github.com/Kinet-s-r-o/netbox-zabbix-status) (by the same author, read-only) brings the Zabbix hosts and their
problems into NetBox and links them to devices. When it is installed, this plugin uses it — there is nothing to configure here:

- a system job reads its host snapshot every minute: a device is DOWN when its enabled Zabbix host has an unsuppressed problem matching
  `zabbix_down_patterns` (for example "Unavailable by ICMP ping");
- devices with an enabled Zabbix host are skipped by the ICMP poller, so nothing is monitored twice;
- the job also repairs a stuck NetBox *Zabbix sync* job (left in `running` after a worker restart).

Without that plugin the Zabbix part is simply inactive and the ICMP poller provides the status of every device.

## Notifications

Everything is configured in **Dependencies → Configuration → Notifications**.

![Notification settings](docs/images/notifications.png)

One message is sent per **root-cause outage** (not per affected device) once it has lasted the configured delay, and one when
the device is UP again (duration and peak impact). Several new root causes in one run are grouped into one message (10 are listed,
the rest is summarised). Every destination keeps its own delivery state: if one fails, only that one is retried (up to 10 times).
Each destination has a **Test** button that sends two clearly marked sample messages.

| Type | What to create | Payload |
|---|---|---|
| Microsoft Teams | Workflow *When a Teams webhook request is received* → *Post card in a chat or channel*, card = `triggerBody()?['card']` | `{"text", "card", "card_json"}` — Adaptive Card 1.4 |
| Slack | Slack app → *Incoming Webhooks* → add to a channel | `{"text", "attachments": [{"color", "blocks": [...]}]}` — Block Kit |
| Generic | any HTTP endpoint that accepts a JSON POST | see below |

**Generic webhook** body (`event` is `outage` or `recovery`; `test: true` for the sample messages):

```json
{"version": 1, "source": "netbox-dependencies", "event": "outage", "test": false,
 "sent_at": "2026-10-13T12:00:00+00:00", "text": "plain text summary",
 "outages": [{"device": {"id": 12, "name": "core-sw-02", "site": "HQ Campus", "url": "...", "graph_url": "..."},
              "started_at": "...", "duration_seconds": 1800, "source": "ICMP poller - no ICMP reply",
              "impact": {"down": 2, "affected": ["srv-erp-01", "dist-sw-01"]}}]}
```

`recovery` carries `recoveries: [{device, started_at, resolved_at, duration_seconds, peak_impact: {down}}]`.
If a **signing secret** is set, every request has the header `X-Signature-256: sha256=<hex HMAC-SHA256 of the raw body>` —
verify it before trusting a request.

Poller health messages use the same destinations: for the generic webhook `event` is `poller_down` or `poller_up` and the body carries
`poller: {name, last_seen, silent_seconds, url}`.

The command `manage.py dependencies_test_notifications [--destination NAME]` sends the sample messages from the command line.

## Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| No **Dependencies** menu after installation | NetBox was not restarted, or the plugin is not in `PLUGINS` | Check `PLUGINS`, run `migrate`, restart **NetBox and the worker**; look for the plugin on the *Plugins* page of the NetBox menu |
| `ModuleNotFoundError: netbox_dependencies` on start | installed into the wrong Python environment | Install with `/opt/netbox/venv/bin/pip` (in Docker: into the image, see the Dockerfile example) |
| Page changed after an upgrade but still looks old | NetBox keeps templates in memory until a restart | Restart NetBox |
| The graph is empty | there are no dependencies yet | *Dependencies → Add dependencies*, or import a CSV |
| All devices are grey / "unknown" | nothing reports a status | Start the ICMP poller, or install `netbox-zabbix-status`; the device also needs a primary IP for the poller |
| A device is grey although the poller runs | no primary IP, it carries the `no-ping` tag, it is in a site claimed by another poller, or it has a Zabbix host | See *What is pinged* on the ICMP poller page |
| The poller log shows `HTTP Error 403` | wrong or expired token, or the token is restricted by `--allowed-ip` | Run `dependencies_setup_poller --rotate` and update the env file |
| The poller log shows `Connection refused` / `Name or service not known` | `NETBOX_URL` is wrong for the container | Use the address the *poller container* can reach NetBox on |
| The poller is "silent" on its page | it stopped or cannot reach NetBox | `docker compose logs dependencies-poller` |
| No Teams / Slack messages | notifications are off, no destination, or the outage is shorter than the delay | *Configuration → Notifications*: switch them on, press *Test*; default delay is 2 minutes. Only devices that have a dependency are announced |
| "Failed" next to a destination | the webhook rejected the message | The error is shown next to it; Teams needs the card from `triggerBody()?['card']` (see Notifications) |

## REST API

| Endpoint | |
|---|---|
| `/api/plugins/dependencies/dependencies/` | CRUD for dependencies |
| `/api/plugins/dependencies/peers/` | CRUD for peer links |
| `/api/plugins/dependencies/topology/`, `.../topology/search/`, `.../topology/<device id>/` | add / search / remove devices of the topology (used by the graph's edit mode) |
| `/api/plugins/dependencies/shapes/`, `.../shapes/<id>/`, `.../shape-links/`, `.../shape-links/<id>/` | shapes drawn on a map and the lines between them (used by the graph's edit mode; permissions follow the dependency permissions) |
| `/api/plugins/dependencies/map-copy/` | POST `{"scope": "site:<id>" \| "region:<id>" \| "map:<id>", "name": "..."}`: a new custom map from a map (devices, layout, shapes; needs the add permission on custom maps) |
| `/api/plugins/dependencies/device-labels/` | POST `{"device": <id>, "name": "..."}`: the name of a device on the custom maps (empty: the NetBox name again; needs the add permission) |
| `/api/plugins/dependencies/maps/` | CRUD for custom maps |
| `/api/plugins/dependencies/maps/<id>/hidden-clouds/` | PATCH `{"site": <id>, "hidden": true \| false}`: hide or show the cloud of a location on a custom map (needs the change permission on custom maps) |
| `/api/plugins/dependencies/overview/?region=<id>` | the clouds of the graph (regions / sites) with their state and merged links |
| `/api/plugins/dependencies/impact/?device=<id>&device=<id>&limit=` | impact of failing devices |
| `/api/plugins/dependencies/outages/` | current root causes and explained outages |
| `/api/plugins/dependencies/status/targets/`, `.../status/report/`, `.../status/states/` | used by the poller and the graph |

## Impact rules

- A device needs **all** of its upstream devices: the failure of any one of them takes it **down**, and the outage propagates further down.
- Peer links (equal devices) have no effect on the outage analysis.

## Security notes

- Webhook URLs and signing secrets are stored **in plaintext in the NetBox database** (many webhook URLs are bearer secrets themselves).
  They are never shown again in the UI (only a masked form), never written to the change log and never logged.
  Restrict database access accordingly and use dedicated webhooks that can be revoked.
- The poller token is limited to what the poller does (read devices, report status); `dependencies_setup_poller` creates exactly that. Do not use an administrator token.
- Reporting a vulnerability: please open a private security advisory on GitHub instead of a public issue.

## Development

```bash
# inside a NetBox container / virtualenv with PostgreSQL and Redis available
python manage.py test netbox_dependencies --keepdb
```

The pure graph algorithm has tests that need no database: `netbox_dependencies/tests/test_graph.py`.

## License

[MIT](LICENSE). Bundled third-party components are listed in [NOTICE](NOTICE).
