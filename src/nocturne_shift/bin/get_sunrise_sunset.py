#!/usr/bin/python

import re
import pprint
import json
import urllib.error
import urllib.parse
import urllib.request
import subprocess

import threading
import logging

from zoneinfo import ZoneInfo
from collections import namedtuple
from typing import Any
from .settings import Settings
from datetime import datetime
from enum import IntEnum
from importlib.metadata import PackageNotFoundError, version

NOAA = "https://api.sunrise-sunset.org/v2"
TIME_THRESHOLD = 3
GEOCLUE_TIMEOUT = 30
TIMEOUT = 15
MAX_BYTES = 64 * 1024  # ~1KB

log = logging.getLogger(__name__)


class AccuracyLevel(IntEnum):
    """Geoclue's accuracy levels (GClueAccuracyLevel), for where-am-i."""

    COUNTRY = 1
    CITY = 4
    NEIGHBORHOOD = 5
    STREET = 6
    EXACT = 8


def _installed_version() -> str:
    """This package's version, like "0.7.6"; "" when it isn't installed."""
    try:
        return version("nocturne-shift")
    except PackageNotFoundError:
        return ""


def notice_error(data: str):
    log.error("fetching sunrise/sunset times failed: %s", data)


def fetch_times_data(lat: float, lng: float) -> dict:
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
            print(f"response: {response}")
            response_data = json.loads(response.read(MAX_BYTES))
            # # Check what the API sent before saving it: ZoneInfo raises for
            # # an unknown or malformed zone name, fromisoformat for anything
            # # that isn't a date-time. isoformat() saves a normalised copy.
            tzid = response_data["tzid"]
            ZoneInfo(tzid)

            sunrise = datetime.fromisoformat(
                response_data["sunrise"]
            ).isoformat()
            sunset = datetime.fromisoformat(
                response_data["sunset"]
            ).isoformat()

            times = (sunrise, sunset)
            # # times_tuple = GLib.Variant("(ss)", times)
            times_tuple = times
            return {
                "timestamp": datetime.now()
                .astimezone()
                .isoformat(timespec="seconds"),
                # The extension compares this with the oldest version it
                # works with, and tells the user to upgrade if it's older.
                "backend-version": _installed_version(),
                "tzid": tzid,
                "times": times_tuple,
            }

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


