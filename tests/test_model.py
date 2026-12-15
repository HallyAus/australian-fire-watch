"""Pure incident ranking and lifecycle regression tests."""

from __future__ import annotations

import unittest
from pathlib import Path
import sys
from types import ModuleType

_PACKAGE = "custom_components.australian_fire_watch"
if _PACKAGE not in sys.modules:
    package = ModuleType(_PACKAGE)
    package.__path__ = [
        str(Path(__file__).parents[1] / "custom_components" / "australian_fire_watch")
    ]
    sys.modules[_PACKAGE] = package

from custom_components.australian_fire_watch.model import (  # noqa: E402
    Incident,
    LifecycleEvent,
    authoritative_incident_snapshot_valid,
    classify_transition,
    incident_event_summary,
    incident_entity_id,
    incident_map_icon,
    incident_notification_priority,
    incident_snapshot,
    sort_incidents,
    sort_incidents_by_distance,
    track_incident_lifecycle,
)


from custom_components.australian_fire_watch.notification_text import (  # noqa: E402
    incident_text,
    routine_follow_up,
)


class PhoneAlertTests(unittest.TestCase):
    def setUp(self):
        self.fire = Incident(
            "example",
            "RIDGE ROAD, EXAMPLE VALLEY",
            warning_level="Advice",
            control_status="Being controlled",
            distance_km=38.1,
            direction="N",
            instruction="A fire has started There is no immediate danger. Stay up to date in case the situation changes",
        )
        self.old = incident_snapshot(self.fire, qualified=True)

    def update(self, **changes):
        from dataclasses import replace

        fire = replace(self.fire, **changes)
        return LifecycleEvent(fire.id, "updated", fire, self.old, True)

    def test_short_control_update(self):
        event = self.update(control_status="Under control")
        title, body = incident_text(event, "Home")
        self.assertEqual(title, "Advice · Example Valley")
        self.assertEqual(
            body,
            "Ridge Road · 38.1 km N of Home\nNow under control. Stay up to date in case the situation changes.",
        )
        self.assertTrue(routine_follow_up(event))

    def test_preserve_custom_advice_and_urgent_warnings(self):
        for level in ("Advice", "Watch and Act", "Emergency Warning"):
            event = self.update(
                warning_level=level,
                control_status="Under control",
                instruction=self.fire.instruction + ". Use the east road.",
            )
            title, body = incident_text(event, "Home")
            self.assertTrue(title.startswith(level))
            self.assertIn("Use the east road.", body)
            self.assertFalse(routine_follow_up(event))
        for level in ("Watch and Act", "Emergency Warning"):
            self.assertFalse(routine_follow_up(self.update(warning_level=level)))

    def test_cautious_removal_and_outside_radius(self):
        event = LifecycleEvent("example", "resolved", None, self.old, True)
        title, body = incident_text(event, "Home")
        self.assertEqual(title, "No longer listed · Example Valley")
        self.assertIn("Ridge Road", body)
        self.assertIn("not an all-clear", body)
        self.assertNotIn("snapshots", body)
        self.assertTrue(routine_follow_up(event))
        outside = LifecycleEvent("example", "left_radius", self.fire, self.old, True)
        self.assertIn("Still listed", incident_text(outside, "Home")[1])
        urgent = dict(self.old, warning_level="Emergency Warning")
        self.assertFalse(
            routine_follow_up(LifecycleEvent("example", "resolved", None, urgent))
        )

    def test_warning_area_and_long_addresses(self):
        event = self.update(
            title="A35, VERY LONG EXAMPLE VALLEY DISTRICT",
            within_warning_area=True,
            control_status="Under control",
        )
        title, body = incident_text(event, "Home")
        self.assertEqual(title, "Advice")
        self.assertIn("A35, Very Long Example Valley District", body)
        self.assertIn("Home is inside the warning area", body)
        self.assertNotIn("38.1", body)
        self.assertFalse(routine_follow_up(event))
        boundary = self.update(distance_to_warning_area_km=4.5)
        self.assertIn("Warning boundary 4.5 km", incident_text(boundary, "Home")[1])

    def test_no_routine_filter_on_worsening_or_new_event(self):
        self.assertFalse(
            routine_follow_up(self.update(control_status="Out of control"))
        )
        self.assertFalse(routine_follow_up(LifecycleEvent("example", "new", self.fire)))
        self.assertFalse(
            routine_follow_up(
                LifecycleEvent("example", "escalated", self.fire, self.old)
            )
        )
        test = LifecycleEvent("example", "test", self.fire)
        self.assertTrue(incident_text(test, "Home")[0].startswith("TEST"))


