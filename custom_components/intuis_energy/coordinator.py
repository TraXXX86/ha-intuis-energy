"""One cloud request for all rooms and both tariffs."""

import logging
import time
from dataclasses import dataclass
from datetime import timedelta, tzinfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import statistics
from .api import ApiError, IntuisClient, LoginError
from .const import DOMAIN, ENABLE_STATS, HOUR, INTERVAL, POLL_MINUTES
from .model import Home, InvalidData, Series, midnight

_LOGGER = logging.getLogger(__name__)


@dataclass
class Snapshot:
    timestamp: int
    start_today: int
    rooms: dict[str, Series]
    synced: dict[str, int]
    import_error: bool
    catching_up: set[str]


class EnergyCoordinator(DataUpdateCoordinator[Snapshot]):
    home: Home
    zone: tzinfo

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                minutes=entry.options.get(INTERVAL, POLL_MINUTES)
            ),
        )
        self.api = IntuisClient(async_get_clientsession(hass), entry.data)
        self.home_id = entry.data["home_id"]
        self.import_stats = entry.options.get(ENABLE_STATS, False)

    async def _async_setup(self) -> None:
        try:
            homes = await self.api.homes()
            if self.home_id not in homes:
                raise ConfigEntryAuthFailed("Maison Intuis introuvable")
            self.home = homes[self.home_id]
            zone = await dt_util.async_get_time_zone(self.home.timezone)
            if zone is None:
                raise InvalidData("Unknown time zone")
            self.zone = zone
        except LoginError as exc:
            raise ConfigEntryAuthFailed("Connexion Intuis refusée") from exc
        except (ApiError, InvalidData) as exc:
            raise UpdateFailed("Découverte Intuis impossible") from exc

    async def _async_update_data(self) -> Snapshot:
        now = int(time.time())
        start = midnight(now, self.zone, days=2)
        previous = None
        overdue = {}
        failed = False
        if self.import_stats:
            try:
                previous = await statistics.history(self.hass, self.home)
                # Resume a longer interruption while bounding the API window.
                oldest = (now // HOUR - 7 * 24) * HOUR
                for room in self.home.rooms:
                    rows = previous[room.statistic_id(self.home.key)]
                    if not rows:
                        continue
                    resume = max(rows) + HOUR
                    if resume < oldest:
                        overdue[room.key] = resume
                    else:
                        start = min(start, resume)
            except Exception:
                failed = True
                _LOGGER.error("Lecture des statistiques Intuis impossible")
        try:
            rooms = await self.api.measure(self.home, start, now)
        except LoginError as exc:
            raise ConfigEntryAuthFailed("Connexion Intuis refusée") from exc
        except (ApiError, InvalidData) as exc:
            raise UpdateFailed("Lecture des mesures Intuis impossible") from exc
        synced = {}
        if previous is not None:
            try:
                normal = {k: v for k, v in rooms.items() if k not in overdue}
                synced = await statistics.sync(
                    self.hass, self.home, previous, normal, start, now
                )
                if overdue:
                    # At most one extra page per refresh. Advance from the
                    # oldest known cursor without suppressing live readings.
                    cursor = min(overdue.values())
                    group = {k for k, t in overdue.items() if t == cursor}
                    page = await self.api.measure(
                        self.home, cursor, cursor + 7 * 24 * HOUR
                    )
                    synced = await statistics.sync(
                        self.hass,
                        self.home,
                        previous,
                        {k: v for k, v in page.items() if k in group},
                        cursor,
                        now,
                    )
                    for room in self.home.rooms:
                        if (
                            room.key in group
                            and synced.get(room.statistic_id(self.home.key), 0) < cursor
                        ):
                            failed = True
            except LoginError as exc:
                raise ConfigEntryAuthFailed("Connexion Intuis refusée") from exc
            except Exception:
                # The energy sensors still work if the local database is down.
                failed = True
                _LOGGER.error("Import horaire Intuis incomplet")
        return Snapshot(
            now, midnight(now, self.zone), rooms, synced, failed, set(overdue)
        )
