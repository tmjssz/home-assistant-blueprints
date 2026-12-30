"""A home with three rooms and a simulated clock, for the tests of the vacation blueprints."""

import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import time_machine
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, callback

BERLIN = ZoneInfo("Europe/Berlin")
MODE = "input_boolean.vacation"
MOTION = "binary_sensor.motion"
PAUSE = "timer.pause"
LIGHTS = "tmjssz/vacation-lights.yaml"
ALARM = "tmjssz/vacation-motion-alarm.yaml"
ROOMS = ["kitchen", "living", "bedroom"]


def room(name, earliest, latest, shortest, longest):
    """A room for the input of the vacation lights."""
    return {
        "name": name,
        "scenes": [f"scene.{name}_bright", f"scene.{name}_cozy"],
        "earliest_start": f"{earliest}:00",
        "latest_start": f"{latest}:00",
        "min_duration": shortest,
        "max_duration": longest,
    }


class Vacation:
    def __init__(self, home):
        self.home = home
        self.hass = home.hass
        self.lamps = {}
        self.history = []  # (time, entity ID, new state)

    @classmethod
    @contextmanager
    def clock(cls, home, when):
        """Let the time start at e.g. 2026-12-01T15:00 and skip the waiting."""
        loop = asyncio.get_running_loop()
        with time_machine.travel(0, tick=False) as clock:
            loop.set_clock(clock, datetime.fromisoformat(when).replace(tzinfo=BERLIN))
            yield cls(home)
            loop.stop_clock()

    async def prepare(self, mode):
        await self.hass.config.async_set_time_zone("Europe/Berlin")
        self.hass.config.latitude, self.hass.config.longitude = 52.5, 13.4
        await self.home.setup("sun", {})
        for room in ROOMS:
            self.lamps[room] = await self.home.light(room)
        # Every room has two scenes with different brightness.
        await self.home.scenes(
            **{f"{room}_{name}": {room: level} for room in ROOMS for name, level in (("bright", 200), ("cozy", 80))}
        )
        await self.home.setup("input_boolean", {"vacation": {"initial": mode}})
        await self.home.setup("timer", {"pause": {"duration": "01:00:00"}})
        self.hass.states.async_set(MOTION, "off")

        @callback
        def changed(event):
            new, old = event.data["new_state"], event.data["old_state"]
            if new and (not old or old.state != new.state):
                self.history.append((self.now, new.entity_id, new.state))

        self.hass.bus.async_listen("state_changed", changed)

    async def start(self, alarm=None, **lights):
        """Add the automations. Without inputs for the alarm there is only the lights automation."""
        automations = {"lights": self._automation(LIGHTS, self.lights_inputs(**lights))}
        if alarm is not None:
            automations["alarm"] = self._automation(ALARM, self.alarm_inputs(**alarm))
        await self.home.setup("automation", [{"id": name, "alias": name, **config} for name, config in automations.items()])
        for name in automations:
            assert self.home.state(f"automation.{name}") == "on", f"Automation {name} isn't running"

    async def boot(self, **lights):
        """Add the lights automation while Home Assistant starts."""
        self.hass.set_state(CoreState.starting)
        await self.start(**lights)
        self.hass.set_state(CoreState.running)
        self.hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await self.settle()

    @staticmethod
    def _automation(path, inputs):
        return {"use_blueprint": {"path": path, "input": inputs}}

    @staticmethod
    def lights_inputs(**inputs):
        return {
            "vacation_mode": MODE,
            "rooms": [
                room("kitchen", "18:00", "18:45", 30, 60),
                room("living", "20:00", "20:30", 60, 90),
                room("bedroom", "22:15", "22:45", 10, 25),
            ],
            **inputs,
        }

    @staticmethod
    def alarm_inputs(**inputs):
        def action(name, *variables):
            values = {variable: f"{{{{ {variable} }}}}" for variable in variables}
            return [{"event": "alarm", "event_data": {"name": name, **values}}]

        return {
            "vacation_mode": MODE,
            "motion_sensor": MOTION,
            "motion_actions": action("motion", "begin", "light"),
            "summary_actions": action("summary", "begin", "end", "quiet", "count", "seconds"),
            **inputs,
        }

    @property
    def now(self):
        return datetime.now(BERLIN)

    async def settle(self):
        """Give everything that is due time to finish."""
        await asyncio.sleep(0.6)

    async def wait(self, **duration):
        """Let time pass, e.g. minutes=5."""
        await asyncio.sleep(timedelta(**duration).total_seconds())
        await self.settle()

    async def until(self, time):
        """Let time pass until the clock shows e.g. 20:00 next."""
        hour, minute = map(int, time.split(":"))
        target = self.now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= self.now:
            target += timedelta(days=1)
        await asyncio.sleep(target.timestamp() - self.now.timestamp())
        await self.settle()

    async def until_on(self, *rooms):
        """Let time pass until only the lights of these rooms are on."""
        for _ in range(24 * 60):
            if self.on() == set(rooms):
                return
            await self.wait(minutes=1)
        raise AssertionError(f"{rooms} never on")

    async def call(self, action, entity_id):
        domain, service = action.split(".")
        await self.hass.services.async_call(domain, service, {"entity_id": entity_id}, blocking=True)
        await self.settle()

    async def mode(self, state):
        await self.call(f"input_boolean.turn_{state}", MODE)

    async def motion(self, state):
        self.hass.states.async_set(MOTION, state)
        await self.settle()

    def on(self):
        """The rooms whose lights are on."""
        return {room for room, lamp in self.lamps.items() if lamp.level is not None}

    async def evening(self, until="23:59"):
        """Run until this time and return when lights were on: [(room, start, minutes)]."""
        first = len(self.history)
        await self.until(until)
        started, result = {}, []
        for time, entity_id, state in self.history[first:]:
            domain, name = entity_id.split(".")
            if domain == "light" and state == "on":
                started[name] = time
            elif domain == "light" and name in started:
                start = started.pop(name)
                result.append((name, start.hour * 60 + start.minute, round((time - start).total_seconds() / 60)))
        assert not started, f"Still on: {started}"
        return result
