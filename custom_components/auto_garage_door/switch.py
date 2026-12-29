"""Pause switch for an automatic garage door."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([GarageDoorSwitch(hass.data[DOMAIN][entry.entry_id], entry)])


class GarageDoorSwitch(RestoreEntity, SwitchEntity):
    """Enable or pause automatic closing."""

    _attr_should_poll = False
    _attr_icon = "mdi:garage"

    def __init__(self, controller, entry):
        self._controller = controller
        self._attr_name = entry.title
        self._attr_unique_id = f"{entry.entry_id}_enabled"

    @property
    def is_on(self):
        return self._controller.enabled

    @property
    def extra_state_attributes(self):
        due = self._controller.next_action
        return {
            "cover": self._controller.cover,
            "sensor": self._controller.sensor,
            "next_close_at": due.isoformat() if due else None,
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state == "off":
            self._controller.set_enabled(False)
        self.async_on_remove(self._controller.add_listener(self.async_write_ha_state))

    async def async_turn_on(self, **kwargs):
        self._controller.set_enabled(True)

    async def async_turn_off(self, **kwargs):
        self._controller.set_enabled(False)
