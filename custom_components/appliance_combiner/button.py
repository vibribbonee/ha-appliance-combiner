"""A button for each extra IR command."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import slugify

from .entity import ApplianceEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    appliance = entry.runtime_data
    async_add_entities(CommandButton(appliance, command) for command in appliance.extra_commands)


class CommandButton(ApplianceEntity, ButtonEntity):
    _attr_icon = "mdi:remote"

    def __init__(self, appliance, command: str) -> None:
        super().__init__(appliance, f"command_{slugify(command)}")
        self._command = command
        self._attr_name = command.replace("_", " ").capitalize()

    @property
    def available(self) -> bool:
        return self.appliance.hass.states.get(self.appliance.remote) is not None

    async def async_press(self) -> None:
        await self.appliance.async_send(self._command)
