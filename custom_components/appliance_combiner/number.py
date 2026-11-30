"""How long the appliance stays on before it turns itself off."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ApplianceEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([AutoOffNumber(entry.runtime_data)])


class AutoOffNumber(ApplianceEntity, NumberEntity):
    _attr_name = "Auto off after"
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = 0
    _attr_native_max_value = 720
    _attr_native_step = 5
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.SLIDER
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, appliance) -> None:
        super().__init__(appliance, "auto_off")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> float:
        return self.appliance.auto_off_minutes

    async def async_set_native_value(self, value: float) -> None:
        await self.appliance.async_set_auto_off(int(value))
