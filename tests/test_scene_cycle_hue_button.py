"""Behaviour of the scene cycle button."""

import asyncio
import time

import pytest
from conftest import BLUEPRINTS
from homeassistant.util.yaml import load_yaml_dict

BLUEPRINT = "tmjssz/scene-cycle-hue-button.yaml"
TIMEOUT = 1  # Button press timeout in seconds
FLOOR = 3  # Lowest dimming brightness

# The commands of a Hue Smart button (ROM001) in the events of ZHA, from its ZHA quirk.
COMMANDS = {
    "short_press": "on_press",
    "short_release": "on_short_release",
    "long_press": "on_hold",
    "long_release": "on_long_release",
    "double_press": "on_double_press",
    "triple_press": "on_triple_press",
}


class Button:
    def __init__(self, home, device_id):
        self.home = home
        self.device_id = device_id

    def fire(self, event):
        self.home.hass.bus.async_fire(
            "zha_event", {"device_id": self.device_id, "command": COMMANDS[event]}
        )

    async def press(self, event="short_release"):
        self.fire(event)
        await self.home.idle()

    async def press_later(self):
        """Press after the button press timeout."""
        await asyncio.sleep(TIMEOUT + 0.1)
        await self.press()

    async def hold(self, seconds, release=True):
        """Hold the button: it repeats "long press" events until the release."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.fire("long_press")
            await asyncio.sleep(min(0.2, max(end - time.monotonic(), 0)))
        if release:
            self.fire("long_release")


@pytest.fixture
async def room(home):
    """Living room with two lights and three scenes. Returns a function that adds the automation."""
    home.lamp = await home.light("lamp", area="Living room")
    home.spot = await home.light("spot", area="Living room")
    home.star = await home.light("star")
    await home.scenes(one={"lamp": 50}, two={"lamp": 100}, three={"lamp": 200})
    await home.setup("counter", {"presses": {}})
    home.button = Button(home, "button")
    home.other_button = Button(home, "other button")

    async def start(**inputs):
        await home.automations(
            BLUEPRINT,
            test={
                "button": ["button"],
                "target_area": "living_room",
                "scene_state_counter_helper": "counter.presses",
                "scenes_default": ["scene.one", "scene.two", "scene.three"],
                "button_press_timeout": {"hours": 0, "minutes": 0, "seconds": TIMEOUT},
                "dim_duration": 1,
                **inputs,
            },
        )
        return home

    return start


# Button input


def _triggers(node):
    """All triggers, also those the actions wait for."""
    if isinstance(node, dict):
        if "platform" in node:
            yield node
        node = list(node.values())
    if isinstance(node, list):
        for value in node:
            yield from _triggers(value)


def test_only_offers_buttons_that_the_triggers_support():
    """Fixed in 2026.12.4: Hue Bridge buttons could be selected, but all triggers need ZHA."""
    blueprint = load_yaml_dict(str(BLUEPRINTS / "scene-cycle-hue-button.yaml"))
    selector = blueprint["blueprint"]["input"]["button"]["selector"]["device"]
    triggers = list(_triggers(blueprint))
    assert {trigger["event_type"] for trigger in triggers} == {"zha_event"}
    assert {trigger["event_data"]["command"] for trigger in triggers} <= set(COMMANDS.values())
    assert {device["integration"] for device in selector["filter"]} == {"zha"}
    assert {entity["integration"] for entity in selector["entity"]} == {"zha"}


async def test_several_buttons_continue_the_same_cycle(room):
    home = await room(button=["button", "other button"])
    await home.button.press()
    assert home.lamp.level == 50
    await home.other_button.press()
    assert home.lamp.level == 100
    await home.button.press_later()
    assert home.lamp.level is None


async def test_single_button_that_is_not_a_list(room):
    """Automations from before 2026.12.5 have the ID of one button."""
    home = await room(button="button")
    await home.other_button.press()
    assert home.lamp.level is None
    await home.button.press()
    assert home.lamp.level == 50


@pytest.mark.parametrize("name", ["button", "other_button"])
async def test_every_button_dims_until_its_own_release(room, name):
    home = await room(button=["button", "other button"], dim_duration=2)
    held, other = home.button, home.other_button
    if name == "other_button":
        held, other = other, held
    await _turn_on(home, "lamp", 50)
    await held.hold(0.4, release=False)
    other.fire("long_release")
    await held.hold(0.4)
    await home.idle()
    # Like with one button: 50 + 0.8 s * 126 per second = 151.
    assert 140 <= home.lamp.level <= 200


# Single press


async def test_cycles_through_the_scenes_and_starts_over(room):
    home = await room()
    levels = []
    for _ in range(4):
        await home.button.press()
        levels.append(home.lamp.level)
    assert levels == [50, 100, 200, 50]
    assert home.state("counter.presses") == "1"


async def test_press_after_the_timeout_turns_the_area_off(room):
    home = await room()
    await _turn_on(home, "star", 80)
    await home.button.press()
    await home.button.press_later()
    assert home.lamp.level is None
    assert home.star.level == 80  # Not in the area


async def test_first_press_ever_turns_lights_off_that_are_on(room):
    home = await room()
    await _turn_on(home, "lamp", 120)
    await home.button.press()
    assert home.lamp.level is None


async def test_first_scene_mode_always_starts_with_the_first_scene(room):
    home = await room(start_cycle_scene="first")
    await home.button.press()
    await home.button.press()
    await home.button.press_later()
    assert home.lamp.level is None
    await home.button.press_later()
    assert home.lamp.level == 50


async def test_last_active_mode_continues_with_the_next_scene(room):
    home = await room(start_cycle_scene="last_active")
    await home.button.press()
    await home.button.press()
    await home.button.press_later()
    assert home.lamp.level is None
    await home.button.press_later()
    assert home.lamp.level == 100
    await home.button.press()
    assert home.lamp.level == 200


async def test_last_active_then_first_mode_starts_over(room):
    home = await room(start_cycle_scene="last_active_then_first")
    await home.button.press()
    await home.button.press()
    await home.button.press_later()
    assert home.lamp.level is None
    await home.button.press_later()
    assert home.lamp.level == 100
    await home.button.press()
    assert home.lamp.level == 50


async def test_last_active_then_first_mode_moves_on_from_the_first_scene(room):
    home = await room(start_cycle_scene="last_active_then_first")
    await home.button.press()
    await home.button.press_later()
    await home.button.press_later()
    assert home.lamp.level == 50
    await home.button.press()
    assert home.lamp.level == 100


async def test_last_active_scene_survives_turning_on_and_off(room):
    """Fixed in 2026.12.3: on and off without a second press changed the last active scene."""
    home = await room(start_cycle_scene="last_active_then_first")
    await home.button.press()
    await home.button.press()
    for _ in range(2):
        await home.button.press_later()
        assert home.lamp.level is None
        await home.button.press_later()
        assert home.lamp.level == 100


@pytest.mark.parametrize("mode", ["first", "last_active", "last_active_then_first"])
async def test_fresh_counter_starts_with_the_first_scene(room, mode):
    home = await room(start_cycle_scene=mode)
    await home.button.press()
    assert home.lamp.level == 50


async def test_custom_actions(home, room):
    await room(
        action_turn_on=home.record("on"),
        action_cycle=home.record("cycle"),
        action_turn_off=home.record("off"),
        action_double_press=home.record("double"),
        action_triple_press=home.record("triple"),
    )
    await home.button.press()
    await home.button.press()
    await home.button.press_later()
    await home.button.press("double_press")
    await home.button.press("triple_press")
    assert home.events == ["on", "cycle", "off", "double", "triple"]
    assert home.lamp.level is None


async def test_ignores_other_buttons(room):
    home = await room()
    await home.button.press()
    await asyncio.sleep(TIMEOUT + 0.1)
    # Doesn't count as a press within the timeout either.
    await home.other_button.press()
    assert home.lamp.level == 50
    await home.button.press()
    assert home.lamp.level is None


# Long press: turn off all lights


async def test_long_press_turns_off_all_lights(room):
    home = await room(action_long_press="turn_off_all_lights")
    await _turn_on(home, "lamp", 100)
    await _turn_on(home, "star", 100)
    await home.button.hold(0.3)
    await home.idle()
    assert (home.lamp.level, home.star.level) == (None, None)


async def test_lights_that_stay_on_go_off_with_the_second_long_press(room):
    home = await room(action_long_press="turn_off_all_lights", off_keep_on_lights=["light.star"])
    group = await home.light("everything", brightness=100, members=["light.lamp", "light.star"])
    await _turn_on(home, "lamp", 100)
    await _turn_on(home, "star", 100)

    # Longer than one "long press" event, which must not count as a second long press.
    await home.button.hold(1)
    await home.idle()
    assert (home.lamp.level, home.star.level) == (None, 100)
    assert group.commands == []  # Would turn off the star as well

    await home.button.hold(0.3)
    await home.idle()
    assert home.star.level is None


# Long press: dim


async def test_dims_only_lights_that_are_on_until_the_release(room):
    home = await room(dim_duration=2)
    await _turn_on(home, "lamp", 50)
    await home.button.hold(0.8)
    await home.idle()
    # One transition to the maximum, stopped at the brightness reached by then:
    # 50 + 0.8 s * 126 per second = 151.
    assert home.lamp.levels[:1] == [255]
    assert home.lamp.commands[0][2] == pytest.approx(1.6, abs=0.1)
    assert 140 <= home.lamp.level <= 200
    assert home.spot.commands == []


async def test_dims_up_from_the_minimum_when_all_lights_are_off(room):
    home = await room(dim_duration=2)
    await home.button.hold(0.4)
    await home.idle()
    for light in (home.lamp, home.spot):
        assert light.levels[:2] == [FLOOR, 255]
        assert FLOOR < light.level < 130


async def test_dims_other_lights_only_while_the_area_is_off(room):
    home = await room(dim_duration=2, dim_when_off_lights=["light.star"])
    await _turn_on(home, "star", 50)
    await home.button.hold(0.4)
    await home.idle()
    assert 50 < home.star.level < 255
    assert home.lamp.commands == []

    await _turn_on(home, "lamp", 50)
    home.star.commands.clear()
    await home.button.hold(0.4)
    await home.idle()
    assert home.lamp.level > 50
    assert home.star.commands == []


async def test_blinks_at_the_maximum_and_stays_there_after_the_release(room):
    home = await room(dim_no_blink_lights=["light.spot"])
    await _turn_on(home, "lamp", 200)
    await _turn_on(home, "spot", 200)
    await home.button.hold(0.3)
    # Released right after the maximum was reached (0.2 s), so stop during the blinking.
    await home.idle()
    assert home.lamp.level == home.spot.level == 255
    assert 100 in home.lamp.levels
    assert set(home.spot.levels) == {255}


async def test_starts_over_from_the_minimum_while_still_held(room):
    home = await room()
    await _turn_on(home, "lamp", 200)
    holding = asyncio.create_task(home.button.hold(5, release=False))
    await home.until(lambda: FLOOR in home.lamp.levels)
    holding.cancel()
    assert home.lamp.levels == [255] + [100, 255] * 3 + [FLOOR]
    # Released during the pause at the minimum.
    home.button.fire("long_release")
    await home.idle()
    assert home.lamp.level == FLOOR


async def test_starts_from_the_minimum_when_already_at_the_maximum(room):
    home = await room()
    await _turn_on(home, "lamp", 255)
    home.button.fire("long_press")
    await home.until(lambda: home.lamp.commands)
    home.button.fire("long_release")
    await home.idle()
    assert home.lamp.levels == [FLOOR]


async def test_lost_release_event_stops_dimming(room):
    home = await room(dim_duration=10)
    await _turn_on(home, "lamp", 50)
    await home.button.hold(0.3, release=False)
    await home.idle()  # Counts as released 1.5 s after the last "long press" event
    assert 50 < home.lamp.level < 150


async def test_button_works_again_after_a_long_press(room):
    home = await room()
    await _turn_on(home, "lamp", 50)
    await home.button.hold(0.2)
    await home.idle()
    await home.button.press_later()
    assert home.lamp.level is None


async def _turn_on(home, name, brightness):
    """Turn on a light by hand, without recording it as a command of the automation."""
    await home.hass.services.async_call(
        "light", "turn_on", {"entity_id": f"light.{name}", "brightness": brightness}, blocking=True
    )
    getattr(home, name).commands.clear()
