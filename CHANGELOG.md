# Changelog

## 2.3.0 — 2026-12-09
- **A cloud of your own.** *Add shape* has a new kind, *Cloud*: a plain cloud in one of the eight colours with your text, as in The Dude. It is not a
  location or a map - it has no outline, opens nothing, has no status and no effect on outages - and can be linked to devices and other shapes.
- **Everything asks before it leaves the map.** Deleting a dependency, a peer link, a shape or its line, removing a device and hiding a cloud now
  show a confirmation that says what changes (a link is deleted in NetBox and on all maps; the rest only changes this map). It replaces the plain
  browser question of the links; *Esc*, a click beside it or *Cancel* keep everything. *Remove* of a selection asks in its bar, as before.
- **Hide a cloud on a custom map.** Right-click a cloud of another location (or click it in the edit mode) and *Hide on this map*: the cloud and its
  lines are no longer drawn there. Nothing is deleted - the dependencies and peer links stay, are on the other maps and count for outages. *Hidden*
  above the map lists the hidden clouds and shows them again; a copy of the map keeps them hidden. Adds a migration (0020).
- **The map follows its links.** Fixed: after deleting the last link to a cloud, the empty cloud stayed until the page was reloaded (and the link
  counts of an unrelated device could change). Fixed: a device added to a custom map that already had links was shown without them until a reload,
  and its cloud still counted it. The edit mode stays on when the map is drawn again.
- **More readable device cards.** The whole card is filled with the colour of the state (green up, red down, grey unknown or not monitored, violet in a
  simulation), as in The Dude. The name is larger (15 px instead of 12 px, the line under it 12.5 px), the padding is small, the grey halo and the round
  badge are gone (a small icon of the role stays) and the width follows the real text instead of an estimate per character. Shapes, clouds and the
  labels of the links have larger text too.
- **Outages at the top of the left panel.** Locations and custom maps with devices down are listed first (worst first, with the path to the location),
  so the red numbers no longer hide in the collapsed tree; the six worst are shown, the rest behind *n more*.
- **Better search in the left panel.** It finds locations, regions and custom maps (ignoring diacritics, with the matched text highlighted and the path
  to the location shown) together with the devices found by name or IP. Up / Down move along the results, Enter opens the selected one, Esc or the cross
  clears the field and `f` jumps to it. While typing, the results replace the tree.
- **The filter of the left panel stays in view.** The search field is no longer part of the scrolling list, and on wide screens the whole panel stays
  under the header of NetBox while the page scrolls.
- **Navigation between the graph and NetBox.** *Edit* of a link (also in the list of a merged line) and *Edit devices / name* of a custom map send
  *Cancel* and *Save* back to the map you came from (they used to end on the detail page of the link or the map). The menu link *Dependency graph*
  continues on the map you were on last (a location, a region, a custom map, all devices; kept in a cookie for 30 days; not a branch or a link from a
  notification) and says so with *Open the overview* next to it. A click on *All* inside the graph and `?home=1` still open the overview. A map that
  no longer exists is ignored.
- **Review of removing things in the graph.** Fixed: taking a device off a *custom map* also removed it from the topology, so it vanished from the map
  of its location, from the other custom maps' neighbourhood and from the status polling; now only that map changes (the API answers 403 without the
  permission to change custom maps, 404 for an unknown map). Fixed: *Undo* after deleting a link to a cloud of another location could not restore it
  (the cloud has no device id); the link is restored and the map redrawn. New: *Undo* after *Remove from map* of a device without links (it comes back
  where it was).
- **Right-click menu of a device is a quick edit menu.** Besides *Highlight dependents* it has *Add dependent…* and *Add parent…* (click the other
  device, the usual new-link dialog opens - no need to switch the edit mode on), *Rename…* and *Remove from map* (the same actions as in the edit mode),
  *Open in NetBox* and *Copy IP address*. A location cloud and a *Map* cloud have *Open map* (in the edit mode a *Map* cloud also *Change…*).
