# Auto Garage Door for Home Assistant

Automatically close a garage door that has been left open. Copy
`custom_components/auto_garage_door` into your Home Assistant configuration's
`custom_components` directory, restart Home Assistant, then add **Auto Garage Door**
under **Settings → Devices & services → Add integration**. Add one instance per
cover; change its settings with **Configure**.

| Option | Meaning |
|---|---|
| Garage door cover | The `cover` entity to close |
| Door sensor | A `binary_sensor` whose `on` state means open and `off` means closed |
| Close after being open for | Delay in seconds (default 300) |
| Active from / until, days | Local time window; overnight windows belong to the day they start. Equal times mean all day. If already open at the window start, the delay starts then |
| Additional attempts / retry interval | Number of retries after the first command (default 3) and seconds between attempts (default 30) |

Each instance has a switch to pause automatic closing; its `next_close_at`
attribute shows the next scheduled check. The switch remembers its state across
restarts. The integration only sends `cover.close_cover` when the sensor is
confirmed open and the cover reports `open`. It waits while the cover is moving
and does not operate when either state is unavailable or the cover reports
closed. Check that the sensor and cover accurately report their states.

The `auto_garage_door_closed` event is fired when the sensor reports closed after
an attempt. If the sensor still reports open after all attempts and the retry
interval, `auto_garage_door_failed` is fired. The failure event is also fired
if the cover cannot be commanded (including while moving) after the same
number of checks, spaced by the retry interval. No further attempts are made
until the sensor reports closed, the switch is toggled, or the integration
is reloaded. Both events contain `entity_id` (the cover) and `attempts`; the
failure event also contains `reason` (`not_closed` or `cover_not_open`).
An unavailable sensor is never treated as confirmation of closure or as a
reset of the retry count. Use the failure event to trigger a notification.

This integration is not a safety system. Use a properly installed garage door
opener with functioning obstruction detection and follow its safety instructions.