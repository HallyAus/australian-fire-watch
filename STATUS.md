# Australian Fire Watch status

## Unreleased dashboard and notification changes, 16 December 2026

- Add a 9 am local default for overnight NSW High forecasts with no prior
  rating or ban, and unchanged ban reminders after a previous announcement.
  The first current district poll rechecks each pending date after a restart.
  New bans, actual increases, Catastrophic danger and warning alerts bypass it.
- Shorten incident titles and show the road, proximity and change in the
  body. Add optional filtering for low-priority closures and control-only
  improvements. Use the same wording in the assigned-alert blueprint.
- Separate planned waits from delivery failures. Show scheduling, recipients,
  acceptance and retry status on both the compact card and the full dashboard.
- Redesign the main warning and compact card with local vector artwork and
  category gauges. Add shortcuts to incident, forecast, warning and reminder
  details. See the [dashboard guide](README.md#dashboard-and-card) for
  synthetic phone, desktop and forecast previews.

## Unreleased source review, 15 December 2026

The public v1.4.0 tag and the 1.4.1 development baseline both use the retired
SA feed. See [issue 22](https://github.com/HallyAus/australian-fire-watch/issues/22)
and the [CFS product directory](https://www.cfs.sa.gov.au/warnings-restrictions/warnings/rss-feeds.jsp).

- Switch to CFS CAP-AU and reject retirement notices. Merge warning polygons
  and points by CFS incident number while preserving the official level,
  instructions and point location. A frozen feed cannot confirm resolution.
- Add optional SA district forecasts with Adelaide date handling. A failed
  forecast leaves the ban unknown without blocking current incident alerts.
  NSW remains the district source on entries that include NSW.
- Distinguish retained warnings from current records across jurisdictions.
  Show partial outages, warning area proximity and out-of-radius warnings.
  Include matching geolocation markers beyond the summary's list limits.
- Expand the README, dashboard example, feed checker and regression tests.

The native map uses markers. Consult CFS for the full warning geometry.
This source change does not publish a HACS release.

## 1.3.2 Lovelace configuration-error recovery

- Ask Home Assistant's connected `hui-card` wrapper to recreate a late-loading
  Fire Watch card. HA may detach the red error element, which prevents a rebuild
  event dispatched from that element from reaching Lovelace.
- Keep a lightweight recovery check active for always-on displays where the
  missing-element error can appear after the initial four-second startup window.
- Continue targeting only the missing `australian-fire-watch-card` error; other
  dashboard configuration errors are never rebuilt by this integration.
- Local validation: 87 Python unit tests and 13 frontend recovery tests pass;
  Python compilation, undefined-name lint, JavaScript syntax and packaging
  JSON/YAML validation pass.

## 1.3.1 visible cameras and compact-card tidy-up

- Show Watchtowers camera sites and branded VIEW buttons immediately in both
  card layouts and incident cards, without a dropdown.
- Replace the compact card's blue BOM image strip with a readable source link
  in the footer, preserving attribution.
- Tighten camera-section spacing and explanatory text, align site information
  with the VIEW button on larger screens, and correct the singular site count.
- Local validation: 87 Python unit tests and 10 frontend tests pass; Python
  compilation, undefined-name lint, JavaScript syntax and JSON/YAML syntax pass.
  A supplementary mypy run reports 26 typing errors in four unchanged backend
  files, identical to the pre-change main revision; this UI patch does not
  resolve those existing findings.

## 1.3.0 Central Watch camera links

- Link current incidents to up to three nearby camera sites using the supplied
  25 views at 16 NSW/ACT locations, grouped by site and matched across borders.
- Add a configurable 1–30 km camera radius (default 30) and an option to disable
  camera links. The nearby-sites browser uses the dashboard monitoring radius.
- Include camera links in full/compact dashboards and current incident
  notifications, retaining official-source access and notification urgency.
- Adapt the supplied Central Watch logo into one branded VIEW button per site
  and retain the Watchtowers Networks attribution logo.
- Omit empty optional incident fields from the dashboard summary to keep camera
  context within HA's history-storage budget; event payloads retain those fields.
- Camera distance is supplementary context, not a visibility or online-status
  assessment. No incident API, stream embedding, scraping or camera polling.

## 1.2.1 original-card startup and recovery

- Register the bundled frontend during integration setup, before any external
  feed refresh. A slow or failed first refresh cannot defer card registration.
- Register and version the integration-owned Lovelace module automatically in
  storage mode; preserve unrelated resources and user-owned YAML resource lists.
- Retry a still-missing original card when returning to the dashboard, resuming
  the app or reconnecting. Recovery is bounded and targets only this card's
  missing-element error, never unrelated configuration errors.
- Keep the original card layout, map, warning semantics and notifications intact.
- Add startup/resource lifecycle and browser-event regression tests.

## 1.2.0 event-map and branding refresh

- Native Home Assistant map markers now use different icons for bush or
  vegetation fire, grass fire, planned burns, other fire, and unknown records.
- Official warning severity takes priority over marker colour. Known planned
  work is green only when no warning applies; unknown warnings remain slate.
- The full and compact map layouts use supported Home Assistant aspect ratios so
  markers are not clipped below the dashboard frame.
- The Australia-and-flame logo, synthetic desktop/mobile dashboard screenshots,
  and phone-notification preview replace the previous presentation assets.

## 1.1.0 cross-border coverage

- Select every state or territory covered by the monitoring radius. Most people
  need one jurisdiction; border communities may need two or more.
- One set of monitoring and alert radii is applied across jurisdiction borders.
- Partial failure in any selected jurisdiction prevents a false confirmed-clear
  state while healthy feeds can still raise or escalate a current warning.
- Existing 1.0.x single-jurisdiction config entries migrate automatically.
- The bundled dashboard links every selected official publisher.

## 1.0.1 reliability fixes

- Warning entity availability is separate from a valid no-warning assessment.
- Valid current feeds can add/escalate independently; missing/de-escalating
  records require complete source coverage.
- HTTP response bodies and validators are cached only after product validation.
- Notifications use an atomic lifecycle/outbox transaction, per-recipient retries,
  stable tags, bounded backoff, expiry and delivery-health diagnostics.
- NSW declarations retain their source calendar dates across midnight and outages.
- Published warning polygons (including holes) determine spatial alert relevance.
- NSW uses the common bushfire-only filtering policy after raw feed validation.
- Regression coverage includes actual Home Assistant setup, reload, unload,
  entity availability, failover and persistence failure paths.

## 1.0.0 national launch

- The public repository is `HallyAus/australian-fire-watch` and the Home
  Assistant domain is `australian_fire_watch`.
- Config flow supports ACT, NSW, NT, Queensland, South Australia, Tasmania,
  Victoria, and Western Australia.
- Jurisdiction-specific CAP, GeoJSON, JSON, KML, and GeoRSS adapters normalise
  official incident records into one safety model.
- The integration-owned sidebar dashboard, Lovelace card, and dashboard strategy
  ship inside the integration and use Home Assistant's native map card.
- NSW RFS cross-checking and NSW/BOM fire-danger enrichment are included.
- Non-NSW fire-danger enrichment is explicitly unavailable rather than inferred.
- Malformed, stale, or missing data never becomes a safe state.

## Publisher caveats

- Western Australia uses the all-regions incident and warning RSS feeds that
  Emergency WA designates on its About page. The coordinator's five-minute
  interval observes the publisher's stated automated-access limit.
- Tasmania uses the public TFS KML products, not permission-gated TasALERT feeds.
- Official schemas can change without notice; parser and live-feed validation is
  required before each release.

## Release validation

- Python unit and packaging tests.
- Python byte-code compilation.
- JavaScript syntax check.
- JSON and YAML parsing with duplicate-key rejection.
- Live official-feed parser smoke tests.
- Home Assistant configuration check before restart or rollout.
