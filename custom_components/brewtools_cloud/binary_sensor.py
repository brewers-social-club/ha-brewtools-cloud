"""Connection and activity flags reported by Brewtools Cloud."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import timer_remaining_seconds
from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsEntity
from .models import as_bool

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BrewtoolsBinaryDescription(BinarySensorEntityDescription):
    """A flag whose absent value must not be interpreted as false."""

    value_key: str = ""
    allow_offline: bool = False


BINARY_SENSORS: tuple[BrewtoolsBinaryDescription, ...] = (
    BrewtoolsBinaryDescription(
        key="online", translation_key="online", allow_offline=True,
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    BrewtoolsBinaryDescription(
        key="remote_control_enabled", translation_key="remote_control_enabled",
        value_key="isRemoteControlActivated", entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:remote",
    ),
    BrewtoolsBinaryDescription(
        key="heater_active", translation_key="heater_active", value_key="heaterState",
        device_class=BinarySensorDeviceClass.RUNNING, icon="mdi:radiator",
    ),
    BrewtoolsBinaryDescription(
        key="pump_active", translation_key="pump_active", value_key="pumpState",
        device_class=BinarySensorDeviceClass.RUNNING, icon="mdi:water-pump",
    ),
    BrewtoolsBinaryDescription(
        key="timer_running", translation_key="timer_running", value_key="timerIsRunning",
        device_class=BinarySensorDeviceClass.RUNNING, icon="mdi:timer-outline",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the flags with the shared coordinator."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities(
        BrewtoolsBinarySensor(coordinator, description) for description in BINARY_SENSORS
    )


class BrewtoolsBinarySensor(BrewtoolsEntity, BinarySensorEntity):
    """Expose confirmed activity, separately from writable controls."""

    entity_description: BrewtoolsBinaryDescription

    @property
    def extra_state_attributes(self) -> dict[str, int | None] | None:
        """Keep the reported timer value read-only, including when paused."""
        state = self._state
        if self.entity_description.key != "timer_running" or state is None:
            return None
        return {"remaining_seconds": timer_remaining_seconds(state.values)}

    @property
    def available(self) -> bool:
        return self.cloud_available if self.entity_description.allow_offline else super().available

    @property
    def is_on(self) -> bool | None:
        state = self._state
        if state is None:
            return None
        if self.entity_description.key == "online":
            return state.online
        return as_bool(state.get(self.entity_description.value_key))
