"""Constants for Appliance Combiner."""
from __future__ import annotations

DOMAIN = "appliance_combiner"

CONF_NAME = "name"
CONF_POWER_SWITCH = "power_switch"
CONF_POWER_SENSOR = "power_sensor"
CONF_RUNNING_WATTS = "running_watts"
CONF_TEMPERATURE_SENSOR = "temperature_sensor"
CONF_REMOTE = "remote"
CONF_REMOTE_DEVICE = "remote_device"
CONF_ON_COMMAND = "on_command"
CONF_OFF_COMMAND = "off_command"
CONF_EXTRA_COMMANDS = "extra_commands"
CONF_POWER_ON_DELAY = "power_on_delay"
CONF_POWER_OFF_DELAY = "power_off_delay"
CONF_AUTO_OFF_MINUTES = "auto_off_minutes"
CONF_HIDDEN = "hidden_entities"

# Mode commands: option key -> Home Assistant hvac mode.
MODE_COMMANDS = {
    "cool_command": "cool",
    "heat_command": "heat",
    "fan_command": "fan_only",
    "dry_command": "dry",
    "auto_command": "auto",
}
