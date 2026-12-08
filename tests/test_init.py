"""Tests for setup, options, unload and migration."""
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.serbian_transport.const import (
    CONF_SEARCH_RADIUS,
    DEFAULT_API_BASE_URL,
    DOMAIN,
)
from custom_components.serbian_transport.coordinator import determine_city

NOVI_SAD = {CONF_LATITUDE: 45.2551, CONF_LONGITUDE: 19.8452, CONF_SEARCH_RADIUS: 500}
STATIONS = [
    {
        "name": "Pozorišni trg",
        "id": "7",
        "vehicles": [
            {"lineNumber": "3", "lineName": "Detelinara", "secondsLeft": 90, "scheduled": True},
            {"lineNumber": "8", "lineName": "Novo naselje", "secondsLeft": 600},
        ],
    },
    {"name": "Uspenska", "id": "11680", "vehicles": []},
]


def mock_city(aioclient_mock: AiohttpClientMocker, city: str, **kwargs) -> None:
    aioclient_mock.get(f"{DEFAULT_API_BASE_URL}/api/stations/{city}/all", **kwargs)


def make_entry(hass: HomeAssistant, data=NOVI_SAD, version=2) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data=dict(data), version=version, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    return entry


def test_determine_city() -> None:
    assert determine_city(44.81, 20.46) == "bg"
    assert determine_city(45.25, 19.84) == "ns"
    assert determine_city(43.32, 21.90) == "nis"
    assert determine_city(44.01, 20.91) == "kg"


async def test_setup_uses_city_from_coordinates(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_city(aioclient_mock, "ns", json=STATIONS)
    entry = make_entry(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert str(aioclient_mock.mock_calls[0][1]).startswith(
        f"{DEFAULT_API_BASE_URL}/api/stations/ns/all"
    )

    count = hass.states.get("sensor.serbian_transport_stations_count")
    assert count.state == "2"
    assert count.attributes["city"] == "ns"
    assert len(count.attributes["stations"]) == 2

    nxt = hass.states.get("sensor.serbian_transport_next_departure")
    assert nxt.state == "2"  # 90 s rounds up, like the card
    assert nxt.attributes["all_departures"][0]["scheduled"] is True


async def test_setup_retries_when_api_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_city(aioclient_mock, "ns", status=503)
    entry = make_entry(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_options_change_reloads_with_new_radius(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_city(aioclient_mock, "ns", json=STATIONS)
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_SEARCH_RADIUS: 2500}
    )
    await hass.async_block_till_done()

    assert entry.options[CONF_SEARCH_RADIUS] == 2500
    assert entry.state is ConfigEntryState.LOADED
    last_url = aioclient_mock.mock_calls[-1][1]
    assert last_url.query["rad"] == "2500"
    state = hass.states.get("sensor.serbian_transport_stations_count")
    assert state.attributes["search_radius"] == 2500


async def test_unload(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_city(aioclient_mock, "ns", json=STATIONS)
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_migrate_v1(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_city(aioclient_mock, "ns", json=STATIONS)
    entry = make_entry(hass, version=1)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.version == 2
    assert entry.state is ConfigEntryState.LOADED


async def test_config_flow_creates_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    mock_city(aioclient_mock, "ns", json=STATIONS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input=NOVI_SAD)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert result["data"][CONF_SEARCH_RADIUS] == 500


@pytest.mark.real_frontend
async def test_card_registered_once_with_version(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    mock_city(aioclient_mock, "ns", json=STATIONS)
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Reload must not register the static route a second time.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    urls = [u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "transport-card.js" in u]
    assert len(urls) == 1
    assert urls[0].startswith("/local/community/serbian_transport/transport-card.js?v=")
    copied = hass.config.path("www", "community", "serbian_transport", "transport-card.js")
    assert await hass.async_add_executor_job(__import__("os").path.isfile, copied)
