// Deterministic event/timing checks, not browser automation or live HA writes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');
const source = fs.readFileSync(path.join(__dirname,
  '../custom_components/australian_fire_watch/frontend/australian-fire-watch-panel.js'), 'utf8');

function environment() {
  let clock = 10000;
  let nextId = 0;
  const timers = new Map();
  const intervals = [];
  const registered = new Map();
  const listeners = new Map();
  const documentListeners = new Map();
  const on = (registry, name, fn) => {
    const callbacks = registry.get(name) || [];
    callbacks.push(fn); registry.set(name, callbacks);
  };
  const document = { children: [], visibilityState: 'visible',
    addEventListener: (name, fn) => on(documentListeners, name, fn) };
  const window = {
    location: { origin: 'https://ha.example.invalid' },
    addEventListener: (name, fn) => on(listeners, name, fn),
    setTimeout(fn, ms) { const id = ++nextId; timers.set(id, { fn, at: clock + ms }); return id; },
    clearTimeout(id) { timers.delete(id); },
    setInterval(fn, ms) { intervals.push({ fn, ms }); return intervals.length; },
    clearInterval() {},
  };
  class FakeDate extends Date { static now() { return clock; } }
  const context = vm.createContext({ window, document, URL, Date: FakeDate,
    HTMLElement: class {}, console: { info() {}, warn() {} },
    CustomEvent: class { constructor(type) { this.type = type; } },
    customElements: { get: name => registered.get(name), define: (name, value) => registered.set(name, value) },
  });
  function load() {
    vm.runInContext(`(() => { ${source}\nglobalThis.recover = recoverFailedFireWatchCards;
      globalThis.cameraHelpers = { ratingDial, renderFacts, renderCommandNav, renderCommandBrief, renderForecastDay, renderDelivery, localClock, extraMapMarkers, normalizeModel, deriveHero, renderBadges, renderHealth, resolveCameraSites, normalizeIncident, renderIncidentCameras, renderCameraNetwork, renderCompactBomAttribution, resolveDisplayOptions }; })()`, context);
  }
  load();
  return { context, document, intervals, listeners, load,
    tick(ms) { clock += ms; },
    drain() {
      let count = 0;
      while (timers.size) {
        assert.ok(++count < 100, 'recovery must remain bounded');
        const [id, timer] = [...timers].sort((a, b) => a[1].at - b[1].at)[0];
        timers.delete(id); clock = timer.at; timer.fn();
      }
    },
    emit(name, detail) { for (const fn of listeners.get(name) || []) fn({ detail }); },
    emitDocument(name) { for (const fn of documentListeners.get(name) || []) fn({}); },
    runIntervals() { for (const interval of intervals) interval.fn(); },
  };
}

test('camera viewers preserve provider encoding and escape display names', () => {
  const { cameraHelpers: helpers } = environment().context;
  const catalogue = { kowen: { name: 'Kowen Forest', region: 'ACT', views: ['Guard', 'Sentry'] } };
  const incident = helpers.normalizeIncident({ id: 'one', nearby_cameras: [{site_id: 'kowen', distance_km: 0}] }, 0, catalogue);
  assert.equal(incident.cameras.length, 1);
  assert.equal(incident.cameras[0].views[0].url, 'https://centralwatch.watchtowers.io/au?camera=Kowen%2520Forest%2520-%2520Guard');
  const html = helpers.renderIncidentCameras(incident);
  assert.equal((html.match(/class="camera-view-button"/g) || []).length, 1);
  assert.ok(html.includes('View Kowen Forest Guard on Central Watch'));
  assert.ok(html.includes('central-watch-view.png'));
  assert.ok(!html.includes('View Sentry'));
  assert.ok(html.includes('reported fire location'));
  assert.ok(!html.includes('<details'), 'Incident cameras must be immediately visible');
  const hostile = helpers.normalizeIncident({nearby_cameras: [{site_id: 'x', distance_km: 2}]}, 0,
    {x: {name: '<img src=x onerror=alert(1)>', views: ['Guard']}});
  assert.ok(!helpers.renderIncidentCameras(hostile).includes('<img src=x'));
});

