"""Offline unit tests. Run under Python 3.13+ with aiohttp."""

import math
import sys
import types
from datetime import datetime
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase, main
from zoneinfo import ZoneInfo

# Load the protocol code without importing the platform registration module.
pkg = types.ModuleType("standalone_intuis")
pkg.__path__ = [
    str(Path(__file__).resolve().parents[1] / "custom_components/intuis_energy")
]
sys.modules[pkg.__name__] = pkg
from standalone_intuis.api import ApiError, IntuisClient, LoginError
from standalone_intuis.model import (
    Home,
    InvalidData,
    Reading,
    Room,
    discover,
    midnight,
    parse,
    plan_import,
)

HOUR = 3600
HOME = Home("home", "Test", "Europe/Paris", (Room("A", "Test", "gw"),))
ZONE = ZoneInfo("Europe/Paris")


def block(hour, *pairs):
    return {"beg_time": hour * 3600 + 1800, "step_time": 3600, "value": list(pairs)}


def decode(*blocks):
    payload = {"body": {"home": {"rooms": [{"id": "A", "measures": list(blocks)}]}}}
    return parse(payload, HOME, 0, 10 * HOUR)["A"]


class Measurements(TestCase):
    def test_tariffs_and_zeros(self):
        data = decode(block(0, [None, 0], [None, 20], [3, 4], [25, None]))
        self.assertEqual([x.wh for x in data.values()], [0, 20, 7, 25])

    def test_null_is_not_zero(self):
        rows = decode(block(0, [None, None], [0, None]))
        self.assertNotIn(0, rows)
        self.assertEqual(rows[HOUR].wh, 0)

    def test_split_blocks_clipped_and_deduped(self):
        rows = decode(
            block(3, [5, None]),
            block(0, [2, None]),
            block(3, [5, None]),
            block(10, [8, None]),
        )
        self.assertEqual(sorted(rows), [0, HOUR * 3])

    def test_conflicts(self):
        with self.assertRaises(InvalidData):
            decode(block(0, [1, None]), block(0, [2, None]))

    def test_invalid_measurement(self):
        for v in (-1, math.inf, math.nan, True, "12"):
            with self.subTest(value=v), self.assertRaises(InvalidData):
                decode(block(0, [v, None]))
        for data in ([1], [None, None], None, [1, 2, 3]):
            with self.subTest(data=data), self.assertRaises(InvalidData):
                decode(block(0, data))

    def test_unexpected_step_or_center(self):
        for k, v in (("beg_time", 0), ("step_time", 900)):
            with self.assertRaises(InvalidData):
                decode({**block(0, [1, 0]), k: v})

    def test_dst(self):
        for date, count in (("2026-03-30", 23), ("2026-10-26", 25), ("2026-06-11", 24)):
            t = int(datetime.fromisoformat(date).replace(tzinfo=ZONE).timestamp())
            self.assertEqual(midnight(t, ZONE) - midnight(t, ZONE, 1), count * HOUR)

    def test_room_order_and_identity(self):
        h = {
            "id": "H",
            "timezone": "Europe/Paris",
            "rooms": [{"id": "X", "name": "Salle"}, {"id": "Y", "name": "Salle"}],
            "modules": [{"type": "NMR"}] * 6 + [{"type": "NMG", "id": "B"}],
        }
        a, b = discover({"body": {"homes": [h]}})["H"].rooms
        self.assertEqual(a.bridge, "B")
        self.assertNotEqual(a.uid("H"), b.uid("H"))
        self.assertEqual(a.uid("H"), Room("X", "Autre", "G").uid("H"))
        h["modules"].append({"type": "NMG", "id": "C"})
        self.assertFalse(discover({"body": {"homes": [h]}}))

    def test_replay_hole_and_correction(self):
        series = decode(block(0, [100, None], [30, None], [None, None], [40, None]))
        existing = plan_import({}, series, 0, HOUR * 4)
        self.assertEqual(existing, {0: 0.1, HOUR: 0.13})
        self.assertEqual(plan_import(existing, series, 0, HOUR * 4), {})
        series[HOUR * 2] = Reading(None, 12)
        series[0] = Reading(None, 60)
        self.assertEqual(
            plan_import(existing, series, 0, HOUR * 4),
            {0: 0.06, HOUR: 0.09, HOUR * 2: 0.102, HOUR * 3: 0.142},
        )

    def test_baseline_and_no_partial_rewrite(self):
        old = {i * HOUR: 1 + i * 0.1 for i in range(4)}
        series = decode(block(1, [50, None]), block(3, [100, None]))
        self.assertEqual(plan_import(old, series, HOUR, 4 * HOUR), {})
        series[2 * HOUR] = Reading(150, None)
        self.assertEqual(plan_import(old, series, HOUR, 4 * HOUR), {HOUR: 1.05})
        with self.assertRaises(InvalidData):
            plan_import(old, series, 6 * HOUR, 8 * HOUR)


