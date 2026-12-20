"""Appliance Combiner: one device from a power switch, IR commands and an off timer."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .appliance import Appliance
from .const import CONF_HIDDEN, CONF_POWER_SENSOR, CONF_POWER_SWITCH, DOMAIN

PLATFORMS = [Platform.BUTTON, Platform.CLIMATE, Platform.NUMBER, Platform.SENSOR, Platform.SWITCH]


def _parts(config: dict) -> list[str]:
    """The entities this appliance is made of, which it hides."""
    return [entity for entity in (config.get(CONF_POWER_SWITCH), config.get(CONF_POWER_SENSOR)) if entity]


def _sync_hidden(hass: HomeAssistant, entry: ConfigEntry, wanted: list[str]) -> None:
    """Hide the parts in use; un-hide what this entry hid but no longer uses.

    Only entities that were visible are hidden, and only those are un-hidden
    later, so a choice made by hand in the entity settings is never undone.
    """
    registry = er.async_get(hass)
    hidden = set(entry.data.get(CONF_HIDDEN, []))
    for entity_id in hidden - set(wanted):
        entity = registry.async_get(entity_id)
        if entity and entity.hidden_by == er.RegistryEntryHider.INTEGRATION:
            registry.async_update_entity(entity_id, hidden_by=None)
        hidden.discard(entity_id)
    for entity_id in wanted:
        entity = registry.async_get(entity_id)
        if entity and entity.hidden_by is None:
            registry.async_update_entity(entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
            hidden.add(entity_id)
    if hidden != set(entry.data.get(CONF_HIDDEN, [])):
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HIDDEN: sorted(hidden)})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    appliance = Appliance(hass, entry)
    entry.runtime_data = appliance
    _sync_hidden(hass, entry, _parts(appliance.config))
    await appliance.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Show the parts again when the appliance is deleted, and drop its saved timer."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
    registry = er.async_get(hass)
    for entity_id in entry.data.get(CONF_HIDDEN, []):
        entity = registry.async_get(entity_id)
        if entity and entity.hidden_by == er.RegistryEntryHider.INTEGRATION:
            registry.async_update_entity(entity_id, hidden_by=None)
