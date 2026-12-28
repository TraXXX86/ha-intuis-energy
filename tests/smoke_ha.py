"""Integration test in a disposable, offline Home Assistant 2026.12.2 container."""

import asyncio
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from aiohttp import ThreadedResolver
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import file_upload
from homeassistant.components.energy.data import DEVICE_CONSUMPTION_SCHEMA
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    list_statistic_ids,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

CONFIG = Path("/config")
CONFIG.joinpath("custom_components").symlink_to(
    "/work/custom_components", target_is_directory=True
)
sys.path.insert(0, str(CONFIG))
from custom_components.intuis_energy.api import IntuisClient, LoginError
from custom_components.intuis_energy.const import DOMAIN
from custom_components.intuis_energy.model import Home, Reading, Room
from custom_components.intuis_energy.statistics import history, sync

ROOMS = [str(i) for i in range(6)]
CALLS = []
correction = 0


async def fake(self, path, *, form=None, body=None):
    CALLS.append(path)
    if path == "/oauth2/token":
        assert form["scope"] == "read_muller"
        if form["password"] == "invalid":
            raise LoginError
        return {"expires_in": 10800, "access_token": "fake"}
    if path == "/api/homesdata":
        return {
            "body": {
                "homes": [
                    {
                        "id": "testhome",
                        "name": "Test",
                        "timezone": "Europe/Paris",
                        "modules": [{"id": "bridge", "type": "NMG"}],
                        "rooms": [{"id": r, "name": "Zone " + r} for r in ROOMS],
                    }
                ]
            }
        }
    assert path == "/api/gethomemeasure" and body["scale"] == "1hour"
    assert len(body["home"]["rooms"]) == 6 and all(
        r["type"] == "sum_energy_elec$1,sum_energy_elec$2"
        for r in body["home"]["rooms"]
    )
    begin = body["date_begin"]
    count = (body["date_end"] + 1 - begin) // 3600
    return {
        "body": {
            "home": {
                "rooms": [
                    {
                        "id": r,
                        "measures": [
                            {
                                "beg_time": begin + 1800,
                                "step_time": 3600,
                                "value": [
                                    [
                                        100
                                        + int(r)
                                        + (correction if r == "1" and i == 5 else 0),
                                        None,
                                    ]
                                    for i in range(count)
                                ],
                            }
                        ],
                    }
                    for r in reversed(ROOMS)
                ]
            }
        }
    }