test('camera section handles disabled, empty and old summaries', () => {
  const helpers = environment().context.cameraHelpers;
  assert.equal(helpers.renderCameraNetwork({}), '');
  assert.equal(helpers.renderIncidentCameras(helpers.normalizeIncident({})), '');
  assert.equal(helpers.resolveCameraSites([{site_id: 'missing', distance_km: 5}], {}).length, 0);
  assert.ok(helpers.renderCameraNetwork({cameraNetwork: {nearbySites: []}}).includes('No listed camera sites'));
  const sites = helpers.resolveCameraSites([{site_id:'one',distance_km:5}], {one:{name:'Fixture',region:'NSW',views:['Guard']}});
  const html = helpers.renderCameraNetwork({cameraNetwork:{nearbySites:sites}});
  assert.ok(!html.includes('<details'), 'Watchtowers must not be hidden behind a dropdown');
  assert.ok(html.includes('1 site</span>'));
  assert.ok(html.includes('camera-view-button'));
  const credit = helpers.renderCompactBomAttribution();
  assert.ok(credit.includes('Weather data: Bureau of Meteorology'));
  assert.ok(!credit.includes('<img'), 'Mobile attribution should be readable text');
});

test('display presets are predictable and legacy compact cards remain compatible', () => {
  const { resolveDisplayOptions } = environment().context.cameraHelpers;
  const full = resolveDisplayOptions({});
  assert.equal(full.mode, 'full');
  assert.equal(full.showMap, true);
  assert.equal(full.showCameras, true);

  const map = resolveDisplayOptions({ display_mode: 'map_only', show_map: false });
  assert.equal(map.showMap, true);
  assert.equal(map.showSummary, false);
  assert.equal(map.showIncidents, false);
  assert.equal(map.showHealth, false);

  const warnings = resolveDisplayOptions({ display_mode: 'warnings_only' });
  assert.equal(warnings.showSummary, true);
  assert.equal(warnings.showIncidents, true);
  assert.equal(warnings.showHealth, true);
  assert.equal(warnings.showCameras, false);

  const custom = resolveDisplayOptions({
    display_mode: 'custom',
    show_cameras: false,
    show_planned: false,
  });
  assert.equal(custom.showCameras, false);
  assert.equal(custom.showPlanned, false);
  assert.equal(custom.showMap, true);

  const legacyCompact = resolveDisplayOptions({ compact: true, show_map: true });
  assert.equal(legacyCompact.mode, 'compact');
  assert.equal(legacyCompact.compact, true);
  assert.equal(legacyCompact.showMap, true);
});

function missingCard({ message = "Custom element doesn't exist: australian-fire-watch-card.", ready = true } = {}) {
  const wrapper = { localName: 'hui-card', isConnected: true, loadAttempts: 0, ready,
    config: { type: 'custom:australian-fire-watch-card' }, children: [],
    load() {
      this.loadAttempts++;
      if (this.ready) {
        error.isConnected = false;
        this._element = { localName: 'australian-fire-watch-card' };
        this.children = [this._element];
      }
    },
  };
  const error = { localName: 'hui-error-card', isConnected: true,
    _config: { message }, attempts: 0,
    dispatchEvent(event) {
      assert.equal(event.type, 'll-rebuild'); this.attempts++;
    },
  };
  wrapper._element = error; wrapper.children = [error];
  return { wrapper, error };
}

test('a rebuild request is not mistaken for a completed rebuild', () => {
  const env = environment(); const { wrapper, error } = missingCard({ ready: false });
  env.document.children = [wrapper]; env.context.recover();
  assert.equal(wrapper.loadAttempts, 1);
  assert.equal(error.attempts, 0);
  wrapper.ready = true; env.tick(1500); env.context.recover();
  assert.equal(wrapper.loadAttempts, 2);
  assert.equal(wrapper._element.localName, 'australian-fire-watch-card');
});

test('rebuilds from the connected wrapper when the error element is detached', () => {
  const env = environment(); const { wrapper, error } = missingCard();
  error.isConnected = false;
  wrapper.children = [];
  env.document.children = [wrapper]; env.context.recover();
  assert.equal(wrapper.loadAttempts, 1);
  assert.equal(error.attempts, 0);
  assert.equal(wrapper._element.localName, 'australian-fire-watch-card');
});

test('falls back to ll-rebuild for older wrappers without load()', () => {
  const env = environment(); const { wrapper, error } = missingCard();
  wrapper.load = undefined;
  env.document.children = [wrapper]; env.context.recover();
  assert.equal(error.attempts, 1);
});

test('periodic recovery catches an error created after the startup window', () => {
  const env = environment(); env.drain();
  const { wrapper } = missingCard(); env.document.children = [wrapper];
  env.runIntervals();
  assert.equal(wrapper._element.localName, 'australian-fire-watch-card');
});