class FakeResponse:
    def __init__(self, status, body=None):
        self.status = status
        self.headers = {"Retry-After": "3000"}
        self.body = body

    async def json(self, **kwargs):
        return self.body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class Session:
    def __init__(self, *responses):
        self.actions = []
        self.responses = iter(responses)

    def request(self, method, url, **kwargs):
        self.actions.append((method, url, kwargs))
        return next(self.responses)


def token(refresh=None):
    data = {"expires_in": 10800, "access_token": "fake"}
    if refresh:
        data["refresh_token"] = refresh
    return FakeResponse(200, data)


class Connection(IsolatedAsyncioTestCase):
    def client(self, *responses):
        self.session = Session(*responses)
        return IntuisClient(
            self.session,
            dict(
                username="test", password="test", client_id="test", client_secret="test"
            ),
        )

    async def test_token_reused_and_read_only(self):
        homes = FakeResponse(200, {"body": {"homes": []}})
        client = self.client(token(), homes, homes)
        await client.homes()
        await client.homes()
        self.assertEqual(len(self.session.actions), 3)
        self.assertEqual(self.session.actions[0][2]["data"]["scope"], "read_muller")
        self.assertFalse(self.session.actions[0][2]["allow_redirects"])

    async def test_single_retry_and_auth_failure(self):
        client = self.client(token(), FakeResponse(401), token(), FakeResponse(401))
        with self.assertRaises(LoginError):
            await client.homes()
        self.assertEqual(len(self.session.actions), 4)

    async def test_refresh_rotation_and_omission(self):
        homes = FakeResponse(200, {"body": {"homes": []}})
        client = self.client(
            token("first"),
            homes,
            token("second"),
            homes,
            token(),
            homes,
            token(),
            homes,
        )
        await client.homes()
        for expected in ("first", "second", "second"):
            client._expires = 0
            await client.homes()
            form = self.session.actions[-2][2]["data"]
            self.assertEqual(form["grant_type"], "refresh_token")
            self.assertEqual(form["refresh_token"], expected)
            self.assertNotIn("username", form)
            self.assertNotIn("password", form)

    async def test_rejected_refresh_uses_one_password_grant(self):
        homes = FakeResponse(200, {"body": {"homes": []}})
        client = self.client(
            token("first"), FakeResponse(401), FakeResponse(400), token(), homes
        )
        await client.homes()
        grants = [
            a[2]["data"]["grant_type"] for a in self.session.actions if a[2]["data"]
        ]
        self.assertEqual(grants, ["password", "refresh_token", "password"])
        self.assertIsNone(client._refresh_token)

    async def test_temporary_refresh_failure_does_not_send_password(self):
        for status in (429, 503):
            client = self.client(
                token("first"), FakeResponse(401), FakeResponse(status)
            )
            with self.assertRaises(ApiError):
                await client.homes()
            self.assertEqual(len(self.session.actions), 3)
            self.assertEqual(client._refresh_token, "first")

    async def test_throttle(self):
        client = self.client(token(), FakeResponse(429))
        for _ in range(2):
            with self.assertRaises(ApiError):
                await client.homes()
        self.assertEqual(len(self.session.actions), 2)

    async def test_combined_read(self):
        fake = FakeResponse(
            200,
            {
                "body": {
                    "home": {
                        "rooms": [{"id": "A", "measures": [block(0, [100, None])]}]
                    }
                }
            },
        )
        client = self.client(token(), fake)
        result = await client.measure(HOME, 0, 3600)
        self.assertEqual(result["A"][0].wh, 100)
        payload = self.session.actions[-1][2]["json"]
        self.assertEqual(payload["date_end"], 3599)
        self.assertEqual(
            payload["home"]["rooms"][0]["type"], "sum_energy_elec$1,sum_energy_elec$2"
        )


if __name__ == "__main__":
    main()
