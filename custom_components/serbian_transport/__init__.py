"""The Serbian Transport integration."""
from __future__ import annotations

import json
import logging
import os
import shutil

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .const import CONF_SEARCH_RADIUS, DEFAULT_SEARCH_RADIUS, DOMAIN, PLATFORMS
from .coordinator import TransportStationsCoordinator

_LOGGER = logging.getLogger(__name__)

CARD_FILE = "transport-card.js"
CARD_URL = f"/local/community/{DOMAIN}/{CARD_FILE}"
_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"


def _install_frontend_files(hass: HomeAssistant) -> str:
    """Copy the card into www/community and return the integration version.

    Runs in the executor: it does blocking file I/O.
    """
    component_dir = os.path.dirname(__file__)
    target_dir = hass.config.path("www", "community", DOMAIN)
    os.makedirs(target_dir, exist_ok=True)

    local_www = os.path.join(component_dir, "www")
    for name in os.listdir(local_www):
        src = os.path.join(local_www, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(target_dir, name))

    with open(os.path.join(component_dir, "manifest.json"), encoding="utf-8") as f:
        return json.load(f).get("version", "0")


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the Lovelace card once per Home Assistant run."""
    if hass.data.get(_FRONTEND_REGISTERED):
        return
    # Set before awaiting so a concurrent setup cannot register the route twice.
    hass.data[_FRONTEND_REGISTERED] = True

    version = await hass.async_add_executor_job(_install_frontend_files, hass)
    file_path = hass.config.path("www", "community", DOMAIN, CARD_FILE)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url_path=CARD_URL, path=file_path, cache_headers=True)]
    )
    # Version in the URL so browsers pick up a new card after an update.
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Serbian Transport from a config entry."""
    # The options flow stores a new radius in options; fall back to setup data.
    rad = entry.options.get(
        CONF_SEARCH_RADIUS, entry.data.get(CONF_SEARCH_RADIUS, DEFAULT_SEARCH_RADIUS)
    )
    coordinator = TransportStationsCoordinator(
        hass,
        entry.data.get(CONF_LATITUDE, hass.config.latitude),
        entry.data.get(CONF_LONGITUDE, hass.config.longitude),
        rad,
        config_entry=entry,
    )
    # Raises ConfigEntryNotReady on failure, so Home Assistant retries setup.
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await _async_register_frontend(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry so a new search radius takes effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old config entries.

    Version 1 stored the same keys (latitude, longitude, search_rad), so the
    migration only bumps the version.
    """
    if entry.version > 2:
        # Downgraded from a newer release that we don't know how to read.
        return False
    if entry.version == 1:
        hass.config_entries.async_update_entry(entry, version=2)
        _LOGGER.info("Migrated Serbian Transport config entry to version 2")
    return True