for (const event of ['location-changed', 'pageshow', 'online', 'connection-status']) {
  test(`recovers an original card on ${event} after the initial four-second window`, () => {
    const env = environment(); env.drain();
    const { wrapper } = missingCard(); env.document.children = [wrapper];
    env.emit(event, 'connected'); env.drain();
    assert.equal(wrapper._element.localName, 'australian-fire-watch-card');
  });
}

test('returning from a backgrounded mobile view schedules recovery', () => {
  const env = environment(); env.drain(); const { wrapper } = missingCard();
  env.document.children = [wrapper]; env.emitDocument('visibilitychange'); env.drain();
  assert.equal(wrapper._element.localName, 'australian-fire-watch-card');
});

test('never replaces unrelated configuration errors', () => {
  const env = environment();
  for (const message of ['Invalid card configuration', "Custom element doesn't exist: other-card."]) {
    const { wrapper, error } = missingCard({ message });
    env.document.children = [wrapper]; env.context.recover();
    assert.equal(wrapper.loadAttempts, 0);
    assert.equal(error.attempts, 0);
  }
});

test('extra-module and Lovelace loading do not duplicate recovery listeners', () => {
  const env = environment(); env.load();
  assert.equal(env.listeners.get('pageshow')?.length, 1);
  assert.equal(env.intervals.length, 1);
});

test('explicit missing location cannot fall back to another household zone', () => {
  const { normalizeModel } = environment().context.cameraHelpers;
  const states = { 'sensor.other': { attributes: { integration: 'australian_fire_watch' } } };
  assert.equal(normalizeModel({states}, {entity: 'sensor.missing'}).configured, false);
});

test('elapsed time and partial assessments override a frozen fresh status', () => {
  const env = environment();
  const { normalizeModel, deriveHero, renderHealth } = env.context.cameraHelpers;
  const feed = {status: 'fresh', assessment_complete: true, age_seconds: 0,
    last_successful_update: new Date(10000).toISOString(), stale_after_seconds: 900};
  const entity = 'sensor.fixture';
  const model = () => normalizeModel({states: {[entity]: {state: 'no_current_warning',
    attributes: {feed, recommended_action: 'No current warning'}}}}, {entity});
  assert.equal(model().feed.stale, false);
  feed.status = 'degraded';
  feed.sources = {sa_danger: {status: 'retained', error: 'fixture'}};
  assert.match(renderHealth(model(),false), /Some sources unavailable/);
  assert.match(renderHealth(model(),false), /sa_danger/);
  assert.doesNotMatch(renderHealth(model(),false), /Receiving updates/);
  feed.assessment_complete = false;
  assert.equal(model().feed.stale, true);
  feed.status = 'fresh';
  feed.assessment_complete = true;
  env.tick(901000);
  assert.equal(model().feed.stale, true);
  assert.doesNotMatch(JSON.stringify(deriveHero(model())), /No current warning/);
});

test('warning area uses its own label, distinct from marker distance', () => {
  const { normalizeIncident, renderBadges } = environment().context.cameraHelpers;
  assert.match(renderBadges(normalizeIncident({within_warning_area:true,distance_km:80})), /inside warning area/);
  assert.match(renderBadges(normalizeIncident({within_warning_area:false,distance_to_warning_area_km:2})), /boundary 2.0 km away/);
  assert.doesNotMatch(renderBadges(normalizeIncident({})), /boundary|inside warning area/);
});

test('map overflow only includes available markers from this Fire Watch entry', () => {
  const { normalizeModel } = environment().context.cameraHelpers;
  const marker = (entry_id, state = '18') => ({ state, attributes: {
    source: 'australian_fire_watch', entry_id, category: 'Advice', planned_activity: false,
  }});
  const states = {
    'sensor.fixture': {state: 'advice', attributes: {entry_id: 'one', incident_count: 12}},
    'geo_location.match': marker('one'),
    'geo_location.other': marker('two'),
    'geo_location.old': marker('one', 'unavailable'),
    'geo_location.unrelated': {state: '9', attributes: {source: 'other', entry_id: 'one'}},
  };
  const model = normalizeModel({states}, {entity: 'sensor.fixture'});
  assert.equal(model.extraMarkers.length, 1);
  assert.equal(model.extraMarkers[0].entityId, 'geo_location.match');
  assert.equal(model.extraMarkers[0].warning, 'Advice');
});