class GetTimeOfSunriseSunset:
    def __init__(
        self,
        verbose: int = 0,
        override: bool = False,
        use_geoclue: bool | None = False,
        settings: Settings | None = None,
        coords: tuple[float, float] | None = None,
    ):
        self.override = override
        self.verbose = verbose
        self.use_geoclue = use_geoclue
        self.settings = settings
        self.agent = None
        self.times: tuple[str, str] | None = None
        if coords is None:
            # Determine Time of sunrise/sunset
            coords = self.determine_location()

        if coords:
            data = fetch_times_data(*coords)
            self._save(data)
            print(f"find-me-data: {data}")
            self.times = data["times"]

    # pass coords from cli to module
    def __call__(self, *coords):
        print(coords)
        data = fetch_times_data(*coords)
        self._save(data)
        self.times = data["times"]

    def determine_location(self) -> tuple[float, float] | None:
        if self.use_geoclue is None and self.settings is not None:
            self.use_geoclue = self.settings.get("use-geoclue")

        # Determine Location
        if self.use_geoclue is True:
            coords = self._get_location()
        else:
            coords = self._get_static_location_from_settings()

        return coords

    def _get_location(self) -> tuple[float, float]:
        try:

            # Get location data from Geoclue
            if self.agent is None:
                self.agent = subprocess.Popen(
                    ["/usr/lib/geoclue-2.0/demos/agent"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

            geoclue_data = subprocess.Popen(
                [
                    "/usr/lib/geoclue-2.0/demos/where-am-i",
                    # Popen takes strings only: an int raises TypeError
                    f"--accuracy-level={AccuracyLevel.STREET.value}",
                    f"--time-threshold={TIME_THRESHOLD}",
                ],  # `run /usr/lib/geoclue-2.0/demo/where-am-i -h` for more information about options
                text=True,
                stdout=subprocess.PIPE,
            )

            lat_regex = r"^(Lat.*:).*([\.\-\d+]+)"
            lng_regex = r"^(Long.*:).*([\.\-\d+]+)"

            # READS response for LAT and LNG
            Coordinates = namedtuple("Coordinates", ["latitude", "longitude"])
            found_coords: dict[str, float | None] = {
                "lat": None,
                "lng": None,
            }

            # Kill where-am-i if it hasn't reported in time: that closes its
            # stdout, so the readline() loop below ends instead of waiting.
            timed_out = threading.Event()

            def give_up():
                timed_out.set()
                geoclue_data.kill()

            timer = threading.Timer(GEOCLUE_TIMEOUT, give_up)
            timer.start()
            try:
                for line in iter(geoclue_data.stdout.readline, ""):
                    found_lat = re.match(lat_regex, line)
                    found_lng = re.match(lng_regex, line)

                    if found_lat:
                        matched_string = found_lat.group().split()[1]
                        found_coords["lat"] = float(matched_string)

                    if found_lng:
                        matched_string = found_lng.group().split()[1]
                        found_coords["lng"] = float(matched_string)

                    # attempt to exit early
                    if (
                        found_coords["lat"] is not None
                        and found_coords["lng"] is not None
                    ):
                        break

            finally:
                timer.cancel()
                geoclue_data.kill()
                geoclue_data.wait()  # reap it, so no zombie is left

            if timed_out.is_set() and None in found_coords.values():
                raise subprocess.TimeoutExpired(
                    geoclue_data.args, GEOCLUE_TIMEOUT
                )

            # raise exception if unable to determine coords
            if found_coords["lat"] is None or found_coords["lng"] is None:
                raise TypeError(
                    "Could not determine location. Please check your geoclue configuration"
                )

            coords = Coordinates(found_coords["lat"], found_coords["lng"])

            previous_coordinates = None
            if self.settings is not None:
                previous_coordinates = self.settings.get(
                    "last-known-coordinates"
                )

            # CHECK if should save?
            if self.override or (list(coords) != previous_coordinates):
                # last_known_coordinates = GLib.Variant("(dd)", coords)
                last_known_coordinates = coords
                data: dict = {
                    "last-known-coordinates": last_known_coordinates,
                }
                self._save(data)
            return coords

        except subprocess.TimeoutExpired as e:
            log.warning(
                "geoclue gave no location within %s seconds", e.timeout
            )
            return None

        except subprocess.CalledProcessError as e:
            log.error(
                "where-am-i failed (exit %s): %s", e.returncode, e.stderr
            )
            return None

        finally:
            try:
                if self.agent is not None:
                    self.agent.kill()  # Gracefully exits
                    self.agent.wait()  # Prevents zombie processes
                    self.agent = None

            except Exception:
                log.exception("stopping geoclue agent failed")

    # def _get_sunrise_sunset(
    #     self, lat: float, lng: float, verbose: int
    # ) -> tuple[float, float]:
    #     try:
    #         params = {"lat": round(lat, 2), "lng": round(lng, 2)}

    #         # Handle response
    #         response = requests.get(NOAA, params, timeout=(5, 15))
    #         response.raise_for_status()

    #         response_data = response.json()

    #         if self.verbose > 1:
    #             json_string = json.dumps(
    #                 response_data, indent=4, sort_keys=True
    #             )
    #             print(f"[nocturne-shift] {json_string}")

    #         # Check what the API sent before saving it: ZoneInfo raises for
    #         # an unknown or malformed zone name, fromisoformat for anything
    #         # that isn't a date-time. isoformat() saves a normalised copy.
    #         tzid = response_data["tzid"]
    #         ZoneInfo(tzid)

    #         sunrise = datetime.fromisoformat(
    #             response_data["sunrise"]
    #         ).isoformat()
    #         sunset = datetime.fromisoformat(
    #             response_data["sunset"]
    #         ).isoformat()

    #         times = (sunrise, sunset)
    #         # times_tuple = GLib.Variant("(ss)", times)
    #         times_tuple = times
    #         saved: dict[str, Any] = {
    #             "timestamp": datetime.now()
    #             .astimezone()
    #             .isoformat(timespec="seconds"),
    #             # The extension compares this with the oldest version it
    #             # works with, and tells the user to upgrade if it's older.
    #             "backend-version": _installed_version(),
    #             "tzid": tzid,
    #             "times": times_tuple,
    #         }

    #         self._save(saved)

    #         return times

    #     except requests.exceptions.HTTPError as http_err:
    #         # Only the status: the exception's text includes the URL, with lat/lng.
    #         # getattr: an HTTPError raised without a response has .response None
    #         status = getattr(http_err.response, "status_code", "no response")
    #         log.error("fetching sunrise/sunset times failed: HTTP %s", status)
    #     except requests.exceptions.RequestException as e:
    #         # Connection errors, timeouts...: their text includes the URL too
    #         log.error(
    #             "fetching sunrise/sunset times failed: %s", type(e).__name__
    #         )
    #     except Exception:
    #         # Anything else is a bug here: keep the traceback
    #         log.exception("fetching sunrise/sunset times failed")

    def _save(self, data) -> None:
        if self.settings is None:
            log.error(
                "unable to save %s: settings unavailable", ", ".join(data)
            )
            return

        try:
            # DataStore.set picks the right Gio setter for each type
            for key, value in data.items():
                self.settings.set(key, value)

            if self.verbose > 0:
                pprint.pprint(data)

        except Exception:
            log.exception("saving %s failed", ", ".join(data))

    def _get_static_location_from_settings(self) -> tuple[float, float]:

        if self.settings is None:
            log.error(
                "no static location: settings unavailable",
            )
            return None

        lat = self.settings.get("static-latitude")
        lng = self.settings.get("static-longitude")

        if lat and lng:
            static_location = (float(lat), float(lng))

            # last_known_coordinates = GLib.Variant("(dd)", static_location)
            last_known_coordinates = static_location
            self._save({"last-known-coordinates": last_known_coordinates})

            return static_location

        else:
            log.warning(
                "no static location set: latitude or longitude is empty",
            )
