"""Runs the blueprints in a real Home Assistant core with fake lights and a fake button.

Plain Home Assistant instead of pytest-homeassistant-custom-component, because
that package is tied to one Home Assistant release and lags behind.
"""

import asyncio
import shutil
import sys
import time
from pathlib import Path
from types import MappingProxyType

import pytest
from homeassistant import loader
from homeassistant.bootstrap import async_load_base_functionality
from homeassistant.components.light import ColorMode, LightEntity, LightEntityFeature
from homeassistant.config_entries import ConfigEntries, ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

TESTS = Path(__file__).parent
BLUEPRINTS = TESTS.parent / "automations"

# Home Assistant imports custom integrations from this package. Importing it here
# makes every instance find the fake ZHA integration instead of the built-in one.
sys.path.insert(0, str(TESTS))
import custom_components  # noqa: E402, F401


class FakeLight(LightEntity):
    """Dimmable light that remembers every command it gets."""

    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_features = LightEntityFeature.TRANSITION

    def __init__(self, name, brightness, members):
        self.entity_id = f"light.{name}"
        self._attr_unique_id = name
        self._attr_name = name
        self._attr_is_on = brightness is not None
        self._attr_brightness = brightness
        if members:
            self._attr_extra_state_attributes = {"entity_id": members}
        self.commands = []

    async def async_turn_on(self, **kwargs):
        self._attr_is_on = True
        self._attr_brightness = kwargs.get("brightness", self._attr_brightness or 255)
        self.commands.append(("on", self._attr_brightness, kwargs.get("transition")))
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        self._attr_is_on = False
        self.commands.append(("off", None, kwargs.get("transition")))
        self.async_write_ha_state()

    @property
    def level(self):
        """Brightness, or None while the light is off."""
        return self._attr_brightness if self._attr_is_on else None

    @property
    def levels(self):
        """The brightness of every "on" command."""
        return [brightness for action, brightness, _ in self.commands if action == "on"]


class Home:
    """What the tests need from Home Assistant."""

    def __init__(self, hass):
        self.hass = hass
        self.events = []

    async def setup(self, domain, config):
        assert await async_setup_component(self.hass, domain, {domain: config})
        await self.hass.async_block_till_done()

    async def light(self, name, brightness=None, area=None, members=None):
        """Add a light. Without brightness it's off, with members it's a group."""
        await self.setup("light", [])
        light = FakeLight(name, brightness, members)
        await self.hass.data["light"].async_add_entities([light])
        if area:
            area_id = ar.async_get(self.hass).async_get_or_create(area).id
            er.async_get(self.hass).async_update_entity(light.entity_id, area_id=area_id)
        return light

    async def scenes(self, **scenes):
        """Add scenes: name={light name: brightness}."""
        await self.setup(
            "scene",
            [
                {
                    "name": name,
                    "entities": {
                        f"light.{light}": {"state": "on", "brightness": brightness}
                        for light, brightness in lights.items()
                    },
                }
                for name, lights in scenes.items()
            ],
        )

    async def automations(self, blueprint, **automations):
        """Add automations: name={blueprint inputs}. Only works once per test."""
        await self.setup(
            "automation",
            [
                {"id": name, "alias": name, "use_blueprint": {"path": blueprint, "input": inputs}}
                for name, inputs in automations.items()
            ],
        )
        for name in automations:
            assert self.state(f"automation.{name}") == "on", f"Automation {name} isn't running"

    def record(self, name):
        """Action that notes that it ran, for the inputs that take custom actions."""
        return [{"event": "test_action", "event_data": {"name": name}}]

    async def until(self, condition, timeout=5):
        """Wait until the condition is true."""
        end = time.monotonic() + timeout
        while not condition():
            assert time.monotonic() < end, "Timed out"
            await asyncio.sleep(0.01)

    async def idle(self, timeout=5):
        """Wait until all automations are done with their current run."""
        await asyncio.sleep(0.05)
        await self.until(
            lambda: all(
                not state.attributes.get("current")
                for state in self.hass.states.async_all("automation")
            ),
            timeout,
        )
        await asyncio.sleep(0.05)

    def state(self, entity_id):
        state = self.hass.states.get(entity_id)
        return state and state.state


@pytest.fixture
async def home(tmp_path, caplog):
    shutil.copytree(BLUEPRINTS, tmp_path / "blueprints" / "automation" / "tmjssz")
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    entity.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})
    await async_load_base_functionality(hass)
    home = Home(hass)

    @callback
    def action_ran(event):
        home.events.append(event.data["name"])

    hass.bus.async_listen("test_action", action_ran)
    await home.setup("homeassistant", {})
    await hass.async_start()
    yield home
    await hass.async_stop(force=True)

    # Template and action errors only show up in the log.
    problems = [
        record.getMessage()
        for record in caplog.records
        if record.levelname in ("WARNING", "ERROR", "CRITICAL")
        and record.name.startswith(
            ("homeassistant.components.automation", "homeassistant.helpers.template",
             "homeassistant.helpers.script", "homeassistant.components.blueprint")
        )
    ]
    assert not problems, problems


@pytest.fixture
def button(home):
    """The device ID of a fake Hue Smart button."""
    entry = ConfigEntry(
        data={}, discovery_keys=MappingProxyType({}), domain="zha", minor_version=1, options={},
        source="user", subentries_data=None, title="ZHA", unique_id=None, version=1,
    )
    home.hass.config_entries._entries[entry.entry_id] = entry
    return dr.async_get(home.hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("zha", "button")},
        manufacturer="Signify Netherlands B.V.", model="ROM001",
    ).id
