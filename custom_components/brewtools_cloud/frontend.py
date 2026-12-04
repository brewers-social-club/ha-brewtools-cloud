"""Serve the bundled card and register it in the Lovelace resource collection."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from pathlib import Path
from urllib.parse import urlsplit

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import (
    DOMAIN as LOVELACE_DOMAIN,
    LOVELACE_DATA,
    MODE_STORAGE,
)
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_when_setup
from homeassistant.util.hass_dict import HassKey

CARD_VERSION = "0.2.3"
FRONTEND_PATH = Path(__file__).parent / "frontend"
FRONTEND_URL = "/brewtools_cloud"
CARD_PATH = FRONTEND_PATH / "brewtools-panel-card.js"
CARD_URL = f"{FRONTEND_URL}/brewtools-panel-card.js"
CARD_MODULE_URL = f"{CARD_URL}?v={CARD_VERSION}"
_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class _FrontendRegistration:
    """Serialize resource updates and keep one static route per HA process."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    path_registered: bool = False
    waiting_for: set[str] = field(default_factory=set)
    yaml_warning_logged: bool = False


DATA_FRONTEND: HassKey[_FrontendRegistration] = HassKey("brewtools_cloud_frontend")


def _is_card_url(url: object) -> bool:
    """Recognize only this integration's local entry point, regardless of version."""
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return (
        not parts.scheme
        and not parts.netloc
        and not parts.fragment
        and parts.path == CARD_URL
    )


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

        lovelace = hass.data[LOVELACE_DATA]
        resources = lovelace.resources
        # The public info method loads the storage collection before async_items().
        await resources.async_get_info()
        items = resources.async_items()

        if lovelace.resource_mode != MODE_STORAGE:
            if not registration.yaml_warning_logged and not any(
                item.get("url") == CARD_MODULE_URL and item.get("type") == "module"
                for item in items
            ):
                _LOGGER.warning(
                    "Brewtools Cloud cannot register its card automatically because "
                    "Lovelace resources use YAML mode. Add or update the following "
                    "entry under lovelace.resources in configuration.yaml: "
                    "url: %s, type: module",
                    CARD_MODULE_URL,
                )
                registration.yaml_warning_logged = True
            return

        assert isinstance(resources, ResourceStorageCollection)
        owned = [item for item in items if _is_card_url(item.get("url"))]
        if not owned:
            await resources.async_create_item(
                {"url": CARD_MODULE_URL, "res_type": "module"}
            )
            return

        # Keep the existing resource ID, preferably the already current module.
        # Only duplicate entries for our exact local entry point are removed.
        keep = next(
            (
                item
                for item in owned
                if item.get("url") == CARD_MODULE_URL and item.get("type") == "module"
            ),
            owned[0],
        )
        if keep.get("url") != CARD_MODULE_URL or keep.get("type") != "module":
            await resources.async_update_item(
                keep["id"], {"url": CARD_MODULE_URL, "res_type": "module"}
            )
        for item in owned:
            if item["id"] != keep["id"]:
                await resources.async_delete_item(item["id"])


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Load the card after the optional frontend and Lovelace are available.

    The integration also works without the frontend. The public static route
    contains only the card source and assets, never account credentials or device data.
    Device state and commands use the authenticated Home Assistant connection.
    The card participates in Lovelace's resource loading and custom-card lifecycle,
    rather than loading as an extra global script. YAML resources remain user managed.
    """
    registration = hass.data.setdefault(DATA_FRONTEND, _FrontendRegistration())
    missing = {frontend.DOMAIN, LOVELACE_DOMAIN} - hass.config.components
    if missing:

        async def component_ready(ready_hass: HomeAssistant, component: str) -> None:
            registration.waiting_for.discard(component)
            await async_setup_frontend(ready_hass)

        for component in missing - registration.waiting_for:
            registration.waiting_for.add(component)
            async_when_setup(hass, component, component_ready)
        return

    await _async_register(hass, registration)
