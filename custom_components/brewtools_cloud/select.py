"""Heater regulation mode and the confirmed temperature source it compares."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsControlEntity
from .models import REGULATION_SOURCES

PARALLEL_UPDATES = 0
HEATER_MODES = ("auto", "mash", "manual")
HEATER_MODE = SelectEntityDescription(
    key="heater_mode", translation_key="heater_mode", options=list(HEATER_MODES),
    icon="mdi:radiator",
)
ACTIVE_TEMPERATURE_SENSOR = SelectEntityDescription(
    key="active_temperature_sensor", translation_key="active_temperature_sensor",
    options=list(REGULATION_SOURCES), icon="mdi:thermometer-check",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Expose the observed regulation mode and Tank / Pump source selectors."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities([
        BrewtoolsHeaterMode(coordinator, HEATER_MODE),
        BrewtoolsActiveTemperatureSensor(coordinator, ACTIVE_TEMPERATURE_SENSOR),
    ])


class BrewtoolsHeaterMode(BrewtoolsControlEntity, SelectEntity):
    """Change regulation within an existing authorized manual brewing session."""

    entity_description: SelectEntityDescription

    @property
    def current_option(self) -> str | None:
        state = self._state
        mode = state.get("heaterControlMode") if state is not None else None
        if isinstance(mode, bool) or not isinstance(mode, int) or mode not in range(len(HEATER_MODES)):
            return None
        return HEATER_MODES[mode]

    async def async_select_option(self, option: str) -> None:
        if option not in HEATER_MODES:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_option"
            )
        await self._async_command("heater_mode", HEATER_MODES.index(option))


class BrewtoolsActiveTemperatureSensor(BrewtoolsControlEntity, SelectEntity):
    """Select the source on the brewer; never just change the displayed reading."""

    entity_description: SelectEntityDescription

    @property
    def current_option(self) -> str | None:
        state = self._state
        return state.regulation_source if state is not None else None

    @property
    def available(self) -> bool:
        # Clicking an already active Cloud temperature card opens its editor.
        # Knowing the actual source is necessary to choose the correct action.
        return super().available and self.current_option is not None

    async def async_select_option(self, option: str) -> None:
        if option not in REGULATION_SOURCES:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_temperature_sensor"
            )
        await self._async_command("active_temperature_sensor", option)
