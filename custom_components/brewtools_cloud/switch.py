"""Manual heater and pump switches, gated by the manufacturer's authorization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsControlEntity
from .models import as_bool

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BrewtoolsSwitchDescription(SwitchEntityDescription):
    """Map a switch to an observed field and an allowed command."""

    command: str
    value_key: str


SWITCHES: tuple[BrewtoolsSwitchDescription, ...] = (
    BrewtoolsSwitchDescription(
        key="heater", translation_key="heater", command="heater_enabled",
        value_key="heaterState", icon="mdi:radiator",
    ),
    BrewtoolsSwitchDescription(
        key="pump", translation_key="pump", command="pump_enabled",
        value_key="pumpState", icon="mdi:water-pump",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switches without changing the current equipment state."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities(BrewtoolsSwitch(coordinator, description) for description in SWITCHES)


class BrewtoolsSwitch(BrewtoolsControlEntity, SwitchEntity):
    """The switch reflects the latest telemetry, never an optimistic command."""

    entity_description: BrewtoolsSwitchDescription

    @property
    def is_on(self) -> bool | None:
        state = self._state
        return as_bool(state.get(self.entity_description.value_key)) if state is not None else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_command(self.entity_description.command, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_command(self.entity_description.command, False)
