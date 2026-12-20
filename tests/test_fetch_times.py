import json
from unittest.mock import patch, MagicMock
import urllib.error
import urllib.parse
import urllib.request
from nocturne_shift.core import (
    GetTimeOfSunriseSunset,
    SunTimes,
    fetch_times,
)


def _mock_response(payload):
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        payload
    ).encode()
    return response


SUNRISE_TIME = "2026-09-25T06:52:10-04:00"
SUNSET_TIME = "2026-09-25T18:51:30-04:00"

API_PAYLOAD = {
    "sunrise": SUNRISE_TIME,
    "sunset": SUNSET_TIME,
    "tzid": "America/New_York",
}


@patch("nocturne_shift.core.GetTimeOfSunriseSunset")
@patch("urllib.request.urlopen")
class TestGetSunriseSunset:

    def test_fetch_times(self, request, mock_get_location):
        verbose = 0
        lat = 40.7128
        lng = -74.0060

        request.return_value = _mock_response(API_PAYLOAD)
        result = fetch_times(lat, lng, verbose)

        assert result == SunTimes(
            SUNRISE_TIME, SUNSET_TIME, "America/New_York"
        )

    def test_when_geoclue_is_None_and_settings_is_None(
        self, fetch_times, mock_get_location
    ):
        verbose = 0
        lat = 40.7128
        lng = -74.0060

        fetch_times.return_value = _mock_response(API_PAYLOAD)
        mock_get_location.return_value = (lat, lng)  # NYC coordinates
        object = GetTimeOfSunriseSunset(
            verbose=verbose,
        )

    def test_call_function(self, urlopen, mock_get_location):
        verbose = 0
        lat = 40.7128
        lng = -74.0060

        urlopen.return_value = _mock_response(API_PAYLOAD)
        coords = (lat, lng)
        sunrise_sunset = GetTimeOfSunriseSunset(
            coords=coords,
            verbose=verbose,
        )

        assert sunrise_sunset((lat, lng)) == (SUNRISE_TIME, SUNSET_TIME)
        assert sunrise_sunset.times == (SUNRISE_TIME, SUNSET_TIME)


URLOPEN = "nocturne_shift.core.urllib.request.urlopen"


# The request URL carries the coordinates; error output must not, since
# under systemd it goes to the journal.
URL_WITH_COORDS = "https://api.sunrise-sunset.org/v2?lat=40.71&lng=-74.01"


def _http_error(code):
    return urllib.error.HTTPError(
        URL_WITH_COORDS, code, "Server Error", {}, None
    )


@patch(URLOPEN)
def test_http_errors_report_the_status_not_the_url(urlopen, caplog):
    urlopen.side_effect = _http_error(500)

    assert fetch_times(40.712776, -74.005974) is None

    (record,) = caplog.records
    assert (
        record.getMessage() == "fetching sunrise/sunset times failed: HTTP 500"
    )
    assert record.exc_info is None  # a traceback would include the URL
    assert "40.71" not in caplog.text and "74.01" not in caplog.text


@patch(URLOPEN)
def test_other_errors_log_only_their_type(urlopen, caplog):
    # e.g. no network: the reason's text can include the host and URL
    urlopen.side_effect = urllib.error.URLError(
        ConnectionRefusedError(f"refused: {URL_WITH_COORDS}")
    )

    assert fetch_times(40.712776, -74.005974) is None

    (record,) = caplog.records
    assert record.getMessage() == (
        "fetching sunrise/sunset times failed: ConnectionRefusedError"
    )
    assert record.exc_info is None
    assert "40.71" not in caplog.text and "74.01" not in caplog.text


@patch(URLOPEN)
def test_read_timeout_is_reported(urlopen, caplog):
    urlopen.side_effect = TimeoutError()

    assert fetch_times(40.7, -74.0) is None
    assert "failed: timeout" in caplog.text


@patch(URLOPEN)
def test_request_has_a_timeout(urlopen):
    # no timeout lets a hung connection block the oneshot service forever
    urlopen.return_value = _mock_response(API_PAYLOAD)

    fetch_times(40.7, -74.0)

    assert urlopen.call_args.kwargs["timeout"] == 15


@patch(URLOPEN)
def test_coordinates_are_rounded_before_the_request(urlopen):
    # 2 decimals is about 1 km: plenty for sunrise/sunset times, and the
    # third-party API doesn't get your exact location
    urlopen.return_value = _mock_response(API_PAYLOAD)

    fetch_times(40.712776, -74.005974)

    request = urlopen.call_args.args[0]
    query = urllib.parse.parse_qs(
        urllib.parse.urlsplit(request.full_url).query
    )
    assert query == {"lat": ["40.71"], "lng": ["-74.01"]}


@patch(URLOPEN)
def test_unexpected_errors_keep_their_traceback(urlopen, caplog):
    # not a network problem: bad data or a bug, so the traceback helps
    urlopen.return_value = _mock_response({**API_PAYLOAD, "tzid": "Not/AZone"})

    assert fetch_times(40.7, -74.0) is None
    (record,) = caplog.records
    assert record.exc_info is not None


@patch(URLOPEN)
def test_given_coordinates_are_fetched_once_without_the_saved_location(
    urlopen,
):
    # nocturne-shift --lat --lng: the saved static location (40.7128,
    # -74.0060 in fake_settings) must not be looked up or fetched first
    urlopen.return_value = _mock_response(API_PAYLOAD)
    coords = (51.5, -0.12)
    getTimeOfSunriseSunset = GetTimeOfSunriseSunset(coords=coords)

    urlopen.assert_called_once()
    assert "lat=51.5&lng=-0.12" in urlopen.call_args.args[0].full_url
    assert getTimeOfSunriseSunset.times == (SUNRISE_TIME, SUNSET_TIME)
