"""Shared base for the entities of one appliance."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .appliance import Appliance
from .const import DOMAIN


class ApplianceEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, appliance: Appliance, key: str) -> None:
        self.appliance = appliance
        self._attr_unique_id = f"{appliance.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, appliance.entry.entry_id)}, name=appliance.entry.title,
            manufacturer="Appliance Combiner", model="Combined appliance",
        )

    @property
    def available(self) -> bool:
        return self.appliance.available

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.appliance.add_listener(self.async_write_ha_state))
