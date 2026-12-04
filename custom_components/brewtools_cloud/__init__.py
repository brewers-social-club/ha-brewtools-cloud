"""Brewtools Cloud integration for the observed Pro Series dashboard."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .api import BrewtoolsClient
from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, CONF_DEVICE_URL, DOMAIN, PLATFORMS
from .coordinator import BrewtoolsCoordinator
from .frontend import async_setup_frontend
from .models import DeviceInfo

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type BrewtoolsConfigEntry = ConfigEntry[BrewtoolsCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Make the bundled card available without creating or replacing dashboards."""
    await async_setup_frontend(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BrewtoolsConfigEntry) -> bool:
    """Read the selected system before making entities available."""
    client = BrewtoolsClient(entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])
    device = DeviceInfo(
        system_id=str(entry.data[CONF_DEVICE_ID]),
        name=entry.data[CONF_DEVICE_NAME],
        url=entry.data[CONF_DEVICE_URL],
    )
    coordinator = BrewtoolsCoordinator(hass, entry, client, device)
    entry.runtime_data = coordinator
    try:
        await coordinator.async_config_entry_first_refresh()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await coordinator.async_shutdown()
        await client.async_close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BrewtoolsConfigEntry) -> bool:
    """Release listeners, polling and the private account session."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
        await entry.runtime_data.client.async_close()
    return unloaded
