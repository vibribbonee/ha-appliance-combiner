"""Shared base for the entities of one appliance."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .appliance import Appliance
from .const import DOMAIN


def register_turn_off_in() -> None:
    """appliance_combiner.turn_off_in on the appliance's main entity (its climate or switch)."""
    entity_platform.async_get_current_platform().async_register_entity_service(
        "turn_off_in",
        {vol.Required("minutes"): vol.All(cv.positive_int, vol.Range(max=1440))},
        "async_turn_off_in",
    )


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

    async def async_turn_off_in(self, minutes: int) -> None:
        await self.appliance.async_turn_off_in(minutes)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.appliance.add_listener(self.async_write_ha_state))
