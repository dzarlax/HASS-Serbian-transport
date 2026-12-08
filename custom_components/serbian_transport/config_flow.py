"""Config flow for Serbian Transport integration."""
from __future__ import annotations

import logging
import voluptuous as vol
from typing import Any

# Import these at module level
from homeassistant.config_entries import ConfigFlow, ConfigEntry, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
import homeassistant.helpers.config_validation as cv

from .const import (
    DOMAIN,
    CONF_SEARCH_RADIUS,
    DEFAULT_SEARCH_RADIUS,
    MAX_SEARCH_RADIUS,
    MIN_SEARCH_RADIUS,
)

RADIUS_VALIDATOR = vol.All(
    vol.Coerce(int), vol.Range(min=MIN_SEARCH_RADIUS, max=MAX_SEARCH_RADIUS)
)

_LOGGER = logging.getLogger(__name__)

class SerbianTransportConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Serbian Transport."""

    VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors = {}

        # Проверка на дубликаты
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if user_input is not None:
            search_rad = user_input.get(CONF_SEARCH_RADIUS, DEFAULT_SEARCH_RADIUS)
            
            try:
                latitude = user_input.get(CONF_LATITUDE, self.hass.config.latitude)
                longitude = user_input.get(CONF_LONGITUDE, self.hass.config.longitude)
            except AttributeError:
                errors["base"] = "invalid_coordinates"
                latitude = None
                longitude = None

            if latitude is not None and longitude is not None:
                return self.async_create_entry(
                    title="Serbian Transport",
                    data={
                        CONF_LATITUDE: latitude,
                        CONF_LONGITUDE: longitude,
                        CONF_SEARCH_RADIUS: search_rad,
                    }
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_LATITUDE,
                        default=self.hass.config.latitude if self.hass.config.latitude else 0.0
                    ): cv.latitude,
                    vol.Required(
                        CONF_LONGITUDE,
                        default=self.hass.config.longitude if self.hass.config.longitude else 0.0
                    ): cv.longitude,
                    vol.Required(
                        CONF_SEARCH_RADIUS,
                        default=DEFAULT_SEARCH_RADIUS
                    ): RADIUS_VALIDATOR,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> SerbianTransportOptionsFlow:
        """Get the options flow for this handler."""
        return SerbianTransportOptionsFlow()


class SerbianTransportOptionsFlow(OptionsFlow):
    """Handle options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SEARCH_RADIUS,
                        default=self.config_entry.options.get(
                            CONF_SEARCH_RADIUS,
                            self.config_entry.data.get(CONF_SEARCH_RADIUS, DEFAULT_SEARCH_RADIUS),
                        ),
                    ): RADIUS_VALIDATOR,
                }
            )
        )