- **Hover cards.** Pointing at a device, a link or a cloud shows a card at once (the browser tooltip came after about a second, was plain text
  and ignored the dark theme). A device: names (also the NetBox name of a renamed one), role · model, the coloured state with its duration and
  source (*Down for 12 min*, *Stale - no update from icmp for 17 d*, *Suppressed - reason, until*), IP, site, links, description. A link: both
  ends, type, medium, description and *the upstream end is down* when it is affected; a merged link lists its links. A location cloud: the number
  of linked devices by state and the first names. A *Map* cloud: the state counts of that map. The cards have the look of the popup of a click (state box, facts in two
  columns, description). Nothing is shown on touch screens.
- **Tidier header of the graph.** The buttons above the graph are *?* (legend), *Select*, *IP*, *Edit*, *Fit* and a *⋯* menu with *Copy to a custom
  map*, *Download PNG* and *Print*. *Snap* moved into the bar of the edit mode (the grid is only used while editing). The outage line and the
  warning about a source that stopped reporting are one line now (*No outages* / the outages and a *Stale: Zabbix 29 d · …* chip with the details
  in its tooltip), and the *Custom map* badge with *Edit devices / name* sits in the breadcrumb row.
- **Copy a map into a custom map.** The *Copy* button above the map of a location, a region or a custom map makes a new custom map from it:
  the devices on it (the clouds of other locations are drawn by the custom map itself), their layout as it is drawn now and the shapes with their
  lines. The original is not changed; the copy has a fixed list of devices. Opens the new map afterwards. With a custom map it duplicates the map.
  `POST /api/plugins/dependencies/map-copy/`. Not offered for *All*, a branch or the clouds. Deleting a custom map now also deletes the shapes
  drawn on it (they stayed in the database before).
- **IP on the cards.** The *IP* button above the graph shows the primary IP address under the name of every device instead of its type
  (devices without an IP keep the type). The choice is remembered in the browser.
- **Own name of a device on custom maps.** In the edit mode of a custom map the device popup has *Rename*: a small dialog shows the NetBox name
  (read-only) and a field for the name on the custom maps (up to 60 characters, empty = the NetBox name). All custom maps show that name on the
  card; the popup keeps the NetBox name under it and the search of the graph finds both. Maps of locations, regions and *All*, the tree, the
  lists, notifications and NetBox itself keep the NetBox name, and the device in NetBox is not changed (so nothing changes for the Zabbix or SNMP
  sync). The icon is still chosen by the NetBox name. *Undo* is offered after a change. New model `DeviceLabel` (migration 0019) and
  `POST /api/plugins/dependencies/device-labels/`.

## 2.2.0 — 2026-12-09
- **Shapes on the graph.** In edit mode *Add shape* draws things that are not monitored devices: a **device** (not monitored: a grey card with a
  dashed outline, an optional icon - a cloud is one of them, for a network or a place - name and details) and a **note** (free text on a coloured
  label). Eight colours with their own look in the light and in the dark theme. Click a shape to read it; in edit mode a bar above it changes the
  colour, *Edit* and *Delete* (both with *Undo*). Shapes can be linked by a plain
  line - medium and an optional label such as *17 GHz* - to devices or to each other (drag from the dot, as for dependencies; the dialog offers
  *Plain line* instead of a dependency). Shapes have no status, are not counted as devices and have no effect on outages or on the highlight of
  dependents. They belong only to the map they were drawn on (site, region, *All* or a custom map) and are not drawn on the branch of one device.
  The legend lists them, the search finds their text and the PNG export includes them.
- **Map clouds.** The shape kind *Map* draws a cloud that opens another map (a custom map, a location, a region or *All*): a click on it
  (outside the edit mode) opens that map, the cloud shows how many devices are on it and turns red when something there is down - it follows
  the live status like the clouds of the other locations. Text is optional (the name of the map is the default). A custom map can combine such
  clouds with its devices, notes and plain lines. Migration `0018_shape_target`; the API takes `kind: "map"` with `target` (`all`, `site:<id>`,
  `region:<id>`, `map:<id>`).
