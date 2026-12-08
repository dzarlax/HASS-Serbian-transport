"""Fixtures for Serbian Transport tests."""
from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture(autouse=True)
def skip_frontend(request):
    """Skip serving the Lovelace card unless a test is marked real_frontend."""
    if request.node.get_closest_marker("real_frontend"):
        yield
        return
    with patch(
        "custom_components.serbian_transport._async_register_frontend",
        return_value=None,
    ):
        yield
