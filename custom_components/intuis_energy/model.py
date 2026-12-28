"""Pure decoding and reconciliation. All instants are UTC epoch seconds."""

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo

from .const import DOMAIN, HOUR


class InvalidData(ValueError):
    """The payload does not support a reliable interpretation."""


@dataclass(frozen=True)
class Room:
    key: str
    name: str
    bridge: str

    def uid(self, home: str) -> str:
        # Keep cloud identifiers out of entity names and exported statistics.
        return hashlib.sha256(f"{home}/{self.key}".encode()).hexdigest()[:24]

    def statistic_id(self, home: str) -> str:
        return f"{DOMAIN}:energy_{self.uid(home)}"


@dataclass(frozen=True)
class Home:
    key: str
    name: str
    timezone: str
    rooms: tuple[Room, ...]


@dataclass(frozen=True)
class Reading:
    peak: float | None
    off_peak: float | None

    @property
    def wh(self) -> float:
        return (self.peak or 0) + (self.off_peak or 0)


type Series = dict[int, Reading]


def discover(obj: dict) -> dict[str, Home]:
    """Accept only unambiguous single-gateway homes with named rooms."""
    homes = {}
    try:
        for h in obj["body"]["homes"]:
            gateways = [m["id"] for m in h.get("modules", []) if m["type"] == "NMG"]
            if len(gateways) != 1:
                continue
            rooms = tuple(
                Room(str(r["id"]), r["name"], gateways[0])
                for r in h["rooms"]
                if r.get("id") and r.get("name")
            )
            if not rooms or len({r.key for r in rooms}) != len(rooms):
                continue
            key = h["id"]
            homes[key] = Home(key, h.get("name") or "Intuis", h["timezone"], rooms)
    except (KeyError, TypeError, AttributeError) as err:
        raise InvalidData("Invalid home data") from err
    return homes


def parse(obj: dict, home: Home, begin: int, end: int) -> dict[str, Series]:
    """Decode all blocks. The API labels each hour at its midpoint."""
    result: dict[str, Series] = {}
    expected = {room.key for room in home.rooms}
    try:
        for room in obj["body"]["home"]["rooms"]:
            key = str(room["id"])
            if key not in expected:
                continue
            series = result.setdefault(key, {})
            for block in room.get("measures", []):
                values = block["value"]
                step = block.get("step_time")
                if step != HOUR and not (step is None and len(values) == 1):
                    raise InvalidData("Unexpected resolution")
                center = block["beg_time"]
                if type(center) is not int or center % HOUR != HOUR // 2:
                    raise InvalidData("Misaligned hourly data")
                for i, pair in enumerate(values):
                    t = center - HOUR // 2 + i * HOUR
                    if t < begin or t >= end:
                        continue
                    if not isinstance(pair, list) or len(pair) != 2:
                        raise InvalidData("Expected two tariff columns")
                    if all(v is None for v in pair):
                        continue
                    if any(
                        v is not None
                        and (
                            type(v) not in (int, float) or not math.isfinite(v) or v < 0
                        )
                        for v in pair
                    ):
                        raise InvalidData("Invalid energy")
                    reading = Reading(*pair)
                    if series.setdefault(t, reading) != reading:
                        raise InvalidData("Contradictory samples")
    except (TypeError, KeyError, AttributeError, OverflowError) as err:
        raise InvalidData("Malformed measurements") from err
    if not any(result.values()):
        raise InvalidData("No measurements")
    return result


def midnight(timestamp: int, zone: tzinfo, days: int = 0) -> int:
    local = datetime.fromtimestamp(timestamp, zone)
    return int(
        (
            local.replace(hour=0, minute=0, second=0, microsecond=0)
            - timedelta(days=days)
        ).timestamp()
    )


def plan_import(
    existing: dict[int, float], data: Series, start: int, cutoff: int
) -> dict[int, float]:
    """Rebuild affected cumulative kWh from the previous confirmed hour.

    Never cross a missing hour, overwrite a previously known value with zero,
    or add an already imported delta twice. Caller supplies a preceding row
    if the table extends beyond the requested window.
    """
    if not data:
        return {}
    if existing:
        latest = max(existing)
        if latest + HOUR < start:
            raise InvalidData("Gap exceeds the reconciliation window")
        # A prior row is the baseline. A retained early series can start
        # inside the window, in which case its first reading starts from zero.
        start = max(start, min(existing))
        if start > min(existing) and start - HOUR not in existing:
            raise InvalidData("Missing prior cumulative value")
    previous = existing.get(start - HOUR, 0.0)
    updates = {}
    for t in range(start, cutoff - HOUR + 1, HOUR):
        if t not in data:
            # Do not publish a partial correction that would break later sums.
            if existing and t <= max(existing):
                return {}
            break
        previous = round(previous + data[t].wh / 1000, 9)
        if t not in existing or not math.isclose(
            existing[t], previous, abs_tol=1e-8, rel_tol=0
        ):
            updates[t] = previous
    return updates
