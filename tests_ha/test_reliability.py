"""Home Assistant runtime, lifecycle, availability, and persistence tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from unittest.mock import patch

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.australian_fire_watch.binary_sensor import (
    FireWatchActiveWarningBinarySensor,
    FireWatchTotalFireBanBinarySensor,
)
from custom_components.australian_fire_watch.const import DOMAIN
from custom_components.australian_fire_watch.model import Incident
from custom_components.australian_fire_watch.coordinator import _quiet_hours_end

from .conftest import cap, geo, snapshot


def entity_id(hass, entry, domain, key):
    return er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{entry.entry_id}_{key}"
    )


def test_quiet_hours_use_home_assistant_local_time_and_cross_midnight():
    zone = dt_util.get_time_zone("Australia/Sydney")
    assert zone is not None
    evening = datetime(2026, 9, 13, 13, 30, tzinfo=timezone.utc)  # 23:30 Sydney
    result = _quiet_hours_end(evening, zone, "22:00:00", "07:00:00")
    assert result == datetime(2026, 9, 13, 21, 0, tzinfo=timezone.utc)
    midday = datetime(2026, 9, 13, 2, 0, tzinfo=timezone.utc)  # 12:00 Sydney
    assert _quiet_hours_end(midday, zone, "22:00:00", "07:00:00") is None


async def test_setup_reload_unload_and_services(hass, entry, loaded):
    assert entry.version == 2
    assert entry.data["jurisdictions"] == ["NSW"]
    assert "jurisdiction" not in entry.data
    assert hass.services.has_service(DOMAIN, "test_alert")
    assert (
        hass.states.get(entity_id(hass, entry, "binary_sensor", "active_warning")).state
        == "off"
    )
    assert (
        hass.states.get(
            entity_id(hass, entry, "binary_sensor", "notification_delivery_problem")
        )
        is not None
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, "test_alert")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert not hass.services.has_service(DOMAIN, "test_alert")
    assert not hass.data[DOMAIN]["entries"]


async def test_active_warning_outage_is_unavailable_not_off(hass, entry, loaded, feeds):
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap("one", "Emergency Warning"))
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("one", "Emergency Warning"))
    await loaded.async_refresh()
    await hass.async_block_till_done()
    warning_id = entity_id(hass, entry, "binary_sensor", "active_warning")
    assert hass.states.get(warning_id).state == "on"
    for name, item in tuple(feeds.items()):
        feeds[name] = replace(
            item,
            response_received=False,
            status="retained",
            fetched_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
    await loaded.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(warning_id).state == "unavailable"
    assert loaded.data["official_warning_level"] == "Emergency Warning"


@pytest.mark.parametrize("healthy", ["rfs_cap", "rfs_geojson"])
async def test_healthy_nsw_source_can_raise_alert_while_other_is_down(
    loaded, feeds, healthy
):
    other = "rfs_geojson" if healthy == "rfs_cap" else "rfs_cap"
    feeds[other] = snapshot(
        other,
        feeds[other].body,
        current=False,
        fetched_at=datetime.now(timezone.utc) - timedelta(hours=2),
    )
    body = (
        cap("new", "Emergency Warning")
        if healthy == "rfs_cap"
        else geo("new", "Emergency Warning")
    )
    feeds[healthy] = snapshot(healthy, body)
    await loaded.async_refresh()
    assert any(
        event.incident_id == "new" and event.qualifies_for_alert
        for event in loaded.last_events
    )
    assert loaded.data["status"] == "emergency_warning"
    assert loaded.data["feed"]["status"] == "degraded"
    assert not loaded.data["feed"]["assessment_complete"]


async def test_partial_assessment_cannot_publish_no_warning(loaded, feeds):
    feeds["rfs_geojson"] = snapshot("rfs_geojson", None, current=False)
    await loaded.async_refresh()
    assert loaded.data["status"] == "unavailable"
    assert FireWatchActiveWarningBinarySensor(loaded).is_on is None


@pytest.mark.parametrize("nearby_fire", [False, True])
async def test_first_missing_snapshot_does_not_clear_warning(
    hass, entry, loaded, feeds, nearby_fire
):
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap("one", "Emergency Warning"))
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("one", "Emergency Warning"))
    await loaded.async_refresh()
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap())
    # An unrelated unclassified fire must not mask the pending warning.
    nearby = geo("other", "Not Applicable") if nearby_fire else geo()
    feeds["rfs_geojson"] = snapshot("rfs_geojson", nearby)
    warning_id = entity_id(hass, entry, "binary_sensor", "active_warning")
    await loaded.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(warning_id).state == "unavailable"
    assert loaded.data["status"] == "unavailable"
    assert loaded.data["last_known_warning_records"][0]["incident_id"] == "one"
    await loaded.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(warning_id).state == "off"
    assert loaded.data["status"] == (
        "incident_nearby" if nearby_fire else "no_current_warning"
    )
    assert loaded.last_events[0].lifecycle == "resolved"


@pytest.mark.parametrize("entry", [{"jurisdiction": "QLD"}], indirect=True)
async def test_regional_warning_survives_incident_feed_outage(
    hass, entry, loaded, feeds
):
    feeds["qld_incidents"] = snapshot("qld_incidents", None, current=False)
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "properties": {
                    "UniqueID": "new",
                    "EventType": "Fire",
                    "WarningLevel": "Emergency Warning",
                    "WarningTitle": "Fixture bushfire",
                },
                "geometry": {"type": "Point", "coordinates": [151.0, -33.0]},
            }
        ],
    }
    feeds["qld_warnings"] = snapshot("qld_warnings", json.dumps(payload).encode())
    await loaded.async_refresh()
    assert loaded.data["status"] == "emergency_warning"
    assert any(
        item.incident_id == "QLD-new" and item.qualifies_for_alert
        for item in loaded.last_events
    )


@pytest.mark.parametrize("entry", [{"jurisdictions": ["QLD", "NSW"]}], indirect=True)
async def test_cross_border_entry_combines_nsw_and_qld(hass, entry, loaded, feeds):
    qld = {
        "type": "FeatureCollection",
        "features": [
            {
                "properties": {
                    "UniqueID": "border-qld",
                    "EventType": "Fire",
                    "WarningLevel": "Emergency Warning",
                    "WarningTitle": "Queensland border bushfire",
                },
                "geometry": {"type": "Point", "coordinates": [151.0, -33.0]},
            }
        ],
    }
    feeds["qld_warnings"] = snapshot("qld_warnings", json.dumps(qld).encode())
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap("border-nsw", "Watch and Act"))
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("border-nsw", "Watch and Act"))

    await loaded.async_refresh()
    await hass.async_block_till_done()

    incident_ids = {item["id"] for item in loaded.data["incidents"]}
    assert {"QLD-border-qld", "border-nsw"} <= incident_ids
    assert loaded.data["jurisdictions"] == ["QLD", "NSW"]
    assert loaded.data["feed"]["assessment_complete"]
    assert {
        item["jurisdiction"] for item in loaded.data["feed"]["official_sources"]
    } == {"QLD", "NSW"}


@pytest.mark.parametrize("entry", [{"jurisdictions": ["QLD", "NSW"]}], indirect=True)
async def test_cross_border_outage_cannot_confirm_all_clear(loaded, feeds):
    qld = {
        "type": "FeatureCollection",
        "features": [
            {
                "properties": {
                    "UniqueID": "border-qld",
                    "EventType": "Fire",
                    "WarningLevel": "Advice",
                    "WarningTitle": "Queensland border bushfire",
                },
                "geometry": {"type": "Point", "coordinates": [151.0, -33.0]},
            }
        ],
    }
    feeds["qld_warnings"] = snapshot("qld_warnings", json.dumps(qld).encode())
    await loaded.async_refresh()

    feeds["qld_incidents"] = snapshot("qld_incidents", None, current=False)
    feeds["qld_warnings"] = snapshot("qld_warnings", None, current=False)
    await loaded.async_refresh()

    assert loaded.data["status"] == "unavailable"
    assert not loaded.data["feed"]["assessment_complete"]
    assert loaded.data["last_known_warning_records"][0]["incident_id"] == (
        "QLD-border-qld"
    )


async def test_old_danger_is_not_relabelled_after_midnight(loaded, feeds):
    now = datetime.now(timezone.utc)
    previous = now - timedelta(days=1)
    districts = {
        "Greater Sydney Region": {
            "today": {"rating": "Moderate", "total_fire_ban": False},
            "tomorrow": {"rating": "Extreme", "total_fire_ban": True},
        }
    }
    feeds["rfs_fdr_toban"] = snapshot(
        "rfs_fdr_toban",
        b"retained",
        current=False,
        fetched_at=previous,
        changed_at=previous,
    )
    danger = loaded._compose_danger(districts, None, feeds)
    assert danger["today"]["rating"] == "Unknown"
    assert danger["today"]["total_fire_ban"] is None
    loaded.data = {**loaded.data, "danger": danger}
    assert not FireWatchTotalFireBanBinarySensor(loaded).available


async def test_revalidated_relative_forecast_keeps_its_original_date(loaded, feeds):
    previous = datetime.now(timezone.utc) - timedelta(days=1)
    districts = {
        "Greater Sydney Region": {
            "today": {"rating": "Moderate", "total_fire_ban": False},
            "tomorrow": {"rating": "Extreme", "total_fire_ban": True},
        }
    }
    feeds["rfs_fdr_toban"] = replace(
        snapshot("rfs_fdr_toban", b"cached", changed_at=previous), not_modified=True
    )
    danger = loaded._compose_danger(districts, None, feeds)
    assert (
        danger["today"]["total_fire_ban"] is True
    )  # Yesterday's tomorrow, not yesterday's today.
    assert danger["tomorrow"]["rating"] == "Unknown"


@pytest.mark.parametrize(
    "entry", [{"notify_services": ["notify.fixture_receiver"]}], indirect=True
)
async def test_lifecycle_and_outbox_are_saved_before_delivery(
    hass, entry, loaded, feeds
):
    saved = []

    async def save(value):
        saved.append(value)

    async def notify(call):
        assert saved
        assert "new" in saved[0]["records"]
        assert saved[0]["notification_outbox"]["pending"]

    hass.services.async_register("notify", "fixture_receiver", notify)
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap("new", "Emergency Warning"))
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("new", "Emergency Warning"))
    with patch.object(loaded._store, "async_save", side_effect=save):
        await loaded.async_refresh()
    assert saved[0]["notification_outbox"]["pending"]
    assert not loaded._outbox.pending
    hass.services.async_remove("notify", "fixture_receiver")


@pytest.mark.parametrize(
    "entry", [{"notify_entities": ["notify.fixture_receiver"]}], indirect=True
)
async def test_modern_notification_entity_uses_send_message_target(hass, loaded):
    calls = []

    async def notify(call):
        calls.append(call)

    hass.services.async_register("notify", "send_message", notify)
    loaded._outbox.stage(
        ("entity:notify.fixture_receiver",),
        "Fixture alert",
        "Current warning",
        {"tag": "fixture-modern-notify"},
        now=datetime.now(timezone.utc),
    )
    await loaded._async_flush_notifications()
    assert len(calls) == 1
    assert calls[0].data["entity_id"] == "notify.fixture_receiver"
    assert not loaded._outbox.pending
    hass.services.async_remove("notify", "send_message")


async def test_failed_atomic_save_rolls_back_lifecycle(loaded, feeds):
    feeds["rfs_cap"] = snapshot("rfs_cap", cap("new", "Emergency Warning"))
    with patch.object(
        loaded._store, "async_save", side_effect=OSError("fixture disk failure")
    ):
        with pytest.raises(OSError):
            await loaded._async_update_data()
    assert "new" not in loaded._records
    await loaded.async_refresh()
    assert any(event.incident_id == "new" for event in loaded.last_events)


async def test_polygon_membership_qualifies_even_with_distant_marker(loaded):
    ring = ((-34.0, 150.0), (-34.0, 152.0), (-32.0, 152.0), (-32.0, 150.0))
    incident = Incident(
        "area",
        "Fixture bushfire",
        warning_level="Emergency Warning",
        latitude=-36.0,
        longitude=148.0,
        polygons=(ring,),
    ).with_home(-33.0, 151.0)
    assert loaded._qualifies(incident)
    _all, monitored = loaded._locate_incidents((incident,))
    assert monitored


async def test_nsw_structure_fire_does_not_enter_alert_lifecycle(loaded, feeds):
    feeds["rfs_cap"] = snapshot("rfs_cap", cap("structure", "Advice", "Structure Fire"))
    await loaded.async_refresh()
    assert loaded.data["incident_count"] == 0
    assert not any(item.incident_id == "structure" for item in loaded.last_events)


async def test_local_notification_publication_preserves_feed_poll_and_health():
    """An outbox refresh must not postpone the next poll or mask its failure."""
    from unittest.mock import patch
    from custom_components.australian_fire_watch.coordinator import FireWatchCoordinator

    coordinator = object.__new__(FireWatchCoordinator)
    coordinator.last_update_success = False
    coordinator.data = {}
    with (
        patch.object(coordinator, "_compose_data", return_value={"local": True}),
        patch.object(coordinator, "async_update_listeners") as listeners,
        patch.object(coordinator, "async_set_updated_data") as reset_poll,
    ):
        coordinator._publish_local_data()
    reset_poll.assert_not_called()
    listeners.assert_called_once()
    assert coordinator.last_update_success is False
    assert coordinator.data == {"local": True}


@pytest.mark.parametrize(
    "entry",
    [{"jurisdictions": ["SA", "QLD"], "sa_fire_danger_district": "Mid North"}],
    indirect=True,
)
async def test_sa_independent_forecast_and_retained_warning(
    hass, entry, feeds, feed_client
):
    from custom_components.australian_fire_watch.const import ADELAIDE_TZ

    now = datetime.now(timezone.utc)
    local = now.astimezone(ADELAIDE_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start = local.astimezone(timezone.utc).isoformat()
    end = (local + timedelta(days=1)).astimezone(timezone.utc).isoformat()
    xml = f"""<product><updated>{now.isoformat()}</updated><header>
      <feedAvailable>true</feedAvailable><forecastActive>true</forecastActive></header>
      <forecast><area type="fire-district" description="Mid North">
      <forecast-period start-time-utc="{start}" end-time-utc="{end}">
        <text type="fire_danger">Extreme</text><text type="fire_ban">true</text><text type="fbi">82</text>
      </forecast-period></area></forecast></product>"""
    feeds["sa_danger"] = snapshot("sa_danger", xml.encode())
    feeds["sa_cap"] = snapshot(
        "sa_cap", f"<feed><updated>{now.isoformat()}</updated></feed>".encode()
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    try:
        assert coordinator.data["danger"]["today"]["fbi"] == 82
        assert FireWatchTotalFireBanBinarySensor(coordinator).is_on is True
        assert coordinator.data["feed"]["status"] == "fresh"
        feeds["sa_danger"] = snapshot("sa_danger", xml.encode(), current=False)
        warning = f"""<feed><updated>{now.isoformat()}</updated><entry><content><alert>
        <status>Actual</status><msgType>Alert</msgType><incidents>F-261215-0001 Test</incidents>
        <info><event>Grass Fire</event><parameter><valueName>WarningLevel</valueName>
        <value>Watch and Act</value></parameter><area><circle>-33,151 0</circle></area></info>
        </alert></content></entry></feed>"""
        feeds["sa_cap"] = snapshot("sa_cap", warning.encode())
        await coordinator.async_refresh()
        assert coordinator.data["feed"]["status"] == "degraded"
        assert coordinator.data["feed"]["assessment_complete"]
        assert coordinator.data["status"] == "watch_and_act"
        assert coordinator.last_events[0].qualifies_for_alert
        assert not FireWatchTotalFireBanBinarySensor(coordinator).available
        assert coordinator.data["danger"]["today"]["fbi"] is None
        frozen = warning.replace(
            now.isoformat(), (now - timedelta(hours=2)).isoformat()
        )
        feeds["sa_cap"] = replace(
            snapshot("sa_cap", frozen.encode()), not_modified=True
        )
        await coordinator.async_refresh()
        assert coordinator.data["status"] == "unavailable"
        assert coordinator.data["official_warning_level"] == "Watch and Act"
        assert not FireWatchActiveWarningBinarySensor(coordinator).available
        assert not coordinator.data["feed"]["sources"]["sa_cap"]["assessment_current"]
        assert not coordinator.last_events
        feeds["sa_cap"] = snapshot(
            "sa_cap",
            f"<feed><updated>{(now - timedelta(hours=2)).isoformat()}</updated></feed>".encode(),
        )
        for _ in range(2):
            await coordinator.async_refresh()
            assert coordinator.data["status"] == "unavailable"
            assert not coordinator.last_events
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def test_sa_config_selection():
    from custom_components.australian_fire_watch.config_flow import (
        _prepare,
        _valid,
        _schema,
    )
    from custom_components.australian_fire_watch import YAML_ENTRY_SCHEMA

    values = YAML_ENTRY_SCHEMA(
        {"jurisdictions": ["SA"], "sa_fire_danger_district": "Mid North"}
    )
    assert _prepare(values)["forecast_delivery_time"] == "09:00:00"
    custom = YAML_ENTRY_SCHEMA(
        {"jurisdictions": ["NSW"], "forecast_delivery_time": "10:15:00"}
    )
    assert _prepare(custom)["forecast_delivery_time"] == "10:15:00"
    assert _prepare(values)["sa_fire_danger_district"] == "Mid North"
    assert _prepare(values)["fire_danger_district"] == ""
    assert (
        _prepare({**values, "jurisdictions": ["SA", "NSW"]})["sa_fire_danger_district"]
        == ""
    )
    assert not _valid({**values, "jurisdictions": []})
    schema = _schema(_prepare(values))
    form = schema({"jurisdictions": ["SA"], "sa_fire_danger_district": "Mid North"})
    assert _valid(form)
    assert _prepare(form)["sa_fire_danger_district"] == "Mid North"
    assert _prepare(schema({"jurisdictions": ["SA"]}))["sa_fire_danger_district"] == ""


@pytest.mark.parametrize(
    "entry",
    [
        {
            "notify_services": ["notify.fixture_receiver"],
            "enable_quiet_hours": True,
            "quiet_end": "07:00:00",
        }
    ],
    indirect=True,
)
async def test_overnight_ban_and_forecast_wait_for_current_local_poll(hass, loaded):
    from custom_components.australian_fire_watch.const import EVENT_ALERT

    zone = dt_util.get_time_zone("Australia/Sydney")
    instant = datetime(2026, 12, 8, 17, 0, tzinfo=zone)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    loaded._danger_records.clear()
    loaded._danger_baseline_complete = True
    ban = {"date": "2026-12-09", "rating": "Extreme", "total_fire_ban": True}
    loaded._danger = {"district": "Fixture", "tomorrow": ban}
    received = []
    unsubscribe = hass.bus.async_listen(EVENT_ALERT, received.append)

    async def poll(current=True):
        ready = await loaded._async_track_danger_lifecycle(current)
        await loaded._async_emit_events([], ready)
        await hass.async_block_till_done()

    with (
        patch("custom_components.australian_fire_watch.coordinator.datetime", Clock),
        patch.object(dt_util, "get_time_zone", return_value=zone),
        patch.object(loaded, "_async_flush_notifications"),
    ):
        await poll()
        assert received.pop().data["delivery_priority"] == "time_sensitive"
        # Simulate prior service acceptance and a second unchanged poll.
        loaded._outbox.pending.clear()
        await poll()
        instant = datetime(2026, 12, 9, 0, 2, tzinfo=zone)
        loaded._danger = {
            "district": "Fixture",
            "today": ban,
            "tomorrow": {
                "date": "2026-12-10",
                "rating": "Unknown",
                "total_fire_ban": False,
            },
        }
        await poll()
        instant = instant.replace(minute=12)
        loaded._danger["tomorrow"]["rating"] = "High"
        await poll()
        saved = json.loads(json.dumps(loaded._persistent_state()))
        assert len(saved["morning_pending"]) == 2
        loaded._morning_pending.clear()
        loaded._restore_persistent_state(saved)
        instant = instant.replace(hour=8, minute=59)
        await poll()
        instant = instant.replace(hour=9, minute=0)
        await poll(current=False)
        assert not received and not loaded._outbox.pending
        instant = instant.replace(minute=3)
        await poll()
        await poll()
        assert len(received) == 2
        assert all(e.data["morning_reminder"] for e in received)
        assert all(e.data["delivery_priority"] == "normal" for e in received)
        assert not loaded._morning_pending
        pending = list(loaded._outbox.pending.values())
        assert len(pending) == 2 and not any(item["critical"] for item in pending)
        assert "Total Fire Ban today" in pending[0]["payload"]["title"]
        assert "High fire danger tomorrow" in pending[1]["payload"]["title"]
    unsubscribe()


@pytest.mark.parametrize(
    "entry",
    [
        {"notify_services": ["notify.fixture"], "reduce_routine_updates": True},
        {"notify_services": ["notify.fixture"]},
    ],
    indirect=True,
)
async def test_follow_up_filter_and_actual_staged_copy(hass, loaded, entry):
    from custom_components.australian_fire_watch.model import (
        LifecycleEvent,
        incident_snapshot,
    )

    previous = Incident(
        "fixture",
        "RIDGE ROAD, EXAMPLE VALLEY",
        warning_level="Advice",
        control_status="Being controlled",
        distance_km=8.4,
        direction="N",
    )
    current = replace(previous, control_status="Under control")
    record = incident_snapshot(previous, qualified=True)
    event = LifecycleEvent("fixture", "updated", current, record, True)
    removal = LifecycleEvent("fixture", "resolved", None, record, True)
    reduced = bool(entry.data.get("reduce_routine_updates"))
    assert loaded._notification_allowed(event) == (not reduced)
    assert loaded._notification_allowed(removal) == (not reduced)
    urgent = replace(current, warning_level="Emergency Warning")
    assert loaded._notification_allowed(
        replace(event, incident=urgent, lifecycle="escalated")
    )
    with patch.object(loaded, "_async_flush_notifications"):
        await loaded._async_emit_events([event], [])
        assert bool(loaded._outbox.pending) == (not reduced)
        if not reduced:
            payload = next(iter(loaded._outbox.pending.values()))["payload"]
            assert payload["title"] == "Advice · Example Valley"
            assert "Now under control." in payload["message"]
        await loaded._async_emit_events(
            [replace(event, incident=urgent, lifecycle="escalated")], []
        )
        assert len(loaded._outbox.pending) == 1
        pending = next(iter(loaded._outbox.pending.values()))
        assert pending["critical"]
        assert pending["payload"]["title"].startswith("Emergency Warning")
        assert pending["payload"]["data"]["tag"].endswith("-fixture")


async def test_short_incident_copy_in_blueprint(hass):
    from pathlib import Path
    import yaml
    from homeassistant.helpers.template import Template

    path = Path(__file__).parents[1] / "blueprints" / "automation" / "hallyaus"
    blueprint = yaml.load(
        (path / "australian_fire_watch_assigned_alerts.yaml").read_text(
            encoding="utf-8"
        ),
        Loader=yaml.BaseLoader,
    )
    data = {
        "notification_title": "No longer listed · Example Valley",
        "notification_message": "Ridge Road · Last warning was Advice.\\nThis is not an all-clear. Check the official map.",
        "summary": "Old wording",
    }
    for key, field in (
        ("alert_title", "notification_title"),
        ("alert_message", "notification_message"),
    ):
        template = Template(blueprint["variables"][key], hass)
        result = template.async_render(
            {"is_danger": False, "lifecycle": "resolved", "alert_data": data},
            parse_result=False,
        )
        assert result.strip() == data[field]


@pytest.mark.parametrize("entry", [{"qld_location_lookup": True, "jurisdictions": ["QLD", "NSW"]}], indirect=True)
async def test_qld_fetch_error_does_not_block_other_states(
    hass, entry, loaded, feeds, caplog
):
    for name in ("rfs_cap", "rfs_incident_alerts"):
        feeds[name] = snapshot(name, cap("iso-nsw", "Watch and Act"))
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("iso-nsw", "Watch and Act"))

    async def boom(_self, latitude, longitude, *, now=None):
        raise RuntimeError("fixture QLD failure")

    with patch(
        "custom_components.australian_fire_watch.coordinator.QldArcGISProvider.async_fetch",
        new=boom,
    ):
        await loaded.async_refresh()
        await hass.async_block_till_done()

    assert loaded.last_update_success
    assert "iso-nsw" in {item["id"] for item in loaded.data["incidents"]}
    assert loaded.data["qld"]["health"] == "unavailable"
    assert "QLD fire danger/ban fetch failed: RuntimeError" in caplog.text


@pytest.mark.parametrize("minutes", [120, -15])
async def test_revalidated_nsw_distribution_cannot_confirm_absence(loaded, feeds, minutes):
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    body = f"<distribution><dateTimeSent>{stamp}</dateTimeSent></distribution>".encode()
    feeds["rfs_cap"] = replace(snapshot("rfs_cap", body), not_modified=True)
    await loaded.async_refresh()
    assert not loaded.data["feed"]["assessment_complete"]
    assert loaded.data["status"] == "unavailable"
    assert FireWatchActiveWarningBinarySensor(loaded).is_on is None
    feeds["rfs_geojson"] = snapshot("rfs_geojson", geo("one", "Emergency Warning"))
    await loaded.async_refresh()
    assert loaded.data["status"] == "emergency_warning"
    assert FireWatchActiveWarningBinarySensor(loaded).is_on is True


async def test_unchanged_empty_supplement_does_not_mask_fresh_primary(loaded, feeds):
    stamp = (datetime.now(timezone.utc) - timedelta(hours=9)).isoformat()
    body = f"<distribution><dateTimeSent>{stamp}</dateTimeSent></distribution>".encode()
    feeds["rfs_incident_alerts"] = snapshot("rfs_incident_alerts", body)
    await loaded.async_refresh()
    assert loaded.data["feed"]["assessment_complete"]
    assert loaded.data["status"] == "no_current_warning"


@pytest.mark.parametrize("entry", [{"zone": "zone.fixture"}], indirect=True)
async def test_missing_custom_zone_never_switches_to_home(hass, entry, feed_client):
    point = {"latitude": -34.0, "longitude": 150.0}
    hass.states.async_set("zone.fixture", "0", point)
    assert await hass.config_entries.async_setup(entry.entry_id)
    coordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    try:
        warning_id = entity_id(hass, entry, "binary_sensor", "active_warning")
        assert coordinator.data["monitored_location"] == point
        hass.states.async_remove("zone.fixture")
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(warning_id).state == "unavailable"
        for state, attrs in (
            ("unavailable", point),
            ("0", {}),
            ("0", dict(point, latitude=91)),
            ("0", dict(point, longitude="NaN")),
        ):
            hass.states.async_set("zone.fixture", state, attrs)
            await coordinator.async_refresh()
            assert not coordinator.last_update_success
            assert coordinator.data["monitored_location"] == point
        hass.states.async_set("zone.fixture", "0", point)
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(warning_id).state == "off"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
