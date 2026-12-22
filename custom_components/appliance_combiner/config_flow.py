"""Set up an appliance from its parts, in one form."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .const import (
    CONF_AUTO_OFF_MINUTES,
    CONF_EXTRA_COMMANDS,
    CONF_NAME,
    CONF_OFF_COMMAND,
    CONF_ON_COMMAND,
    CONF_POWER_OFF_DELAY,
    CONF_POWER_ON_DELAY,
    CONF_POWER_SENSOR,
    CONF_POWER_SWITCH,
    CONF_REMOTE,
    CONF_REMOTE_DEVICE,
    CONF_RUNNING_WATTS,
    CONF_TEMPERATURE_SENSOR,
    DOMAIN,
    MODE_COMMANDS,
)

_TEXT = selector.TextSelector()
_SECONDS = selector.NumberSelector(selector.NumberSelectorConfig(
    min=0, max=30, step=0.5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX))


def _opt(key: str, current: dict, default=None):
    value = current.get(key, default)
    return vol.Optional(key, description={"suggested_value": value} if value not in (None, "") else None)


def _schema(current: dict, with_name: bool) -> vol.Schema:
    power = {
        vol.Required(CONF_POWER_SWITCH, default=current.get(CONF_POWER_SWITCH, vol.UNDEFINED)):
            selector.EntitySelector(selector.EntitySelectorConfig(domain="switch")),
        _opt(CONF_POWER_SENSOR, current): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="power")),
        vol.Optional(CONF_RUNNING_WATTS, default=current.get(CONF_RUNNING_WATTS, 10)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=5000, step=1, unit_of_measurement="W",
                                          mode=selector.NumberSelectorMode.BOX)),
        _opt(CONF_TEMPERATURE_SENSOR, current): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")),
    }
    remote = {
        _opt(CONF_REMOTE, current): selector.EntitySelector(selector.EntitySelectorConfig(domain="remote")),
        _opt(CONF_REMOTE_DEVICE, current): _TEXT,
        _opt(CONF_ON_COMMAND, current): _TEXT,
        _opt(CONF_OFF_COMMAND, current): _TEXT,
        **{_opt(key, current): _TEXT for key in MODE_COMMANDS},
        _opt(CONF_EXTRA_COMMANDS, current): _TEXT,
        vol.Optional(CONF_POWER_ON_DELAY, default=current.get(CONF_POWER_ON_DELAY, 2)): _SECONDS,
        vol.Optional(CONF_POWER_OFF_DELAY, default=current.get(CONF_POWER_OFF_DELAY, 2)): _SECONDS,
    }
    timer = {
        vol.Optional(CONF_AUTO_OFF_MINUTES, default=current.get(CONF_AUTO_OFF_MINUTES, 0)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=720, step=5, unit_of_measurement="min",
                                          mode=selector.NumberSelectorMode.BOX)),
    }
    fields: dict = {}
    if with_name:
        fields[vol.Required(CONF_NAME, default=current.get(CONF_NAME, ""))] = _TEXT
    fields[vol.Required("power")] = section(vol.Schema(power), {"collapsed": False})
    fields[vol.Required("remote")] = section(vol.Schema(remote), {"collapsed": not current.get(CONF_REMOTE)})
    fields[vol.Required("timer")] = section(vol.Schema(timer), {"collapsed": False})
    return vol.Schema(fields)


def _flatten(user_input: dict) -> dict:
    flat = {}
    for key, value in user_input.items():
        if isinstance(value, dict):
            flat.update({k: v for k, v in value.items() if v not in (None, "")})
        elif value not in (None, ""):
            flat[key] = value
    return flat


class ApplianceCombinerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is None and not self.hass.states.async_entity_ids("switch") and not any(
            e.domain == "switch" for e in er.async_get(self.hass).entities.values()
        ):
            return self.async_abort(reason="no_switch")
        if user_input is not None:
            data = _flatten(user_input)
            name = str(data.pop(CONF_NAME, "")).strip()
            switch = data[CONF_POWER_SWITCH]
            state = self.hass.states.get(switch)
            # Registered counts too: right after a restart a Zigbee or MQTT
            # switch can exist before its first state arrives.
            if state is None and er.async_get(self.hass).async_get(switch) is None:
                errors["base"] = "switch_missing"
            else:
                # Claim the switch only once it checks out, and never let an
                # earlier unfinished form block this one.
                await self.async_set_unique_id(switch, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                fallback = state.name if state else switch.split(".", 1)[1].replace("_", " ").title()
                return self.async_create_entry(title=name or fallback, data=data)
        return self.async_show_form(step_id="user", data_schema=_schema(_flatten(user_input or {}), True),
                                    errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ApplianceCombinerOptionsFlow()


class ApplianceCombinerOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=_flatten(user_input))
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(current, False))
