"""Read-only panel metadata from the observed DOM and bounded telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
import html
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.brewtools_cloud.api import _parse_state, timer_remaining_seconds
from custom_components.brewtools_cloud.binary_sensor import BINARY_SENSORS, BrewtoolsBinarySensor
from custom_components.brewtools_cloud.models import DeviceInfo, DeviceState
from custom_components.brewtools_cloud.sensor import SENSORS, BrewtoolsSensor

DEVICE = DeviceInfo("42", "Fixture B150 Pro", "https://brewtools.cloud/systems/42")


def _dashboard(cards: str, **changes):
    snapshot = json.loads((Path(__file__).parent / "fixtures/dashboard_snapshot.json").read_text())
    snapshot["data"].update(changes)
    raw = json.dumps(snapshot, ensure_ascii=False, indent=2)
    document = (
        '<html><meta name="csrf-token" content="fixture-csrf-token">'
        f'<div wire:snapshot="{html.escape(raw, quote=True)}">{cards}</div>'
        '<script data-update-uri="/livewire/update"></script></html>'
    )
    return document, raw


def _card(source: str, *, selected: bool = True) -> str:
    classes = "fcs-label fcs-pill" if selected else "fcs-label"
    return (
        f'<div wire:key="temp-card-{source}"><input type="hidden">'
        f'<span><span class="{classes}">{source} °C</span></span></div>'
    )


@pytest.mark.parametrize(
    "cards,expected",
    [
        (_card("tank") + _card("pump", selected=False), "tank"),
        (_card("tank", selected=False) + _card("pump"), "pump"),
        (_card("tank", selected=False) + _card("pump", selected=False), None),
        (_card("tank") + _card("pump"), None),
        (_card("mash") + _card("return"), None),
        ('<span class="fcs-label fcs-pill">Tank °C</span>', None),
        ('<div wire:key="temp-card-tank"><span class="fcs-pill">Unrelated pill</span></div>', None),
        ("", None),
    ],
)
def test_source_comes_only_from_the_unique_selected_temperature_label(cards, expected):
    document, raw = _dashboard(cards, activeTemperatureSensor=99)
    state = _parse_state(DEVICE, document)
    assert state.get("activeTemperatureSource") == expected
    assert state.snapshot == raw
    assert "activeTemperatureSource" not in json.loads(state.snapshot)["data"]


def test_numeric_enum_and_snapshot_source_cannot_override_the_dom():
    document, raw = _dashboard(_card("pump"), activeTemperatureSensor=0, activeTemperatureSource="tank")
    state = _parse_state(DEVICE, document)
    assert state.get("activeTemperatureSource") == "pump"
    assert state.snapshot == raw
    assert json.loads(raw)["data"]["activeTemperatureSource"] == "tank"
    document, _ = _dashboard("", activeTemperatureSensor=0, activeTemperatureSource="tank")
    assert _parse_state(DEVICE, document).get("activeTemperatureSource") is None


def test_missing_ui_sensor_field_is_not_filled_from_device_snapshot():
    raw_snapshot = json.loads((Path(__file__).parent / "fixtures/dashboard_snapshot.json").read_text())
    raw_snapshot["data"].pop("activeTemperatureSensor")
    raw = json.dumps(raw_snapshot)
    document = (
        '<html><meta name="csrf-token" content="fixture-csrf-token">'
        f'<div wire:snapshot="{html.escape(raw, quote=True)}">{_card("tank")}</div>'
        '<script data-update-uri="/livewire/update"></script></html>'
    )
    state = _parse_state(DEVICE, document)
    assert state.get("activeTemperatureSensor") is None
    assert state.get("deviceSnapshot")["activeTemperatureSensor"] == 0
    assert state.regulation_sensor_token is None
    assert state.regulation_source is None
    assert state.snapshot == raw


def test_closing_card_ends_the_source_scope():
    document, _ = _dashboard(
        _card("tank", selected=False)
        + '<span class="fcs-label fcs-pill">Unrelated selected label</span>'
    )
    assert _parse_state(DEVICE, document).get("activeTemperatureSource") is None


@pytest.mark.parametrize(
    "minutes,seconds,expected",
    [(0, 0, 0), (12, 34, 754), (1440, 59, 86459),
     (-1, 0, None), (1441, 0, None), (1, -1, None), (1, 60, None),
     (None, 0, None), (1, None, None), (True, 0, None), (1, False, None),
     ("1", 0, None), (1, "30", None), (1.0, 0, None), (1, 0.0, None)],
)
def test_timer_values_are_bounded_integers(minutes, seconds, expected):
    assert timer_remaining_seconds({"timerTimeMinutes": minutes, "timerTimeSeconds": seconds}) == expected


def _coordinator(**changes):
    values = {
        "isDeviceOffline": False,
        "isRemoteControlActivated": False,
        "currentWindow": 2,
        "currentState": "Manual control",
        "heaterControlMode": 2,
        "activeTemperatureSource": "tank",
        "activeTemperatureSensor": 0,
        "deviceSnapshot": {"activeTemperatureSensor": 0},
        "timerTimeMinutes": 12,
        "timerTimeSeconds": 34,
        "timerIsRunning": False,
        **changes,
    }
    state = DeviceState(
        device=DEVICE, values=values, last_seen=datetime.now(timezone.utc),
        snapshot="fixture-sensitive-snapshot", csrf_token="fixture-sensitive-csrf",
        update_url="https://brewtools.cloud/livewire/update",
    )
    return SimpleNamespace(
        data=state, device=DEVICE, control_enabled=False, last_update_success=True,
        async_set_value=AsyncMock(),
    )


def _operating_sensor(coordinator):
    return BrewtoolsSensor(coordinator, next(d for d in SENSORS if d.key == "operating_state"))


@pytest.mark.parametrize(
    "mode,expected", [(0, "auto"), (1, "mash"), (2, "manual"), (3, None),
                      (True, None), (False, None), ("1", None), (1.0, None), (None, None)],
)
def test_operating_mode_attributes_are_read_only_and_normalized(mode, expected):
    coordinator = _coordinator(heaterControlMode=mode)
    sensor = _operating_sensor(coordinator)
    assert sensor.available
    assert sensor.native_value == "Manual control"
    assert sensor.extra_state_attributes == {
        "heater_control_mode": expected,
        "active_temperature_source": "tank",
        "timer_remaining_seconds": 754,
        "current_window": 2,
    }
    coordinator.async_set_value.assert_not_awaited()


def test_timer_and_operating_sensor_share_the_same_read_only_value():
    coordinator = _coordinator()
    timer = BrewtoolsBinarySensor(coordinator, next(d for d in BINARY_SENSORS if d.key == "timer_running"))
    operating = _operating_sensor(coordinator)
    assert timer.is_on is False
    assert timer.extra_state_attributes == {"remaining_seconds": 754}
    assert operating.extra_state_attributes["timer_remaining_seconds"] == 754
    assert set(operating.extra_state_attributes) == {
        "heater_control_mode", "active_temperature_source", "timer_remaining_seconds",
        "current_window",
    }
    coordinator.async_set_value.assert_not_awaited()


def test_missing_or_unrecognized_metadata_stays_unknown():
    coordinator = _coordinator(activeTemperatureSource="mash", timerTimeMinutes=True)
    operating = _operating_sensor(coordinator)
    assert operating.extra_state_attributes["active_temperature_source"] is None
    assert operating.extra_state_attributes["timer_remaining_seconds"] is None
    timer = BrewtoolsBinarySensor(coordinator, next(d for d in BINARY_SENSORS if d.key == "timer_running"))
    assert timer.extra_state_attributes == {"remaining_seconds": None}
    coordinator.data = None
    assert operating.extra_state_attributes is None
    assert timer.extra_state_attributes is None


@pytest.mark.parametrize("ui,device,expected", [
    (0, 0, "tank"), (37, 37, "tank"), (37, 0, None), (0, 37, None),
    (False, 0, None), (0, False, None), (True, True, None),
    ("0", "0", None), (0.0, 0.0, None), (None, 0, None), (0, None, None),
])
def test_panel_source_requires_corroborated_strict_device_value(ui, device, expected):
    coordinator = _coordinator(activeTemperatureSensor=ui, deviceSnapshot={"activeTemperatureSensor": device})
    assert _operating_sensor(coordinator).extra_state_attributes["active_temperature_source"] == expected
    coordinator.async_set_value.assert_not_awaited()


def test_other_entities_do_not_gain_panel_attributes_or_new_entities():
    coordinator = _coordinator()
    assert len(SENSORS) == 11
    assert len(BINARY_SENSORS) == 5
    assert all(
        BrewtoolsSensor(coordinator, description).extra_state_attributes is None
        for description in SENSORS if description.key != "operating_state"
    )
    assert all(
        BrewtoolsBinarySensor(coordinator, description).extra_state_attributes is None
        for description in BINARY_SENSORS if description.key != "timer_running"
    )


@pytest.mark.parametrize("value,expected", [
    (0, 0), (100, 100), (-1, None), (101, None), (True, None),
    (False, None), (2.0, None), ("2", None), (None, None),
])
def test_current_window_is_a_bounded_integer(value, expected):
    coordinator = _coordinator(currentWindow=value)
    assert _operating_sensor(coordinator).extra_state_attributes["current_window"] == expected
