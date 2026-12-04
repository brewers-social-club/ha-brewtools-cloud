"""Shared entities for the observed Brewtools Pro Cloud dashboard."""

from __future__ import annotations

from math import isfinite
from typing import Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BrewtoolsCoordinator
from .models import DeviceState


def finite_number(value: Any) -> float | None:
    """Normalize numeric JSON values without treating flags or NaN as readings."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if isfinite(number) else None


def target_temperature(state: DeviceState) -> float | None:
    """Prefer the reported setpoint over the dashboard's editable field."""
    return finite_number(
        state.get("temperatureSetpoint", state.get("targetTemperature"))
    )


class BrewtoolsEntity(CoordinatorEntity[BrewtoolsCoordinator]):
    """Shared device identity; never expose the signed snapshot as attributes."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: BrewtoolsCoordinator,
        description: EntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device.system_id}_{description.key}"

    @property
    def _state(self) -> DeviceState | None:
        return self.coordinator.data

    @property
    def cloud_available(self) -> bool:
        """Cloud access can succeed even when the equipment is offline."""
        return super().available and self._state is not None

    @property
    def available(self) -> bool:
        """Do not present old equipment values as current telemetry."""
        state = self._state
        return self.cloud_available and state is not None and state.online

    @property
    def device_info(self) -> DeviceInfo:
        device = self.coordinator.device
        state = self._state
        return DeviceInfo(
            identifiers={(DOMAIN, device.system_id)},
            manufacturer="Brewtools",
            model="B150 Pro" if "B150" in device.name.upper().replace(" ", "") else "Pro Series",
            name=device.name,
            sw_version=state.firmware if state is not None else None,
            configuration_url=device.url,
        )


class BrewtoolsControlEntity(BrewtoolsEntity):
    """Control only during an authorized, fresh manual-mode session."""

    @property
    def available(self) -> bool:
        state = self._state
        return (
            super().available
            and self.coordinator.control_enabled
            and state is not None
            and state.can_control
        )

    async def _async_command(self, command: str, value: bool | int | float | str) -> None:
        """Recheck availability and leave state confirmation to the coordinator."""
        if not self.available:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="control_unavailable",
            )
        await self.coordinator.async_set_value(command, value)
