<p align="center">
  <img src="custom_components/australian_fire_watch/brand/icon.png" width="128" height="128" alt="Australian Fire Watch logo">
</p>

<h1 align="center">Australian Fire Watch</h1>

<p align="center">
  A Home Assistant integration and mobile-first dashboard for bushfire awareness
  across every Australian state and territory.
</p>

<p align="center">
  <a href="https://github.com/HallyAus/australian-fire-watch/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/HallyAus/australian-fire-watch?display_name=tag&amp;sort=semver"></a>
  <a href="https://github.com/HallyAus/australian-fire-watch/releases"><img alt="Release downloads" src="https://img.shields.io/github/downloads/HallyAus/australian-fire-watch/total?label=Release%20downloads"></a>
  <a href="https://github.com/HallyAus/australian-fire-watch/actions/workflows/validate.yml"><img alt="Validation" src="https://img.shields.io/github/actions/workflow/status/HallyAus/australian-fire-watch/validate.yml?branch=main&amp;label=validation"></a>
  <img alt="Minimum Home Assistant version 2025.12" src="https://img.shields.io/badge/Home%20Assistant-2025.12%2B-18BCF2?logo=homeassistant&amp;logoColor=white">
  <img alt="Listed in the HACS default catalogue" src="https://img.shields.io/badge/HACS-Default%20catalogue-41BDF5?logo=homeassistantcommunitystore&amp;logoColor=white">
</p>

<p align="center">
  <a href="https://buymeacoffee.com/hallyaus"><img alt="Support Australian Fire Watch on Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20me%20a%20coffee-Support-FFDD00?logo=buymeacoffee&amp;logoColor=000000"></a>
</p>


