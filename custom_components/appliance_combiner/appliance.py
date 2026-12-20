"""One appliance: a power switch, optional IR commands, and an off timer."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AUTO_OFF_MINUTES,
    CONF_EXTRA_COMMANDS,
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

_LOGGER = logging.getLogger(__name__)


def split_commands(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        items = value
    else:
        items = str(value or "").replace("\n", ",").split(",")
    return list(dict.fromkeys(item.strip() for item in items if str(item).strip()))


class Appliance:
    """Everything the entities of one appliance share."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        # Configure saves the whole form, so cleared fields really are gone.
        self.config = dict(entry.options) if entry.options else dict(entry.data)
        self._store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: set = set()
        self._unsub_deadline = None
        self.mode: str | None = None          # last chosen hvac mode while on
        self.auto_off_minutes: int = int(self.config.get(CONF_AUTO_OFF_MINUTES, 0) or 0)
        self.deadline: datetime | None = None
        self._busy = asyncio.Lock()

    # ---- configuration -------------------------------------------------
    @property
    def switch(self) -> str:
        return self.config[CONF_POWER_SWITCH]

    @property
    def power_sensor(self) -> str | None:
        return self.config.get(CONF_POWER_SENSOR) or None

    @property
    def temperature_sensor(self) -> str | None:
        return self.config.get(CONF_TEMPERATURE_SENSOR) or None

    @property
    def remote(self) -> str | None:
        return self.config.get(CONF_REMOTE) or None

    @property
    def modes(self) -> dict[str, str]:
        """hvac mode -> IR command, for the modes that have one."""
        return {mode: str(self.config[key]).strip() for key, mode in MODE_COMMANDS.items()
                if self.remote and str(self.config.get(key) or "").strip()}

    @property
    def extra_commands(self) -> list[str]:
        return split_commands(self.config.get(CONF_EXTRA_COMMANDS)) if self.remote else []

    # ---- state ---------------------------------------------------------
    @property
    def available(self) -> bool:
        state = self.hass.states.get(self.switch)
        return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)

    @property
    def powered(self) -> bool:
        state = self.hass.states.get(self.switch)
        return state is not None and state.state == STATE_ON

    @property
    def watts(self) -> float | None:
        state = self.hass.states.get(self.power_sensor) if self.power_sensor else None
        try:
            return float(state.state) if state else None
        except (TypeError, ValueError):
            return None

    @property
    def running(self) -> bool | None:
        """Drawing more than the threshold; None without a power sensor."""
        watts = self.watts
        if watts is None:
            return None
        return watts >= float(self.config.get(CONF_RUNNING_WATTS, 10) or 0)

    @property
    def temperature(self) -> float | None:
        state = self.hass.states.get(self.temperature_sensor) if self.temperature_sensor else None
        try:
            return float(state.state) if state else None
        except (TypeError, ValueError):
            return None

    def add_listener(self, listener):
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    # ---- commands ------------------------------------------------------
    async def async_send(self, command: str) -> None:
        if not self.remote or not command:
            return
        data = {"entity_id": self.remote, "command": command}
        if device := str(self.config.get(CONF_REMOTE_DEVICE) or "").strip():
            data["device"] = device
        await self.hass.services.async_call("remote", "send_command", data, blocking=True)

    async def async_turn_on(self, mode: str | None = None) -> None:
        async with self._busy:
            mode = mode or self.mode or next(iter(self.modes), None)
            failed: HomeAssistantError | None = None
            try:
                if not self.powered:
                    await self.hass.services.async_call("switch", "turn_on", {"entity_id": self.switch},
                                                        blocking=True)
                    # Give the appliance time to wake before it can hear the remote.
                    await asyncio.sleep(float(self.config.get(CONF_POWER_ON_DELAY, 0) or 0))
                    await self.async_send(str(self.config.get(CONF_ON_COMMAND) or "").strip())
                if mode and mode in self.modes:
                    await self.async_send(self.modes[mode])
            except HomeAssistantError as err:
                failed = err
            self.mode = mode
            await self._async_save()
        self._notify()
        if failed:
            raise HomeAssistantError(f"{self.entry.title}: {failed}") from failed

    async def async_turn_off(self) -> None:
        async with self._busy:
            if self.powered:
                try:
                    await self.async_send(str(self.config.get(CONF_OFF_COMMAND) or "").strip())
                    # Let it stop (fans, compressor) before cutting the power.
                    await asyncio.sleep(float(self.config.get(CONF_POWER_OFF_DELAY, 0) or 0))
                except HomeAssistantError as err:
                    # Off must always work: cut the power even if the remote failed.
                    _LOGGER.warning("%s: off command failed (%s), cutting the power", self.entry.title, err)
                await self.hass.services.async_call("switch", "turn_off", {"entity_id": self.switch}, blocking=True)
        self._notify()

    # ---- off timer -----------------------------------------------------
    async def async_set_auto_off(self, minutes: int) -> None:
        """Changing the duration while on starts a fresh countdown from now."""
        self.auto_off_minutes = max(0, int(minutes))
        if self.powered:
            self._set_deadline(self._from_now())
        await self._async_save()
        self._notify()

    async def async_turn_off_in(self, minutes: int) -> None:
        """One-off "turn off in N minutes" (0 cancels). The standing Auto off after setting stays as it is."""
        if not self.powered:
            raise ServiceValidationError(f"{self.entry.title} is off")
        minutes = max(0, int(minutes))
        self._set_deadline(dt_util.utcnow() + timedelta(minutes=minutes) if minutes else None)

    def _from_now(self) -> datetime | None:
        if not self.auto_off_minutes:
            return None
        return dt_util.utcnow() + timedelta(minutes=self.auto_off_minutes)

    @callback
    def _set_deadline(self, deadline: datetime | None) -> None:
        if self._unsub_deadline:
            self._unsub_deadline()
            self._unsub_deadline = None
        self.deadline = deadline
        if deadline is not None:
            self._unsub_deadline = async_track_point_in_utc_time(self.hass, self._deadline_reached, deadline)
        self.hass.async_create_task(self._async_save())
        self._notify()

    @callback
    def _deadline_reached(self, _now) -> None:
        self._unsub_deadline = None
        if self.powered:
            _LOGGER.debug("%s: off timer reached", self.entry.title)
            self.hass.async_create_task(self.async_turn_off())
        self.deadline = None
        self.hass.async_create_task(self._async_save())
        self._notify()

    @callback
    def _switch_changed(self, event: Event) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        was = old.state if old else None
        now = new.state if new else None
        if was == STATE_OFF and now == STATE_ON:
            # A real start: the countdown begins. Reconnects and restarts
            # (unavailable -> on) keep the deadline they already had.
            self._set_deadline(self._from_now())
        elif now == STATE_OFF and self.deadline is not None:
            self._set_deadline(None)
        elif now == STATE_ON and was in (None, STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._check_deadline()
        self._notify()

    @callback
    def _parts_changed(self, _event: Event) -> None:
        self._notify()

    @callback
    def _check_deadline(self) -> None:
        """After a restart or reconnect: act on a missed deadline, never extend one."""
        if not self.powered:
            return
        if self.deadline is None:
            if self.auto_off_minutes:
                self._set_deadline(self._from_now())
        elif self.deadline <= dt_util.utcnow():
            self._deadline_reached(None)
        elif self._unsub_deadline is None:
            self._set_deadline(self.deadline)

    # ---- lifecycle -----------------------------------------------------
    async def _async_save(self) -> None:
        await self._store.async_save({
            "mode": self.mode,
            "auto_off_minutes": self.auto_off_minutes,
            "deadline": self.deadline.isoformat() if self.deadline else None,
        })

    async def async_start(self) -> None:
        stored = await self._store.async_load() or {}
        self.mode = stored.get("mode") or self.mode
        if stored.get("auto_off_minutes") is not None:
            self.auto_off_minutes = int(stored["auto_off_minutes"])
        if stored.get("deadline"):
            self.deadline = dt_util.parse_datetime(stored["deadline"])
        watched = [entity for entity in (self.switch, self.power_sensor, self.temperature_sensor) if entity]
        self.entry.async_on_unload(async_track_state_change_event(self.hass, [self.switch], self._switch_changed))
        self.entry.async_on_unload(async_track_state_change_event(self.hass, watched, self._parts_changed))
        self.entry.async_on_unload(self._cancel)
        self._check_deadline()

    @callback
    def _cancel(self) -> None:
        if self._unsub_deadline:
            self._unsub_deadline()
            self._unsub_deadline = None
