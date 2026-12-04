"""Parser and command contract tests with sanitized fixtures and mocked I/O."""

from __future__ import annotations

import asyncio
from collections import deque
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import html
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "custom_components" / "brewtools_cloud"
if "_brewtools_unit" not in sys.modules:
    package = types.ModuleType("_brewtools_unit")
    package.__path__ = [str(SOURCE)]
    sys.modules["_brewtools_unit"] = package

from _brewtools_unit import api
from _brewtools_unit.models import DeviceInfo

FIXTURES = Path(__file__).parent / "fixtures"
DEVICE = DeviceInfo("42", "Brewtools B150pro", "https://brewtools.cloud/systems/42-brewtools-b150pro")


def snapshot(**changes):
    result = json.loads((FIXTURES / "dashboard_snapshot.json").read_text())
    result["data"]["lastDataReceivedAt"][0] = (
        datetime.now(timezone.utc) - timedelta(seconds=2)
    ).isoformat()
    result["data"].update(changes)
    return result


def render(value, *, source=None):
    raw = json.dumps(value, indent=2, ensure_ascii=False)
    selected_card = (
        f'<div wire:key="temp-card-{source}"><span class="fcs-label fcs-pill">{source} °C</span></div>'
        if source is not None else ""
    )
    document = (
        '<html><meta content="fixture-csrf-token" name="csrf-token">'
        f'<div wire:snapshot="{html.escape(raw, quote=True)}">{selected_card}</div>'
        '<script data-update-uri="/livewire/update"></script></html>'
    )
    return document, raw


def updated(value, **changes):
    result = deepcopy(value)
    previous = datetime.fromisoformat(result["data"]["lastDataReceivedAt"][0])
    result["data"]["lastDataReceivedAt"][0] = (previous + timedelta(seconds=1)).isoformat()
    result["data"].update(changes)
    return result


def response(value, effects=None):
    return {"components": [{
        "snapshot": json.dumps(value),
        "effects": {"returns": [None]} if effects is None else effects,
    }]}


