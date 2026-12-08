"""Data coordinator for the Serbian Transport integration."""
from __future__ import annotations

import asyncio
import logging
import math
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CITY_CENTERS,
    DEFAULT_API_BASE_URL,
    DEFAULT_API_TIMEOUT,
    DEFAULT_UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def determine_city(lat: float, lon: float) -> str:
    """Return the code of the supported city nearest to the coordinates."""
    cos_lat = math.cos(math.radians(lat))

    def distance(center: tuple[float, float]) -> float:
        # Equirectangular approximation: plenty for picking the nearest city.
        return math.hypot(lat - center[0], (lon - center[1]) * cos_lat)

    return min(CITY_CENTERS, key=lambda code: distance(CITY_CENTERS[code]))


class TransportStationsCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Fetch nearby stations with live/scheduled arrivals."""

    def __init__(
        self,
        hass: HomeAssistant,
        lat: float,
        lon: float,
        rad: int,
        config_entry: ConfigEntry | None = None,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="serbian_transport",
            update_interval=timedelta(seconds=DEFAULT_UPDATE_INTERVAL),
        )
        self.lat = lat
        self.lon = lon
        self.rad = rad
        self.city = determine_city(lat, lon)
        self._session = async_get_clientsession(hass)
        _LOGGER.debug(
            "Using city %s for coordinates (%.6f, %.6f)", self.city, lat, lon
        )

    @property
    def station_count(self) -> int:
        """Return the number of stations in the current data."""
        return len(self.data) if self.data else 0

    @property
    def has_data(self) -> bool:
        """Return True if the coordinator has any stations."""
        return bool(self.data)

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch stations from the API."""
        url = f"{DEFAULT_API_BASE_URL}/api/stations/{self.city}/all"
        params = {"lat": self.lat, "lon": self.lon, "rad": self.rad}
        try:
            async with self._session.get(
                url,
                params=params,
                timeout=aiohttp.ClientTimeout(total=DEFAULT_API_TIMEOUT),
            ) as resp:
                if resp.status != 200:
                    raise UpdateFailed(f"API returned HTTP {resp.status} for {url}")
                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise UpdateFailed(f"Error fetching {url}: {err}") from err

        if not isinstance(data, list):
            raise UpdateFailed(f"Unexpected response from {url}")
        return data
