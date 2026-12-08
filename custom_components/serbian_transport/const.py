"""Constants for the Serbian Transport integration."""
from typing import Final

DOMAIN: Final = "serbian_transport"
PLATFORMS: Final[list[str]] = ["sensor"]

# API configuration
DEFAULT_API_BASE_URL: Final = "https://transport-api.dzarlax.dev"
DEFAULT_API_TIMEOUT: Final = 10  # seconds
DEFAULT_UPDATE_INTERVAL: Final = 30  # seconds

# Cities served by the API, with approximate centre coordinates.
# The configured location is matched to the nearest one.
CITY_CENTERS: Final[dict[str, tuple[float, float]]] = {
    "bg": (44.8176, 20.4633),  # Belgrade
    "ns": (45.2551, 19.8452),  # Novi Sad
    "nis": (43.3209, 21.8958),  # Niš
    "kg": (44.0128, 20.9114),  # Kragujevac
}

# Configuration keys
CONF_SEARCH_RADIUS: Final = "search_rad"
DEFAULT_SEARCH_RADIUS: Final = 1000  # meters
MIN_SEARCH_RADIUS: Final = 100
MAX_SEARCH_RADIUS: Final = 20000  # the API caps the radius at 20 km

# Sensor attributes
ATTR_STATIONS: Final = "stations"
ATTR_STATION_COUNT: Final = "station_count"
