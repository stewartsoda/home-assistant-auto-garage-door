"""Configuration for Auto Garage Door."""

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_COVER,
    CONF_DAYS,
    CONF_DELAY,
    CONF_END,
    CONF_RETRIES,
    CONF_RETRY_INTERVAL,
    CONF_SENSOR,
    CONF_START,
    DEFAULTS,
    DOMAIN,
    WEEKDAYS,
)


def _number(minimum: int, maximum: int, unit: str | None = None):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            **({"unit_of_measurement": unit} if unit is not None else {}),
        )
    )


def _schema(values: dict[str, Any], include_cover: bool) -> vol.Schema:
    fields = {}
    if include_cover:
        fields[vol.Required(CONF_COVER)] = selector.EntitySelector(
            selector.EntitySelectorConfig(domain="cover")
        )
    fields[vol.Required(CONF_SENSOR, **(
        {"default": values[CONF_SENSOR]} if CONF_SENSOR in values else {}
    ))] = selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor"))
    for key, maximum, minimum, unit in (
        (CONF_DELAY, 86400, 0, "s"),
        (CONF_RETRIES, 20, 0, None),
        (CONF_RETRY_INTERVAL, 3600, 5, "s"),
    ):
        fields[vol.Required(key, default=values.get(key, DEFAULTS[key]))] = _number(
            minimum, maximum, unit
        )
    for key in (CONF_START, CONF_END):
        fields[vol.Required(key, default=values.get(key, DEFAULTS[key]))] = (
            selector.TimeSelector()
        )
    fields[vol.Required(CONF_DAYS, default=values.get(CONF_DAYS, WEEKDAYS))] = (
        selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=WEEKDAYS,
                multiple=True,
                translation_key="days",
                mode=selector.SelectSelectorMode.LIST,
            )
        )
    )
    return vol.Schema(fields)


def _clean(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: int(value) if key in (CONF_DELAY, CONF_RETRIES, CONF_RETRY_INTERVAL) else value
        for key, value in values.items()
    }


class GarageDoorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create one configuration per cover."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_COVER])
            self._abort_if_unique_id_configured()
            if not user_input.get(CONF_DAYS):
                errors[CONF_DAYS] = "no_days"
            else:
                state = self.hass.states.get(user_input[CONF_COVER])
                title = state.name if state else user_input[CONF_COVER]
                return self.async_create_entry(
                    title=f"Auto garage door {title}", data=_clean(user_input)
                )
        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}, True), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GarageDoorOptionsFlow()


class GarageDoorOptionsFlow(OptionsFlow):
    """Edit a door's settings."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            if not user_input.get(CONF_DAYS):
                errors[CONF_DAYS] = "no_days"
            else:
                return self.async_create_entry(data=_clean(user_input))
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(user_input if user_input is not None else current, False),
            errors=errors,
        )