async def test(hass):
    flow = hass.config_entries.flow
    auth = {
        "username": "test",
        "password": "test",
        "client_id": "test",
        "client_secret": "test",
    }
    account = {k: auth[k] for k in ("username", "password")}
    oauth = {k: auth[k] for k in ("client_id", "client_secret")}
    manual = account | {"advanced": oauth}
    result = await flow.async_init(DOMAIN, context={"source": "user"})
    assert result["step_id"] == "user", result
    fields = result["data_schema"].schema
    assert set(fields) == {"username", "password", "advanced"}
    assert fields["username"].config["type"] == "email"
    assert fields["password"].config["type"] == "password"
    assert fields["advanced"].options["collapsed"]
    advanced = fields["advanced"].schema.schema
    assert all(advanced[k].config["type"] == "password" for k in oauth)
    for data, error in [
        (account, "missing_oauth"),
        (manual | {"advanced": {"client_id": "test"}}, "invalid_input"),
        (manual | {"password": "invalid"}, "invalid_auth"),
    ]:
        invalid = await flow.async_configure(result["flow_id"], user_input=data)
        assert invalid["errors"]["base"] == error
        assert not hass.config_entries.async_entries(DOMAIN)
    form = await flow.async_configure(result["flow_id"], user_input=manual)
    assert form["step_id"] == "home"
    flow.async_abort(form["flow_id"])
    path = CONFIG / "intuis_energy.local.json"
    await hass.async_add_executor_job(path.write_text, json.dumps(oauth))
    result = await flow.async_init(DOMAIN, context={"source": "user"})
    form = await flow.async_configure(result["flow_id"], user_input=account)
    assert form["step_id"] == "home"
    flow.async_abort(form["flow_id"])
    await hass.async_add_executor_job(path.unlink)
    result = await flow.async_init(DOMAIN, context={"source": "user"})
    uploads = await file_upload.FileUploadData.create(hass)
    hass.data[file_upload._DATA] = uploads
    upload_id = "1" * 32
    for contents in ({"invalid": True}, auth):
        uploads.files[upload_id] = "test.json"
        path = uploads.file_path(upload_id)
        await hass.async_add_executor_job(path.parent.mkdir)
        await hass.async_add_executor_job(path.write_text, json.dumps(contents))
        form = await flow.async_configure(
            result["flow_id"], user_input={"advanced": {"credentials_file": upload_id}}
        )
        assert not await hass.async_add_executor_job(path.exists)
        if contents != auth:
            assert form["errors"]["base"] == "invalid_input"
    print("OK local OAuth, manual credentials and disposable file import", flush=True)
    assert form["step_id"] == "home", form
    result = await flow.async_configure(
        form["flow_id"], user_input={"home_id": "testhome", "hourly_statistics": False}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY, result
    entry = result["result"]
    assert dict(entry.data) == auth | {"home_id": "testhome"}
    await hass.async_block_till_done()
    assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
    hub = entry.runtime_data
    sensors = [s for s in hass.states.async_all("sensor") if "intuis" in s.entity_id]
    assert len(sensors) == 12, [
        (s.entity_id, s.state) for s in hass.states.async_all("sensor")
    ]
    assert (
        len([s for s in sensors if s.attributes.get("unit_of_measurement") == "kWh"])
        == 6
    )
    assert not any((await history(hass, hub.home)).values())
    assert CALLS.count("/api/gethomemeasure") == 1
    print(
        "OK discovery, opt-out, 12 sensors and one grouped measurement call", flush=True
    )
    opt = hass.config_entries.options
    options = await opt.async_init(entry.entry_id)
    result = await opt.async_configure(
        options["flow_id"], user_input={"poll_minutes": 30, "hourly_statistics": True}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    hub = entry.runtime_data
    assert hub.import_stats and hub.update_interval.total_seconds() == 1800
    assert not hub.data.import_error
    data = await history(hass, hub.home)
    assert len(data) == 6
    for i, room in enumerate(hub.home.rooms):
        rows = data[room.statistic_id(hub.home.key)]
        assert len(rows) >= 46, len(rows)
        assert abs(rows[max(rows)] - (100 + i) * len(rows) / 1000) < 1e-8, rows
    print(
        "OK Recorder wrote and confirmed",
        sum(map(len, data.values())),
        "hourly points",
        flush=True,
    )
    await hub.async_refresh()
    assert await history(hass, hub.home) == data
    global correction
    correction = 70
    await hub.async_refresh()
    updated = await history(hass, hub.home)
    for i, room in enumerate(hub.home.rooms):
        sid = room.statistic_id(hub.home.key)
        rows = updated[sid]
        for j, t in enumerate(sorted(rows)):
            assert (
                abs(rows[t] - data[sid][t] - (0.07 if i == 1 and j >= 5 else 0)) < 1e-8
            )
    print("OK replay and retroactive correction", flush=True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await history(hass, entry.runtime_data.home) == updated
    for source, step, reason in [
        ("reconfigure", "reconfigure", "reconfigure_successful"),
        ("reauth", "reauth_confirm", "reauth_successful"),
    ]:
        form = await flow.async_init(
            DOMAIN,
            context={"source": source, "entry_id": entry.entry_id},
            data=entry.data if source == "reauth" else None,
        )
        assert form["step_id"] == step, form["step_id"]
        old = dict(entry.data)
        refused = await flow.async_configure(
            form["flow_id"], user_input=account | {"password": "invalid"}
        )
        assert refused["errors"]["base"] == "invalid_auth"
        assert old == dict(entry.data)
        new = account | {"password": "demo-" + source}
        result = await flow.async_configure(form["flow_id"], user_input=new)
        assert result["reason"] == reason
        await hass.async_block_till_done()
        assert entry.data["password"] == new["password"]
        assert all(entry.data[k] == oauth[k] for k in oauth)
        assert entry.data["home_id"] == "testhome"
        assert entry.runtime_data.import_stats
        assert await history(hass, entry.runtime_data.home) == updated
    print("OK masked fields, login, safe failure, reconfiguration, reauthentication")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not [
        s
        for s in hass.states.async_all("sensor")
        if "intuis" in s.entity_id and s.state != "unavailable"
    ]
    print("OK reload, no double count, unload", flush=True)
    # Isolate a 10-day gap in one room while the others have no prior data.
    from homeassistant.util import dt as dt_util

    from custom_components.intuis_energy.coordinator import EnergyCoordinator

    gap_hub = EnergyCoordinator(hass, entry)
    gap_hub.home = Home("resume", "Test gap", "Europe/Paris", hub.home.rooms)
    gap_hub.zone = await dt_util.async_get_time_zone("Europe/Paris")
    now = int(dt_util.utcnow().timestamp())
    start = (now // 3600 - 240) * 3600
    prev = await history(hass, gap_hub.home)
    await sync(
        hass,
        gap_hub.home,
        prev,
        {"0": {start: Reading(100, None), start + 3600: Reading(100, None)}},
        start,
        now,
    )
    res = await gap_hub._async_update_data()
    assert res.catching_up == {"0"} and not res.import_error
    sid = gap_hub.home.rooms[0].statistic_id("resume")
    assert len(res.synced) == 6 and res.synced[sid] == start + 167 * 3600
    res = await gap_hub._async_update_data()
    assert not res.catching_up and not res.import_error
    assert res.synced[sid] == max(res.rooms["0"]) - 3600
    print(
        "OK isolated ten-day gap caught up without blocking the other five", flush=True
    )


class OfflineResolver(ThreadedResolver):
    """Provide the shutdown hook expected by the HA network adapter."""

    async def real_close(self):
        await self.close()


async def test_energy(hass):
    """Use a synthetic day, including one hour that arrives late."""
    home = Home("meter", "Test", "UTC", (Room("meter", "Test", "bridge"),))
    sid = home.rooms[0].statistic_id(home.key)
    at = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp())
    end = at + 24 * 3600
    day = {at + i * 3600: Reading(100, None) for i in range(-1, 25)}
    for reading, expected in [(100, 2400), (150, 2450), (150, 2450), (80, 2380)]:
        day[at + 3600] = Reading(None, reading)
        old = await history(hass, home)
        await sync(hass, home, old, {"meter": day}, at - 3600, end + 1800)
        after = await history(hass, home)
        assert len(after[sid]) == 25
        assert end not in after[sid]
        recorder = get_instance(hass)
        result = await recorder.async_add_executor_job(
            statistics_during_period,
            hass,
            datetime.fromtimestamp(at, UTC),
            datetime.fromtimestamp(end, UTC),
            {sid},
            "hour",
            None,
            {"change"},
        )
        wh = [round(row["change"] * 1000) for row in result[sid]]
        assert len(wh) == 24 and sum(wh) == expected, wh
        assert wh[1] == reading
    items = await recorder.async_add_executor_job(list_statistic_ids, hass, {sid})
    assert len(items) == 1 and items[0]["has_sum"]
    DEVICE_CONSUMPTION_SCHEMA({"stat_consumption": sid})
    print("OK Energy API, upward and downward corrections, replay, provisional hour")


async def main():
    hass = HomeAssistant(str(CONFIG))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    with (
        patch.object(IntuisClient, "_request", fake),
        patch(
            "homeassistant.helpers.aiohttp_client._async_make_resolver",
            lambda hass: OfflineResolver(),
        ),
    ):
        try:
            config = {
                "homeassistant": {
                    "name": "Offline",
                    "latitude": 0.0,
                    "longitude": 0.0,
                    "time_zone": "Europe/Paris",
                    "elevation": 1,
                    "unit_system": "metric",
                    "country": "FR",
                },
                "recorder": {
                    "db_url": "sqlite:////config/test.db",
                    "commit_interval": 1,
                },
                "sensor": {},
            }
            await bootstrap.async_from_config_dict(config, hass)
            await hass.async_start()
            await hass.async_block_till_done()
            await get_instance(hass).async_block_till_done()
            await test(hass)
            await test_energy(hass)
        finally:
            await hass.async_stop(force=True)


logging.basicConfig(level=logging.WARNING)
asyncio.run(asyncio.wait_for(main(), timeout=75))
