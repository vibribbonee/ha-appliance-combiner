"""When the off timer will turn the appliance off."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ApplianceEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([TurnsOffAtSensor(entry.runtime_data)])


class TurnsOffAtSensor(ApplianceEntity, SensorEntity):
    _attr_name = "Turns off at"
    _attr_icon = "mdi:timer-off-outline"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, appliance) -> None:
        super().__init__(appliance, "turns_off_at")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.appliance.deadline if self.appliance.powered else None
