"""Behaviour of the vacation lights."""

import pytest
from vacation import ROOMS, Vacation, room


@pytest.fixture
async def vacation(home, request):
    """December, 15:00, vacation mode on. Change it with parametrize(indirect)."""
    when, mode = getattr(request, "param", ("2026-12-01T15:00", True))
    with Vacation.clock(home, when) as vacation:
        await vacation.prepare(mode)
        yield vacation


def at(when, mode=True):
    return pytest.mark.parametrize("vacation", [(when, mode)], indirect=True)


async def test_a_week(vacation):
    """Every evening the three rooms in this order, within their times."""
    await vacation.start()
    days = []
    for _ in range(7):
        await vacation.until("15:00")
        for lamp in vacation.lamps.values():
            lamp.commands.clear()
        day = await vacation.evening()
        assert [room for room, _, _ in day] == ROOMS
        (_, kitchen, kitchen_for), (_, living, living_for), (_, bedroom, bedroom_for) = day
        assert 18 * 60 <= kitchen <= 18 * 60 + 45 and 30 <= kitchen_for <= 60
        assert 20 * 60 <= living <= 20 * 60 + 30 and 60 <= living_for <= 90
        assert 22 * 60 + 15 <= bedroom <= 22 * 60 + 45 and 10 <= bedroom_for <= 25
        scenes = [vacation.lamps[room].levels for room in ROOMS]
        assert all(len(levels) == 1 for levels in scenes)
        days.append(list(zip(day, scenes)))
    # Not the same every day: neither the times nor the scenes.
    for room in range(3):
        assert len({day[room][0][1] for day in days}) > 3
        assert len({day[room][0][2] for day in days}) > 3
        assert len({day[room][1][0] for day in days}) == 2


@at("2026-06-20T15:00")
async def test_waits_for_sunset(vacation):
    """In June the sun sets at 21:30, so the kitchen stays dark."""
    await vacation.start()
    day = await vacation.evening()
    assert "kitchen" not in [room for room, _, _ in day]
    assert day[-1][0] == "bedroom"
    assert all(start >= 21 * 60 + 20 for _, start, _ in day)


@at("2026-12-01T03:00")
async def test_goes_off_at_sunrise(vacation):
    await vacation.start(rooms=[room("kitchen", "07:00", "07:00", 300, 300)])
    ((name, start, minutes),) = await vacation.evening("12:00")
    assert (name, start) == ("kitchen", 7 * 60)
    assert 45 <= minutes <= 65  # Sunrise is at 07:55


@at("2026-12-01T21:00")
async def test_plan_goes_on_after_midnight(vacation):
    await vacation.start(rooms=[room("kitchen", "23:50", "00:10", 40, 40)])
    for _ in range(4):
        ((name, start, minutes),) = await vacation.evening("03:00")
        assert (name, minutes) == ("kitchen", 40)
        assert start >= 23 * 60 + 50 or start <= 10


async def test_overlapping_rooms_go_one_after_another(vacation):
    await vacation.start(
        rooms=[room("kitchen", "18:00", "18:00", 60, 60), room("living", "18:30", "18:30", 60, 60)]
    )
    (kitchen, living) = await vacation.evening()
    assert kitchen == ("kitchen", 18 * 60, 60)
    assert living[0] == "living"
    assert living[1] in (19 * 60, 19 * 60 + 1)
    assert living[1] + living[2] == 19 * 60 + 30


async def test_more_than_three_rooms(vacation):
    """The same room can also be in the list more than once."""
    names = ["kitchen", "living", "kitchen", "bedroom", "living", "bedroom"]
    await vacation.start(
        rooms=[room(name, f"{hour}:00", f"{hour}:20", 10, 30) for hour, name in enumerate(names, 17)]
    )
    evening = await vacation.evening()
    assert [name for name, _, _ in evening] == names
    assert [start // 60 for _, start, _ in evening] == [17, 18, 19, 20, 21, 22]


async def test_longest_duration_below_the_shortest(vacation):
    await vacation.start(rooms=[room("kitchen", "18:00", "18:45", 20, 10)])
    ((_, _, minutes),) = await vacation.evening()
    assert minutes == 20


async def test_turns_off_lights_left_on_in_other_rooms(vacation):
    await vacation.start()
    await vacation.call("light.turn_on", "light.bedroom")
    await vacation.until_on("kitchen")


async def test_turning_the_mode_off_keeps_the_lights(vacation):
    await vacation.start()
    await vacation.until_on("living")
    await vacation.mode("off")
    assert vacation.on() == {"living"}
    assert vacation.hass.states.get("automation.lights").attributes["current"] == 0
    await vacation.until("23:59")
    assert vacation.on() == {"living"}


async def test_turning_the_mode_on_during_the_plan(vacation):
    """The lights go on within a minute, even if the start of the room is over."""
    await vacation.start()
    await vacation.until_on("living")
    await vacation.mode("off")
    await vacation.call("light.turn_off", "light.living")
    await vacation.mode("on")
    await vacation.wait(minutes=1)
    assert vacation.on() == {"living"}


@at("2026-12-01T15:00", mode=False)
async def test_does_nothing_while_the_mode_is_off(vacation):
    await vacation.start()
    assert await vacation.evening() == []


@at("2026-12-01T21:00")
async def test_lights_go_on_after_a_start_during_the_plan(vacation):
    await vacation.boot()
    assert vacation.on() == {"living"}


@at("2026-12-01T19:50")
async def test_lights_go_off_if_their_time_ended_before_the_start(vacation):
    await vacation.call("light.turn_on", "light.kitchen")
    await vacation.boot()
    assert vacation.on() == set()


@at("2026-12-01T19:50", mode=False)
async def test_start_leaves_the_lights_alone_while_the_mode_is_off(vacation):
    await vacation.call("light.turn_on", "light.kitchen")
    await vacation.boot()
    assert vacation.on() == {"kitchen"}
