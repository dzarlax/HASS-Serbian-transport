"""Serbian Transport sensor platform."""
from __future__ import annotations

import logging
import math
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_STATION_COUNT,
    ATTR_STATIONS,
    CONF_SEARCH_RADIUS,
    DEFAULT_SEARCH_RADIUS,
    DOMAIN,
)
from .coordinator import TransportStationsCoordinator

_LOGGER = logging.getLogger(__name__)

DEVICE_INFO = DeviceInfo(
    identifiers={(DOMAIN, "transport_stations")},
    name="Serbian Transport",
    manufacturer="Serbian Transport Integration",
    model="Transport Monitor",
)


def minutes_left(seconds_left: int) -> int:
    """Round seconds up to whole minutes, like the Lovelace card does."""
    return max(0, math.ceil(seconds_left / 60))


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict[str, Any],
    add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    """Set up sensors from configuration.yaml (legacy)."""
    _LOGGER.warning(
        "Configuration via configuration.yaml is deprecated. Please use the UI configuration."
    )
    lat = config.get("lat", hass.config.latitude)
    lon = config.get("lon", hass.config.longitude)
    rad = config.get(CONF_SEARCH_RADIUS, DEFAULT_SEARCH_RADIUS)
    if lat is None or lon is None:
        _LOGGER.error("Latitude and longitude must be configured")
        return

    coordinator = TransportStationsCoordinator(hass, lat, lon, rad)
    await coordinator.async_refresh()
    add_entities(
        [
            TransportStationsCountSensor(coordinator),
            TransportNextDepartureSensor(coordinator),
        ]
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors from a config entry."""
    coordinator: TransportStationsCoordinator = entry.runtime_data
    async_add_entities(
        [
            TransportStationsCountSensor(coordinator),
            TransportNextDepartureSensor(coordinator),
        ]
    )


class TransportStationsCountSensor(
    CoordinatorEntity[TransportStationsCoordinator], SensorEntity
):
    """Number of nearby stations; the full station list is in attributes."""

    _attr_has_entity_name = True
    _attr_name = "Stations Count"
    _attr_icon = "mdi:bus-stop"
    _attr_native_unit_of_measurement = "stations"
    _attr_unique_id = f"{DOMAIN}_stations_count"
    _attr_device_info = DEVICE_INFO
    # The station list is large and changes every update: the Lovelace card
    # reads it from the live state, the recorder does not need to store it.
    _unrecorded_attributes = frozenset({ATTR_STATIONS})

    @property
    def native_value(self) -> int:
        """Return the number of stations."""
        return self.coordinator.station_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the station list and search parameters."""
        if not self.coordinator.has_data:
            return {}
        return {
            ATTR_STATIONS: self.coordinator.data,
            ATTR_STATION_COUNT: self.coordinator.station_count,
            "city": self.coordinator.city,
            "search_radius": self.coordinator.rad,
            "coordinates": f"{self.coordinator.lat:.6f}, {self.coordinator.lon:.6f}",
        }


class TransportNextDepartureSensor(
    CoordinatorEntity[TransportStationsCoordinator], SensorEntity
):
    """Minutes until the next departure from any nearby station."""

    _attr_has_entity_name = True
    _attr_name = "Next Departure"
    _attr_icon = "mdi:bus-clock"
    _attr_native_unit_of_measurement = "min"
    _attr_unique_id = f"{DOMAIN}_next_departure"
    _attr_device_info = DEVICE_INFO
    _unrecorded_attributes = frozenset({"all_departures"})

    def _departures(self) -> list[dict[str, Any]]:
        departures = []
        for station in self.coordinator.data or []:
            for vehicle in station.get("vehicles") or []:
                seconds_left = vehicle.get("secondsLeft")
                if seconds_left is None:
                    continue
                departures.append(
                    {
                        "station": station.get("name", "Unknown"),
                        "line": vehicle.get("lineNumber", "Unknown"),
                        "destination": vehicle.get("lineName", "Unknown"),
                        "minutes": minutes_left(seconds_left),
                        "stations_between": vehicle.get("stationsBetween", 0),
                        "scheduled": bool(vehicle.get("scheduled", False)),
                    }
                )
        departures.sort(key=lambda d: d["minutes"])
        return departures

    @property
    def available(self) -> bool:
        """Unavailable when there are no stations to report on."""
        return super().available and self.coordinator.has_data

    @property
    def native_value(self) -> int | None:
        """Return minutes until the next departure."""
        departures = self._departures()
        return departures[0]["minutes"] if departures else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the nearest departures."""
        departures = self._departures()
        return {
            "all_departures": departures[:10],
            "departure_count": len(departures),
        }
