"""A plug + power reading + IR remote, combined into one appliance."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.core import ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.appliance_combiner.const import DOMAIN

PLUG = "switch.fan_plug"
POWER = "sensor.fan_plug_power"
REMOTE = "remote.ir"
CLIMATE = "climate.cooler"


@pytest.fixture
def devices(hass):
    """A plug that reports its new state, a power sensor, and a remote that records commands."""
    registry = er.async_get(hass)
    registry.async_get_or_create("switch", "demo", "plug", suggested_object_id="fan_plug")
    registry.async_get_or_create("sensor", "demo", "power", suggested_object_id="fan_plug_power")
    hass.states.async_set(PLUG, "off")
    hass.states.async_set(POWER, "0", {"device_class": "power", "unit_of_measurement": "W"})
    hass.states.async_set(REMOTE, "on")
    class Log(list):
        pass

    log = Log()

    async def plug(call: ServiceCall):
        log.append(("plug", call.service))
        hass.states.async_set(PLUG, "on" if call.service == "turn_on" else "off")

    async def send(call: ServiceCall):
        log.append(("ir", call.data.get("device"), call.data["command"]))

    def install():
        # Loading the integration sets up HA's switch component, which
        # registers the real services; put the fake plug back on top.
        hass.services.async_register("switch", "turn_on", plug)
        hass.services.async_register("switch", "turn_off", plug)
        hass.services.async_register("remote", "send_command", send)

    install()
    log.install = install
    hass.data["_test_devices"] = log
    return log


CONFIG = {
    "power_switch": PLUG, "power_sensor": POWER, "running_watts": 50,
    "remote": REMOTE, "remote_device": "cooler", "on_command": "on", "off_command": "off",
    "cool_command": "cool", "fan_command": "fan", "extra_commands": "swing, timer",
    "power_on_delay": 0, "power_off_delay": 0, "auto_off_minutes": 0,
}


async def _setup(hass, **changes):
    entry = MockConfigEntry(domain=DOMAIN, title="Cooler", data={**CONFIG, **changes})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.data["_test_devices"].install()
    return entry


async def test_set_up_from_the_form_and_parts_are_hidden(hass, devices):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {
        "name": "Cooler",
        "power": {"power_switch": PLUG, "power_sensor": POWER, "running_watts": 50},
        "remote": {"remote": REMOTE, "remote_device": "cooler", "on_command": "on", "off_command": "off",
                   "cool_command": "cool", "fan_command": "fan", "extra_commands": "swing",
                   "power_on_delay": 0, "power_off_delay": 0},
        "timer": {"auto_off_minutes": 60},
    })
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    devices.install()
    registry = er.async_get(hass)
    assert registry.async_get(PLUG).hidden_by == er.RegistryEntryHider.INTEGRATION
    assert registry.async_get(POWER).hidden_by == er.RegistryEntryHider.INTEGRATION
    assert hass.states.get(CLIMATE).attributes["hvac_modes"] == ["off", "cool", "fan_only"]
    assert hass.states.get("button.cooler_swing") is not None

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(PLUG).hidden_by is None, "shown again once the appliance is gone"


async def test_turning_on_powers_up_then_sends_the_remote_commands(hass, devices):
    await _setup(hass)
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": CLIMATE, "hvac_mode": "cool"},
                                   blocking=True)
    assert devices == [("plug", "turn_on"), ("ir", "cooler", "on"), ("ir", "cooler", "cool")]
    assert hass.states.get(CLIMATE).state == "cool"

    hass.states.async_set(POWER, "620")
    await hass.async_block_till_done()
    assert hass.states.get(CLIMATE).attributes["hvac_action"] == "cooling"
    hass.states.async_set(POWER, "3")
    await hass.async_block_till_done()
    assert hass.states.get(CLIMATE).attributes["hvac_action"] == "idle"

    devices.clear()
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": CLIMATE, "hvac_mode": "fan_only"},
                                   blocking=True)
    assert devices == [("ir", "cooler", "fan")], "already on: only the mode changes"

    devices.clear()
    await hass.services.async_call("climate", "turn_off", {"entity_id": CLIMATE}, blocking=True)
    assert devices == [("ir", "cooler", "off"), ("plug", "turn_off")], "the remote first, then the power"
    assert hass.states.get(CLIMATE).state == "off"

    await hass.services.async_call("button", "press", {"entity_id": "button.cooler_swing"}, blocking=True)
    assert devices[-1] == ("ir", "cooler", "swing")


async def test_off_timer_counts_from_each_start(hass, devices, freezer):
    await _setup(hass)
    await hass.services.async_call("number", "set_value", {"entity_id": "number.cooler_auto_off_after", "value": 60},
                                   blocking=True)
    assert hass.states.get("sensor.cooler_turns_off_at").state == "unknown", "nothing counts while off"

    hass.states.async_set(PLUG, "on")  # started some other way, e.g. its own button
    await hass.async_block_till_done()
    deadline = dt_util.parse_datetime(hass.states.get("sensor.cooler_turns_off_at").state)
    assert abs((deadline - dt_util.utcnow()).total_seconds() - 3600) < 5

    freezer.tick(timedelta(minutes=30))
    await hass.services.async_call("number", "set_value", {"entity_id": "number.cooler_auto_off_after", "value": 45},
                                   blocking=True)
    deadline = dt_util.parse_datetime(hass.states.get("sensor.cooler_turns_off_at").state)
    assert abs((deadline - dt_util.utcnow()).total_seconds() - 2700) < 5, "a new duration counts from now"

    devices.clear()
    freezer.tick(timedelta(minutes=46))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert devices == [("ir", "cooler", "off"), ("plug", "turn_off")]
    assert hass.states.get(PLUG).state == "off"


async def test_a_restart_never_extends_the_timer(hass, devices, freezer):
    entry = await _setup(hass, auto_off_minutes=60)
    hass.states.async_set(PLUG, "on")
    await hass.async_block_till_done()
    first = hass.states.get("sensor.cooler_turns_off_at").state

    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(timedelta(minutes=20))
    hass.states.async_set(PLUG, "unavailable")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    devices.install()
    hass.states.async_set(PLUG, "on")  # reconnects
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cooler_turns_off_at").state == first

    # Home Assistant was down past the deadline: it turns off on the way up.
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(timedelta(minutes=50))
    devices.clear()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ("plug", "turn_off") in devices


async def test_without_mode_commands_it_is_a_switch(hass, devices):
    await _setup(hass, remote=None, cool_command=None, fan_command=None, extra_commands="")
    assert hass.states.get(CLIMATE) is None
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.cooler"}, blocking=True)
    assert hass.states.get(PLUG).state == "on"
    assert hass.states.get("switch.cooler").state == "on"


async def test_changing_parts_shows_the_old_ones_again(hass, devices):
    entry = await _setup(hass)
    registry = er.async_get(hass)
    assert registry.async_get(POWER).hidden_by == er.RegistryEntryHider.INTEGRATION
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {
        "power": {"power_switch": PLUG, "running_watts": 50},
        "remote": {"remote": REMOTE, "remote_device": "cooler", "cool_command": "cool",
                   "power_on_delay": 0, "power_off_delay": 0},
        "timer": {"auto_off_minutes": 0},
    })
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert registry.async_get(POWER).hidden_by is None, "no longer a part, so visible again"
    assert registry.async_get(PLUG).hidden_by == er.RegistryEntryHider.INTEGRATION


async def test_a_hand_hidden_entity_stays_hidden(hass, devices):
    registry = er.async_get(hass)
    registry.async_update_entity(POWER, hidden_by=er.RegistryEntryHider.USER)
    entry = await _setup(hass)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(POWER).hidden_by == er.RegistryEntryHider.USER


async def test_a_switch_that_has_not_loaded_yet_and_a_failed_attempt_do_not_block_setup(hass, devices):
    er.async_get(hass).async_get_or_create("switch", "demo", "late", suggested_object_id="late_plug")
    form = {"name": "Late", "power": {"power_switch": "switch.missing"}, "remote": {}, "timer": {}}
    first = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    first = await hass.config_entries.flow.async_configure(first["flow_id"], form)
    assert first["errors"] == {"base": "switch_missing"}
    # The first form is left open; a new attempt with a registered-but-not-loaded switch works.
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**form, "power": {"power_switch": "switch.late_plug"}})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Late"
    await hass.async_block_till_done()


async def test_turn_off_in_is_a_one_off_that_keeps_the_setting(hass, devices, freezer):
    await _setup(hass)
    hass.states.async_set(PLUG, "on")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cooler_turns_off_at").state == "unknown", "no standing timer set"

    await hass.services.async_call(DOMAIN, "turn_off_in", {"entity_id": CLIMATE, "minutes": 20}, blocking=True)
    deadline = dt_util.parse_datetime(hass.states.get("sensor.cooler_turns_off_at").state)
    assert abs((deadline - dt_util.utcnow()).total_seconds() - 1200) < 5
    assert hass.states.get("number.cooler_auto_off_after").state == "0", "the standing setting is untouched"

    await hass.services.async_call(DOMAIN, "turn_off_in", {"entity_id": CLIMATE, "minutes": 0}, blocking=True)
    assert hass.states.get("sensor.cooler_turns_off_at").state == "unknown", "0 cancels"

    await hass.services.async_call(DOMAIN, "turn_off_in", {"entity_id": CLIMATE, "minutes": 5}, blocking=True)
    devices.clear()
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert devices == [("ir", "cooler", "off"), ("plug", "turn_off")]


async def test_deleting_the_appliance_drops_its_saved_timer(hass, devices, hass_storage):
    entry = await _setup(hass)
    await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": CLIMATE, "hvac_mode": "cool"},
                                   blocking=True)
    await hass.async_block_till_done()
    key = f"{DOMAIN}.{entry.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_a_failing_remote_never_keeps_the_appliance_running(hass, devices):
    """A command that was never learned, or an offline IR blaster."""
    from homeassistant.exceptions import HomeAssistantError
    await _setup(hass)

    async def broken(call: ServiceCall):
        raise HomeAssistantError("command not learned")

    hass.services.async_register("remote", "send_command", broken)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("climate", "set_hvac_mode", {"entity_id": CLIMATE, "hvac_mode": "cool"},
                                       blocking=True)
    assert hass.states.get(PLUG).state == "on"
    assert hass.states.get(CLIMATE).state == "cool", "shows what is powered, so it can be turned off"

    await hass.services.async_call("climate", "turn_off", {"entity_id": CLIMATE}, blocking=True)
    assert hass.states.get(PLUG).state == "off", "off still cuts the power"


async def test_a_house_without_switches_is_told_what_to_add(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "no_switch"
