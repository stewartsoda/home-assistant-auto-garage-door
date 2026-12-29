"""Schedule and verify automatic garage door closures."""

from datetime import datetime, time, timedelta
import logging

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COVER,
    CONF_DAYS,
    CONF_DELAY,
    CONF_END,
    CONF_RETRIES,
    CONF_RETRY_INTERVAL,
    CONF_SENSOR,
    CONF_START,
    DOMAIN,
    WEEKDAYS,
)

_LOGGER = logging.getLogger(__name__)


class GarageDoorController:
    """Control one cover using a separate open/closed sensor."""

    def __init__(self, hass, config):
        self.hass = hass
        self.config = config
        self.enabled = True
        self.next_action = None
        self._timer = None
        self._unsub = []
        self._listeners = []
        self._attempts = 0
        self._deferrals = 0
        self._in_flight = False
        self._stopped = False
        self._failed = False
        self._last_attempt = None

    @property
    def cover(self):
        return self.config[CONF_COVER]

    @property
    def sensor(self):
        return self.config[CONF_SENSOR]

    def add_listener(self, listener):
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _notify(self):
        for listener in self._listeners:
            listener()

    @callback
    def start(self):
        self._unsub.append(
            async_track_state_change_event(
                self.hass, [self.sensor, self.cover], self._state_changed
            )
        )
        boundaries = {
            time.fromisoformat(self.config[CONF_START]),
            time.fromisoformat(self.config[CONF_END]),
            time.min,
        }
        for boundary in boundaries:
            self._unsub.append(
                async_track_time_change(
                    self.hass, self._boundary, boundary.hour, boundary.minute, boundary.second
                )
            )
        self.evaluate()

    @callback
    def stop(self):
        self._stopped = True
        self._cancel_timer()
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()

    def _cancel_timer(self):
        if self._timer is not None:
            self._timer()
            self._timer = None
        self.next_action = None

    @callback
    def _state_changed(self, event):
        old = event.data.get("old_state")
        new = event.data.get("new_state")
        if old is not None and new is not None and old.state == new.state:
            return
        if event.data["entity_id"] == self.sensor:
            if new is not None and new.state == STATE_OFF and self._attempts:
                self.hass.bus.async_fire(
                    f"{DOMAIN}_closed",
                    {"entity_id": self.cover, "attempts": self._attempts},
                )
            if new is not None and new.state == STATE_OFF:
                self._attempts = 0
                self._deferrals = 0
                self._last_attempt = None
                self._failed = False
        self.evaluate()

    @callback
    def _boundary(self, _now):
        self.evaluate()

    @callback
    def set_enabled(self, enabled):
        if self.enabled == enabled:
            return
        self.enabled = enabled
        self._attempts = 0
        self._deferrals = 0
        self._last_attempt = None
        self._failed = False
        self.evaluate()

    def _window_start(self, now):
        now = dt_util.as_local(now)
        start = time.fromisoformat(self.config[CONF_START])
        end = time.fromisoformat(self.config[CONF_END])
        days = self.config[CONF_DAYS]
        if start == end:
            day = now.date()
            if WEEKDAYS[day.weekday()] not in days:
                return None
            # Consecutive all-day windows form one continuous window.
            for _ in range(len(WEEKDAYS) - 1):
                previous = day - timedelta(days=1)
                if WEEKDAYS[previous.weekday()] not in days:
                    break
                day = previous
            return dt_util.start_of_local_day(day)
        for day in (now.date(), now.date() - timedelta(days=1)):
            if WEEKDAYS[day.weekday()] not in days:
                continue
            beginning = dt_util.start_of_local_day(day).replace(
                hour=start.hour, minute=start.minute, second=start.second
            )
            end_day = day if end > start else day + timedelta(days=1)
            ending = dt_util.start_of_local_day(end_day).replace(
                hour=end.hour, minute=end.minute, second=end.second
            )
            if beginning <= now < ending:
                return beginning
        return None

    @callback
    def evaluate(self):
        self._cancel_timer()
        self._notify()
        if self._stopped or not self.enabled or self._in_flight or self._failed:
            return
        sensor = self.hass.states.get(self.sensor)
        if sensor is None or sensor.state != STATE_ON:
            return
        now = dt_util.utcnow()
        window_start = self._window_start(now)
        if window_start is None:
            return
        due = max(sensor.last_changed, dt_util.as_utc(window_start)) + timedelta(
            seconds=self.config[CONF_DELAY]
        )
        if self._last_attempt is not None:
            due = max(
                due,
                self._last_attempt + timedelta(seconds=self.config[CONF_RETRY_INTERVAL]),
            )
        self.next_action = due
        self._timer = async_call_later(
            self.hass, max(0, (due - now).total_seconds()), self._fire
        )
        self._notify()

    async def _fire(self, _now):
        self._timer = None
        self.next_action = None
        sensor = self.hass.states.get(self.sensor)
        if (
            self._stopped
            or not self.enabled
            or sensor is None
            or sensor.state != STATE_ON
            or self._window_start(dt_util.utcnow()) is None
        ):
            self.evaluate()
            return
        cover = self.hass.states.get(self.cover)
        if self._attempts > self.config[CONF_RETRIES]:
            self._fail("not_closed")
            return
        if cover is None or cover.state != "open":
            # Do not send commands to a moving, unavailable, or conflicting cover.
            self._last_attempt = dt_util.utcnow()
            self._deferrals += 1
            if self._deferrals > self.config[CONF_RETRIES]:
                self._fail("cover_not_open")
                return
            self.next_action = self._last_attempt + timedelta(
                seconds=self.config[CONF_RETRY_INTERVAL]
            )
            self._timer = async_call_later(
                self.hass, self.config[CONF_RETRY_INTERVAL], self._fire
            )
            self._notify()
            return
        self._deferrals = 0
        self._attempts += 1
        self._last_attempt = dt_util.utcnow()
        self._in_flight = True
        try:
            await self.hass.services.async_call(
                "cover", "close_cover", {"entity_id": self.cover}, blocking=True
            )
        except Exception:
            _LOGGER.exception("Could not close garage door %s", self.cover)
        finally:
            self._in_flight = False
            self.evaluate()

    def _fail(self, reason):
        self._failed = True
        self.hass.bus.async_fire(
            f"{DOMAIN}_failed",
            {"entity_id": self.cover, "attempts": self._attempts, "reason": reason},
        )
        self._notify()
