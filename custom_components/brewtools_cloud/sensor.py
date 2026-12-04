"""Readings reported by Brewtools Cloud for a Pro brewing system."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .api import timer_remaining_seconds
from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsEntity, finite_number, target_temperature

PARALLEL_UPDATES = 0


def _bounded_integer(value: object, maximum: int) -> int | None:
    """Keep telemetry integers bounded without coercing booleans or strings."""
    return (
        value if not isinstance(value, bool) and isinstance(value, int) and 0 <= value <= maximum
        else None
    )


@dataclass(frozen=True, kw_only=True)
class BrewtoolsSensorDescription(SensorEntityDescription):
    """Describe a verified dashboard reading and its conversion."""

    value_key: str = ""
    temperature: bool = False
    percentage: bool = False
    zero_is_missing: bool = False
    allow_offline: bool = False


SENSORS: tuple[BrewtoolsSensorDescription, ...] = (
    BrewtoolsSensorDescription(
        key="tank_temperature", translation_key="tank_temperature", value_key="temperatureTank",
        temperature=True, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    BrewtoolsSensorDescription(
        key="pump_temperature", translation_key="pump_temperature", value_key="temperaturePump",
        temperature=True, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    BrewtoolsSensorDescription(
        key="return_temperature", translation_key="return_temperature", value_key="temperatureReturn",
        temperature=True, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    BrewtoolsSensorDescription(
        key="mash_temperature", translation_key="mash_temperature", value_key="temperatureMash",
        temperature=True, zero_is_missing=True, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    BrewtoolsSensorDescription(
        key="target_temperature", translation_key="target_temperature",
        temperature=True, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    ),
    BrewtoolsSensorDescription(
        key="heater_percentage", translation_key="heater_percentage", value_key="heaterPercentage",
        percentage=True, native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
        icon="mdi:radiator",
    ),
    BrewtoolsSensorDescription(
        key="pump_percentage", translation_key="pump_percentage", value_key="pumpPercentage",
        percentage=True, native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
        icon="mdi:water-pump",
    ),
    BrewtoolsSensorDescription(
        key="operating_state", translation_key="operating_state", value_key="currentState",
        icon="mdi:state-machine",
    ),
    BrewtoolsSensorDescription(
        key="firmware", translation_key="firmware", allow_offline=True,
        entity_category=EntityCategory.DIAGNOSTIC, icon="mdi:chip",
    ),
    BrewtoolsSensorDescription(
        key="last_seen", translation_key="last_seen", allow_offline=True,
        entity_category=EntityCategory.DIAGNOSTIC, device_class=SensorDeviceClass.TIMESTAMP,
    ),
    BrewtoolsSensorDescription(
        key="recipe", translation_key="recipe", value_key="recipeName",
        entity_registry_enabled_default=False, icon="mdi:beer",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors after the coordinator's first confirmed fetch."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities(BrewtoolsSensor(coordinator, description) for description in SENSORS)


class BrewtoolsSensor(BrewtoolsEntity, SensorEntity):
    """Read one value; unsupported units and missing probes remain unknown."""

    entity_description: BrewtoolsSensorDescription

    @property
    def extra_state_attributes(self) -> dict[str, StateType] | None:
        """Expose normalized panel readings without adding writable controls."""
        state = self._state
        if self.entity_description.key != "operating_state" or state is None:
            return None
        mode = state.get("heaterControlMode")
        heater_mode = (
            ("auto", "mash", "manual")[mode]
            if not isinstance(mode, bool) and isinstance(mode, int) and mode in (0, 1, 2)
            else None
        )
        source = state.get("activeTemperatureSource")
        return {
            "heater_control_mode": heater_mode,
            "active_temperature_source": source if source in ("tank", "pump") else None,
            "timer_remaining_seconds": timer_remaining_seconds(state.values),
            "current_window": _bounded_integer(state.get("currentWindow"), 100),
        }

    @property
    def available(self) -> bool:
        description = self.entity_description
        base_available = self.cloud_available if description.allow_offline else super().available
        if description.temperature:
            return base_available and self._state is not None and self._state.temperature_unit == UnitOfTemperature.CELSIUS
        return base_available

    @property
    def native_value(self) -> StateType | datetime:
        state = self._state
        if state is None:
            return None
        description = self.entity_description
        if description.key == "firmware":
            return state.firmware
        if description.key == "last_seen":
            return state.last_seen
        if description.temperature:
            if state.temperature_unit != UnitOfTemperature.CELSIUS:
                return None
            number = (
                target_temperature(state) if description.key == "target_temperature"
                else finite_number(state.get(description.value_key))
            )
            if description.zero_is_missing and number == 0:
                return None
            return number
        if description.percentage:
            number = finite_number(state.get(description.value_key))
            return number if number is not None and 0 <= number <= 100 else None
        value = state.get(description.value_key)
        return value if isinstance(value, str) and value else None