class IncidentModelTests(unittest.TestCase):
    def test_geo_entity_id_is_valid_lowercase(self) -> None:
        entity_id = incident_entity_id("01M16G3T2VNK", "incident-1")
        self.assertEqual(entity_id, entity_id.lower())
        self.assertTrue(entity_id.startswith("geo_location.australian_fire_watch_"))

    def test_map_icons_encode_event_type_not_warning_severity(self) -> None:
        cases = (
            (
                Incident("bush", "Ridge Road", "Bush Fire", "Emergency Warning", is_fire=True),
                "mdi:pine-tree-fire",
            ),
            (
                Incident("grass", "Paddock", "Grass Fire", "Advice", is_fire=True),
                "mdi:grass",
            ),
            (
                Incident("planned", "Forest operation", "Hazard Reduction", is_fire=True),
                "mdi:fire-off",
            ),
            (
                Incident("generic", "Reported fire", "Fire", is_fire=True),
                "mdi:fire",
            ),
            (
                Incident("unknown", "Unclassified event", "Unknown", is_fire=False),
                "mdi:alert-circle",
            ),
        )
        for incident, expected in cases:
            with self.subTest(incident=incident.id):
                self.assertEqual(expected, incident_map_icon(incident))

        lower_warning = Incident(
            "bush-advice", "Ridge Road", "Bush Fire", "Advice", is_fire=True
        )
        self.assertEqual("mdi:pine-tree-fire", incident_map_icon(lower_warning))

    def test_authoritative_snapshot_rejects_partial_or_unexpected_empty(self) -> None:
        self.assertFalse(
            authoritative_incident_snapshot_valid(
                response_received=True,
                parsed_count=2,
                advertised_count=3,
                existing_record_count=1,
            )
        )
        self.assertFalse(
            authoritative_incident_snapshot_valid(
                response_received=True,
                parsed_count=0,
                advertised_count=0,
                existing_record_count=1,
            )
        )
        self.assertTrue(
            authoritative_incident_snapshot_valid(
                response_received=True,
                parsed_count=3,
                advertised_count=3,
                existing_record_count=1,
            )
        )
        self.assertTrue(
            authoritative_incident_snapshot_valid(
                response_received=True,
                parsed_count=0,
                advertised_count=0,
                existing_record_count=1,
                empty_corroborated=True,
            )
        )

    def test_warning_ranks_before_distance(self) -> None:
        advice = Incident(
            id="advice",
            title="Advice fire",
            warning_level="Advice",
            distance_km=40,
            is_fire=True,
        )
        unclassified = Incident(
            id="near",
            title="Near fire",
            warning_level="Not Applicable",
            distance_km=2,
            is_fire=True,
        )
        self.assertEqual(sort_incidents((unclassified, advice))[0].id, "advice")

    def test_display_list_is_nearest_without_changing_alert_priority(self) -> None:
        emergency = Incident(
            id="emergency",
            title="Distant emergency",
            warning_level="Emergency Warning",
            distance_km=40,
            is_fire=True,
        )
        nearby = Incident(
            id="nearby",
            title="Nearby unclassified fire",
            warning_level="Not Applicable",
            distance_km=2,
            is_fire=True,
        )
        unknown = Incident(
            id="unknown",
            title="Unknown distance",
            warning_level="Watch and Act",
            distance_km=None,
            is_fire=True,
        )

        incidents = (nearby, unknown, emergency)
        self.assertEqual(
            [item.id for item in sort_incidents_by_distance(incidents)],
            ["nearby", "emergency", "unknown"],
        )
        self.assertEqual(sort_incidents(incidents)[0].id, "emergency")

    def test_planned_display_list_is_nearest_first(self) -> None:
        farther = Incident(
            id="farther",
            title="Far hazard reduction",
            distance_km=30,
            is_planned=True,
        )
        nearer = Incident(
            id="nearer",
            title="Near hazard reduction",
            distance_km=5,
            is_planned=True,
        )
        unknown = Incident(
            id="unknown-planned",
            title="Unlocated hazard reduction",
            distance_km=None,
            is_planned=True,
        )
        self.assertEqual(
            [
                item.id
                for item in sort_incidents_by_distance((farther, unknown, nearer))
            ],
            ["nearer", "farther", "unknown-planned"],
        )

    def test_small_size_changes_do_not_create_update_churn(self) -> None:
        original = Incident(id="fire-1", title="Fire", size_ha=1.0)
        changed_size = Incident(id="fire-1", title="Fire", size_ha=1.1)
        self.assertIsNone(
            classify_transition(incident_snapshot(original), changed_size)
        )

    def test_resolution_retains_previous_qualification(self) -> None:
        incident = Incident(id="fire-1", title="Ridge fire", distance_km=4)
        records, events, baseline = track_incident_lifecycle(
            {}, (incident,), {incident.id}, baseline_complete=False
        )
        self.assertTrue(baseline)
        self.assertEqual(events, ())
        self.assertTrue(records[incident.id]["qualified"])

        records, events, _ = track_incident_lifecycle(
            records, (), (), baseline_complete=True
        )
        self.assertEqual(events, ())
        self.assertEqual(records[incident.id]["missing_count"], 1)

        records, events, _ = track_incident_lifecycle(
            records, (), (), baseline_complete=True
        )
        self.assertEqual(records, {})
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event.lifecycle, "resolved")
        self.assertTrue(event.qualifies_for_alert)
        self.assertIn("no longer in current feed", incident_event_summary(event))
        self.assertNotIn("all clear", incident_event_summary(event).casefold())
        self.assertEqual(incident_notification_priority(event), "normal")

    def test_incident_outside_monitor_radius_is_not_resolved(self) -> None:
        inside = Incident(id="fire-1", title="Ridge fire", distance_km=5)
        outside = Incident(id="fire-1", title="Ridge fire", distance_km=180)
        records, _, _ = track_incident_lifecycle(
            {}, (inside,), {inside.id}, baseline_complete=False
        )
        records, events, _ = track_incident_lifecycle(
            records,
            (),
            (),
            baseline_complete=True,
            authoritative_incidents=(outside,),
        )
        self.assertEqual(records, {})
        self.assertEqual(events[0].lifecycle, "left_radius")
        self.assertNotIn("no longer in current feed", incident_event_summary(events[0]))
        self.assertEqual(incident_notification_priority(events[0]), "normal")

    def test_reappearance_resets_missing_counter_persistently(self) -> None:
        incident = Incident(id="fire-1", title="Fire")
        records, _, _ = track_incident_lifecycle(
            {}, (incident,), (), baseline_complete=False
        )
        records, _, _ = track_incident_lifecycle(
            records, (), (), baseline_complete=True
        )
        self.assertEqual(records[incident.id]["missing_count"], 1)
        records, events, _ = track_incident_lifecycle(
            records, (incident,), (), baseline_complete=True
        )
        self.assertEqual(events, ())
        self.assertEqual(records[incident.id]["missing_count"], 0)

    def test_exact_configured_radius_entry_escalates(self) -> None:
        outside = Incident(
            id="fire-1", title="Fire", warning_level="Advice", distance_km=31
        )
        inside = Incident(
            id="fire-1", title="Fire", warning_level="Advice", distance_km=29
        )
        records, _, _ = track_incident_lifecycle(
            {}, (outside,), (), baseline_complete=False
        )
        _, events, _ = track_incident_lifecycle(
            records, (inside,), {inside.id}, baseline_complete=True
        )
        self.assertEqual("escalated", events[0].lifecycle)
        self.assertTrue(events[0].qualifies_for_alert)

    def test_missing_does_not_advance_without_source_quorum(self) -> None:
        incident = Incident(id="fire-1", title="Fire")
        records, _, _ = track_incident_lifecycle(
            {}, (incident,), {incident.id}, baseline_complete=False
        )
        records, events, _ = track_incident_lifecycle(
            records,
            (),
            (),
            baseline_complete=True,
            allow_missing_updates=False,
        )
        self.assertEqual((), events)
        self.assertEqual(0, records[incident.id]["missing_count"])

    def test_lifecycle_snapshot_retains_incident_official_url(self) -> None:
        incident = Incident(
            "qld-one",
            "Border fire",
            official_url="https://www.fire.qld.gov.au/Current-Incidents",
        )
        self.assertEqual(
            incident.official_url,
            incident_snapshot(incident)["official_url"],
        )


if __name__ == "__main__":
    unittest.main()
