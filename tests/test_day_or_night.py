import datetime
import time
import pytest

from freezegun import freeze_time
from unittest.mock import patch, MagicMock, create_autospec
from nocturne_shift.core import day_or_night

# The API returns ISO date-times in the location's time zone.
# 2026-09-25 is in daylight saving time, so New York is UTC-4.
DATE = "2026-09-25"
OFFSET = "-04:00"
TIMES = (f"{DATE}T07:00:00{OFFSET}", f"{DATE}T20:00:00{OFFSET}")


@pytest.fixture(autouse=True)
def computer_in_new_york(monkeypatch):
    """Put the computer in New York, whatever machine runs the tests.

    is_day_or_night converts the saved times with .astimezone(), which uses
    the system time zone (TZ), not freezegun's tz_offset.
    """
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def at(local_time, date=DATE):
    """Freeze the clock at `local_time` New York time.

    tz_offset makes datetime.now() return New York time as well.
    """
    return freeze_time(f"{date}T{local_time}:00{OFFSET}", tz_offset=-4)


def test_is_day_or_night_during_day():
    """Test detection of daytime"""
    with at("12:00"):
        assert day_or_night(TIMES) == "day"


def test_is_day_or_night_before_sunrise():
    """Test detection night before sunrise"""
    with at("06:59"):
        assert day_or_night(TIMES) == "night"


def test_is_day_or_night_at_sunrise():
    """Test detection transition at sunrise"""
    with at("07:00"):
        assert day_or_night(TIMES) == "day"


def test_is_day_or_night_before_sunset():
    """Test detection of daytime before sunset"""
    with at("19:48"):
        assert day_or_night(TIMES) == "day"


def test_is_day_or_night_at_sunset():
    """Test detection of transition at sunset"""
    with at("20:00"):
        assert day_or_night(TIMES) == "night"


def test_is_day_or_night_during_night():
    """Test detection of nighttime"""
    with at("20:01"):
        assert day_or_night(TIMES) == "night"


@pytest.mark.parametrize(
    "now, expected", [("05:59", "night"), ("12:00", "day"), ("18:30", "night")]
)
def test_given_times_are_used_instead_of_saved_ones(now, expected):
    times = (f"{DATE}T07:00:00{OFFSET}", f"{DATE}T18:00:00{OFFSET}")
    with at(now):
        assert datetime.datetime.now().strftime("%H:%M") == now
        assert day_or_night(times) == expected


def test_given_times_work_without_settings():
    with at("21:00"):
        assert day_or_night(TIMES) == "night"


def test_without_times_returns_None():
    assert day_or_night(None) is None


def test_times_from_an_earlier_day_still_work():
    """The times are saved by the last fetch, which may have been yesterday."""
    with at("12:00", date="2026-09-26"):
        assert day_or_night(TIMES) == "day"


def test_times_in_another_time_zone_are_converted_to_local():
    """11:00/23:59 UTC is 07:00/19:59 New York: day at 12:00, night at 06:30."""
    times_in_utc = (f"{DATE}T11:00:00+00:00", f"{DATE}T23:59:00+00:00")
    with at("12:00"):
        assert day_or_night(times_in_utc) == "day"
    with at("06:30"):
        assert day_or_night(times_in_utc) == "night"


@pytest.mark.parametrize(
    "now, expected",
    [
        ("12:00", "night"),
        ("14:00", "day"),
        ("23:00", "day"),
        ("01:00", "day"),
        ("02:00", "night"),
    ],
)
def test_day_that_spans_midnight_in_local_time(now, expected):
    """Los Angeles times on a computer whose clock is set to UTC.

    06:52-18:51 Los Angeles (UTC-7) is 13:52-01:51 UTC, so the day wraps
    past midnight in the computer's time zone.
    """
    times = (f"{DATE}T06:52:00-07:00", f"{DATE}T18:51:00-07:00")
    with patch.dict("os.environ", {"TZ": "UTC"}):
        time.tzset()
        with freeze_time(f"{DATE}T{now}:00+00:00"):
            assert day_or_night(times) == expected
    time.tzset()


@pytest.mark.parametrize("times", [("sunrise", "sunset"), ("06:00", "18:00")])
def test_unusable_times_are_none_with_a_warning(times, caplog):
    assert day_or_night(times) is None
    assert "no usable sunrise/sunset" in caplog.text
