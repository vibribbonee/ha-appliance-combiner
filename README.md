<img src="custom_components/appliance_combiner/brand/icon.png" alt="" width="64" height="64" align="right">

# Appliance Combiner

Turns a "dumb" appliance into one Home Assistant device: the smart plug that powers it, its power reading, the remote commands learned for it, and an off timer. For things like a portable air conditioner, a heater or a fan.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-appliance-combiner&category=integration)

![A portable AC made from a plug, a power sensor and a learned remote](docs/portable-ac.jpg)

## What you get

- **One control.** With mode commands (cool, heat, fan, dry, auto) it's a thermostat; without, a switch. On powers the plug, waits, then sends the remote's commands. Off sends the off command, then cuts the power, even if the remote fails.
- **Running or idle**, from the power reading, so it notices when someone used the appliance's own remote.
- **Buttons** for other learned commands, like swing.
- **Off timer.** *Auto off after* starts counting each time it's switched on. A restart never extends it.
- **Turn off in…** The `appliance_combiner.turn_off_in` action, for "turn the AC off in 45 minutes".
- The plug and power sensor are hidden from entity lists while they're part of the appliance.

## Setup

1. Install with the button above and restart Home Assistant.
2. **Settings → Devices & services → Add integration → Appliance Combiner.** Pick the plug, and if you have them, its power sensor, a temperature sensor and a remote.
3. Change it later with **Configure**.

Any remote that works with `remote.send_command` will do, for example Broadlink. Use the device and command names you learned.

## License

[MIT](LICENSE)
