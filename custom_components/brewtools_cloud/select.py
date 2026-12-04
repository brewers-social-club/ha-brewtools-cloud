"""The heater regulation mode, distinct from the overall brewing mode."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import BrewtoolsCoordinator
from .entity import BrewtoolsControlEntity

PARALLEL_UPDATES = 0
HEATER_MODES = ("auto", "mash", "manual")
HEATER_MODE = SelectEntityDescription(
    key="heater_mode", translation_key="heater_mode", options=list(HEATER_MODES),
    icon="mdi:radiator",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Expose only the observed Auto / Mash / Manual heater selector."""
    coordinator: BrewtoolsCoordinator = entry.runtime_data
    async_add_entities([BrewtoolsHeaterMode(coordinator, HEATER_MODE)])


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
