"""Exercise the dashboard API with real HA and publisher-shaped fixtures."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from custom_components.australian_fire_watch.const import DOMAIN
from .conftest import snapshot


@pytest.mark.parametrize("entry", [{"jurisdictions": ["SA"]}], indirect=True)
async def test_warning_area_permissions_and_expiry(hass, entry, feeds, feed_client, hass_ws_client):
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=1)
    ring = "-33.1,150.9 -33.1,151.1 -32.9,151.1 -32.9,150.9 -33.1,150.9"
    xml = f"""<feed><updated>{now.isoformat()}</updated><entry><content><alert>
      <status>Actual</status><msgType>Alert</msgType><incidents>F-261215-0001 Fixture</incidents>
      <info><event>Grass Fire</event><expires>{expires.isoformat()}</expires>
      <parameter><valueName>WarningLevel</valueName><value>Watch and Act</value></parameter>
      <area><polygon>{ring}</polygon></area></info></alert></content></entry></feed>"""
    feeds["sa_cap"] = snapshot("sa_cap", xml.encode())
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def request(number, key=entry.entry_id):
        await client.send_json({"type": f"{DOMAIN}/warning_areas", "id": number, "entry_id": key})
        msg = await client.receive_json()
        assert msg["success"], msg
        return msg["result"]

    result, = await request(1)
    assert result["areas"][0][0][0] == [-33.1, 150.9]
    assert result["warning"] == "Watch and Act"
    marker = hass.states.get(result["entity_id"])
    assert marker.attributes["has_warning_area"] and "areas" not in marker.attributes
    assert await request(2, "missing") == []
    with patch("homeassistant.auth.permissions.AbstractPermissions.check_entity", return_value=False):
        assert await request(3) == []
    with patch("custom_components.australian_fire_watch.warning_map.dt_util.utcnow", return_value=expires):
        assert await request(4) == []


@pytest.mark.parametrize("entry", [{"jurisdictions": ["QLD"]}], indirect=True)
async def test_existing_qld_entry_never_sends_location_without_opt_in(hass, entry, feed_client):
    with patch("custom_components.australian_fire_watch.coordinator.QldArcGISProvider.async_fetch") as lookup:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        lookup.assert_not_awaited()
