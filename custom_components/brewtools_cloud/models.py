"""State models for the observed Brewtools Pro dashboard protocol."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

MAX_TELEMETRY_AGE = 180
MAX_CLOCK_SKEW = 30


def as_bool(value: Any) -> bool | None:
    """Accept only booleans and the observed integer 0/1 representation."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return None


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    """A device link discovered in the authenticated systems page."""

    system_id: str
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class DeviceState:
    """Server state and its original signed Livewire envelope.

    Snapshot and CSRF are transport material, never diagnostics or entity attrs.
    Values are server-reported state; the integration does not restore outputs.
    """

    device: DeviceInfo
    values: dict[str, Any] = field(repr=False)
    last_seen: datetime | None
    snapshot: str = field(repr=False)
    csrf_token: str = field(repr=False)
    update_url: str = field(repr=False)

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    @property
    def online(self) -> bool:
        if as_bool(self.get("isDeviceOffline")) is not False:
            return False
        if self.last_seen is None or self.last_seen.tzinfo is None:
            return False
        age = (datetime.now(timezone.utc) - self.last_seen).total_seconds()
        return -MAX_CLOCK_SKEW <= age <= MAX_TELEMETRY_AGE

    @property
    def remote_enabled(self) -> bool:
        return as_bool(self.get("isRemoteControlActivated")) is True

    @property
    def manual_mode(self) -> bool:
        value = self.get("currentWindow")
        return not isinstance(value, bool) and value == 2

    @property
    def can_control(self) -> bool:
        return self.online and self.remote_enabled and self.manual_mode

    @property
    def temperature_unit(self) -> str | None:
        value = self.get("temperatureUnit")
        return "°C" if not isinstance(value, bool) and value == 0 else None

    @property
    def firmware(self) -> str | None:
        value = self.get("firmwarePackageVersion")
        return value if isinstance(value, str) and value else None
