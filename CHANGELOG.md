# Changelog

All notable changes to the blueprints in this repository, newest first.

## 🔘 Scene Cycle Button (Philips Hue)

### 2026.12.2

New optional input **Independent lights** for lights that are switched on and off on their own, e.g. a decoration light with its own schedule:

- A single press ignores them. They don't count as "lights on" in the area, so if only they are on, the press turns on a scene. Turning the area off leaves them as they are.
- **Dim lights** dims them together with the other lights that are on, but doesn't turn them on when all lights are off.
- **Turn off all lights**: the first long press turns off all lights except these. Once no other light is on, the next long press turns them off too. Only single lights are turned off, no light groups, because a group that contains one of these lights (also nested in another group) would turn it off as well. The groups go off anyway once their lights are off.
- The **Turn off all lights** long press now waits until the button is released, so holding it longer doesn't count as a second long press.
- A single press now turns off the single lights of the area instead of the area itself, so independent lights in a light group of the area stay on.

Without independent lights, the button works as before.

### 2026.12.1

Reworked the **Dim lights** long press action:

- Dims only the lights in the area that are already on. Lights that are off stay off. If all lights are off, they turn on at minimum brightness and get brighter.
- Dims smoothly instead of in steps: each light gets one long transition towards maximum brightness, and all lights move at the same speed.
- Always gets brighter. At maximum brightness the lights blink three times with a short, soft dip. If the button is still held, dimming starts over from the minimum brightness after a short pause there.
- If all lights are already at maximum when the button is pressed, dimming starts directly from the minimum.
- Stops when the button is released, at the brightness reached by then. Also stops when the button stops sending "long press" events, so a lost release event no longer makes dimming run on.
- New input **Dimming duration** (default 5 s) for the time from minimum to maximum brightness.
- New optional input **Lights that should not blink** for lights that react slowly to quick brightness changes.
- Automation mode changed from `restart` to `single`, so the repeated "long press" events don't interrupt the running dimming.

### 2026.12.0

- Fixed an error on the first button press when the automation had never run before.
- Added `source_url`, so the blueprint can be re-imported in Home Assistant.

### 2025.1.0

- New option for **Start scene cycle with**: *Last active scene + then first scene*. The cycle starts with the last active scene, and the next press starts over with the first scene.

### 2024.10.1

- New optional custom actions for a single button press: when the lights are turned on, when switching to the next scene, and when the lights are turned off.

### 2024.10.0

- Renamed the blueprint to *Scene Cycle Button (Philips Hue)*, because it only works with Philips Hue Smart buttons.
- New inputs: target **area**, **counter helper** for the number of presses in a row, the **scenes** to cycle through, and whether to start the cycle with the first or the last active scene.
- Actions for long, double and triple press.
- Long press dims all lights in the area instead of a single light.

### Initial version (2024-07-21)

- First version of the scene cycle button blueprint.

## 🕒 Time-based Scene Trigger Sensor

### 2026.12.0

- Each automation now stores its own snapshot scene (`scene.active_scene_<automation>`) instead of a shared `scene.active_scene`, so multiple automations no longer overwrite each other.
- An unavailable or non-numeric illuminance sensor counts as "dark", so the lights still turn on.
- Both override modes are checked the same way.
- Added `source_url`, so the blueprint can be re-imported in Home Assistant.

### 2025.1.0

- Fixed the timer sometimes not starting during the day when daylight scene entities were on, which left the lights on indefinitely.

### 2024.10.1

- New input boolean helper to control whether the automation is active. The automation only reacts to triggers while it is **off**.

### 2024.10.0

- First version: activates scenes based on a trigger sensor, the time of day and the illuminance level, with day and night scenes and optional scene combinations for specific times of the day.