- **A new, empty custom map can be edited.** The *Edit* button did nothing on a map without devices or shapes, so the first device could not be added; the empty map now opens with a hint and the edit mode works.
- **Editing a map.** In the edit mode a click on a cloud of another location selects it (it used to leave the page): its popup has *Open*, and
  the cloud can be dragged. In a custom map *Remove from map* works for every device, also one that has links (only the membership goes, the
  links stay and now lead to a cloud); elsewhere it is still only for devices added to the topology that have no links.
- **Select several items.** *Select* above the graph turns a drag on empty space into a selection rectangle (Ctrl+click adds one); the items move
  together and, in the edit mode, a bar removes them from the map after a confirmation (shapes and devices without links). *Snap* puts dropped items on a grid.
- Migrations `0016_map_shapes` (models `MapShape`, `ShapeLink`) and `0017_shape_size_no_cloud` (the short-lived *cloud* kind becomes a device with the cloud icon). REST API: `shapes/`, `shapes/<id>/`, `shape-links/`, `shape-links/<id>/`; creating,
  changing and deleting need the add / change / delete permission on dependencies, like drawing a link. The layout of a map keeps the position of
  its shapes (node keys `s<id>`).

## 2.1.0 — 2026-11-19
- Graph on a **touch screen**: a long-press on a device or a link opens the same menu as the right click (highlight dependents; medium,
  reverse direction). In edit mode a tap on a device shows its handle and links can be drawn with a finger (pointer events).
- **No jumping graph:** the dependents / simulation bar floats over the top right corner of the graph; the outages line is always there
  (*No outages* when all is well) and its full list opens over the page instead of pushing the graph down. Same for the clouds view.
- **Stale status:** a device whose last status is too old has a dotted amber border, and its card says *Stale - no update from zabbix
  for 9 d* instead of a plain *Unknown*. When a whole source stops reporting (e.g. the Zabbix sync has not run), one warning above the
  graph names it with the number of devices (`/status/states/` returns `stale_sources` and a stale flag per device). Legend updated.
- **Several links to one cloud:** the popup is a compact list - one row per link with only the device in the remote site (the
  common device is in the title), an arrow for the direction, the medium and icon buttons (edit, reverse, delete); long names wrap
  instead of a horizontal scrollbar, and the name opens the dependency.
- **Fix:** two links in opposite directions between a device and a cloud (or two parallel straight links) were drawn as sharply
  bent lines - Cytoscape took the S-curve control points as the gap between parallel links. Straight links now fan out into two
  gentle arcs; the control points are only on real S-curves. Same in the clouds view.
- Edit mode: the handle for drawing a link is bigger (26 px, with a larger invisible target) and easier to hit on small cards.
- *Add dependencies*: the form is as wide as NetBox's own edit forms (centred, max. 800 px) instead of the whole page.
- Geographic map: the site popup opened from the graph (*Map*) - or by hand - no longer closes at the 30 s refresh.

## 2.0.0 — 2026-11-19
**Breaking:** the redundancy group is removed. A device now needs all of its upstream devices: the failure of any one of them takes
it down (as before for links without a group), and the *degraded* state no longer exists.
- Migration `0015_remove_redundancy_group` drops `Dependency.redundancy_group` (values are lost) and `OutageNotification.peak_degraded`.
- REST API: no `redundancy_group` on dependencies (and no filter for it), no `degraded_count` in `/outages/`, the impact summary has only `down`.
- Notifications: no "N degraded"; the generic webhook has `impact: {down, affected}` and `peak_impact: {down}` (no `degraded`).
- CSV export / import: the column `redundancy_group` is gone (an old CSV that still has it is rejected — delete the column).
- UI: no redundancy field in the forms, the *New link* dialog, the list, the dependency page, the device tab and the tree; no purple glow
  for grouped links and no *Degraded* in the graph legend, the outage simulation, the impact page and *Live outages*.
- Graph: the right click on a device no longer simulates its outage; it opens a small menu with *Highlight dependents* (with their
  count) - the device and everything below it stand out, the rest is dimmed and a bar names how many devices (and other locations)
  depend on it; *Clear*, Esc or a click on empty space ends it. The outage simulation page and the impact view opened from a
  notification stay; the simulation page is now in the menu (*Dependencies → Outage simulation*).
