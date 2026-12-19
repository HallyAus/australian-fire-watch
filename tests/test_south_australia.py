"""Synthetic SA CFS product regressions, including issue 22."""

from datetime import datetime, timezone
from pathlib import Path
import sys
from types import ModuleType
import unittest

_PACKAGE = "custom_components.australian_fire_watch"
if _PACKAGE not in sys.modules:
    package = ModuleType(_PACKAGE)
    package.__path__ = [
        str(Path(__file__).parents[1] / "custom_components" / "australian_fire_watch")
    ]
    sys.modules[_PACKAGE] = package

from custom_components.australian_fire_watch.jurisdictions import JURISDICTIONS
from custom_components.australian_fire_watch.parsers import FeedParseError
from custom_components.australian_fire_watch.regional_parsers import (
    PARSER_NAMES,
    fire_incidents_only,
)
from custom_components.australian_fire_watch.sa_danger import (
    parse_sa_danger,
    sa_danger_days,
)

PROFILE = JURISDICTIONS["SA"]
FEED = PROFILE.feeds[0]
FORECAST = """<product><updated>2026-12-14T05:00:00Z</updated>
<header><feedAvailable>true</feedAvailable><forecastActive>true</forecastActive></header>
<forecast><area type="fire-district" description="Mid North">
<forecast-period start-time-utc="2026-12-14T13:30:00Z" end-time-utc="2026-12-15T13:30:00Z">
<text type="fire_danger">High</text><text type="fire_ban">false</text><text type="fbi">28</text>
</forecast-period></area></forecast></product>"""


def parse(entries):
    xml = f'<feed xmlns="http://www.w3.org/2005/Atom"><updated>2026-12-15T00:00:00Z</updated>{entries}</feed>'
    return fire_incidents_only(
        PARSER_NAMES[FEED.parser](
            xml, source=PROFILE.agency, official_url=PROFILE.official_url
        )
    )


def entry(level, geometry, suffix="Fixture", kind="Grass Fire"):
    return f"""<entry><content><alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
    <status>Actual</status><msgType>Alert</msgType><incidents>F-261215-0001 {suffix}</incidents>
    <info><event>{kind}</event>
    <parameter><valueName>Status</valueName><value>Controlled</value></parameter>
    <parameter><valueName>WarningLevel</valueName><value>{level}</value></parameter>
    <area>{geometry}</area></info></alert></content></entry>"""


POINT = "<circle>-32,151 0</circle>"
POLYGON = (
    "<polygon>-33.1,150.9 -33.1,151.1 -32.9,151.1 -32.9,150.9 -33.1,150.9</polygon>"
)


