"""The triggers of a Hue Smart button (ROM001), fired by a test event."""

import voluptuous as vol
from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger

EVENT = "fake_zha_button"

# From the ZHA quirk of the ROM001. An unknown type fails, like in real ZHA.
TYPES = [
    "remote_button_short_press",
    "remote_button_short_release",
    "remote_button_long_press",
    "remote_button_long_release",
    "remote_button_double_press",
    "remote_button_triple_press",
    "remote_button_quadruple_press",
    "remote_button_quintuple_press",
]

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {vol.Required("type"): vol.In(TYPES), vol.Required("subtype"): "turn_on"}
)


async def async_attach_trigger(hass, config, action, trigger_info):
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            "platform": "event",
            "event_type": EVENT,
            "event_data": {"device_id": config["device_id"], "type": config["type"]},
        }
    )
    return await event_trigger.async_attach_trigger(
        hass, event_config, action, trigger_info, platform_type="device"
    )
