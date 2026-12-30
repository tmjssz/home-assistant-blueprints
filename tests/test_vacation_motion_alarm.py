"""Behaviour of the vacation motion alarm."""

import pytest
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from vacation import PAUSE, Vacation

LIGHT = {"alarm_scene": "scene.living_cozy", "lights_automation": "automation.lights"}


@pytest.fixture
async def vacation(home, request):
    """December, noon, vacation mode on. Change it with parametrize(indirect)."""
    when, mode = getattr(request, "param", ("2026-12-01T12:00", True))
    with Vacation.clock(home, when) as vacation:
        await vacation.prepare(mode)
        vacation.alarms = []

        @callback
        def alarm(event):
            vacation.alarms.append(dict(event.data))

        home.hass.bus.async_listen("alarm", alarm)
        yield vacation


def at(when, mode=True):
    return pytest.mark.parametrize("vacation", [(when, mode)], indirect=True)


async def motion(vacation, **duration):
    await vacation.motion("on")
    await vacation.wait(**duration)
    await vacation.motion("off")


def names(vacation):
    return [alarm["name"] for alarm in vacation.alarms]


def summary(vacation):
    """(quiet, count, minutes of motion, minutes from begin to end) of the last alarm."""
    data = vacation.alarms[-1]
    assert data["name"] == "summary"
    return data["quiet"], data["count"], round(data["seconds"] / 60), round((data["end"] - data["begin"]) / 60)


async def test_alarm_and_summary(vacation):
    await vacation.start(alarm={})
    await motion(vacation, minutes=2)
    assert names(vacation) == ["motion"]
    assert vacation.alarms[0]["begin"] == pytest.approx(vacation.now.timestamp() - 120, abs=5)
    await vacation.wait(minutes=4)
    assert names(vacation) == ["motion"]
    await vacation.wait(minutes=2)
    assert names(vacation) == ["motion", "summary"]
    assert summary(vacation) == (True, 1, 2, 2)


async def test_summary_is_optional(vacation):
    await vacation.start(alarm={"summary_actions": []})
    await motion(vacation, minutes=1)
    await vacation.wait(minutes=6)
    assert names(vacation) == ["motion"]


async def test_more_motion_belongs_to_the_same_alarm(vacation):
    await vacation.start(alarm={})
    for minutes in (1, 2, 3):
        await motion(vacation, minutes=minutes)
        await vacation.wait(minutes=4)
    assert names(vacation) == ["motion"]
    await vacation.wait(minutes=2)
    assert summary(vacation) == (True, 3, 6, 14)


async def test_motion_without_end(vacation):
    """There's a summary anyway, and the next motion is a new alarm."""
    await vacation.start(alarm={})
    await vacation.motion("on")
    await vacation.wait(minutes=29)
    assert names(vacation) == ["motion"]
    await vacation.wait(minutes=2)
    assert summary(vacation) == (False, 1, 30, 30)
    await vacation.motion("off")
    await vacation.motion("on")
    assert names(vacation) == ["motion", "summary", "motion"]


async def test_motion_again_and_again(vacation):
    """It never gets quiet, but the alarm ends after the longest duration."""
    await vacation.start(alarm={})
    for _ in range(7):
        await motion(vacation, minutes=1)
        await vacation.wait(minutes=4)
    assert names(vacation) == ["motion", "summary"]
    assert summary(vacation) == (False, 7, 6, 30)


async def test_own_times(vacation):
    await vacation.start(alarm={"quiet_minutes": 1, "max_minutes": 3})
    await motion(vacation, seconds=10)
    await vacation.wait(seconds=65)
    assert summary(vacation) == (True, 1, 0, 0)
    await vacation.motion("on")
    await vacation.wait(minutes=3, seconds=5)
    assert summary(vacation) == (False, 1, 3, 3)


@at("2026-12-01T12:00", mode=False)
async def test_no_alarm_while_the_mode_is_off(vacation):
    await vacation.start(alarm=LIGHT)
    await motion(vacation, minutes=1)
    await vacation.wait(minutes=6)
    assert vacation.alarms == []


# The light