class CfsTests(unittest.TestCase):
    def test_registry_and_retirement(self):
        self.assertEqual(FEED.url, "https://data.eso.sa.gov.au/feeds/prod/cap-au.xml")
        self.assertFalse(parse("").incidents)
        with self.assertRaisesRegex(FeedParseError, "retired"):
            parse(
                "<entry><title>Feed Retirement Notice</title><content><alert/></content></entry>"
            )
        with self.assertRaises(FeedParseError):
            parse("<entry><content>Maintenance</content></entry>")

    def test_point_and_warning_merge_in_both_orders(self):
        point = entry("Incident", POINT)
        for level in ("Advice", "Watch and Act", "Emergency Warning"):
            area = entry(level, POLYGON, "Renamed")
            for xml in (point + area, area + point):
                with self.subTest(level=level, point_first=xml.startswith(point)):
                    (record,) = parse(xml).incidents
                    incident = record.with_home(-33, 151)
                    self.assertEqual(incident.id, "F-261215-0001")
                    self.assertEqual(incident.warning_level, level)
                    self.assertEqual(incident.control_status, "Controlled")
                    self.assertTrue(incident.within_warning_area)
                    self.assertEqual(incident.alert_distance_km, 0)
                    self.assertGreater(incident.distance_km, 100)

    def test_point_without_warning_and_planned_burn(self):
        (record,) = parse(entry("", POINT)).incidents
        self.assertTrue(record.is_fire)
        self.assertEqual(record.warning_level, "Unknown")
        burn = entry("Incident", POINT, kind="Fire").replace(
            "</info>",
            "<parameter><valueName>SubCategory</valueName><value>Burn Off</value></parameter></info>",
        )
        self.assertTrue(parse(burn).incidents[0].is_planned)
        self.assertFalse(
            parse(entry("Incident", POINT, kind="Structure Fire")).incidents
        )

    def test_updated_msg_type_is_accepted(self):
        for msg_type in ("Update", "Updated"):
            with self.subTest(msg_type=msg_type):
                (record,) = parse(
                    entry("Advice", POLYGON).replace(
                        "<msgType>Alert</msgType>", f"<msgType>{msg_type}</msgType>"
                    )
                ).incidents
                self.assertEqual(record.id, "F-261215-0001")
                self.assertEqual(record.warning_level, "Advice")
                self.assertTrue(record.is_fire)

    def test_unexpected_msg_type_fails_closed(self):
        for msg_type in ("Cancel", "Ack", "Error", "Arbitrary"):
            with (
                self.subTest(msg_type=msg_type),
                self.assertRaisesRegex(FeedParseError, "Unexpected SA CAP message type"),
            ):
                parse(
                    entry("Advice", POLYGON).replace(
                        "<msgType>Alert</msgType>", f"<msgType>{msg_type}</msgType>"
                    )
                )

    def test_broken_area_cannot_be_a_healthy_empty_product(self):
        for xml in (entry("", POLYGON), entry("Advice", "<polygon>bad</polygon>")):
            with self.assertRaises(FeedParseError):
                parse(xml)
        self.assertFalse(
            parse(entry("Unrecognised", POLYGON)).metadata["snapshot_complete"]
        )

    def test_forecast_uses_adelaide_midnight(self):
        result = parse_sa_danger(FORECAST)
        before = datetime(2026, 12, 15, 13, 29, tzinfo=timezone.utc)
        today = sa_danger_days(result, "Mid North", before)["today"]
        self.assertEqual(
            (today["rating"], today["total_fire_ban"], today["fbi"]),
            ("High", False, 28),
        )
        frozen = parse_sa_danger(FORECAST.replace("2026-12-14T05:", "2026-12-12T05:"))
        self.assertIsNone(
            sa_danger_days(frozen, "Mid North", before)["today"]["total_fire_ban"]
        )
        for district, now in (
            ("Mid North", before.replace(minute=30)),
            ("Flinders", before),
        ):
            day = sa_danger_days(result, district, now)["today"]
            self.assertFalse(day["available"])
            self.assertIsNone(day["total_fire_ban"])
            self.assertIsNone(day["fbi"])

    def test_midnight_duplicate_is_one_day_not_tomorrow(self):
        period = FORECAST[
            FORECAST.index("<forecast-period") : FORECAST.index("</area>")
        ]
        second = period.replace("<forecast-period ", '<forecast-period index="2" ')
        third = (
            period.replace("12-15", "12-16")
            .replace("12-14", "12-15")
            .replace("28", "42")
        )
        xml = FORECAST.replace("</area>", second + third + "</area>")
        product = parse_sa_danger(xml)
        now = datetime(2026, 12, 14, 13, 31, tzinfo=timezone.utc)
        days = sa_danger_days(product, "Mid North", now)
        self.assertEqual(days["today"]["fbi"], 28)
        self.assertEqual(days["tomorrow"]["fbi"], 42)
        self.assertEqual(len(product["districts"]["Mid North"]), 2)

    def test_conflicting_declarations_never_silently_override(self):
        period = FORECAST[
            FORECAST.index("<forecast-period") : FORECAST.index("</area>")
        ]
        for old, new in (("false", "true"), ("High", "Extreme"), ("28", "29")):
            with (
                self.subTest(field=old),
                self.assertRaisesRegex(FeedParseError, "Conflicting"),
            ):
                parse_sa_danger(
                    FORECAST.replace("</area>", period.replace(old, new) + "</area>")
                )

    def test_missing_ban_never_defaults_to_false(self):
        result = parse_sa_danger(FORECAST.replace("false", "pending"))
        self.assertIsNone(
            result["districts"]["Mid North"]["2026-12-15"]["total_fire_ban"]
        )
        for xml in (
            FORECAST.replace("true", "false"),
            FORECAST.replace("13:30", "12:30"),
        ):
            with self.assertRaises(FeedParseError):
                parse_sa_danger(xml)
