"""Constants for the Auto Garage Door integration."""

DOMAIN = "auto_garage_door"
PLATFORMS = ["switch"]

CONF_COVER = "cover"
CONF_SENSOR = "sensor"
CONF_DELAY = "delay"
CONF_START = "start_time"
CONF_END = "end_time"
CONF_DAYS = "days"
CONF_RETRIES = "retries"
CONF_RETRY_INTERVAL = "retry_interval"

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEFAULTS = {
    CONF_DELAY: 300,
    CONF_START: "00:00:00",
    CONF_END: "00:00:00",
    CONF_DAYS: WEEKDAYS,
    CONF_RETRIES: 3,
    CONF_RETRY_INTERVAL: 30,
}