async def test_no_light_during_the_day(vacation):
    await vacation.start(alarm=LIGHT)
    await vacation.motion("on")
    assert vacation.alarms[0]["light"] is False
    assert vacation.on() == set()


@at("2026-12-01T17:00")
async def test_no_light_without_scene(vacation):
    await vacation.start(alarm={})
    await vacation.motion("on")
    assert vacation.alarms[0]["light"] is False
    assert vacation.on() == set()


@pytest.mark.parametrize("lights_automation", ["", "automation.lights"])
@at("2026-12-01T17:00")
async def test_light_in_the_dark(vacation, lights_automation):
    await vacation.start(alarm={**LIGHT, "lights_automation": lights_automation})
    await motion(vacation, minutes=1)
    assert vacation.alarms[0]["light"] is True
    assert vacation.on() == {"living"}
    await vacation.wait(minutes=4)
    assert vacation.on() == {"living"}
    await vacation.wait(minutes=2)
    assert vacation.on() == set()


@at("2026-12-01T17:00")
async def test_leaves_the_vacation_lights_alone(vacation):
    await vacation.start(alarm=LIGHT)
    await vacation.until_on("kitchen")
    await motion(vacation, minutes=1)
    assert vacation.alarms[0]["light"] is False
    assert vacation.on() == {"kitchen"}
    await vacation.wait(minutes=6)
    assert names(vacation) == ["motion", "summary"]
    assert vacation.on() == {"kitchen"}


@at("2026-12-01T19:58")
async def test_vacation_lights_take_over_the_light(vacation):
    """The living room is next in the plan during the alarm, so its light stays on."""
    await vacation.start(alarm=LIGHT)
    await vacation.motion("on")
    assert vacation.alarms[0]["light"] is True
    for _ in range(8):  # Motion every 4 minutes, so the alarm goes on
        await vacation.motion("off")
        await vacation.wait(minutes=4)
        await vacation.motion("on")
    await vacation.motion("off")
    await vacation.wait(minutes=6)
    assert names(vacation) == ["motion", "summary"]
    assert vacation.on() == {"living"}


@at("2026-12-01T17:00")
async def test_coming_home_during_an_alarm(vacation):
    """Whoever turns the mode off keeps the light and gets no summary."""
    await vacation.start(alarm=LIGHT)
    await motion(vacation, minutes=1)
    await vacation.mode("off")
    await vacation.wait(minutes=10)
    assert names(vacation) == ["motion"]
    assert vacation.on() == {"living"}


# The pause


@at("2026-12-01T17:00")
async def test_pause(vacation):
    """The running alarm ends without a summary, and there is no new one until the timer ends."""
    await vacation.start(alarm={**LIGHT, "pause_timer": PAUSE})
    await motion(vacation, minutes=1)
    await vacation.call("timer.start", PAUSE)
    await vacation.wait(minutes=6)
    assert vacation.on() == set()
    await motion(vacation, minutes=1)
    await vacation.wait(minutes=30)
    assert names(vacation) == ["motion"]
    await vacation.wait(minutes=30)
    await motion(vacation, minutes=1)
    assert names(vacation) == ["motion", "motion"]


# Actions that don't work


@at("2026-12-01T17:00")
async def test_goes_on_if_the_actions_fail(vacation):
    def offline(call):
        raise HomeAssistantError("No connection")

    vacation.hass.services.async_register("notify", "phone", offline)
    vacation.home.expected_problems.append("No connection")
    await vacation.start(alarm={**LIGHT, "motion_actions": [{"action": "notify.phone"}]})
    await motion(vacation, minutes=1)
    assert vacation.on() == {"living"}
    await vacation.wait(minutes=6)
    assert vacation.on() == set()
    assert names(vacation) == ["summary"]


@at("2026-12-01T17:00")
async def test_goes_on_if_a_condition_in_the_actions_is_false(vacation):
    await vacation.start(alarm={**LIGHT, "motion_actions": [{"condition": "template", "value_template": "{{ false }}"}]})
    await motion(vacation, minutes=1)
    assert vacation.on() == {"living"}
    await vacation.wait(minutes=6)
    assert names(vacation) == ["summary"]
