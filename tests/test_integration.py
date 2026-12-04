"""Exercise setup, real HA registries, config flow and lifecycle without a cloud account."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brewtools_cloud.api import BrewtoolsClient, CommandRejected, CommandUncertain, InvalidCredentials, RateLimited
from custom_components.brewtools_cloud.const import DOMAIN
from custom_components.brewtools_cloud.coordinator import BrewtoolsCoordinator
from custom_components.brewtools_cloud.diagnostics import async_get_config_entry_diagnostics
from custom_components.brewtools_cloud.models import DeviceInfo, DeviceState
from custom_components.brewtools_cloud.session import EmailUnverified, InactiveAccount

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")
DEVICE = DeviceInfo("42", "Brewtools B150pro", "https://brewtools.cloud/systems/42")
ENTRY_DATA = {
    CONF_USERNAME: "brewer@example.test", CONF_PASSWORD: "fake-account-password",
    "system_id": "42", "system_name": DEVICE.name, "system_url": DEVICE.url,
}


@pytest.fixture
def device_state():
    raw = json.loads((Path(__file__).parent / "fixtures/dashboard_snapshot.json").read_text())
    return DeviceState(
        device=DEVICE, values=raw["data"], last_seen=datetime.now(timezone.utc),
        snapshot="fake-sensitive-snapshot", csrf_token="fake-sensitive-csrf", update_url="https://brewtools.cloud/livewire/update",
    )


@pytest.fixture
def client(device_state):
    value = AsyncMock(spec=BrewtoolsClient)
    value.async_discover.return_value = [DEVICE]
    value.async_read_state.return_value = device_state
    value.async_command.return_value = device_state
    return value


@pytest.fixture
def entry(hass):
    result = MockConfigEntry(
        domain=DOMAIN, title=DEVICE.name, unique_id="42", data=ENTRY_DATA,
        options={"enable_control": True, "scan_interval": 20},
    )
    result.add_to_hass(hass)
    return result


async def test_real_platform_setup_registry_and_unload(hass, entry, client):
    with patch("custom_components.brewtools_cloud.BrewtoolsClient", return_value=client):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        assert len(entities) == 22
        assert len({entity.device_id for entity in entities}) == 1
        tank = next(e for e in entities if e.domain == "sensor" and e.unique_id == "42_tank_temperature")
        assert hass.states.get(tank.entity_id).state == "16.38"
        assert hass.states.get(tank.entity_id).attributes["unit_of_measurement"] == "°C"
        recipe = next(e for e in entities if e.unique_id == "42_recipe")
        assert recipe.disabled_by is not None
        assert all(e.unique_id.startswith("42_") for e in entities)
        client.async_command.assert_not_awaited()
        assert await hass.config_entries.async_unload(entry.entry_id)
        client.async_close.assert_awaited_once()


async def test_user_flow_validates_account_then_device(hass, client):
    with patch("custom_components.brewtools_cloud.config_flow.BrewtoolsClient", return_value=client), \
         patch("custom_components.brewtools_cloud.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        assert result["step_id"] == "user"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_USERNAME: ENTRY_DATA[CONF_USERNAME], CONF_PASSWORD: ENTRY_DATA[CONF_PASSWORD]})
        assert result["step_id"] == "device"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"system_id": "42"})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["result"].unique_id == "42"
        assert result["data"]["system_id"] == "42"
        assert result["options"]["enable_control"] is True
        await hass.async_block_till_done()
        assert client.async_close.await_count == 2
        client.async_command.assert_not_awaited()


async def test_user_flow_invalid_password_stays_in_form(hass, client):
    client.async_login.side_effect = InvalidCredentials("Fixed safe message")
    with patch("custom_components.brewtools_cloud.config_flow.BrewtoolsClient", return_value=client):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER}, data={CONF_USERNAME: "brewer@example.test", CONF_PASSWORD: "bad"})
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_auth"}
        client.async_close.assert_awaited_once()


async def test_duplicate_system_prevented(hass, entry, client):
    with patch("custom_components.brewtools_cloud.config_flow.BrewtoolsClient", return_value=client):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER}, data={CONF_USERNAME: "brewer@example.test", CONF_PASSWORD: "fake"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"system_id": "42"})
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "already_configured"


async def test_reauth_updates_existing_entry(hass, entry, client):
    with patch("custom_components.brewtools_cloud.config_flow.BrewtoolsClient", return_value=client), \
         patch.object(hass.config_entries, "async_reload", return_value=True) as reload_entry:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id}, data=entry.data)
        assert result["step_id"] == "reauth_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_USERNAME: "brewer@example.test", CONF_PASSWORD: "replacement-test-password"})
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "reauth_successful"
        assert entry.data[CONF_PASSWORD] == "replacement-test-password"
        assert len(hass.config_entries.async_entries(DOMAIN)) == 1
        await hass.async_block_till_done()
        reload_entry.assert_awaited_once_with(entry.entry_id)


async def test_options_reload_and_read_only(hass, entry):
    with patch.object(hass.config_entries, "async_reload", return_value=True) as reload_entry:
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["step_id"] == "init"
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"enable_control": False, "scan_interval": 30})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options["enable_control"] is False
        await hass.async_block_till_done()
        reload_entry.assert_awaited_once_with(entry.entry_id)


@pytest.mark.parametrize("error", [InvalidCredentials("safe"), EmailUnverified("safe"), InactiveAccount("safe")])
async def test_permanent_auth_errors_start_reauthentication(hass, entry, client, error):
    coordinator = BrewtoolsCoordinator(hass, entry, client, DEVICE)
    client.async_read_state.side_effect = error
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
    await coordinator.async_shutdown()


async def test_rate_limit_delays_polling_then_recovers(hass, entry, client, device_state):
    coordinator = BrewtoolsCoordinator(hass, entry, client, DEVICE)
    client.async_read_state.side_effect = [RateLimited(120), device_state]
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert coordinator.update_interval.total_seconds() == 120
    assert await coordinator._async_update_data() is device_state
    assert coordinator.update_interval.total_seconds() == 20
    await coordinator.async_shutdown()


async def test_coordinator_does_not_predict_or_repeat_failed_command(hass, entry, client, device_state):
    coordinator = BrewtoolsCoordinator(hass, entry, client, DEVICE)
    coordinator.async_set_updated_data(device_state)
    client.async_command.side_effect = CommandUncertain("Fixed safe message")
    with patch.object(coordinator, "async_request_refresh", new_callable=AsyncMock) as refresh:
        with pytest.raises(HomeAssistantError):
            await coordinator.async_set_value("pump_enabled", True)
        await hass.async_block_till_done()
        refresh.assert_awaited_once()
    assert coordinator.data is device_state
    client.async_command.assert_awaited_once_with(DEVICE, "pump_enabled", True)
    await coordinator.async_shutdown()


async def test_read_only_and_stale_state_do_not_send(hass, entry, client, device_state):
    coordinator = BrewtoolsCoordinator(hass, entry, client, DEVICE)
    coordinator.async_set_updated_data(replace(device_state, last_seen=datetime.now(timezone.utc) - timedelta(minutes=10)))
    with pytest.raises(ServiceValidationError):
        await coordinator.async_set_value("heater_enabled", True)
    coordinator.async_set_updated_data(device_state)
    hass.config_entries.async_update_entry(entry, options={"enable_control": False})
    with pytest.raises(ServiceValidationError):
        await coordinator.async_set_value("heater_enabled", True)
    client.async_command.assert_not_awaited()
    await coordinator.async_shutdown()


async def test_diagnostics_exclude_credentials_transport_and_identifiers(hass, entry, client, device_state):
    coordinator = BrewtoolsCoordinator(hass, entry, client, DEVICE)
    coordinator.async_set_updated_data(device_state)
    entry.runtime_data = coordinator
    report = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    for private in (ENTRY_DATA[CONF_USERNAME], ENTRY_DATA[CONF_PASSWORD], device_state.snapshot, device_state.csrf_token, DEVICE.url, DEVICE.name):
        assert private not in report
    assert '"system_id"' not in report
    assert "V2.2.1" in report
    await coordinator.async_shutdown()
