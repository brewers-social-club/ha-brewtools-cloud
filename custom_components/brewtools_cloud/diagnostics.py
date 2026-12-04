"""Allowlisted diagnostics with no credentials, signed snapshots or device IDs."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    coordinator = entry.runtime_data
    state = coordinator.data
    return {
        "integration_version": "0.1.0",
        "last_update_success": coordinator.last_update_success,
        "controls_enabled": coordinator.control_enabled,
        "poll_interval_seconds": coordinator.update_interval.total_seconds() if coordinator.update_interval else None,
        "system": None if state is None else {
            "online": state.online,
            "remote_enabled": state.remote_enabled,
            "manual_window": state.manual_mode,
            "firmware": state.firmware,
            "temperature_unit": state.temperature_unit,
            "fields_present": sorted(k for k in (
                "temperatureTank", "temperaturePump", "temperatureReturn", "temperatureMash",
                "temperatureSetpoint", "heaterState", "pumpState", "heaterPercentage",
                "pumpPercentage", "heaterControlMode", "lastDataReceivedAt",
            ) if k in state.values),
        },
    }