- Graph: fixed clicks landing beside the device after a bar above the graph appeared or disappeared (the dependents bar, the outages line,
  warnings) - for example a right click on the same device right after clearing the highlight did nothing for a while. Esc first closes an
  open menu and only the next press clears the highlight; the menus no longer slip under the page scrollbar.
- Graph: the device card (left click) has a new look - the role icon in the state colour next to the name, the state as one tinted line
  (source, age, detail), the facts in two columns with icons (IP with a copy button, site, depends on / dependents, location, tenant, serial)
  and the main actions as icon tiles: *Open*, *Dependencies*, *Branch* and the new **Map** - the device's site on the geographic map
  (inactive with an explanation when the site has no GPS coordinates). *Suppress…*, *+ Dependents* and *+ Parent* sit below as small buttons.
- Graph sidebar: the filter also finds **devices of the topology by name or IP** (also a beginning of an IP, e.g. `192.168.101.`). The matches are
  listed below the matching locations (name, IP, site); a click (or Enter for the first one) opens the map of its site with the device centred and
  its card open. The search API takes `topology=1` for this and returns `ip` and `graph_url`.
- Includes the unreleased 1.24.0 below (reverse a dependency, new look of the graph edit mode).

## 1.24.0 — 2026-11-18 (not released separately, part of 2.0.0)
- **Reverse a dependency** (upstream ⇄ downstream) without deleting and re-creating it: *Reverse direction* in the right-click menu of a link in the
  graph and *Reverse* in its popup (also for each link of a merged line), with *Undo*; a *Reverse direction* button on the dependency page and
  *Reverse selected* in the list. The same object is kept (type, medium, description, tags, custom fields, changelog). A reversal that would create a cycle is refused. New endpoint
  `POST /api/plugins/dependencies/dependencies/<id>/reverse/` (needs *change dependency*). No migration.
- Graph edit mode, new look: a compact toolbar (*Editing* with a pulsing dot, *Add device*, help, *Done*) and a dashed outline around the graph
  while editing; the help lists the actions with icons (incl. reverse). The *Add device* and *New link* dialogs have a header with an icon and a
  close button, the two devices of a new link as one chip, search results with an icon and badges (keyboard: Enter adds), and the dialog opens
  under the toolbar instead of over it. Notifications over the graph (created / deleted / reversed, errors) are small cards with an icon, *Undo*
  and a bar that runs down until they close (paused on hover), at most four at a time.

## 1.23.0 — 2026-11-18
- Zabbix integration: tolerant of a higher `netbox-zabbix-status` version. A renamed or removed class/field/helper on the upstream plugin (`ZabbixHost`, `ZabbixHostStatusChoices`, `ZabbixProblem` fields, `ZabbixSyncJob`, `zabbix.get_setting`) no longer crashes the Zabbix sync, the poller coverage lookup or the watchdog — the plugin degrades to "Zabbix unavailable" with a warning in the log.

## 1.22.0 — 2026-11-09
- Graph: several links between one device and one cloud are merged into a single line "N links"; a click lists them (open, edit, and delete in edit mode). Single links and links in opposite directions are unchanged.

