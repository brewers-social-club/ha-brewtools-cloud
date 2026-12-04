"""Entity behavior with real HA entity classes and simulated cloud telemetry.

No account access, network request, or command to equipment is performed.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.brewtools_cloud import binary_sensor, number, select, sensor, switch
from custom_components.brewtools_cloud.binary_sensor import BINARY_SENSORS, BrewtoolsBinarySensor
from custom_components.brewtools_cloud.const import DOMAIN
from custom_components.brewtools_cloud.models import DeviceInfo, DeviceState
from custom_components.brewtools_cloud.number import NUMBERS, BrewtoolsNumber
from custom_components.brewtools_cloud.select import (
    ACTIVE_TEMPERATURE_SENSOR,
    HEATER_MODE,
    BrewtoolsActiveTemperatureSensor,
    BrewtoolsHeaterMode,
)
from custom_components.brewtools_cloud.sensor import SENSORS, BrewtoolsSensor
from custom_components.brewtools_cloud.switch import SWITCHES, BrewtoolsSwitch


@pytest.fixture
def coordinator():
    device = DeviceInfo("fixture-system", "B150 Pro local", "https://brewtools.cloud/systems/fixture-system")
    state = DeviceState(
        device=device,
        values={
            "isDeviceOffline": False,
            "isRemoteControlActivated": True,
            "currentWindow": 2,
            "currentState": "Manual control",
            "temperatureUnit": 0,
            "temperatureTank": "16.4",
            "temperaturePump": "15.8",
            "temperatureReturn": "15.9",
            "temperatureMash": 0,
            "temperatureSetpoint": "68.00",
            "targetTemperature": "68.00",
            "heaterPercentage": 29,
            "pumpPercentage": 0,
            "heaterState": False,
            "pumpState": 0,
            "heaterControlMode": 0,
            "activeTemperatureSource": "tank",
            "activeTemperatureSensor": 0,
            "deviceSnapshot": {"activeTemperatureSensor": 0},
            "timerIsRunning": False,
            "firmwarePackageVersion": "V2.2.1",
            "recipeName": None,
        },
        last_seen=datetime.now(timezone.utc),
        snapshot="fixture-private-snapshot",
        csrf_token="fixture-private-csrf",
        update_url="https://brewtools.cloud/livewire/update",
    )
    return SimpleNamespace(
        data=state, device=device, control_enabled=True, last_update_success=True,
        async_set_value=AsyncMock(),
    )


def update(coordinator, **values):
    coordinator.data = replace(coordinator.data, values={**coordinator.data.values, **values})


def get_sensor(coordinator, key):
    return BrewtoolsSensor(coordinator, next(d for d in SENSORS if d.key == key))


def get_number(coordinator, key):
    return BrewtoolsNumber(coordinator, next(d for d in NUMBERS if d.key == key))


def get_switch(coordinator, key):
    return BrewtoolsSwitch(coordinator, next(d for d in SWITCHES if d.key == key))


def get_binary(coordinator, key):
    return BrewtoolsBinarySensor(coordinator, next(d for d in BINARY_SENSORS if d.key == key))


def test_temperature_strings_and_disconnected_mash_probe(coordinator):
    assert get_sensor(coordinator, "tank_temperature").native_value == 16.4
    assert get_sensor(coordinator, "pump_temperature").native_value == 15.8
    assert get_sensor(coordinator, "return_temperature").native_value == 15.9
    assert get_sensor(coordinator, "target_temperature").native_value == 68.0
    assert get_sensor(coordinator, "mash_temperature").native_value is None
    update(coordinator, temperatureMash="0.0", temperatureTank="0.0")
    assert get_sensor(coordinator, "mash_temperature").native_value is None
    assert get_sensor(coordinator, "tank_temperature").native_value == 0
    update(coordinator, temperatureMash="64.7")
    assert get_sensor(coordinator, "mash_temperature").native_value == 64.7


@pytest.mark.parametrize("value", [None, "", "nan", "inf", "-inf", True, False, {}, []])
def test_invalid_readings_are_unknown_not_zero(coordinator, value):
    update(coordinator, temperatureTank=value, heaterPercentage=value)
    assert get_sensor(coordinator, "tank_temperature").native_value is None
    assert get_sensor(coordinator, "heater_percentage").native_value is None


def test_unknown_temperature_unit_does_not_get_a_celsius_value(coordinator):
    update(coordinator, temperatureUnit=1)
    temperature = get_sensor(coordinator, "tank_temperature")
    target = get_number(coordinator, "target_temperature")
    assert not temperature.available
    assert temperature.native_value is None
    assert not target.available
    assert target.native_value is None
    assert get_sensor(coordinator, "pump_percentage").available
    with pytest.raises(ServiceValidationError):
        asyncio.run(target.async_set_native_value(65.0))
    coordinator.async_set_value.assert_not_awaited()


def test_offline_keeps_connection_and_last_seen_diagnostics(coordinator):
    update(coordinator, isDeviceOffline=True)
    online = get_binary(coordinator, "online")
    assert online.available
    assert online.is_on is False
    assert get_sensor(coordinator, "last_seen").available
    assert get_sensor(coordinator, "last_seen").native_value == coordinator.data.last_seen
    assert get_sensor(coordinator, "firmware").available
    assert not get_sensor(coordinator, "tank_temperature").available
    assert not get_switch(coordinator, "pump").available
    coordinator.last_update_success = False
    assert not online.available
    assert not get_sensor(coordinator, "last_seen").available


@pytest.mark.parametrize(
    "reason", ["remote_disabled", "offline", "stale", "future", "not_manual", "read_only", "cloud_failed", "no_data"]
)
def test_control_gates_rechecked_before_command(coordinator, reason):
    if reason == "remote_disabled":
        update(coordinator, isRemoteControlActivated=False)
    elif reason == "offline":
        update(coordinator, isDeviceOffline=True)
    elif reason == "stale":
        coordinator.data = replace(coordinator.data, last_seen=datetime.now(timezone.utc) - timedelta(minutes=10))
    elif reason == "future":
        coordinator.data = replace(coordinator.data, last_seen=datetime.now(timezone.utc) + timedelta(minutes=10))
    elif reason == "not_manual":
        update(coordinator, currentWindow=3)
    elif reason == "read_only":
        coordinator.control_enabled = False
    elif reason == "cloud_failed":
        coordinator.last_update_success = False
    else:
        coordinator.data = None
    controls = [
        *(get_number(coordinator, item.key) for item in NUMBERS),
        *(get_switch(coordinator, item.key) for item in SWITCHES),
        BrewtoolsHeaterMode(coordinator, HEATER_MODE),
        BrewtoolsActiveTemperatureSensor(coordinator, ACTIVE_TEMPERATURE_SENSOR),
    ]
    assert all(not entity.available for entity in controls)
    with pytest.raises(ServiceValidationError):
        asyncio.run(get_switch(coordinator, "pump").async_turn_on())
    coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize("mode,available", [(0, False), (1, False), (2, True), (True, False), (None, False)])
def test_heater_percentage_is_writable_only_in_manual_regulation(coordinator, mode, available):
    update(coordinator, heaterControlMode=mode)
    setting = get_number(coordinator, "heater_percentage")
    assert setting.available is available
    assert get_sensor(coordinator, "heater_percentage").available
    assert get_sensor(coordinator, "heater_percentage").native_value == 29
    if not available:
        with pytest.raises(ServiceValidationError):
            asyncio.run(setting.async_set_native_value(40))
        coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize(
    "key,value",
    [("pump_percentage", value) for value in (True, None, float("nan"), float("inf"), -1, 101, 42.5)]
    + [("target_temperature", value) for value in (9.9, 90.1, 68.05, float("nan"), True)],
)
def test_invalid_commands_never_reach_coordinator(coordinator, key, value):
    with pytest.raises(ServiceValidationError):
        asyncio.run(get_number(coordinator, key).async_set_native_value(value))
    coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize(
    "key,value,expected",
    [("pump_percentage", 0, 0), ("pump_percentage", 100, 100), ("heater_percentage", 29, 29),
     ("target_temperature", 10, 10.0), ("target_temperature", 90, 90.0), ("target_temperature", 68.1, 68.1)],
)
def test_allowed_numbers_preserve_units_and_integer_percentages(coordinator, key, value, expected):
    update(coordinator, heaterControlMode=2)
    asyncio.run(get_number(coordinator, key).async_set_native_value(value))
    coordinator.async_set_value.assert_awaited_once_with(key, expected)
    if key.endswith("percentage"):
        assert isinstance(coordinator.async_set_value.await_args.args[1], int)


def test_controls_never_predict_success(coordinator):
    pump = get_switch(coordinator, "pump")
    asyncio.run(pump.async_turn_on())
    coordinator.async_set_value.assert_awaited_once_with("pump_enabled", True)
    assert pump.is_on is False
    coordinator.async_set_value.reset_mock()
    setting = get_number(coordinator, "pump_percentage")
    asyncio.run(setting.async_set_native_value(60))
    assert setting.native_value == 0
    selector = BrewtoolsHeaterMode(coordinator, HEATER_MODE)
    asyncio.run(selector.async_select_option("manual"))
    assert selector.current_option == "auto"
    update(coordinator, pumpState=True, pumpPercentage=60, heaterControlMode=2)
    assert pump.is_on is True
    assert setting.native_value == 60
    assert selector.current_option == "manual"


@pytest.mark.parametrize("mode,expected", [(0, "auto"), (1, "mash"), (2, "manual"), (True, None), (3, None), ("2", None)])
def test_heater_modes_do_not_change_brewing_mode(coordinator, mode, expected):
    update(coordinator, heaterControlMode=mode)
    assert BrewtoolsHeaterMode(coordinator, HEATER_MODE).current_option == expected


def test_invalid_select_option_rejected_without_command(coordinator):
    with pytest.raises(ServiceValidationError):
        asyncio.run(BrewtoolsHeaterMode(coordinator, HEATER_MODE).async_select_option("recipe"))
    coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize("option", ["mash", "return", "auto", 0, None])
def test_invalid_regulation_source_rejected_without_command(coordinator, option):
    selector = BrewtoolsActiveTemperatureSensor(coordinator, ACTIVE_TEMPERATURE_SENSOR)
    with pytest.raises(ServiceValidationError):
        asyncio.run(selector.async_select_option(option))
    coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize("target,method_token", [("pump", 37), ("tank", 0)])
def test_regulation_selector_sends_source_without_predicting_success(coordinator, target, method_token):
    initial = "tank" if target == "pump" else "pump"
    initial_token = 0 if initial == "tank" else 37
    update(coordinator, activeTemperatureSource=initial, activeTemperatureSensor=initial_token,
           deviceSnapshot={"activeTemperatureSensor": initial_token})
    selector = BrewtoolsActiveTemperatureSensor(coordinator, ACTIVE_TEMPERATURE_SENSOR)
    assert selector.options == ["tank", "pump"]
    assert selector.available
    asyncio.run(selector.async_select_option(target))
    coordinator.async_set_value.assert_awaited_once_with("active_temperature_sensor", target)
    assert selector.current_option == initial
    update(coordinator, activeTemperatureSource=target, activeTemperatureSensor=method_token,
           deviceSnapshot={"activeTemperatureSensor": method_token})
    assert selector.current_option == target


@pytest.mark.parametrize("changes", [
    {"activeTemperatureSource": None},
    {"activeTemperatureSource": "mash"},
    {"activeTemperatureSensor": 37},
    {"activeTemperatureSensor": None},
    {"activeTemperatureSensor": False},
    {"activeTemperatureSensor": "0", "deviceSnapshot": {"activeTemperatureSensor": "0"}},
    {"activeTemperatureSensor": 0.0, "deviceSnapshot": {"activeTemperatureSensor": 0.0}},
    {"deviceSnapshot": None},
    {"deviceSnapshot": {}},
    {"deviceSnapshot": {"activeTemperatureSensor": False}},
])
def test_unconfirmed_regulation_source_is_unavailable(coordinator, changes):
    update(coordinator, **changes)
    selector = BrewtoolsActiveTemperatureSensor(coordinator, ACTIVE_TEMPERATURE_SENSOR)
    assert selector.current_option is None
    assert not selector.available
    with pytest.raises(ServiceValidationError):
        asyncio.run(selector.async_select_option("pump"))
    coordinator.async_set_value.assert_not_awaited()


@pytest.mark.parametrize("value,expected", [(False, False), (0, False), (True, True), (1, True), (None, None), (2, None), ("false", None)])
def test_activity_flags_are_strict_and_missing_is_unknown(coordinator, value, expected):
    update(coordinator, heaterState=value)
    assert get_binary(coordinator, "heater_active").is_on is expected
    assert get_switch(coordinator, "heater").is_on is expected


def test_identity_and_attributes_never_expose_transport_material(coordinator):
    entity = get_sensor(coordinator, "tank_temperature")
    assert entity.unique_id == "fixture-system_tank_temperature"
    assert entity.device_info["identifiers"] == {(DOMAIN, "fixture-system")}
    assert entity.device_info["model"] == "B150 Pro"
    assert entity.device_info["sw_version"] == "V2.2.1"
    assert entity.extra_state_attributes is None
    assert not entity.should_poll
    assert "snapshot" not in entity.device_info
    assert "csrf_token" not in entity.device_info


def test_all_platforms_register_without_commands(coordinator):
    entities = []
    entry = SimpleNamespace(runtime_data=coordinator)
    for platform in (sensor, binary_sensor, number, switch, select):
        asyncio.run(platform.async_setup_entry(None, entry, entities.extend))
    assert len(entities) == 23
    assert len([entity for entity in entities if entity.entity_description.key == "recipe"]) == 1
    assert get_sensor(coordinator, "recipe").entity_registry_enabled_default is False
    coordinator.async_set_value.assert_not_awaited()
