"""UI setup and reauthentication for Brewtools Cloud."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import (
    BrewtoolsClient,
    BrewtoolsError,
    InvalidCredentials,
    SessionExpired,
    UnsupportedDevice,
)
from .session import EmailUnverified, InactiveAccount
from .const import (
    CONF_DEVICE_ID, CONF_DEVICE_NAME, CONF_DEVICE_URL, CONF_ENABLE_CONTROL,
    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, MAX_SCAN_INTERVAL, MIN_SCAN_INTERVAL,
)
from .models import DeviceInfo


def _credential_schema(username: str = "") -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_USERNAME, default=username): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
        ),
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
    })


def _error_key(error: BrewtoolsError) -> str:
    if isinstance(error, EmailUnverified):
        return "email_unverified"
    if isinstance(error, InactiveAccount):
        return "inactive_account"
    if isinstance(error, (InvalidCredentials, SessionExpired)):
        return "invalid_auth"
    if isinstance(error, UnsupportedDevice):
        return "unsupported_device"
    return "cannot_connect"


class BrewtoolsCloudConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure one account-owned Pro system per entry."""

    VERSION = 1

    def __init__(self) -> None:
        self._credentials: dict[str, str] = {}
        self._devices: list[DeviceInfo] = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> BrewtoolsOptionsFlow:
        return BrewtoolsOptionsFlow()

    async def _discover(self, credentials: dict[str, str]) -> list[DeviceInfo]:
        client = BrewtoolsClient(credentials[CONF_USERNAME], credentials[CONF_PASSWORD])
        try:
            await client.async_login()
            return await client.async_discover()
        finally:
            await client.async_close()

    async def _validate_device(self, device: DeviceInfo) -> DeviceInfo:
        client = BrewtoolsClient(
            self._credentials[CONF_USERNAME], self._credentials[CONF_PASSWORD]
        )
        try:
            await client.async_login()
            state = await client.async_read_state(device)
            return state.device
        finally:
            await client.async_close()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            credentials = {
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            try:
                self._devices = await self._discover(credentials)
            except BrewtoolsError as err:
                errors["base"] = _error_key(err)
            else:
                if not self._devices:
                    errors["base"] = "no_devices"
                else:
                    self._credentials = credentials
                    return await self.async_step_device()
        return self.async_show_form(
            step_id="user",
            data_schema=_credential_schema((user_input or {}).get(CONF_USERNAME, "")),
            errors=errors,
        )

    async def async_step_device(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            device = next((d for d in self._devices if d.system_id == user_input[CONF_DEVICE_ID]), None)
            if device is None:
                errors["base"] = "no_devices"
            else:
                await self.async_set_unique_id(device.system_id)
                self._abort_if_unique_id_configured()
                try:
                    device = await self._validate_device(device)
                except BrewtoolsError as err:
                    errors["base"] = _error_key(err)
                else:
                    return self.async_create_entry(
                        title=device.name,
                        data={
                            **self._credentials,
                            CONF_DEVICE_ID: device.system_id,
                            CONF_DEVICE_NAME: device.name,
                            CONF_DEVICE_URL: device.url,
                        },
                        options={CONF_ENABLE_CONTROL: True, CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL},
                    )
        schema = vol.Schema({
            vol.Required(CONF_DEVICE_ID, default=self._devices[0].system_id): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[selector.SelectOptionDict(value=d.system_id, label=d.name) for d in self._devices],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        })
        return self.async_show_form(step_id="device", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            self._credentials = {
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            try:
                devices = await self._discover(self._credentials)
                device = next((d for d in devices if d.system_id == str(entry.data[CONF_DEVICE_ID])), None)
                if device is None:
                    errors["base"] = "wrong_device"
                else:
                    device = await self._validate_device(device)
                    await self.async_set_unique_id(device.system_id)
                    self._abort_if_unique_id_mismatch()
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            **self._credentials,
                            CONF_DEVICE_NAME: device.name,
                            CONF_DEVICE_URL: device.url,
                        },
                    )
            except BrewtoolsError as err:
                errors["base"] = _error_key(err)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_credential_schema(entry.data[CONF_USERNAME]),
            errors=errors,
        )


class BrewtoolsOptionsFlow(OptionsFlowWithReload):
    """Change polling and control exposure without storing another password."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_ENABLE_CONTROL, default=options.get(CONF_ENABLE_CONTROL, True)): bool,
                vol.Required(CONF_SCAN_INTERVAL, default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)):
                    vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
            }),
        )
