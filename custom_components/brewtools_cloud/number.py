"""Temperature and percentage settings from verified Brewtools controls."""

from __future__ import annotations

from dataclasses import dataclass
from math import isclose

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsControlEntity, finite_number, target_temperature

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BrewtoolsNumberDescription(NumberEntityDescription):
    """Only these three dashboard setting fields are supported."""

    command: str
    value_key: str = ""
    temperature: bool = False
    manual_heater_only: bool = False


NUMBERS: tuple[BrewtoolsNumberDescription, ...] = (
    BrewtoolsNumberDescription(
        key="target_temperature", translation_key="target_temperature", command="target_temperature",
        temperature=True, device_class=NumberDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=10, native_max_value=90, native_step=0.1, mode=NumberMode.BOX,
    ),
    BrewtoolsNumberDescription(
        key="heater_percentage", translation_key="heater_percentage", command="heater_percentage",
        value_key="heaterPercentage", manual_heater_only=True,
        native_unit_of_measurement=PERCENTAGE, native_min_value=0, native_max_value=100,
        native_step=1, mode=NumberMode.BOX, icon="mdi:radiator",
    ),
    BrewtoolsNumberDescription(
        key="pump_percentage", translation_key="pump_percentage", command="pump_percentage",
        value_key="pumpPercentage", native_unit_of_measurement=PERCENTAGE,
        native_min_value=0, native_max_value=100, native_step=1, mode=NumberMode.BOX,
        icon="mdi:water-pump",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up control entities, including when controls are currently disabled."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities(BrewtoolsNumber(coordinator, description) for description in NUMBERS)


class BrewtoolsNumber(BrewtoolsControlEntity, NumberEntity):
    """A setting that never restores or predicts a hardware state."""

    entity_description: BrewtoolsNumberDescription

    @property
    def available(self) -> bool:
        if not super().available or self._state is None:
            return False
        description = self.entity_description
        if description.temperature and self._state.temperature_unit != UnitOfTemperature.CELSIUS:
            return False
        if description.manual_heater_only:
            mode = self._state.get("heaterControlMode")
            return not isinstance(mode, bool) and mode == 2
        return True

    @property
    def native_value(self) -> float | None:
        state = self._state
        if state is None:
            return None
        description = self.entity_description
        if description.temperature:
            return target_temperature(state) if state.temperature_unit == UnitOfTemperature.CELSIUS else None
        number = finite_number(state.get(description.value_key))
        return number if number is not None and 0 <= number <= 100 else None

    async def async_set_native_value(self, value: float) -> None:
        """Reject non-finite/out-of-range values before asking the coordinator."""
        number = finite_number(value)
        description = self.entity_description
        if (
            number is None
            or not description.native_min_value <= number <= description.native_max_value
            or not isclose(
                (number - description.native_min_value) / description.native_step,
                round((number - description.native_min_value) / description.native_step),
                rel_tol=0,
                abs_tol=0.000001,
            )
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_value"
            )
        normalized = round(number, 1) if description.temperature else int(number)
        await self._async_command(description.command, normalized)
