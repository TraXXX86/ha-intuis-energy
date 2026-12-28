"""Synchronize per-room external hourly statistics with Home Assistant."""

import asyncio
import math
from datetime import UTC, datetime

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
    async_add_external_statistics,
    get_last_statistics,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_conversion import EnergyConverter

from .const import DOMAIN, HOUR
from .model import Home, InvalidData, Series, plan_import

# One extra row gives us the baseline for the earliest revisited hour.
HISTORY = 8 * 24 + 2


def _read(hass: HomeAssistant, ids: list[str]) -> dict[str, dict[int, float]]:
    result = {}
    for stat_id in ids:
        rows = get_last_statistics(hass, HISTORY, stat_id, False, {"sum"})
        result[stat_id] = {
            int(row["start"]): row["sum"] for row in rows.get(stat_id, [])
        }
    return result


async def history(hass: HomeAssistant, home: Home) -> dict[str, dict[int, float]]:
    return await get_instance(hass).async_add_executor_job(
        _read, hass, [r.statistic_id(home.key) for r in home.rooms]
    )


async def sync(
    hass: HomeAssistant,
    home: Home,
    previous: dict[str, dict[int, float]],
    data: dict[str, Series],
    start: int,
    now: int,
) -> dict[str, int]:
    """Only import closed hours with a newer observation and a 15 min margin."""
    planned = {}
    for room in home.rooms:
        series = data.get(room.key)
        if not series:
            continue
        stat_id = room.statistic_id(home.key)
        old = previous[stat_id]
        cutoff = min(max(series), now - 900)
        if old and max(old) + HOUR > cutoff:
            # Partial or stale cloud response. Do not truncate newer sums.
            continue
        updates = plan_import(old, series, start, cutoff)
        if not updates:
            continue
        meta = StatisticMetaData(
            has_sum=True,
            mean_type=StatisticMeanType.NONE,
            name=f"Intuis · {room.name} · Énergie horaire",
            source=DOMAIN,
            statistic_id=stat_id,
            unit_class=EnergyConverter.UNIT_CLASS,
            unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        )
        records = [
            StatisticData(start=datetime.fromtimestamp(t, UTC), sum=value, state=value)
            for t, value in updates.items()
        ]
        planned[stat_id] = (meta, records, updates)

    if planned:
        recorder = get_instance(hass)
        for meta, records, _ in planned.values():
            async_add_external_statistics(hass, meta, records)
        # Recorder may still have the preceding transaction's commit future.
        # Only accept matching database values. Never enqueue the same batch
        # again while waiting for confirmation.
        for delay in (0, 0.2, 0.5, 1, 2):
            if delay:
                await asyncio.sleep(delay)
            await recorder.async_block_till_done()
            actual = await recorder.async_add_executor_job(_read, hass, list(planned))
            if all(
                math.isclose(actual[sid].get(t, -1), v, abs_tol=1e-8, rel_tol=0)
                for sid, (_, _, expected) in planned.items()
                for t, v in expected.items()
            ):
                break
        else:
            raise InvalidData("Recorder did not confirm the statistics")
        previous.update(actual)
    return {key: max(rows) for key, rows in previous.items() if rows}
