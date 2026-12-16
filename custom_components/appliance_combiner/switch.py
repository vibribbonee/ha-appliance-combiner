"""The appliance as a switch, when it has no IR modes."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ApplianceEntity, register_turn_off_in


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    if not entry.runtime_data.modes:
        async_add_entities([ApplianceSwitch(entry.runtime_data)])
        register_turn_off_in()


class ApplianceSwitch(ApplianceEntity, SwitchEntity):
    _attr_name = None

    def __init__(self, appliance) -> None:
        super().__init__(appliance, "switch")

    @property
    def is_on(self) -> bool:
        return self.appliance.powered

    @property
    def extra_state_attributes(self) -> dict:
        return {"power": self.appliance.watts, "running": self.appliance.running,
                "turns_off_at": self.appliance.deadline}

    async def async_turn_on(self, **kwargs) -> None:
        await self.appliance.async_turn_on()

    async def async_turn_off(self, **kwargs) -> None:
        await self.appliance.async_turn_off()