class FakeSession:
    def __init__(self, pages=(), command_response=None):
        self.authenticated = True
        self.pages = deque(pages)
        self.last_page = None
        self.command_response = command_response
        self.keepalive_response = None
        self.gets = []
        self.posts = []
        self.logins = 0
        self.login_error = None
        self.closed = False

    async def login(self, email, password):
        self.logins += 1
        if self.login_error is not None:
            raise self.login_error
        self.authenticated = True
        return ("Customer",)

    async def get_authenticated_page(self, url):
        self.gets.append(url)
        result = self.pages.popleft() if self.pages else self.last_page
        if isinstance(result, BaseException):
            raise result
        if result is None:
            raise AssertionError("No mocked page is available.")
        self.last_page = result
        return result

    async def post_verified(self, url, **kwargs):
        self.posts.append((url, deepcopy(kwargs)))
        result = self.command_response if kwargs.get("livewire") else self.keepalive_response
        if isinstance(result, deque):
            result = result.popleft()
        if isinstance(result, BaseException):
            raise result
        return result

    async def close(self):
        self.closed = True
        self.authenticated = False

    @property
    def commands(self):
        return [post for post in self.posts if post[1].get("livewire")]


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clients = []
        self.interval = patch.object(api, "CONFIRM_INTERVAL", 0.001)
        self.timeout = patch.object(api, "CONFIRM_TIMEOUT", 0.025)
        self.interval.start()
        self.timeout.start()

    async def asyncTearDown(self):
        self.interval.stop()
        self.timeout.stop()
        for client in self.clients:
            await client.async_close()

    def client(self, pages=(), command_response=None):
        client = api.BrewtoolsClient("fixture@example.invalid", "fixture-password")
        client._session = FakeSession(pages, command_response)
        self.clients.append(client)
        return client, client._session

    def test_sanitized_real_snapshot_parses_with_signature_unchanged(self):
        document = (FIXTURES / "dashboard.html").read_text()
        state = api._parse_state(DEVICE, document)
        self.assertEqual(state.get("heaterPercentage"), 29)
        self.assertEqual(state.get("cmdSendt"), [])
        self.assertEqual(state.get("temperatureSetpoint"), "68.00")
        self.assertEqual(state.temperature_unit, "°C")
        self.assertEqual(state.firmware, "V2.2.1")
        self.assertIsNotNone(state.last_seen.tzinfo)
        fresh_document, raw = render(snapshot())
        self.assertEqual(api._parse_state(DEVICE, fresh_document).snapshot, raw)
        self.assertNotIn("fixture-csrf-token", repr(state))
        self.assertNotIn("fixture-checksum", repr(state))

    def test_parser_rejects_mismatched_component_device_or_endpoint(self):
        base = snapshot()
        for mutation in ("device", "component", "path", "checksum", "endpoint", "csrf"):
            with self.subTest(mutation=mutation):
                current = deepcopy(base)
                if mutation == "device":
                    current["data"]["deviceId"] = 43
                elif mutation == "component":
                    current["memo"]["name"] = "other.component"
                elif mutation == "path":
                    current["memo"]["path"] = "systems/43"
                elif mutation == "checksum":
                    current["checksum"] = ""
                document, _ = render(current)
                if mutation == "endpoint":
                    document = document.replace("/livewire/update", "https://elsewhere.invalid/livewire/update")
                elif mutation == "csrf":
                    document = document.replace("fixture-csrf-token", "")
                with self.assertRaises(api.BrewtoolsError):
                    api._parse_state(DEVICE, document)

    async def test_discovery_uses_observed_links_and_excludes_other_routes(self):
        document = (FIXTURES / "systems.html").read_text()
        document += '<a href="https://elsewhere.invalid/systems/99">Other</a>'
        client, session = self.client([document])
        self.assertEqual(await client.async_discover(), [DEVICE])
        self.assertEqual(session.gets, ["https://brewtools.cloud/systems"])
        self.assertEqual(session.posts, [])

    async def test_keepalive_exact_route_throttled_and_optional(self):
        document, _ = render(snapshot())
        client, session = self.client([document])
        await client.async_read_state(DEVICE)
        await client.async_read_state(DEVICE)
        self.assertEqual(session.posts, [("https://brewtools.cloud/devices/42/live-mode/ping", {
            "csrf_token": "fixture-csrf-token",
        })])
        self.assertTrue(all(url == "https://brewtools.cloud/systems/42" for url in session.gets))
        other, other_session = self.client([document])
        await other.async_read_state(DEVICE, keep_alive=False)
        self.assertEqual(other_session.posts, [])

    async def test_read_session_expiry_reauthenticates_once(self):
        document, _ = render(snapshot())
        client, session = self.client([api.SessionExpired("expired"), document])
        await client.async_read_state(DEVICE, keep_alive=False)
        self.assertEqual(session.logins, 1)
        second, second_session = self.client([api.SessionExpired("expired"), api.SessionExpired("expired")])
        with self.assertRaises(api.SessionExpired):
            await second.async_read_state(DEVICE, keep_alive=False)
        self.assertEqual(second_session.logins, 1)

    async def test_keepalive_reauth_does_not_repeat_any_command(self):
        document, _ = render(snapshot())
        client, session = self.client([document, document])
        session.keepalive_response = deque([api.SessionExpired("expired"), None])
        await client.async_read_state(DEVICE)
        self.assertEqual(session.logins, 1)
        self.assertEqual(len(session.posts), 2)
        self.assertEqual(session.commands, [])

    async def test_auxiliary_ping_failures_preserve_valid_telemetry_and_throttle(self):
        before = snapshot()
        document, _ = render(before)
        expected_timestamp = datetime.fromisoformat(before["data"]["lastDataReceivedAt"][0])
        for error in (
            api.PermissionDenied("forbidden"),
            api.ProtocolError("not found"),
            api.ConnectionFailed("server error"),
            api.RequestTimedOut("timeout"),
            api.RateLimited(),
        ):
            with self.subTest(error=type(error).__name__):
                client, session = self.client([document])
                session.keepalive_response = error
                started = asyncio.get_running_loop().time()
                state = await client.async_read_state(DEVICE)
                self.assertEqual(state.get("temperatureTank"), before["data"]["temperatureTank"])
                self.assertEqual(state.last_seen, expected_timestamp)
                self.assertGreaterEqual(client._next_ping["42"], started + 20)
                await client.async_read_state(DEVICE)
                self.assertEqual(len(session.gets), 2)
                self.assertEqual(len(session.posts), 1)
                self.assertEqual(session.logins, 0)
                self.assertEqual(session.commands, [])

    async def test_ping_rate_limit_honors_retry_after_without_retrying(self):
        client, session = self.client([render(snapshot())[0]])
        session.keepalive_response = api.RateLimited(120)
        started = asyncio.get_running_loop().time()
        await client.async_read_state(DEVICE)
        self.assertGreaterEqual(client._next_ping["42"], started + 120)
        await client.async_read_state(DEVICE)
        self.assertEqual(len(session.posts), 1)

    async def test_ping_definitive_authentication_failures_still_propagate(self):
        document, _ = render(snapshot())
        for error in (
            api.InvalidCredentials("invalid"),
            api.EmailUnverified("unverified"),
            api.InactiveAccount("inactive"),
        ):
            with self.subTest(error=type(error).__name__):
                client, session = self.client([document])
                session.keepalive_response = api.SessionExpired("expired")
                session.login_error = error
                with self.assertRaises(type(error)):
                    await client.async_read_state(DEVICE)
                self.assertEqual(session.logins, 1)
                self.assertEqual(len(session.posts), 1)

        client, session = self.client([document, document])
        session.keepalive_response = deque([
            api.SessionExpired("expired"), api.SessionExpired("still expired")
        ])
        with self.assertRaises(api.SessionExpired):
            await client.async_read_state(DEVICE)
        self.assertEqual(session.logins, 1)
        self.assertEqual(len(session.posts), 2)
        self.assertEqual(session.commands, [])

    async def test_all_six_commands_match_observed_ui_payload_types(self):
        cases = (
            ("heater_enabled", True, "heaterState", "setHeaterState", [True]),
            ("pump_enabled", True, "pumpState", "setPumpState", [True]),
            ("heater_percentage", 50, "heaterPercentage", "setHeaterPercentage", ["50"]),
            ("pump_percentage", 35, "pumpPercentage", "setPumpPercentage", ["35"]),
            ("heater_mode", 0, "heaterControlMode", "setHeaterControlMode", [0]),
            ("target_temperature", 70.1, "temperatureSetpoint", "saveSetting", ["temperatureSetpoint", "70.1"]),
        )
        for command, desired, key, method, params in cases:
            with self.subTest(command=command):
                before = snapshot()
                after = updated(before, **{key: desired})
                before_html, raw = render(before)
                client, session = self.client([before_html, render(after)[0]], response(before))
                result = await client.async_command(DEVICE, command, desired)
                self.assertEqual(result.get(key), desired)
                self.assertEqual(len(session.commands), 1)
                url, kwargs = session.commands[0]
                self.assertEqual(url, "https://brewtools.cloud/livewire/update")
                self.assertEqual(kwargs["payload"], {
                    "_token": "fixture-csrf-token",
                    "components": [{
                        "snapshot": raw,
                        "updates": {},
                        "calls": [{"path": "", "method": method, "params": params}],
                    }],
                })
                self.assertEqual(session.logins, 0)

    async def test_preconditions_block_physical_posts(self):
        cases = (
            ({"isDeviceOffline": True}, "heater_enabled", True),
            ({"isRemoteControlActivated": False}, "heater_enabled", True),
            ({"currentWindow": 1}, "pump_enabled", True),
            ({"heaterControlMode": 0}, "heater_percentage", 60),
            ({"temperatureUnit": 1}, "target_temperature", 70),
            ({"lastDataReceivedAt": None}, "heater_enabled", True),
            ({"lastDataReceivedAt": "2000-01-01T00:00:00+00:00"}, "heater_enabled", True),
        )
        for changes, command, value in cases:
            with self.subTest(changes=changes):
                client, session = self.client([render(snapshot(**changes))[0]])
                with self.assertRaises(api.CommandRejected):
                    await client.async_command(DEVICE, command, value)
                self.assertEqual(session.commands, [])

    async def test_invalid_commands_block_even_reads(self):
        for command, value in (
            ("arbitrary_method", 1), ("heater_enabled", "true"),
            ("heater_percentage", -1), ("pump_percentage", 101),
            ("pump_percentage", 10.2), ("heater_mode", 3),
            ("target_temperature", 9.9), ("target_temperature", 90.1),
            ("target_temperature", 68.15), ("target_temperature", "68.0"),
            ("heater_percentage", True), ("target_temperature", float("nan")),
            ("pump_percentage", float("inf")),
            ("active_temperature_sensor", "return"), ("active_temperature_sensor", "Pump"),
            ("active_temperature_sensor", 0), ("active_temperature_sensor", True),
            ("active_temperature_sensor", None),
        ):
            with self.subTest(command=command, value=value):
                client, session = self.client()
                with self.assertRaises(api.CommandRejected):
                    await client.async_command(DEVICE, command, value)
                self.assertEqual(session.gets, [])
                self.assertEqual(session.posts, [])

    async def test_regulation_source_uses_observed_card_clicks_without_enum_mapping(self):
        # 37 is deliberately a synthetic opaque value, not a claim that Pump=37.
        # The command sends the observed method name and never a numeric mapping.
        for current_source, target_source, initial_token, new_token, method in (
            ("tank", "pump", 0, 37, "onPumpCardClick"),
            ("pump", "tank", 37, 0, "onTankCardClick"),
        ):
            with self.subTest(target=target_source):
                before = snapshot(activeTemperatureSensor=initial_token)
                before["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = initial_token
                after = updated(before, activeTemperatureSensor=new_token)
                after["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = new_token
                before_html, raw = render(before, source=current_source)
                client, session = self.client(
                    [before_html, render(after, source=target_source)[0]], response(before)
                )
                result = await client.async_command(DEVICE, "active_temperature_sensor", target_source)
                self.assertEqual(result.regulation_source, target_source)
                self.assertEqual(result.regulation_sensor_token, new_token)
                self.assertEqual(len(session.commands), 1)
                self.assertEqual(session.commands[0][1]["payload"], {
                    "_token": "fixture-csrf-token",
                    "components": [{
                        "snapshot": raw,
                        "updates": {},
                        "calls": [{"path": "", "method": method, "params": []}],
                    }],
                })

    async def test_active_source_is_not_clicked_again_or_replaced_when_unknown(self):
        known = snapshot(activeTemperatureSensor=37)
        known["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = 37
        client, session = self.client([render(known, source="pump")[0]])
        result = await client.async_command(DEVICE, "active_temperature_sensor", "pump")
        self.assertEqual(result.regulation_source, "pump")
        self.assertEqual(session.commands, [])

        for mismatch in ("no_label", "discordant", "missing_ui", "missing_device", "boolean", "string"):
            with self.subTest(mismatch=mismatch):
                before = snapshot()
                source = "tank"
                if mismatch == "no_label":
                    source = None
                elif mismatch == "discordant":
                    before["data"]["activeTemperatureSensor"] = 37
                elif mismatch == "missing_ui":
                    before["data"].pop("activeTemperatureSensor")
                elif mismatch == "missing_device":
                    before["data"]["deviceSnapshot"][0].pop("activeTemperatureSensor")
                elif mismatch == "boolean":
                    before["data"]["activeTemperatureSensor"] = False
                else:
                    before["data"]["activeTemperatureSensor"] = "0"
                    before["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = "0"
                client, session = self.client([render(before, source=source)[0]])
                with self.assertRaises(api.CommandRejected):
                    await client.async_command(DEVICE, "active_temperature_sensor", "pump")
                self.assertEqual(session.commands, [])

    async def test_source_change_needs_new_device_token_matching_dom_and_new_timestamp(self):
        for incomplete in ("ui_only", "old_tokens", "old_label", "old_timestamp"):
            with self.subTest(incomplete=incomplete):
                before = snapshot()
                after = updated(before, activeTemperatureSensor=37)
                after["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = 37
                source = "pump"
                if incomplete == "ui_only":
                    after["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = 0
                elif incomplete == "old_tokens":
                    after["data"]["activeTemperatureSensor"] = 0
                    after["data"]["deviceSnapshot"][0]["activeTemperatureSensor"] = 0
                elif incomplete == "old_label":
                    source = "tank"
                else:
                    after["data"]["lastDataReceivedAt"] = before["data"]["lastDataReceivedAt"]
                client, session = self.client(
                    [render(before, source="tank")[0], render(after, source=source)[0]],
                    response(before),
                )
                with self.assertRaises(api.CommandUncertain):
                    await client.async_command(DEVICE, "active_temperature_sensor", "pump")
                self.assertEqual(len(session.commands), 1)

    async def test_idempotent_value_does_not_submit_command(self):
        document, _ = render(snapshot())
        client, session = self.client([document])
        result = await client.async_command(DEVICE, "heater_enabled", False)
        self.assertFalse(result.get("heaterState"))
        self.assertEqual(session.commands, [])

    async def test_matching_value_requires_strictly_newer_telemetry(self):
        before = snapshot()
        unchanged_time = deepcopy(before)
        unchanged_time["data"]["heaterState"] = True
        client, session = self.client([render(before)[0], render(unchanged_time)[0]], response(before))
        with self.assertRaises(api.CommandUncertain):
            await client.async_command(DEVICE, "heater_enabled", True)
        self.assertEqual(len(session.commands), 1)

    async def test_newer_wrong_value_is_not_confirmation(self):
        before = snapshot()
        after = updated(before)
        client, session = self.client([render(before)[0], render(after)[0]], response(before))
        with self.assertRaises(api.CommandUncertain):
            await client.async_command(DEVICE, "heater_enabled", True)
        self.assertEqual(len(session.commands), 1)

    async def test_post_transport_failures_are_never_retried(self):
        for error, expected in (
            (api.RequestTimedOut("timeout"), api.CommandUncertain),
            (api.ConnectionFailed("connection"), api.CommandUncertain),
            (api.SessionExpired("expired"), api.SessionExpired),
            (api.RateLimited(10), api.RateLimited),
        ):
            with self.subTest(error=type(error).__name__):
                client, session = self.client([render(snapshot())[0]], error)
                with self.assertRaises(expected):
                    await client.async_command(DEVICE, "heater_enabled", True)
                self.assertEqual(len(session.commands), 1)
                self.assertEqual(len(session.gets), 1)
                self.assertEqual(session.logins, 0)

    async def test_livewire_validation_and_command_events_reject_http_success(self):
        before = snapshot()
        invalid = deepcopy(before)
        invalid["memo"]["errors"] = {"temperatureSetpoint": ["private error"]}
        cases = (
            (response(invalid), api.CommandRejected),
            (response(before, {"dispatches": [{"name": "command-error", "params": {"message": "private error"}}]}), api.CommandRejected),
            (response(before, {"dispatches": [{"name": "command-timeout"}]}), api.CommandUncertain),
            (response(before, {"redirect": "https://elsewhere.invalid"}), api.CommandUncertain),
            ({"message": "private error"}, api.CommandUncertain),
        )
        for command_response, expected in cases:
            with self.subTest(response=command_response):
                client, session = self.client([render(before)[0]], command_response)
                with self.assertRaises(expected) as caught:
                    await client.async_command(DEVICE, "heater_enabled", True)
                self.assertNotIn("private error", str(caught.exception))
                self.assertEqual(len(session.commands), 1)
                self.assertEqual(len(session.gets), 1)

    async def test_invalid_temperature_never_falls_back_to_other_field(self):
        bad = snapshot(temperatureSetpoint="invalid", targetTemperature="68.00")
        state = api._parse_state(DEVICE, render(bad)[0])
        self.assertFalse(api._matches(state, "target_temperature", 68.0))
        del bad["data"]["temperatureSetpoint"]
        del bad["data"]["deviceSnapshot"][0]["temperatureSetpoint"]
        state = api._parse_state(DEVICE, render(bad)[0])
        self.assertTrue(api._matches(state, "target_temperature", 68.0))

    async def test_close_clears_credential_references(self):
        client, session = self.client()
        await client.async_close()
        self.assertTrue(session.closed)
        self.assertEqual(client._email, "")
        self.assertEqual(client._password, "")


if __name__ == "__main__":
    unittest.main()
