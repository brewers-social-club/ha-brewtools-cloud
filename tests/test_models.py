"""Deterministic state-safety tests without a live account or device."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "brewtools_cloud"
    / "models.py"
)
SPEC = importlib.util.spec_from_file_location("brewtools_models_review", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
models = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = models
SPEC.loader.exec_module(models)

NOW = datetime(2026, 12, 4, 14, 0, 0, tzinfo=timezone.utc)


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz is not None else NOW.replace(tzinfo=None)


class DeviceStateTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(models, "datetime", FrozenDatetime)
        clock.start()
        self.addCleanup(clock.stop)
        self.state = models.DeviceState(
            device=models.DeviceInfo("42", "Test B150", "https://brewtools.cloud/systems/42"),
            values={
                "isDeviceOffline": False,
                "isRemoteControlActivated": True,
                "currentWindow": 2,
                "temperatureUnit": 0,
            },
            last_seen=NOW,
            snapshot="signed-snapshot-private-test-marker",
            csrf_token="csrf-private-test-marker",
            update_url="https://brewtools.cloud/livewire/update",
        )

    def changed(self, **values):
        return replace(self.state, values={**self.state.values, **values})

    def test_device_timestamp_controls_freshness_at_boundaries(self):
        for age, expected in (
            (0, True),
            (180, True),
            (181, False),
            (3600, False),
            (-30, True),
            (-31, False),
        ):
            with self.subTest(age=age):
                state = replace(self.state, last_seen=NOW - timedelta(seconds=age))
                self.assertIs(state.online, expected)
                self.assertIs(state.can_control, expected)

    def test_missing_and_timezone_naive_timestamps_are_unavailable(self):
        for stamp in (None, NOW.replace(tzinfo=None)):
            with self.subTest(stamp=stamp):
                state = replace(self.state, last_seen=stamp)
                self.assertFalse(state.online)
                self.assertFalse(state.can_control)

    def test_equivalent_non_utc_timestamp_is_accepted(self):
        stamp = NOW.astimezone(timezone(timedelta(hours=1)))
        self.assertTrue(replace(self.state, last_seen=stamp).online)

    def test_offline_flag_must_explicitly_indicate_online(self):
        for value in (True, 1, None, "false", "true", "0", 0.0, {}, []):
            with self.subTest(value=value):
                self.assertFalse(self.changed(isDeviceOffline=value).online)
                self.assertFalse(self.changed(isDeviceOffline=value).can_control)
        self.assertTrue(self.changed(isDeviceOffline=False).online)
        self.assertTrue(self.changed(isDeviceOffline=0).online)

    def test_remote_control_requires_explicit_boolean_or_one(self):
        for value in (False, 0, None, "true", "false", "1", 1.0, {}, []):
            with self.subTest(value=value):
                state = self.changed(isRemoteControlActivated=value)
                self.assertFalse(state.remote_enabled)
                self.assertFalse(state.can_control)
        self.assertTrue(self.changed(isRemoteControlActivated=True).can_control)
        self.assertTrue(self.changed(isRemoteControlActivated=1).can_control)

    def test_brewing_manual_window_is_distinct_from_heater_mode(self):
        for window in (None, False, True, 0, 1, 3, "2"):
            with self.subTest(window=window):
                state = self.changed(currentWindow=window, heaterControlMode=2)
                self.assertFalse(state.manual_mode)
                self.assertFalse(state.can_control)
        self.assertTrue(self.changed(currentWindow=2, heaterControlMode=0).can_control)

    def test_false_is_not_the_celsius_enum_zero(self):
        self.assertEqual(self.changed(temperatureUnit=0).temperature_unit, "°C")
        for value in (False, True, None, 1, "0", "C", "Celsius"):
            with self.subTest(value=value):
                self.assertIsNone(self.changed(temperatureUnit=value).temperature_unit)

    def test_missing_protocol_fields_do_not_enable_control(self):
        state = replace(self.state, values={})
        self.assertFalse(state.online)
        self.assertFalse(state.remote_enabled)
        self.assertFalse(state.manual_mode)
        self.assertFalse(state.can_control)

    def test_state_repr_does_not_expose_transport_material(self):
        output = repr(self.state)
        self.assertNotIn("signed-snapshot-private-test-marker", output)
        self.assertNotIn("csrf-private-test-marker", output)
        self.assertNotIn("livewire/update", output)


if __name__ == "__main__":
    unittest.main()
