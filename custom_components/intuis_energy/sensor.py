"""Per-room energy and freshness sensors."""

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import IntuisEntry
from .const import DOMAIN, HOUR
from .coordinator import EnergyCoordinator
from .model import Room, Series


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntuisEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    async_add_entities(
        [
            entity(hub, room)
            for room in hub.home.rooms
            for entity in (DailyEnergy, LatestMeasurement)
        ]
    )


class RoomSensor(CoordinatorEntity[EnergyCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, hub: EnergyCoordinator, room: Room) -> None:
        super().__init__(hub)
        self.room = room
        uid = room.uid(hub.home.key)
        self._attr_unique_id = f"{uid}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            manufacturer="Intuis",
            model="Intuis Connect",
            name=f"Intuis {room.name}",
        )

    @property
    def series(self) -> Series:
        return self.coordinator.data.rooms.get(self.room.key, {})

    @property
    def available(self) -> bool:
        return super().available and bool(self.series)


class DailyEnergy(RoomSensor):
    _attr_translation_key = "daily"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 3

    @property
    def today(self) -> Series:
        start = self.coordinator.data.start_today
        return {t: v for t, v in self.series.items() if t >= start}

    @property
    def last_reset(self) -> datetime:
        return datetime.fromtimestamp(self.coordinator.data.start_today, UTC)

    @property
    def native_value(self) -> float | None:
        data = self.today
        return sum(m.wh for m in data.values()) / 1000 if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        series = self.today
        d = self.coordinator.data
        return {
            "heures_pleines_kwh": sum((r.peak or 0) for r in series.values()) / 1000
            if series
            else None,
            "heures_creuses_kwh": sum((r.off_peak or 0) for r in series.values()) / 1000
            if series
            else None,
            "creneaux_recus": len(series),
            "heures_closes_manquantes": sum(
                t not in series
                for t in range(d.start_today, d.timestamp // HOUR * HOUR, HOUR)
            ),
            "provisoire": True,
        }


class LatestMeasurement(RoomSensor):
    _attr_translation_key = "latest"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> datetime | None:
        return (
            datetime.fromtimestamp(max(self.series) + HOUR // 2, UTC)
            if self.series
            else None
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data
        attrs: dict[str, Any] = {
            "derniere_lecture": datetime.fromtimestamp(d.timestamp, UTC).isoformat()
        }
        if self.coordinator.import_stats:
            sid = self.room.statistic_id(self.coordinator.home.key)
            attrs["statistique_horaire"] = sid
            attrs["import_en_erreur"] = d.import_error
            attrs["rattrapage_en_cours"] = self.room.key in d.catching_up
            last = d.synced.get(sid)
            attrs["dernier_debut_importe"] = (
                datetime.fromtimestamp(last, UTC).isoformat()
                if last is not None
                else None
            )
        return attrs
