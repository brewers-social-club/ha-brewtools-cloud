"""Serve the bundled dashboard card without changing Lovelace configuration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_when_setup
from homeassistant.util.hass_dict import HassKey

CARD_VERSION = "0.2.0"
FRONTEND_PATH = Path(__file__).parent / "frontend"
FRONTEND_URL = "/brewtools_cloud"
CARD_PATH = FRONTEND_PATH / "brewtools-panel-card.js"
CARD_URL = f"{FRONTEND_URL}/brewtools-panel-card.js"
CARD_MODULE_URL = f"{CARD_URL}?v={CARD_VERSION}"


@dataclass(slots=True)
class _FrontendRegistration:
    """Keep one static route and module per Home Assistant process."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    path_registered: bool = False
    module_registered: bool = False
    waiting_for_frontend: bool = False


DATA_FRONTEND: HassKey[_FrontendRegistration] = HassKey("brewtools_cloud_frontend")


async def _async_register(
    hass: HomeAssistant, registration: _FrontendRegistration
) -> None:
    """Serialize concurrent setup and preserve completed registration stages."""
    async with registration.lock:
        if not registration.path_registered:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(FRONTEND_URL, str(FRONTEND_PATH), True)]
            )
            registration.path_registered = True

        if not registration.module_registered:
            frontend.add_extra_js_url(hass, CARD_MODULE_URL)
            registration.module_registered = True


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Load the card when the optional Home Assistant frontend is available.

    The integration also works without the frontend. The public static route
    contains only the card source and assets, never account credentials or device data.
    Device state and commands use the authenticated Home Assistant connection.
    """
    registration = hass.data.setdefault(DATA_FRONTEND, _FrontendRegistration())
    if frontend.DOMAIN in hass.config.components:
        await _async_register(hass, registration)
        return

    if registration.waiting_for_frontend:
        return
    registration.waiting_for_frontend = True

    async def frontend_ready(ready_hass: HomeAssistant, _: str) -> None:
        registration.waiting_for_frontend = False
        await _async_register(ready_hass, registration)

    async_when_setup(hass, frontend.DOMAIN, frontend_ready)
