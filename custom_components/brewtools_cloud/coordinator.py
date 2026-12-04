"""One shared polling loop and serialized commands for a Brewtools system."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    BrewtoolsClient,
    BrewtoolsError,
    CommandRejected,
    CommandUncertain,
    InvalidCredentials,
    RateLimited,
    SessionExpired,
)
from .const import CONF_ENABLE_CONTROL, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .models import DeviceInfo, DeviceState
from .session import EmailUnverified, InactiveAccount

_LOGGER = logging.getLogger(__name__)


class BrewtoolsCoordinator(DataUpdateCoordinator[DeviceState]):
    """Poll actual telemetry; never restore or optimistically update outputs."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: BrewtoolsClient,
        device: DeviceInfo,
    ) -> None:
        self.entry = entry
        self.client = client
        self.device = device
        self._api_lock = asyncio.Lock()
        self._poll_seconds = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            name=f"Brewtools Cloud {device.name}",
            config_entry=entry,
            update_interval=timedelta(seconds=self._poll_seconds),
        )

    @property
    def control_enabled(self) -> bool:
        return self.entry.options.get(CONF_ENABLE_CONTROL, True) is True

    async def _async_update_data(self) -> DeviceState:
        try:
            async with self._api_lock:
                state = await self.client.async_read_state(self.device)
        except (InvalidCredentials, SessionExpired, EmailUnverified, InactiveAccount) as err:
            raise ConfigEntryAuthFailed("Reconnect the Brewtools Cloud account.") from err
        except RateLimited as err:
            if err.retry_after is not None:
                self.update_interval = timedelta(
                    seconds=max(self._poll_seconds, min(err.retry_after, 3600))
                )
            raise UpdateFailed("Brewtools Cloud is limiting requests. Waiting before retrying.") from err
        except BrewtoolsError as err:
            raise UpdateFailed("Unable to read the Brewtools Cloud system.") from err
        self.update_interval = timedelta(seconds=self._poll_seconds)
        return state

    async def async_set_value(self, command: str, value: Any) -> None:
        """Send once, publish only a verified device state, expose failures."""
        if not self.control_enabled or not self.data or not self.data.can_control:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="control_unavailable",
            )
        try:
            async with self._api_lock:
                state = await self.client.async_command(self.device, command, value)
        except (InvalidCredentials, SessionExpired, EmailUnverified, InactiveAccount) as err:
            self.entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="authentication_expired",
            ) from err
        except CommandRejected as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_rejected",
            ) from err
        except CommandUncertain as err:
            self.hass.async_create_task(self.async_request_refresh())
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_uncertain",
            ) from err
        except BrewtoolsError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
            ) from err
        self.async_set_updated_data(state)
