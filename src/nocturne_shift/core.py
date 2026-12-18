from datetime import datetime
import logging

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SunTimes:
    sunrise: str  # ISO 8601
    sunset: str
    tzid: str


def fetch_times(lat: float, lng: float, verbose: int = 0) -> SunTimes | None:
    # was fetch_times_data(lat: float, lng: float, verbose: int = 0) -> dict | None:
    params = {"lat": round(lat, 2), "lng": round(lng, 2)}
    try:
        query = urllib.parse.urlencode(params)
        request = urllib.request.Request(
            f"{NOAA}?{query}",
            headers={
                "User-Agent": "nocturne-shift",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            response_data = json.loads(response.read(MAX_BYTES))
            # Check what the API sent before saving it: ZoneInfo raises for
            # an unknown or malformed zone name, fromisoformat for anything
            # that isn't a date-time. isoformat() saves a normalised copy.
            tzid = response_data["tzid"]
            ZoneInfo(tzid)

            sunrise = datetime.fromisoformat(
                response_data["sunrise"]
            ).isoformat()
            sunset = datetime.fromisoformat(
                response_data["sunset"]
            ).isoformat()

            times = (sunrise, sunset)
            data = {
                "timestamp": datetime.now()
                .astimezone()
                .isoformat(timespec="seconds"),
                # The extension compares this with the oldest version it
                # works with, and tells the user to upgrade if it's older.
                "backend-version": _installed_version(),
                "tzid": tzid,
                "times": times,
            }

            if verbose > 1:
                json_string = json.dumps(
                    response_data, indent=4, sort_keys=True
                )

                log.debug("API response: %s", json_string)
            return data

    except (
        urllib.error.HTTPError
    ) as e:  # must come before URLError (it's a subclass)
        notice_error(f"HTTP {e.code}")
    except urllib.error.URLError as e:  # DNS, refused connection, TLS errors
        notice_error(type(e.reason).__name__)
    except TimeoutError:  # a read that timed out
        notice_error("timeout")
    except json.JSONDecodeError:
        notice_error("response not valid JSON")
    except Exception:
        # bad data (unknown tzid, not an ISO time) or a bug: keep the traceback
        log.exception("fetching sunrise/sunset times failed")


def day_or_night(
    times: tuple[str, str], verbose: int = 0, now: datetime | None = None
) -> str | None:
    # was is_day_or_night(
    """Work out "day" or "night" and save it.

    `times` is a (sunrise, sunset) pair of ISO formatted (8601) date-time strings.
    """

    if not times:
        return
    # Compare times of day in this computer's time zone: the saved ISO times
    # are in the location's time zone, and can be from an earlier day.
    try:
        sunrise, sunset = (
            datetime.fromisoformat(t).astimezone().time() for t in times
        )
    except ValueError:
        # the schema default ("sunrise", "sunset"), or "HH:MM" saved before this change
        log.warning(
            "no usable sunrise/sunset saved (%s): run nocturne-shift -w", times
        )
        return None

    current_time = now

    # Checks if currrent time is after sunrise or sunset
    DAY_NIGHT: str

    if verbose >= 1:
        print(sunrise, current_time, sunset)

    if sunrise <= sunset:
        is_day = sunrise <= current_time < sunset
    else:
        # In this computer's time zone the location's day spans midnight
        # (e.g. Los Angeles on a UTC clock: sunrise 13:52, sunset 01:51)
        is_day = current_time >= sunrise or current_time < sunset

    DAY_NIGHT = "day" if is_day else "night"

    print(f"{DAY_NIGHT}")
    return DAY_NIGHT
