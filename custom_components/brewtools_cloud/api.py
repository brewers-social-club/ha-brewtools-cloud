"""Client for the observed Brewtools Pro dashboard on Brewtools Cloud.

This client uses the web application's private Livewire protocol. It does not
claim an official API contract. Signed snapshots remain unchanged in requests.
Only controls observed on the manual brewing screen are exposed.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import datetime
from html.parser import HTMLParser
import json
import math
import re
from typing import Any

import aiohttp
from yarl import URL

from .models import REGULATION_SOURCES, DeviceInfo, DeviceState, as_bool
from .session import (
    ORIGIN,
    BrewtoolsError,
    BrewtoolsSession,
    ConnectionFailed,
    EmailUnverified,
    InactiveAccount,
    InvalidCredentials,
    InvalidPageURL,
    LoginRequired,
    PermissionDenied,
    ProtocolError,
    RateLimited,
    RedirectRejected,
    RequestTimedOut,
    SessionExpired,
)

DASHBOARD_COMPONENT = "devices.brewing-dashboard"
KEEPALIVE_INTERVAL = 20.0
CONFIRM_INTERVAL = 1.5
CONFIRM_TIMEOUT = 12.0
_SYSTEM_PATH = re.compile(r"^/systems/([0-9]+)(?:-[^/]+)?/?$")
_VOID_ELEMENTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
_TEMPERATURE_CARDS = {"temp-card-tank": "tank", "temp-card-pump": "pump"}


class UnsupportedDevice(BrewtoolsError):
    """The page does not match the observed Pro-series dashboard."""


class CommandRejected(BrewtoolsError):
    """A command is invalid, prohibited by state, or rejected by the server."""


class CommandUncertain(BrewtoolsError):
    """A submitted command could not be confirmed; it must not be replayed."""


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.csrf_token: str | None = None
        self.update_uri: str | None = None
        self.snapshots: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._link_text: list[str] = []
        self._elements: list[tuple[str, str | None]] = []
        self._active_temperature_sources: set[str] = set()

    @property
    def active_temperature_source(self) -> str | None:
        """Use the selected DOM label without guessing snapshot enum values."""
        if len(self._active_temperature_sources) == 1:
            return next(iter(self._active_temperature_sources))
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs}
        source = self._elements[-1][1] if self._elements else None
        card_key = values.get("wire:key") or ""
        if card_key.startswith("temp-card-"):
            source = _TEMPERATURE_CARDS.get(card_key)
        classes = set((values.get("class") or "").split())
        if source is not None and {"fcs-label", "fcs-pill"} <= classes:
            self._active_temperature_sources.add(source)
        if tag not in _VOID_ELEMENTS:
            self._elements.append((tag, source))
        if tag == "meta" and (values.get("name") or "").lower() == "csrf-token":
            self.csrf_token = values.get("content")
        if tag == "script" and values.get("data-update-uri"):
            self.update_uri = values["data-update-uri"]
        if snapshot := values.get("wire:snapshot"):
            self.snapshots.append(snapshot)
        if tag == "a":
            self._href = values.get("href")
            self._link_text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._link_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(" ".join(self._link_text).split())))
            self._href = None
            self._link_text = []
        for index in range(len(self._elements) - 1, -1, -1):
            if self._elements[index][0] == tag:
                del self._elements[index:]
                break


def _parse_page(html: str) -> _PageParser:
    parser = _PageParser()
    try:
        parser.feed(html)
        parser.close()
    except (ValueError, RecursionError):
        raise ProtocolError("The Brewtools Cloud page could not be parsed.") from None
    return parser


def _same_origin_url(value: str) -> URL | None:
    try:
        url = ORIGIN.join(URL(value))
        if (
            url.scheme == "https"
            and url.host == ORIGIN.host
            and url.port == 443
            and url.user is None
            and url.password is None
            and not url.fragment
            and not url.query_string
        ):
            return url
    except (TypeError, ValueError, UnicodeError):
        pass
    return None


def _unwrap(value: Any, depth: int = 0) -> Any:
    """Decode observed Livewire synthesizers for reads, never for writes."""
    if depth > 64:
        raise ProtocolError("The Brewtools Cloud snapshot is too deeply nested.")
    if (
        isinstance(value, list)
        and len(value) == 2
        and isinstance(value[1], dict)
        and value[1].get("s") in {"arr", "cbn", "mdl"}
    ):
        return _unwrap(value[0], depth + 1)
    if isinstance(value, dict):
        return {key: _unwrap(item, depth + 1) for key, item in value.items()}
    if isinstance(value, list):
        return [_unwrap(item, depth + 1) for item in value]
    return value


def _snapshot_object(raw: str) -> dict[str, Any]:
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError, RecursionError):
        raise ProtocolError("The Brewtools Cloud snapshot is invalid.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("memo"), dict):
        raise ProtocolError("The Brewtools Cloud snapshot is invalid.")
    return payload


def _last_seen(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _parse_state(device: DeviceInfo, html: str) -> DeviceState:
    parser = _parse_page(html)
    candidates: list[tuple[str, dict[str, Any]]] = []
    for raw in parser.snapshots:
        snapshot = _snapshot_object(raw)
        if snapshot["memo"].get("name") == DASHBOARD_COMPONENT:
            candidates.append((raw, snapshot))
    if len(candidates) != 1:
        raise UnsupportedDevice("The page is not a supported Brewtools Pro dashboard.")
    raw, snapshot = candidates[0]
    data = _unwrap(snapshot.get("data"))
    if not isinstance(data, dict):
        raise ProtocolError("The Brewtools dashboard contains no usable state.")
    identifier = data.get("deviceId", data.get("id"))
    if isinstance(identifier, bool) or str(identifier) != device.system_id:
        raise UnsupportedDevice("The Brewtools dashboard belongs to a different device.")
    memo_path = snapshot["memo"].get("path")
    path_match = _SYSTEM_PATH.fullmatch("/" + memo_path.lstrip("/")) if isinstance(memo_path, str) else None
    if path_match is None or path_match.group(1) != device.system_id:
        raise UnsupportedDevice("The Brewtools dashboard has an unexpected device path.")
    if not isinstance(snapshot.get("checksum"), str) or not snapshot["checksum"]:
        raise ProtocolError("The Brewtools dashboard has no signed snapshot.")
    csrf = parser.csrf_token
    if not csrf or len(csrf) > 4096 or "\r" in csrf or "\n" in csrf:
        raise ProtocolError("The Brewtools dashboard has no valid CSRF token.")
    update_url = _same_origin_url(parser.update_uri) if parser.update_uri else None
    if update_url is None or update_url.path != "/livewire/update":
        raise UnsupportedDevice("The Brewtools dashboard uses an unsupported update endpoint.")
    nested = data.get("deviceSnapshot")
    active_sensor_ui = data.get("activeTemperatureSensor")
    values = dict(nested) if isinstance(nested, dict) else {}
    values.update(data)
    # Preserve the top-level field's original absence: inheriting it from the
    # nested device snapshot would manufacture agreement between the two.
    values["activeTemperatureSensor"] = active_sensor_ui
    # Read-only derived metadata. Never alter the signed snapshot sent back to
    # Livewire, and never infer an undocumented activeTemperatureSensor enum.
    values["activeTemperatureSource"] = parser.active_temperature_source
    return DeviceState(
        device=device,
        values=values,
        last_seen=_last_seen(values.get("lastDataReceivedAt")),
        snapshot=raw,
        csrf_token=csrf,
        update_url=str(update_url),
    )


def timer_remaining_seconds(values: Mapping[str, Any]) -> int | None:
    """Normalize the observed timer fields; malformed data stays unknown."""
    minutes = values.get("timerTimeMinutes")
    seconds = values.get("timerTimeSeconds")
    if (
        isinstance(minutes, bool)
        or not isinstance(minutes, int)
        or not 0 <= minutes <= 1440
        or isinstance(seconds, bool)
        or not isinstance(seconds, int)
        or not 0 <= seconds <= 59
    ):
        return None
    return minutes * 60 + seconds


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _command_value(command: str, value: Any) -> bool | int | float | str:
    if command == "active_temperature_sensor":
        if not isinstance(value, str) or value not in REGULATION_SOURCES:
            raise CommandRejected("The regulation source must be tank or pump.")
        return value
    if command in {"heater_enabled", "pump_enabled"}:
        if not isinstance(value, bool):
            raise CommandRejected("This control requires a boolean value.")
        return value
    if command not in {"heater_percentage", "pump_percentage", "heater_mode", "target_temperature"}:
        raise CommandRejected("This Brewtools command is not supported.")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CommandRejected("This control requires a finite numeric value.")
    number = _finite_number(value)
    if number is None:
        raise CommandRejected("This control requires a finite numeric value.")
    if command == "target_temperature":
        if not 10 <= number <= 90 or not math.isclose(number * 10, round(number * 10), abs_tol=1e-7):
            raise CommandRejected("The temperature must be between 10 and 90 °C in steps of 0.1 °C.")
        return round(number, 1)
    if not number.is_integer():
        raise CommandRejected("This control requires a whole number.")
    if command == "heater_mode":
        if number not in (0, 1, 2):
            raise CommandRejected("This heating mode is not supported.")
    elif not 0 <= number <= 100:
        raise CommandRejected("The percentage must be between 0 and 100.")
    return int(number)


def _matches(state: DeviceState, command: str, value: bool | int | float | str) -> bool:
    if command == "active_temperature_sensor":
        return state.regulation_source == value
    key = {
        "heater_enabled": "heaterState",
        "pump_enabled": "pumpState",
        "heater_percentage": "heaterPercentage",
        "pump_percentage": "pumpPercentage",
        "heater_mode": "heaterControlMode",
        "target_temperature": "temperatureSetpoint",
    }[command]
    actual = state.get(key)
    if command == "target_temperature" and key not in state.values:
        actual = state.get("targetTemperature")
    if isinstance(value, bool):
        return as_bool(actual) is value
    number = _finite_number(actual)
    return number is not None and math.isclose(number, value, rel_tol=0, abs_tol=0.001)


def _command_call(command: str, value: bool | int | float | str) -> dict[str, Any]:
    if command == "active_temperature_sensor":
        # These exact card-click methods were observed in the authenticated DOM.
        # The numeric sensor enum is deliberately not inferred from their labels.
        return {
            "path": "",
            "method": {"tank": "onTankCardClick", "pump": "onPumpCardClick"}[value],
            "params": [],
        }
    method = {
        "heater_enabled": "setHeaterState",
        "pump_enabled": "setPumpState",
        "heater_percentage": "setHeaterPercentage",
        "pump_percentage": "setPumpPercentage",
        "heater_mode": "setHeaterControlMode",
        "target_temperature": "saveSetting",
    }[command]
    if command == "target_temperature":
        params = ["temperatureSetpoint", f"{value:.1f}"]
    elif command in {"heater_percentage", "pump_percentage"}:
        params = [str(value)]
    else:
        params = [value]
    return {"path": "", "method": method, "params": params}


def _check_command_response(payload: Any, before: DeviceState) -> None:
    """HTTP 200 alone does not mean Livewire or the controller accepted a call."""
    if not isinstance(payload, dict):
        raise CommandUncertain("Brewtools Cloud returned an unrecognized command response.")
    components = payload.get("components")
    if not isinstance(components, list) or len(components) != 1 or not isinstance(components[0], dict):
        raise CommandUncertain("Brewtools Cloud returned an unrecognized command response.")
    component = components[0]
    try:
        snapshot = _snapshot_object(component.get("snapshot"))
        previous = _snapshot_object(before.snapshot)
    except ProtocolError:
        raise CommandUncertain("Brewtools Cloud returned an invalid command response.") from None
    memo = snapshot["memo"]
    if memo.get("name") != DASHBOARD_COMPONENT or memo.get("id") != previous["memo"].get("id"):
        raise CommandUncertain("Brewtools Cloud returned a different component after the command.")
    if memo.get("errors"):
        raise CommandRejected("Brewtools Cloud rejected the command during validation.")
    effects = component.get("effects")
    if not isinstance(effects, dict):
        raise CommandUncertain("Brewtools Cloud returned an invalid command result.")
    if effects.get("redirect"):
        raise CommandUncertain("Brewtools Cloud redirected the command result; no redirect was followed.")
    dispatches = effects.get("dispatches", [])
    if not isinstance(dispatches, list):
        raise CommandUncertain("Brewtools Cloud returned an invalid command result.")
    for event in dispatches:
        if not isinstance(event, dict):
            continue
        if event.get("name") == "command-error":
            raise CommandRejected("Brewtools Cloud reported that the command failed.")
        if event.get("name") == "command-timeout":
            raise CommandUncertain("Brewtools Cloud could not confirm the command before its timeout.")


class BrewtoolsClient:
    """Authenticate, discover Pro systems, read state, and confirm bounded calls."""

    def __init__(
        self,
        email: str,
        password: str,
        *,
        connector: aiohttp.BaseConnector | None = None,
        request_timeout: float = 20.0,
    ) -> None:
        self._email = email
        self._password = password
        self._session = BrewtoolsSession(connector=connector, request_timeout=request_timeout)
        self._auth_lock = asyncio.Lock()
        self._command_lock = asyncio.Lock()
        self._auth_generation = 0
        self._next_ping: dict[str, float] = {}

    async def async_login(self) -> None:
        async with self._auth_lock:
            await self._session.login(self._email, self._password)
            self._auth_generation += 1
            self._next_ping.clear()

    async def _ensure_login(self) -> None:
        async with self._auth_lock:
            if not self._session.authenticated:
                await self._session.login(self._email, self._password)
                self._auth_generation += 1
                self._next_ping.clear()

    async def _reauthenticate(self, generation: int) -> None:
        async with self._auth_lock:
            if generation == self._auth_generation or not self._session.authenticated:
                await self._session.login(self._email, self._password)
                self._auth_generation += 1
                self._next_ping.clear()

    async def _get_page(self, url: str) -> str:
        await self._ensure_login()
        generation = self._auth_generation
        try:
            return await self._session.get_authenticated_page(url)
        except (SessionExpired, LoginRequired):
            await self._reauthenticate(generation)
            return await self._session.get_authenticated_page(url)

    async def async_discover(self) -> list[DeviceInfo]:
        parser = _parse_page(await self._get_page(str(ORIGIN / "systems")))
        devices: dict[str, DeviceInfo] = {}
        for href, label in parser.links:
            url = _same_origin_url(href)
            match = _SYSTEM_PATH.fullmatch(url.path) if url else None
            if match is None:
                continue
            system_id = match.group(1)
            if system_id not in devices:
                devices[system_id] = DeviceInfo(
                    system_id=system_id,
                    name=label or f"Brewtools {system_id}",
                    url=str(url),
                )
        return list(devices.values())

    @staticmethod
    def _device_url(device: DeviceInfo) -> str:
        if not re.fullmatch(r"[0-9]+", device.system_id):
            raise UnsupportedDevice("The Brewtools system identifier is invalid.")
        known_url = _same_origin_url(device.url)
        match = _SYSTEM_PATH.fullmatch(known_url.path) if known_url else None
        if match is None or match.group(1) != device.system_id:
            raise UnsupportedDevice("The Brewtools device URL does not match its identifier.")
        return str(ORIGIN / "systems" / device.system_id)

    async def async_read_state(
        self, device: DeviceInfo, *, keep_alive: bool = True
    ) -> DeviceState:
        page_url = self._device_url(device)
        state = _parse_state(device, await self._get_page(page_url))
        now = asyncio.get_running_loop().time()
        if keep_alive and now >= self._next_ping.get(device.system_id, -math.inf):
            generation = self._auth_generation
            retry_delay = KEEPALIVE_INTERVAL
            try:
                try:
                    await self._session.post_verified(
                        str(ORIGIN / "devices" / device.system_id / "live-mode" / "ping"),
                        csrf_token=state.csrf_token,
                    )
                except (SessionExpired, LoginRequired):
                    await self._reauthenticate(generation)
                    state = _parse_state(device, await self._session.get_authenticated_page(page_url))
                    await self._session.post_verified(
                        str(ORIGIN / "devices" / device.system_id / "live-mode" / "ping"),
                        csrf_token=state.csrf_token,
                    )
            except (InvalidCredentials, EmailUnverified, InactiveAccount, SessionExpired):
                raise
            except RateLimited as err:
                if err.retry_after is not None:
                    retry_delay = max(retry_delay, err.retry_after)
            except BrewtoolsError:
                # The web UI also treats keepalive as auxiliary. A failed ping
                # must not discard telemetry successfully fetched from the page.
                pass
            finally:
                self._next_ping[device.system_id] = (
                    asyncio.get_running_loop().time() + retry_delay
                )
        return state

    async def async_command(self, device: DeviceInfo, command: str, value: Any) -> DeviceState:
        desired = _command_value(command, value)
        async with self._command_lock:
            before = await self.async_read_state(device)
            if not before.online:
                raise CommandRejected("The brewer is offline or its telemetry is too old.")
            if not before.remote_enabled:
                raise CommandRejected("Remote control must first be enabled on the brewer.")
            if not before.manual_mode:
                raise CommandRejected("Commands are supported only in the brewer's manual control screen.")
            if command == "heater_percentage" and before.get("heaterControlMode") != 2:
                raise CommandRejected("Heater power can be changed only in manual heater mode.")
            if command == "target_temperature" and before.temperature_unit != "°C":
                raise CommandRejected("Temperature commands require the brewer to use Celsius.")
            if command == "active_temperature_sensor" and before.regulation_source is None:
                raise CommandRejected("The brewer's current regulation source is unknown or inconsistent.")
            previous_sensor_token = before.regulation_sensor_token
            if _matches(before, command, desired):
                return before
            payload = {
                "_token": before.csrf_token,
                "components": [{
                    "snapshot": before.snapshot,
                    "updates": {},
                    "calls": [_command_call(command, desired)],
                }],
            }
            try:
                response = await self._session.post_verified(
                    before.update_url,
                    csrf_token=before.csrf_token,
                    payload=payload,
                    livewire=True,
                )
            except (ConnectionFailed, RequestTimedOut, ProtocolError, RedirectRejected):
                raise CommandUncertain(
                    "The command outcome is unknown. Refresh the brewer state before trying again."
                ) from None
            _check_command_response(response, before)
            loop = asyncio.get_running_loop()
            deadline = loop.time() + CONFIRM_TIMEOUT
            while loop.time() < deadline:
                await asyncio.sleep(min(CONFIRM_INTERVAL, max(0, deadline - loop.time())))
                remaining = deadline - loop.time()
                if remaining <= 0:
                    break
                try:
                    async with asyncio.timeout(remaining):
                        current = await self.async_read_state(device)
                except BrewtoolsError:
                    raise CommandUncertain(
                        "The command was submitted, but a fresh brewer state could not be read."
                    ) from None
                except TimeoutError:
                    break
                if (
                    current.online
                    and before.last_seen is not None
                    and current.last_seen is not None
                    and current.last_seen > before.last_seen
                    and _matches(current, command, desired)
                    and (
                        command != "active_temperature_sensor"
                        or current.regulation_sensor_token != previous_sensor_token
                    )
                ):
                    return current
            raise CommandUncertain(
                "The brewer did not confirm the new value with fresh telemetry. The command was not resent."
            )

    async def async_close(self) -> None:
        await self._session.close()
        self._email = ""
        self._password = ""
