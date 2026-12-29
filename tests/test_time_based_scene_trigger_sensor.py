"""Behaviour of the time-based scene trigger sensor."""

import pytest

BLUEPRINT = "tmjssz/time-based-scene-trigger-sensor.yaml"
SNAPSHOT = "scene.active_scene_test"


class Hallway:
    def __init__(self, home, lamp):
        self.home = home
        self.lamp = lamp

    def set(self, entity_id, state, **attributes):
        self.home.hass.states.async_set(entity_id, state, attributes)

    def sun(self, elevation):
        self.set("sun.sun", "above_horizon" if elevation >= 0 else "below_horizon", elevation=elevation)

    def illuminance(self, value):
        self.set("sensor.illuminance", value)

    async def motion(self, state):
        self.set("binary_sensor.motion", state)
        await self.home.idle()

    async def disable(self, state="on"):
        await self.home.hass.services.async_call(
            "input_boolean", f"turn_{state}", {"entity_id": "input_boolean.manual"}, blocking=True
        )
        await self.home.idle()

    async def timer_ends(self):
        await self.home.hass.services.async_call(
            "timer", "finish", {"entity_id": "timer.off"}, blocking=True
        )
        await self.home.idle()

    @property
    def timer(self):
        return self.home.state("timer.off")

    async def automation(self, **inputs):
        await self.home.automations(BLUEPRINT, test=self.inputs(**inputs))

    @staticmethod
    def inputs(**inputs):
        return {
            "trigger_sensor": "binary_sensor.motion",
            "timer": "timer.off",
            "is_disabled_input_boolean": "input_boolean.manual",
            "daylight_scenes": ["scene.day"],
            "trigger_illuminance_sensor": "sensor.illuminance",
            "nightlight_scenes": ["scene.night"],
            **inputs,
        }


@pytest.fixture
async def hallway(home):
    """Dark hallway during the day, no motion."""
    lamp = await home.light("lamp")
    home.porch = await home.light("porch")
    await home.scenes(day={"lamp": 200}, night={"lamp": 100, "porch": 100}, late={"lamp": 10}, party={"lamp": 255}, porch={"porch": 80})
    await home.setup("timer", {"off": {"duration": "00:01:00"}, "porch": {"duration": "00:01:00"}})
    await home.setup("input_boolean", {"manual": {"initial": False}})
    hallway = Hallway(home, lamp)
    hallway.sun(20)
    hallway.illuminance("1")
    for entity_id in ("binary_sensor.motion", "binary_sensor.late", "binary_sensor.party"):
        hallway.set(entity_id, "off")
    return hallway


@pytest.mark.parametrize(
    ("elevation", "illuminance", "level"),
    [
        (20, "1", 200),
        (20, "6.9", 200),
        (20, "7", None),  # Default threshold
        (20, "500", None),
        (20, "unavailable", 200),  # Counts as dark
        (20, "unknown", 200),
        (0, "1", 200),
        (-1, "1", 100),
        (-1, "500", 100),  # Illuminance only matters during the day
    ],
)
async def test_scene_for_sun_and_illuminance(hallway, elevation, illuminance, level):
    await hallway.automation()
    hallway.sun(elevation)
    hallway.illuminance(illuminance)
    await hallway.motion("on")
    assert hallway.lamp.level == level


@pytest.mark.parametrize(
    ("late", "party", "level"),
    [("off", "off", 200), ("on", "off", 10), ("off", "on", 255), ("on", "on", 10)],
)
async def test_extra_modes_override_day_and_night(hallway, late, party, level):
    await hallway.automation(
        override_1_tod="binary_sensor.late",
        override_1_scenes=["scene.late"],
        override_2_tod="binary_sensor.party",
        override_2_scenes=["scene.party"],
    )
    hallway.set("binary_sensor.late", late)
    hallway.set("binary_sensor.party", party)
    await hallway.motion("on")
    assert hallway.lamp.level == level


async def test_extra_mode_without_scenes_is_ignored(hallway):
    await hallway.automation(override_1_tod="binary_sensor.late")
    hallway.set("binary_sensor.late", "on")
    await hallway.motion("on")
    assert hallway.lamp.level == 200


async def test_lights_go_off_when_the_timer_ends(hallway):
    await hallway.automation()
    await hallway.motion("on")
    assert hallway.timer == "idle"
    assert hallway.home.state(SNAPSHOT) is not None
    await hallway.motion("off")
    assert hallway.timer == "active"
    assert hallway.lamp.level == 200
    await hallway.timer_ends()
    assert hallway.lamp.level is None
    assert hallway.home.state(SNAPSHOT) is None


async def test_motion_while_the_timer_runs_keeps_the_lights_on(hallway):
    await hallway.automation()
    await hallway.motion("on")
    await hallway.motion("off")
    await hallway.motion("on")
    assert hallway.timer == "idle"
    assert hallway.lamp.levels == [200]  # The scene isn't turned on again


async def test_timer_starts_when_the_lights_made_it_bright(hallway):
    """Fixed in 2025.1.0: the timer didn't start, so the lights stayed on."""
    await hallway.automation()
    await hallway.motion("on")
    hallway.illuminance("50")
    await hallway.motion("off")
    assert hallway.timer == "active"


async def test_after_sunset_turns_off_only_the_lights_of_the_day_scene(hallway):
    """The snapshot counts, not the scene that would be turned on now."""
    await hallway.automation()
    await hallway.motion("on")
    await hallway.motion("off")
    hallway.sun(-10)
    await hallway.timer_ends()
    assert hallway.lamp.level is None
    assert hallway.home.porch.commands == []


async def test_two_automations_keep_separate_snapshots(hallway):
    """Fixed in 2026.12.0: all automations shared one snapshot scene."""
    porch_only = {"trigger_sensor": "binary_sensor.party", "timer": "timer.porch"}
    await hallway.home.automations(
        BLUEPRINT,
        test=hallway.inputs(),
        porch=hallway.inputs(**porch_only, daylight_scenes=["scene.porch"]),
    )
    await hallway.motion("on")
    hallway.set("binary_sensor.party", "on")
    await hallway.home.idle()
    assert (hallway.lamp.level, hallway.home.porch.level) == (200, 80)
    await hallway.motion("off")
    await hallway.timer_ends()
    assert (hallway.lamp.level, hallway.home.porch.level) == (None, 80)


async def test_does_nothing_while_disabled(hallway):
    await hallway.automation()
    await hallway.disable()
    await hallway.motion("on")
    assert hallway.lamp.level is None
    await hallway.disable("off")
    await hallway.motion("off")
    await hallway.motion("on")
    assert hallway.lamp.level == 200


async def test_disabling_stops_the_timer_and_keeps_the_lights_on(hallway):
    await hallway.automation()
    await hallway.motion("on")
    await hallway.motion("off")
    await hallway.disable()
    assert hallway.timer == "idle"
    assert hallway.lamp.level == 200


async def test_ignores_other_timers(hallway):
    await hallway.automation()
    await hallway.motion("on")
    hallway.home.hass.bus.async_fire("timer.finished", {"entity_id": "timer.other"})
    await hallway.home.idle()
    assert hallway.lamp.level == 200
