<img src="custom_components/appliance_combiner/brand/icon.png" alt="" width="64" height="64" align="right">

# Appliance Combiner

Turn the parts of a "dumb" appliance into one proper device: the smart plug that powers it, its power reading, the infrared commands a remote has learned for it, and an off timer. Made for things like a portable air conditioner, a heater or a fan.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-appliance-combiner&category=integration)

## What you get

- **One main entity.** With mode commands (cool, heat, fan, dry, auto) it is a climate entity: pick Off, Cool or Fan on any thermostat card. Turning it on switches the plug, waits a moment, then sends the remote's on and mode commands. Turning it off sends the off command first, then cuts the power. Without mode commands it is a switch.
- **Running or idle** from the power reading, so it also knows when the appliance was started with its own remote.
- **Buttons** for other learned commands, such as swing or the appliance's own timer.
- **An off timer.** *Auto off after* (minutes) and *Turns off at*. The countdown starts each time the appliance is switched on; changing the duration while it runs starts a fresh countdown. A restart or a plug reconnecting never extends it, and if Home Assistant was down past the deadline, the appliance is turned off when it starts.
- **Turn off in…** The `appliance_combiner.turn_off_in` action turns it off once after a number of minutes (0 cancels), without changing *Auto off after*. Handy for voice: "turn the AC off in 45 minutes".
- **Tidy entity lists.** The plug and power sensor are hidden once they are part of the appliance, and shown again if you remove it or swap parts. Entities you hid yourself stay hidden.

## Setup

1. Install with the button above (or add the custom repository in the Marketplace, category Integration) and restart Home Assistant.
2. Add **Appliance Combiner** under **Settings → Devices & services** (it is a helper). Choose the power switch and, if you have them, its power sensor, a room temperature sensor, and a remote with learned commands (the device name and command names as you learned them).
3. Change anything later with **Configure**; the timer duration is also on the device page.

Commands are sent with Home Assistant's `remote.send_command`, so any remote integration that has learned the commands works (for example Broadlink).

## Contributing

Pull requests are welcome. Describe the change and how you tested it.

## License

[MIT](LICENSE)
