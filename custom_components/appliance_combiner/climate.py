"""The appliance as a climate entity, when it has IR mode commands."""
from __future__ import annotations

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ApplianceEntity, register_turn_off_in

_ACTIONS = {"cool": HVACAction.COOLING, "heat": HVACAction.HEATING, "fan_only": HVACAction.FAN,
            "dry": HVACAction.DRYING}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    if entry.runtime_data.modes:
        async_add_entities([ApplianceClimate(entry.runtime_data)])
        register_turn_off_in()


class ApplianceClimate(ApplianceEntity, ClimateEntity):
    _attr_name = None
    _attr_supported_features = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, appliance) -> None:
        super().__init__(appliance, "climate")

    @property
    def hvac_modes(self) -> list[HVACMode]:
        return [HVACMode.OFF, *(HVACMode(mode) for mode in self.appliance.modes)]

    @property
    def hvac_mode(self) -> HVACMode:
        if not self.appliance.powered:
            return HVACMode.OFF
        mode = self.appliance.mode if self.appliance.mode in self.appliance.modes else next(iter(self.appliance.modes))
        return HVACMode(mode)

    @property
    def hvac_action(self) -> HVACAction | None:
        if not self.appliance.powered:
            return HVACAction.OFF
        running = self.appliance.running
        if running is None:
            return None
        return _ACTIONS.get(self.hvac_mode, HVACAction.FAN) if running else HVACAction.IDLE

    def _sensor_unit(self) -> str:
        # The room sensor's own unit, so a Fahrenheit sensor isn't read as Celsius.
        state = self.hass.states.get(self.appliance.temperature_sensor or "") if self.hass else None
        unit = state.attributes.get("unit_of_measurement") if state else None
        return UnitOfTemperature.FAHRENHEIT if unit == UnitOfTemperature.FAHRENHEIT else UnitOfTemperature.CELSIUS

    if hasattr(ClimateEntity, "native_current_temperature"):
        # Home Assistant 2026.11 and later
        @property
        def native_temperature_unit(self) -> str:
            return self._sensor_unit()

        @property
        def native_current_temperature(self) -> float | None:
            return self.appliance.temperature
    else:
        @property
        def temperature_unit(self) -> str:
            return self._sensor_unit()

        @property
        def current_temperature(self) -> float | None:
            return self.appliance.temperature

    @property
    def extra_state_attributes(self) -> dict:
        return {"power": self.appliance.watts, "turns_off_at": self.appliance.deadline}

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.appliance.async_turn_off()
        else:
            await self.appliance.async_turn_on(str(hvac_mode))

    async def async_turn_on(self) -> None:
        await self.appliance.async_turn_on()

    async def async_turn_off(self) -> None:
        await self.appliance.async_turn_off()