## 1.21.1 — 2026-11-09
- Graph: links to a cloud are straight lines that end on the outline of the cloud (the S-curve bent sharply on long diagonals and the arrow stopped in the corner of the cloud's box).

## 1.21.0 — 2026-11-03
- **Graph: clouds by default.** The dependency graph now opens as clouds - regions (any depth: kraj → okres → obec) and the sites in the open region -
  with the number of sites / devices, the live state and one merged link per pair of clouds. A click opens the level below (a site opens its devices).
  The new *Clouds / Devices* switch shows all devices of a map at once as before; a site, a custom map, a branch and the links in notifications still
  open the devices directly. New endpoint `/api/plugins/dependencies/overview/`. No migration.

## 1.20.0 — 2026-11-03
- Map: the switch "Site names" shows the name of each site next to its pin (remembered in the browser).

## 1.19.2 — 2026-10-23
- Map: the "Only problems" and "Links between sites" switches are remembered in the browser too (with the position, zoom and background).

## 1.19.1 — 2026-10-23
- Map: no black frame around a line after a click on it.

## 1.19.0 — 2026-10-23
- Map: sites that are close to each other are grouped into one pin (zoom in with a click), the position and zoom of the map are remembered per browser, and the background switch is a proper button group (the Leaflet layer control showed an empty square because its icon image is not bundled).

## 1.18.0 — 2026-10-23
- Map: a layer switch (Street / Terrain / Satellite), remembered per browser; the backgrounds are configurable with `map_layers`. The dark-theme inversion applies to the street layer only.

## 1.17.1 — 2026-10-23
- Map: the tile requests now send the origin as the Referer (NetBox sets `Referrer-Policy: same-origin`, so OpenStreetMap answered 403 "Access blocked" to every tile).

## 1.17.0 — 2026-10-23
- **Geographic map** (*Dependencies → Geographic map*, *Map* button in the graph): the sites of the topology on a free OpenStreetMap background by the
  GPS coordinates of the sites - markers coloured by live state with the number of devices / devices down and pulsing root causes, lines between
  linked sites (by medium, red when the upstream end is down), popups with the outages of a site and links to its graph, search, "only problems",
  links on / off, a list of sites without coordinates, refresh every 30 s, dark theme. The Leaflet library is bundled; the tile server is configurable
  (`map_tile_url`, `map_attribution`, ...). New endpoint `/api/plugins/dependencies/map/`. No migration.

## 1.16.2 — 2026-10-22
- Graph: the outages banner above the map is a single compact line - the number of outages, the first three root causes of this map as buttons that
  zoom to them, and a "+ N more" list (with a note for outages on other maps) and a link to *Live outages* - instead of a long wrapping list.

## 1.16.1 — 2026-10-22
- Edit mode: the bar is a compact floating panel in the corner of the canvas (it no longer pushes the graph down), the hint is behind a help button
  and the *Undo* messages float over the canvas too.
- Fix: an arrow dragged from a device and released on empty space stayed on the canvas; it is dropped now and nothing is created.

## 1.16.0 — 2026-10-22
- **Edit mode in the graph** (*Edit* button, for users who may add dependencies): *Add device* (search NetBox, put the device on the maps of its
  location), draw a dependency by dragging from the dot under the parent to the device that depends on it, *Delete link*, *Remove from map*;
  every step has an *Undo*. A device added this way is in the topology (on the maps, in the tree and the sidebar, pinged by the poller, announced
  in notifications) even before it has a dependency.
- **Peer links** between equal devices: no arrow, no effect on the outage analysis, own list / API / CSV import (*Dependencies → Peer links*),
  drawn in the graph (hold *Shift* when you release the arrow, or choose *Peer (equal)*), chips in the tree, a *Show peer links* filter and a legend
  entry. A pair of devices is either a dependency or a peer link.
- New REST endpoints: `peers/`, `topology/`, `topology/search/`, `topology/<device id>/`. Migrations 0013 and 0014.

## 1.15.0 — 2026-10-20
- **Suppressed devices**: a device can be taken out of the outage analysis for a while (a backup unit that is switched off, planned maintenance).
  It is treated as up: not a root cause, no notification (an outage that was already announced is closed quietly, without an "ended" message),
  nothing is degraded or taken down below it. A suppression has an optional reason, an optional end time and an option to ignore everything
  below the device as well. It ends by itself or with *Resume*.
- New page *Dependencies → Suppressed devices*, a *Suppress… / Resume* button in the graph's device popup, dimmed devices in the graph and
  the tree, a *Suppressed devices* card on the Live outages page and a `suppressed` list in the REST API (`status/states/`, `outages/`).
- Migration 0012 (permissions `…devicesuppression` control who may suppress and resume).

## 1.14.0 — 2026-10-20
- A region map (and the *All* map) without a layout of its own is now **composed from the layouts of its sub-maps**: each sub-location keeps
  the arrangement you made and the blocks are placed side by side (wrapping into rows); devices that are on none of them go into a grid below.
  Sub-regions without a layout are composed from their own sub-maps. Moving any device saves the layout of the parent map; only a map that
  has neither its own layout nor anything to take over still starts from the *All* map.

## 1.13.0 — 2026-10-16
- Graph: **Filters → Link style** chooses between curved (S-shaped) and straight arrows; the choice is remembered in the browser.
- Graph: hovering a device shows, below the headline, its description and notes (shortened) in the tooltip.

## 1.12.0 — 2026-10-16
- Graph: the device type (model; the role when there is none) is shown under the device name in a pale grey. Works in the light and the dark theme.

## 1.11.1 — 2026-10-16
- The poller no longer depends on a registry: the documented and printed compose service builds the image straight from this repository
  (`build: https://github.com/Kinet-s-r-o/netbox-dependencies.git#v<version>:poller`), which works for everyone. The prebuilt image on
  `ghcr.io/kinet-s-r-o/netbox-dependencies-poller` stays as an option once its package is public.

## 1.11.0 — 2026-10-16
- Graph: the device popup has **Add dependents** and **Add parent** shortcuts (shown to users who may add dependencies). The add page opens with
  that device filled in - as the upstream device, or as the downstream one with several parents to pick - and returns to the graph afterwards.
- The add page can create the links in both directions (one upstream with several dependents, or one device with several parents); cycles and
  duplicates are still rejected, and a `return_url` pointing to another site is ignored.

## 1.10.3 — 2026-10-16
- The project lives in the GitHub organisation `Kinet-s-r-o` now: all links point to https://github.com/Kinet-s-r-o/netbox-dependencies and the
  poller image is published as `ghcr.io/kinet-s-r-o/netbox-dependencies-poller:<version>` (the workflow uses the owner of the repository, so
  it follows a future move). Older images stay under `ghcr.io/adrian-13/…`.

## 1.10.2 — 2026-10-16
- Fix: deleting a custom map ended with a server error (`SerializerNotFound`). Custom maps now have a REST API serializer and endpoint
  (`/api/plugins/dependencies/maps/`), which NetBox needs when it processes a change of the object.

## 1.10.1 — 2026-10-15
- `dependencies_setup_poller` prints a complete walk-through (step 1 environment file — with the `docker compose cp` command when run inside
  a container, step 2 the compose service, step 3 start and check) instead of just the files.
- The ICMP poller page explains how to add the first poller when none has reported yet; the example compose file lists all steps.
- README: installation for netbox-docker and for a classic setup, poller setup, the Zabbix plugin link and a troubleshooting table.

## 1.10.0 — 2026-10-14
- ICMP poller page: worst-case round time per poller against its interval, with a warning and a suggested "devices at once"
  when the round may not finish in time (and when the last real round did not).
- Recommended settings: five profiles (small, medium, large, fast detection, slow links) with the detection time and the worst-case
  round for your device count; *Use* fills the form. A sizing section in the README.

## 1.9.1 — 2026-10-14
- The re-importable CSV is now an entry of the standard **Export** dropdown (*Re-importable CSV*) instead of a separate button.

## 1.9.0 — 2026-10-14
- **Export for import** button on the dependency list: a CSV (respecting the list filters) in the exact columns the Import page reads,
  so a list can be exported, edited and imported again, or moved to another NetBox.

## 1.8.0 — 2026-10-14
- New look of the **Dependency tree**: rows with a round status disc holding the device icon, guide lines between levels, chips for
  the link medium (with the same line pattern as in the graph), redundancy group and multiple upstream, a "Down" highlight, counters of
  direct / total dependents, edit and delete actions on hover. Works in the dark theme.
- The device icon set and its selection rules now live in one place (`icons.py`) and are shared by the tree and the graph.

## 1.7.0 — 2026-10-14
- *Recent notifications* is paginated (it showed only the last 15) and can be filtered: ongoing outages, ended, not delivered,
  and a device-name search.

## 1.6.0 — 2026-10-14
- `manage.py dependencies_setup_poller`: creates a restricted user (read devices, report status — nothing else), its API token and the
  environment file / compose service for the poller. The token is shown once; the file is written with mode 600 and never overwritten;
  `--rotate` replaces the token, `--allowed-ip` restricts where it works.
- The poller image is built by GitHub Actions on every release and published as `ghcr.io/adrian-13/netbox-dependencies-poller:<version>`
  (amd64 and arm64); no clone or build needed. The example compose service runs it with all capabilities dropped except `NET_RAW`
  and a read-only filesystem.

## 1.5.0 — 2026-10-14
- Pollers can be registered, edited and unregistered on the ICMP poller page (*Add poller*): description, enabled, **scope (sites)** and
  own interval / packets / timeout / concurrency. A poller with sites pings only those sites and the others skip them, so several
  pollers never ping the same device. Pollers that merely report show as *auto-detected* with a *Register* button.
- The poller sends its name (`?poller=`) when it asks for targets. Update the poller container together with the plugin.
- Migration 0011.

## 1.4.0 — 2026-10-14
- New page **Dependencies → Configuration → ICMP poller**: the state of every poller (last report, round time, devices up / down)
  and its settings. The poller downloads the settings every round, so changing the interval, packets, timeout, concurrency,
  failure threshold or pausing it needs no container restart. Environment variables are only the fallback.
- Devices carrying the exclusion tag (default `no-ping`) are never pinged; "only devices with a dependency" is now a setting too.
- The poller sends a heartbeat after every round. A poller silent for longer than the limit raises one alert to the notification
  destinations (Teams / Slack / generic webhook), and a message when it is back.
- Poller: `POLLER_NAME` variable. Poller image / plugin must be updated together (the poller now reads its settings from the plugin).
- Migration 0010 (two new tables).

## 1.3.0 — 2026-10-14
- Link media: added VPN / tunnel, LTE / 5G and satellite (each with its own colour and line pattern in the graph, legend,
  filters and the right-click menu). No migration needed.
- Click a link in the graph to see its details (medium, type, redundancy group, description) with Open / Edit buttons.

## 1.2.0 — 2026-10-14
- More device icons (15): firewall, router, switch, Wi-Fi access point, base station, radio link / CPE, satellite, server, storage,
  camera, VoIP phone, printer, UPS, PDU, media converter. The icon is picked from the device role, then the model, then the name;
  the Legend lists them.
- Links in Teams / Slack messages now open the graph with that outage already simulated and the camera framed on the root cause
  and the devices it takes down (`?focus=<device>&impact=1`).
- The overview minimap follows the dark theme (also when the theme is switched).

## 1.1.1 — 2026-10-14
- The graph canvas is plain again (the dot grid from 1.1.0 is removed).

## 1.1.0 — 2026-10-14
- New graph design: device cards with a round status badge and role icon, smooth S-curved links, a dot-grid canvas,
  soft shadows, pulsing root causes, link highlight on hover, and light / dark theme that follows NetBox (also live).
- Clouds (other locations) redrawn as outlined, softly tinted shapes.
- Notification times now show the time zone (NetBox `TIME_ZONE`), e.g. `2026-10-14 08:00 CEST`.

## 1.0.1 — 2026-10-14
- Fix: notifications were also sent for devices that are down but not part of any dependency. Only devices that
  take part in at least one dependency are announced now.

## 1.0.0 — 2026-10-13
First public release.

- Dependency model (upstream → downstream, link medium, redundancy groups) with validation (no cycles, no duplicates).
- Dependency tree, device tab, outage simulation, REST API and CSV import.
- Interactive Cytoscape.js graph: maps per site / region / custom map, clouds for other locations, search, filters,
  role icons, link media (Ethernet / optical / radio), automatic layout saving, PNG export, minimap.
- Live device status from Zabbix (optional `netbox_zabbix_status` plugin) and from a built-in ICMP poller container;
  root-cause analysis (root causes vs. outages explained by an upstream failure); watchdog for a stuck Zabbix sync.
- Notifications to any number of destinations — Microsoft Teams (Adaptive Card), Slack (Block Kit) and a generic
  JSON webhook with optional HMAC-SHA256 signature; outage and recovery messages, per-destination retries.
- Pagination and limits for large installations.