test('an out-of-radius warning is labelled in context', () => {
  const { normalizeModel, deriveHero } = environment().context.cameraHelpers;
  const states = { 'sensor.fixture': {state:'no_current_warning', attributes:{
    highest_priority_incident:{warning_level:'Advice'},
    feed:{status:'fresh', last_successful_update:new Date(10000).toISOString()},
  }}};
  assert.equal(deriveHero(normalizeModel({states},{entity:'sensor.fixture'})).title,
    'Advice outside alert radius');
});

test('forecast reminders show local time and distinguish waiting from failure', () => {
  const { renderDelivery, localClock } = environment().context.cameraHelpers;
  assert.equal(localClock('00:00'), '12:00 am');
  assert.equal(localClock('13:30:00'), '1:30 pm');
  assert.equal(localClock('25:05'), '');
  const delivery = {forecast_time:'09:00:00', forecast_dates:['2026-12-09'],
    time_zone:'Australia/Sydney', pending_count:1, scheduled_count:1};
  const draw = () => renderDelivery({ delivery, alertAssignment:{count:1}, deliveryOpen:true });
  assert.match(draw(), /Forecast pending · 9:00 am/);
  assert.match(draw(), /class="delivery" open/);
  assert.doesNotMatch(draw(), /data-problem/);
  delivery.last_error = 'sensitive failure <script>';
  assert.match(draw(), /Delivery problem/);
  assert.doesNotMatch(draw(), /sensitive failure/);
  delete delivery.last_error;
  delivery.forecast_time = '00:00:00';
  assert.match(draw(), /Forecasts sent immediately/);
  delete delivery.forecast_time;
  assert.doesNotMatch(draw(), /Morning reminders|Forecast pending/);
});

test('fire danger dials use the published category and never infer missing ratings', () => {
  const { ratingDial, renderForecastDay } = environment().context.cameraHelpers;
  const pointers = new Set();
  for (const rating of ['Moderate','High','Extreme','Catastrophic']) {
    const svg = ratingDial(rating);
    assert.match(svg, /aria-hidden="true"/);
    assert.equal((svg.match(/stroke="var\(--dot\)"/g) || []).length, 1);
    pointers.add(svg.match(/<path transform="rotate\(([-.\d]+)/)[1]);
    assert.match(renderForecastDay('Today', {rating}), new RegExp('>' + rating + '<'));
  }
  assert.equal(pointers.size, 4);
  for (const rating of [undefined, null, 'unavailable', 'Unknown', 'No Rating']) {
    assert.equal(ratingDial(rating), '');
    assert.doesNotMatch(renderForecastDay('Today', {rating, fbi: 99}), /rating-dial/);
  }
});

test('dashboard shortcuts only target sections present in this card', () => {
  const { renderFacts, renderCommandNav } = environment().context.cameraHelpers;
  const model = {
    today:{rating:'High',totalFireBan:false}, tomorrow:{rating:'Unknown'},
    delivery:{forecast_time:'09:00:00'}, feed:{stale:true}, incidents:[],
    incidentCount:0, locationName:'<script>', integrationName:'Fire Watch',
  };
  assert.doesNotMatch(renderFacts(model), /data-action/);
  assert.doesNotMatch(renderCommandNav(model, '', false), /open-notifications|<script>/);
  const nav = renderCommandNav(model, '', true);
  assert.match(nav, /open-notifications/);
  assert.match(nav, /9:00 am/);
  assert.match(nav, /Delayed/);
  const html = renderFacts(model, {showDanger:true, showIncidents:true});
  assert.match(html, /open-forecast/);
  assert.match(html, /open-tomorrow/);
  assert.match(html, /open-incidents/);
  assert.match(html, /List may be incomplete/);
  assert.doesNotMatch(html, /<strong>0</);
  assert.equal((html.match(/rating-dial/g) || []).length, 1);
});

test('the warning stays legible without art and emergency controls never offer snooze', () => {
  const { normalizeModel, renderCommandBrief } = environment().context.cameraHelpers;
  const entity = 'sensor.fixture';
  const attributes = {
    official_warning_level:'Emergency Warning',
    incidents:[{id:'fire', title:'Example Hill', warning_level:'Emergency Warning'}],
    feed:{status:'fresh', age_seconds:0, last_successful_update:new Date(10000).toISOString()},
  };
  const model = normalizeModel({states:{[entity]:{state:'emergency_warning',attributes}}}, {entity});
  const html = renderCommandBrief(model, false, {showDanger:true});
  assert.match(html, /brief-status severity-emergency/);
  assert.match(html, /Emergency Warning/);
  assert.match(html, /Example Hill/);
  assert.match(html, /data-action="acknowledge"/);
  assert.doesNotMatch(html, /data-action="snooze"/);
});