[Install](#install-with-marketplace) · [South Australia](#south-australia) · [Feed health](#check-feed-health) · [Cards](#dashboard-and-card) · [Notifications](#notifications) · [Screenshots](#screenshots)

Monitor a Home Assistant zone for bushfires, grass fires and planned burns.
See what the publisher reported, how far away it is and when the data last
updated. The sidebar dashboard and reusable card come with the integration.

> [!WARNING]
> **Safety**. This unofficial integration polls public feeds every five minutes.
> Alerts can arrive late or be missing. Keep your official emergency app and
> alerts enabled and follow emergency service instructions. A blank map or zero
> incidents cannot establish safety. In a life-threatening emergency call **000**.

> [!IMPORTANT]
> **South Australia**. Upgrade from v1.4.0 to [v1.5.0 or later](https://github.com/HallyAus/australian-fire-watch/releases/latest)
> to replace the retired incident feed. Choose your **SA fire ban district**
> in the integration options for ratings and ban data. Use the [CFS map](https://www.cfs.sa.gov.au/warnings-restrictions/warnings/)
> for full warning boundaries.

[What changed in v1.6.0](STATUS.md) · [Morning reminder settings](#morning-forecast-reminders)

![Desktop dashboard with a sample Advice warning, priority incident and pending morning forecast](docs/images/overview-desktop.png)

## Install with Marketplace

Requires **Home Assistant 2025.12.0 or later**. No feed API key is needed.

On Home Assistant 2026.11 or later, open **Settings → Marketplace**.
If Australian Fire Watch is already installed, open it there to update.
For a new install, search for **Australian Fire Watch**. If it is missing,
choose **Add from link** and enter `HallyAus/australian-fire-watch`.
Choose **Integration** if prompted, then install. Check the configuration,
restart Home Assistant and follow steps 4 to 6 below.

See [Marketplace help](https://www.home-assistant.io/integrations/marketplace/)
for GitHub connection instructions. If the integration does not appear in Marketplace
search, use **Add from link** as described above.

## Install with HACS

Australian Fire Watch is in the [HACS default catalogue](https://github.com/hacs/default/pull/10640).

1. Open HACS and search for **Australian Fire Watch**.
2. If the listing has not appeared yet, open **Custom repositories** and add `https://github.com/HallyAus/australian-fire-watch` as an **Integration**. Do not add it again if it is already installed.
3. Download **Australian Fire Watch**, check your Home Assistant configuration and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Australian Fire Watch**.
5. Pick your zone and every state or territory within its monitoring radius. Select the relevant fire district if available.
6. Open **Australian Fire Watch** in the sidebar. Expand **Sources, alerts & data health** and compare the reported time and source with the official incident page.

For a manual install, copy the integration folder to
`config/custom_components/australian_fire_watch/` with `manifest.json` directly
inside it. Check the configuration, restart and follow steps 4 to 6. The
integration registers the frontend automatically.

### Choose your radii

| Setting | Default | What it controls |
| --- | ---: | --- |
| Dashboard monitoring | 150 km | Incidents considered for the zone |
| Emergency Warning | 100 km | Emergency Warning alerts |
| Watch and Act | 50 km | Watch and Act alerts |
| Advice | 20 km | Advice alerts |
| Unclassified active fire | 10 km | Nearby fires identified as active without a recognised level |
| Stale threshold | 45 min | Maximum age before incident data is treated as stale |

Keep the monitoring radius at least as large as the largest alert radius.
If a selected custom zone disappears or has invalid coordinates, the next poll
marks the assessment unavailable until the zone recovers. Check the selected
zone and official sources. A successful download alone cannot confirm that the
NSW primary CAP distribution or SA CAP feed is current. The separate NSW
incident polygon feed can remain unchanged between warnings.

The monitored point is the centre of your zone. If a publisher supplies a
warning polygon, the alert calculation uses distance to the area, including
zero inside it. A map marker can be much farther away. The native map shows
points. Select **View warning areas** in the Fire Watch dashboard to see
current SA and NSW polygons when available. Choose a warning to zoom in or
**Back to incident pins** to return to the native map. The boundary view
shows only warnings with published geometry. The outline is a warning area,
not a fire perimeter. Check the official map for current instructions.

Opening this optional view requests map tiles for the visible area from
[OpenStreetMap](https://www.openstreetmap.org/copyright). Polygon data comes
from your Home Assistant instance. Missing boundaries, expired warnings and
tile errors do not establish safety.

## South Australia

The [SA Country Fire Service feed directory](https://www.cfs.sa.gov.au/warnings-restrictions/warnings/rss-feeds.jsp)
lists two separate products.

| Product | How to enable it | What appears |
| --- | --- | --- |
| [CFS CAP-AU](https://data.eso.sa.gov.au/feeds/prod/cap-au.xml) | Select **SA** | Filtered incidents, planned burns and published warning levels |
| [CFS district forecasts](https://data.eso.sa.gov.au/prod/cfs/criimson/fireDangerRating.xml) | Also select **SA fire ban district** | Today and tomorrow's rating, Total Fire Ban and Fire Behaviour Index (FBI) when supplied |

Existing SA entries use the new incident endpoint automatically on upgrading
to v1.5.0 or later. Open the entry's options and select your
[actual CFS district](https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/)
to see forecasts. Changing the incident radius has no effect on district data.
Forecast days follow Adelaide local time. Missing declarations remain unknown.

Each entry displays one district forecast. With both NSW and SA selected,
NSW takes priority. Use a separate SA entry for SA forecasts and check
notification assignments to avoid duplicates. SA district data populates
the dashboard and sensors. Automatic danger and ban notifications are NSW-only.

## Queensland

Select **QLD** for incidents. For district ratings and local fire bans, turn on
**QLD ratings and local fire bans** in the entry options. This is off by default.
When enabled, Fire Watch sends the monitored zone's coordinates to QFD's
ArcGIS service on refresh to match the district and local council.

- [Fire danger ratings](https://www.fire.qld.gov.au/prepare/bushfire/fire-danger-ratings)
  use Queensland local dates. When the publisher rolls forward early, a previously
  observed rating for today can remain available for the same district and date.
- [Local fire bans](https://www.fire.qld.gov.au/safety-education/using-fire-outdoors/fire-bans-and-restrictions)
  use the existing fire ban sensor. Check the council and QFD notice for coverage
  and dates. A council result cannot establish restrictions for a specific address.
  The ban and rating can each be unavailable independently.
- For border locations, a QLD match takes priority over other district forecasts.
  Use separate entries for different forecast districts. Automatic district
  notifications are NSW-only.

## Check feed health

Open **Developer tools → States** and select the integration's **Feed health**
sensor. Expand `sources` and look for the relevant key, such as `sa_cap` or
`sa_danger`. Compare `last_successful_fetch` with `generated_at` where supplied.
A coordinator log line reporting success only means the update cycle finished.

| What you see | How to interpret it |
| --- | --- |
| Fresh, empty map | Check the selected states, zone and radius. Planned burns have their own list. Compare with the official page. |
| Degraded | At least one source has a problem. Check `assessment_complete` to see whether every required incident feed is current. |
| Stale or unavailable | Treat visible records as historical. Use official sources. Check the failing source's timestamp and error. |
| `not_modified` | The publisher revalidated cached data. A frozen SA issue time still prevents a current assessment. |
| No SA bans or FBI | Check the installed version and district. Check `sa_danger` separately from `sa_cap`. |
| No phone alert | Check recipient type, radius, initial baseline, [morning reminders](#morning-forecast-reminders), quiet hours and the **Notification delivery problem** sensor. |
| Wrong or missing card | Select the correct **Status** sensor explicitly. Reload the browser after upgrading the integration. |

When reporting a problem, include the Home Assistant and integration versions,
jurisdiction, feed key, status, timestamps and redacted error text. Remove zone
coordinates, addresses, entry identifiers and notification targets. Avoid posting
the entire Status sensor or a private dashboard screenshot.

## Dashboard and card

The integration registers `/australian-fire-watch` as its sidebar dashboard.
The full view leads with the official warning, recommended action and feed
age. The priority incident below shows its distance and control status.
The landscape is decorative. It stays on your device and does not represent
local terrain, weather or fire activity.

| Select | What opens |
| --- | --- |
| Fire danger today or Total fire ban | District forecast and restrictions |
| Tomorrow | The next day’s [forecast and weather](docs/images/forecast-comparison.png) |
| Incidents in radius | The incident list, nearest first |
| Fire weather warning | Warning details and the official article link |
| Bell or Notifications | Pending forecast dates, quiet hours, direct recipients and the last request Home Assistant accepted |

The gauges show the published danger category. When a rating is missing or
listed as **No Rating**, the text stays visible and the needle is omitted.
Shortcuts appear when the corresponding section is enabled. Forecast and
notification panels stay open across data refreshes. The notification settings
link opens the integration page. Select the relevant location if you monitor
several zones.

Use this YAML to add the full card to another dashboard.

    type: custom:australian-fire-watch-card
    display_mode: full

This compact Home view hides the map.

    type: custom:australian-fire-watch-card
    display_mode: compact
    show_map: false

For a focused view, choose one of the following presets.

| Display mode | Sections |
| --- | --- |
| `map_only` | Native map and marker key |
| `warnings_only` | Summary, incidents and feed health |

Choose **Custom sections** in the visual editor for individual controls. YAML
users can set `display_mode: custom` and use `show_summary`, `show_map`,
`show_incidents`, `show_danger`, `show_readiness`, `show_planned`,
`show_cameras`, and `show_health`. Existing `compact: true` configurations are
still recognised.

If you monitor more than one location, replace the example entity with the
correct **Status** sensor. A missing selection will not switch to another zone.

    type: custom:australian-fire-watch-card
    entity: sensor.australian_fire_watch_home_status

Home Assistant's native map card uses `default_zoom: 11`,
`auto_fit: false`, `fit_zones: false` and a 4:3 layout (16:9 in the
compact card). This avoids a distant statewide incident pulling the local view
away from the monitored zone or hiding markers below the dashboard's map frame.
Its native icon-marker mode uses the incident entity's pictogram for event type.
Red, orange, and yellow marker borders represent Emergency Warning, Watch and
Act, and Advice. Unclassified incidents remain slate and planned burns are
green. Australian Fire Watch intentionally filters out unrelated medical,
storm, transport, and structure-fire events rather than presenting itself as an
all-hazards service.

| Normalised fire event | Native map icon |
| --- | --- |
| Bush, forest, scrub, vegetation, or wildfire | `mdi:pine-tree-fire` |
| Grass, stubble, crop, or pasture fire | `mdi:grass` |
| Planned, prescribed, permitted, cultural, or hazard-reduction burn | `mdi:fire-off` |
| Other fire | `mdi:fire` |
| Unclassified record | `mdi:alert-circle` |

The [dashboard strategy](examples/fire-season.yaml) supports a dedicated view.

    strategy:
      type: custom:australian-fire-watch

## Screenshots

These previews use fictional incidents. The [compact Home card](docs/images/overview-compact.png)
uses the same notification settings as the full dashboard. The examples show
the wording Fire Watch generates. Your phone controls the layout, grouping
and truncation. Available buttons depend on the recipient and camera match.

<p align="center">
  <img src="docs/images/overview-phone.png" width="42%" alt="Mobile dashboard with synthetic incidents">
  <img src="docs/images/notification-examples.png" width="42%" alt="Sample wording for a control change, removal and escalation">
</p>

Earlier examples show the [desktop map](docs/images/dashboard-desktop.png),
[mobile dashboard](docs/images/dashboard-mobile.png) and
[phone actions](docs/images/notification-mobile.png). Map data
© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## Jurisdictions and official data

The integration combines the selected incident feeds. A current publisher can
raise a warning even if another source is down. A partial assessment cannot
confirm absence. District forecasts are available for NSW, SA and Queensland.

| Jurisdiction | Publisher and product |
| --- | --- |
| ACT | ACT Emergency Services Agency CAP incidents |
| NSW | NSW RFS CAP-AU, Current Incidents GeoJSON, IncidentAlerts, and fire-danger/Total Fire Ban products, optional BOM NSW context |
| NT | NT Police, Fire and Emergency Services incident-map JSON |
| Queensland | Queensland Fire Department ESCAD incidents, public warning points and optional district ratings and council fire bans |
| South Australia | CFS CAP-AU incidents and warnings, optional CFS district forecasts |
| Tasmania | Tasmania Fire Service bushfire and alert KML |
| Victoria | Emergency Management Victoria public events GeoJSON |
| Western Australia | Emergency WA's designated public incident and warning RSS feeds |

Every adapter filters for bush, grass, vegetation, or wildfire activity and
explicit planned burns. Structure, vehicle, and building fires are excluded.
The upstream record's warning and control fields are never conflated. Official
warning-area membership and distance to its boundary determine alert relevance
when polygon geometry is supplied. Marker distance remains a separate display
field. Missing or stale warning assessments make the warning binary sensor
unavailable, never Off.

Emergency WA permits automated access only to its designated RSS, CAP-AU, and
SLIP feeds, with no more than one request per feed every five minutes. Australian
Fire Watch uses the official all-regions incident and warning RSS links exposed
on Emergency WA's About page, and its five-minute coordinator interval observes
that limit. It does not use undocumented Emergency WA API endpoints.

Tasmania uses the public TFS KML products. Australian Fire Watch does not scrape
TasALERT or use feeds for which the publisher requires prior permission.

## NSW fire-danger enrichment

NSW uses several products to assess incidents and district forecasts.

- NSW RFS is the source of truth for current warning levels, fire-danger
  ratings, and Total Fire Bans.
- BOM products add optional fire-weather and Fire Behaviour Index context.
- Validated current sources can independently raise or escalate a warning.
- Full incident products and the supplemental warning feed must be current before
  missing incidents can move toward resolved. Two healthy missing snapshots are
  required. Uncertainty is not represented as a cleared warning.
- Relative fire-danger periods are anchored to the source date, rather than
  relabelling retained data at midnight. Expired declarations are unavailable.

## Entities and automation

| Entity | Purpose |
| --- | --- |
| Status | Zone summary, ranked incident, nearby lists and publisher links |
| Highest priority incident | Leading incident, which may differ from the nearest one |
| Monitored incident count | Active incidents in scope, with planned activity separate |
| Official warning in alert radius | On for a qualifying warning, unavailable when absence cannot be assessed |
| Fire danger today and Total Fire Ban today | District rating and declaration, with additional fields on the rating sensor |
| Feed health and Feed problem | Source status, timestamps and errors |
| Notification delivery problem | Overdue or failed delivery |
| Dynamic geo-location entities | Mapped incidents and planned burns |

For automations, handle `unknown` and `unavailable` explicitly. Keep official
warning level separate from containment, incident type and distance. The
summary lists up to ten incidents and four planned burns. The map also uses
the selected entry's geolocation entities beyond those limits.

## Notifications

Select one or more **Notification recipients** in the integration options. The
picker uses Home Assistant's modern `notify.send_message` entity action. Existing
fully-qualified `notify.*` actions remain supported in the separate legacy field,
so upgrades do not break established phone notifications.
Direct notification delivery, mobile acknowledgement and snooze actions, and
labelled test alerts are built in. No separate automation is required.

The first current snapshot establishes a baseline without sending existing
incidents. A labelled test action sends a real test message to configured
recipients. Mobile actions and priority support depend on the notify provider.

Notifications are raised only for meaningful lifecycle changes such as newly
qualifying incidents, escalation, de-escalation, leaving the monitored radius,
or resolution after healthy snapshots.

Direct notifications are staged in persistent storage together with the lifecycle
change, then delivered separately to each configured recipient. Transient failures
are retried every 30 seconds with bounded backoff. A newer incident update replaces
an older pending message. Undelivered messages expire 15 minutes after the first
scheduled attempt or at the publisher's earlier expiry. The **Notification delivery problem** binary sensor
flags failed or overdue attempts. A routine message waiting for its scheduled time stays off. Successful delivery means the Home Assistant
notify action accepted the request, not confirmation that a phone displayed it.
A restart after delivery but before the acknowledgement is saved can replay a
message. Stable notification tags limit duplicate notifications.

Emergency Warning updates cannot be silenced by acknowledgement or snooze.
Android and iOS notification priorities are derived from the official warning
level. Test alerts are clearly labelled and never use the critical path.

### Fewer incident notifications

Fire Watch puts the warning level and locality in the title when they fit.
The next line identifies the road and distance, or tells you when the monitored
point is inside a warning area. A control change can say **Now under control**
while the official warning remains **Advice**. **No longer listed** means the
incident was absent from two complete updates. Check the official map before
drawing conclusions about current conditions.

For fewer follow-ups, enable **Fewer routine incident notifications** in the
integration options or set `reduce_routine_updates: true` in YAML. This is
off by default. For Advice and lower-level incidents outside a known warning
area, the option skips removal and out-of-range notices, plus updates where
the only change is an improvement to **Under control**. It preserves new alerts,
escalations, changes of instructions and Watch and Act or Emergency Warning
updates. The dashboard still tracks muted incidents.

The optional blueprint uses the same short messages. Reimport the updated
blueprint if you use it for delivery. Custom event automations should respect
`notification_allowed` and can use `notification_title` and
`notification_message` on incident events.

### Morning forecast reminders

NSW entries wait until **9 am in Home Assistant's time zone** for two kinds
of overnight reminders. The dashboard and sensors still update as soon as
the data arrives. There is no daily message when nothing qualifies.

| Overnight change | When Fire Watch raises the alert |
| --- | --- |
| First High forecast for a date with no ban and no previous known rating | First current district update at or after 9 am |
| An already announced ban moves from tomorrow to today with the same district and rating | Same morning check, at normal priority |
| New ban, first ban after a silent baseline, known delivery problem on rollover, worsening rating or Catastrophic danger | Immediately on detection |
| Incident warning | Unaffected by the forecast schedule |

Open **Settings > Devices & services > Australian Fire Watch > Configure**
and set **NSW morning forecast reminders**. For YAML imports, use
`forecast_delivery_time: "09:00:00"` on the NSW entry. Set the time to **00:00**
to turn off the hold. Existing entries use 9 am unless you select another time.

For example, a forecast received at 12:12 am can arrive at 9:03 am if that is
the first successful refresh after 9. Fire Watch checks the rating and ban
again, drops withdrawn High forecasts and skips reminders left over from
an earlier day. A restart preserves the queue. A failed refresh cannot release
a reminder. Each forecast date gets its own notification.

The same timing applies to danger events on `australian_fire_watch_alert`.
Released reminders carry `morning_reminder: true` and normal delivery priority.
Separate automations triggered directly by sensor state can still run overnight.

### Quiet hours and automations

Optional quiet hours can defer normal-priority updates, de-escalations,
out-of-radius notices, and feed resolutions until a sensible local time. They
never delay new warnings, escalations, time-sensitive or critical delivery,
Emergency Warnings, dangerous fire conditions, or user-triggered tests. Quiet
hours are off by default and use Home Assistant's configured time zone.

An optional blueprint for users who want to own the alert automation is available
at `blueprints/automation/hallyaus/australian_fire_watch_assigned_alerts.yaml`.

The event is `australian_fire_watch_alert`. Mobile actions use the
`AUSTRALIAN_FIRE_WATCH_*` prefix. See the [blueprint](blueprints/automation/hallyaus/australian_fire_watch_assigned_alerts.yaml)
and [service definitions](custom_components/australian_fire_watch/services.yaml).

## Configuration

Use the integration options for most installations. This optional YAML example
monitors a single SA district. Replace the district with your own.

```yaml
australian_fire_watch:
  name: Home
  zone: zone.home
  jurisdictions: [SA]
  sa_fire_danger_district: Mid North
  monitor_radius_km: 150
  emergency_radius_km: 100
  watch_radius_km: 50
  advice_radius_km: 20
  unclassified_fire_radius_km: 10
  stale_after_minutes: 45
```

For NSW, use `jurisdictions: [NSW]` with `fire_danger_district` and optionally
`enable_bom_enrichment: true`. Use `notify_entities` for actual notify entities
and `notify_services` for legacy actions. The legacy singular `jurisdiction`
key remains accepted. See the [dashboard example](examples/fire-season.yaml)
and [readiness helpers](examples/readiness-package.yaml).

## Central Watch cameras

### With thanks to Watchtowers Networks

<a href="https://centralwatch.watchtowers.io/au">
  <img src="custom_components/australian_fire_watch/frontend/watchtowers-networks.jpg" alt="Watchtowers Networks" width="420">
</a>

**A big thank you to the team at Watchtowers Networks**, who operate a fire camera
network across NSW and the ACT. Their public platform,
[Central Watch](https://centralwatch.watchtowers.io/au), brings camera streams and
incident information together, giving people another way to see what is happening
in their region. Building and maintaining this network, and making those views
available to the public, is a valuable contribution to bushfire awareness.

The team reached out to Australian Fire Watch and generously shared their camera
locations, direct viewer links and logos. That practical support made this feature
possible: people using Home Assistant can now go from a reported fire to a nearby
camera view with a single **VIEW** button. We're grateful for their work and their
willingness to help make useful information easier for the community to access.

**[Explore Central Watch and the team's camera network →](https://centralwatch.watchtowers.io/au)**

### Using the camera links

Australian Fire Watch includes links to **25 public Central Watch camera views
at 16 sites in NSW and ACT**, using locations supplied by Watchtowers Networks.
No account or API key is required by this integration.

- **Nearby fire cameras** on an incident or priority card immediately shows up to three
  nearest sites within 30 km of the reported fire location. Each site groups its
  Guard and Sentry views into one branded **VIEW** image button. It opens Guard
  where present, otherwise Sentry, in the provider's viewer.
- **Watchtowers cameras** is always visible in the dashboard, showing sites within your
  dashboard monitoring radius, even when there are no reported incidents. These
  distances are from the monitored location, not from a fire.
- Camera names and the branded **VIEW** buttons are shown without a dropdown.
  The compact card includes a readable Bureau of Meteorology source link in its
  footer instead of the tiny blue attribution image.
- Notifications with a current nearby camera offer **Open official map**,
  **View camera**, and **Acknowledge**. The nearest site's first available view
  (Guard when present) is used. Snooze remains in the dashboard. Notifications
  without a camera match retain their existing buttons.
- In integration options, turn **Show Central Watch camera links** off or adjust
  **Camera distance from reported fire location** from 1 to 30 km (default 30).
  Camera links are enabled by default. YAML settings are `enable_central_watch`
  and `camera_radius_km`.

Camera matching crosses state borders and does not change official warnings,
alert radii, notification urgency or deduplication. Missing fire coordinates
produce no camera match. Distance is to the reported incident point, which may
represent a warning area rather than the exact fire position. Proximity does
not confirm visibility, camera direction or online status.

The catalogue was supplied in September 2026 and is bundled with the integration.
Updates to locations require an integration update. There is no public incident
API involved and no video embedding, snapshot capture or background polling of
Central Watch. Opening a camera link visits the external provider's site, which
controls access to its viewer.

Camera links and original Central Watch and Watchtowers Networks logos are provided by
[Watchtowers Networks / Central Watch](https://centralwatch.watchtowers.io/au).
The Central Watch artwork is adapted into a single **VIEW** image button.
The Watchtowers Networks attribution logo is unchanged. The provider's branding
remains its property. Other states keep the same fire
monitoring features and can gain camera links as additional locations are supplied.

## Migration from a legacy RFS dashboard

1. Install Australian Fire Watch and configure the same zone.
2. Confirm the summary, feed-health, and mapped incident entities update.
3. Test the bundled dashboard and notification path.
4. Disable old real-time RFS alert automations to prevent duplicate notices.
5. Keep old entities for comparison until at least one healthy refresh cycle.
6. Remove legacy dashboards and integrations only after the new path is proven.

## Recovery and rollback

If a release fails:

1. Keep official emergency channels enabled and use them as the source of truth.
2. Check which feeds the older release supports before redownloading it in HACS. Version 1.4.0 cannot restore SA coverage.
3. Restart Home Assistant.
4. If necessary, disable the config entry under **Settings → Devices & services**.

Removing the integration stops its entities, panel, services, and notifications.
It does not remove Home Assistant zones or readiness helpers.

## Development and validation

    python -m unittest discover -s tests -v
    python -m compileall custom_components tests tests_ha
    node --test tests/frontend-recovery.test.cjs
    node --check custom_components/australian_fire_watch/frontend/australian-fire-watch-panel.js

The runtime tests use the pinned Home Assistant harness with Python 3.14.
Run them in a separate environment.

    python -m pip install -r requirements-test-ha.txt
    python -m pytest -q tests_ha --asyncio-mode=auto

Use `python scripts/check_live_feeds.py` for a separate read-only check of the
public feeds. It makes real network requests. Respect publisher polling limits.
The offline suites use synthetic fixtures.

Before restarting a live instance, run Home Assistant's configuration check.
Tests cover feed parsing, lifecycle safety, native-map packaging, JSON/YAML
validity, and rejection of private Home Assistant state.

## Data sources and attribution

All feed content remains owned by its publisher and is fetched directly by each
Home Assistant instance. Official URLs and attribution are exposed on the
integration's feed-health data and dashboard. See [third-party notices](THIRD_PARTY_NOTICES.md) for
publisher and licensing notes.

The downloads badge counts GitHub release asset downloads across releases. It does not measure active households.

## Licence

Project code is released under the MIT License. Official feed content and
publisher branding are not covered by the project's licence.
