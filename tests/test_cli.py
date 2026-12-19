import pytest
import json
from unittest.mock import patch

from nocturne_shift.core import SunTimes
from nocturne_shift.cli import main

TIMES = ("2026-09-25T06:52:00-04:00", "2026-09-25T18:51:00-04:00")
RESULT = SunTimes(*TIMES, "America/New_York")


@pytest.fixture
def mock_fetcher():
    with patch(
        "nocturne_shift.cli.fetch_times", autospec=True, return_value=RESULT
    ) as fetcher:
        yield fetcher


@pytest.fixture
def mock_check():
    with patch(
        "nocturne_shift.cli.day_or_night", autospec=True, return_value="day"
    ) as check:
        yield check


# --- latitude / longitude ---------------------------------------------------


def test_no_arguments_prints_help(mock_fetcher):
    mock_fetcher.return_value = RESULT
    result = main()
    assert result is not None


def test_lat_lng_fetches_and_exits_cleanly(
    argv, mock_fetcher, mock_check, capsys
):
    argv("--lat=40.7", "--lng=-74.0")

    assert main() is None

    mock_fetcher.assert_called_once_with(40.7, -74.0, 0)
    mock_check.assert_not_called()
    assert (
        capsys.readouterr().out == f"{TIMES[0]} {TIMES[1]} America/New_York\n"
    )


def test_lat_lng_json(argv, mock_fetcher, capsys):
    argv("--lat=40.7", "--lng=-74.0", "--json")

    main()

    assert json.loads(capsys.readouterr().out) == {
        "sunrise": TIMES[0],
        "sunset": TIMES[1],
        "tzid": "America/New_York",
    }


def test_verbose_reaches_fetch_times(argv, mock_fetcher):
    argv("--lat=40.7", "--lng=-74.0", "--vv")

    main()

    mock_fetcher.assert_called_with(40.7, -74.0, 2)  # lat, lng, verboae


def test_a_failed_fetch_exits_1_and_prints_nothing(argv, mock_fetcher, capsys):
    argv("--lat=40.7", "--lng=-74.0")
    mock_fetcher.return_value = None

    assert main() == 1
    assert capsys.readouterr().out == ""


# --- -c/ --check-now: print day or night ------------------------------------------------------


@pytest.mark.parametrize("flag", ["-c", "--check-now"])
def test_check_now_prints_day_or_night(argv, mock_fetcher, capsys, flag):
    argv("--lat=40.7", "--lng=-74.0", flag, "-v")

    assert main() is None
    mock_check.assert_called_once_with(TIMES, 1)
    assert capsys.readouterr().out.strip() == "day"


def test_check_now_json(argv, mock_fetcher, mock_check, capsys):
    argv("--lat=40.7", "--lng=-74.0", "-c", "--json")

    main()

    assert json.loads(capsys.readouterr().out) == {"day_or_night": "day"}


def test_check_now_exits_1_when_times_are_unusable(
    argv, mock_fetcher, mock_check, capsys
):
    argv("--lat=40.7", "--lng=-74.0", "-c")
    mock_check.return_value = None

    assert main() == 1
    assert capsys.readouterr().out == ""


def test_check_now_after_a_failed_fetch_does_not_check(
    argv, mock_fetcher, mock_check
):
    argv("--lat=40.7", "--lng=-74.0", "-c")
    mock_fetcher.return_value = None
    assert main == 1
    mock_check.assert_not_called()


# --- Usage errors------------------------------------------------------
def test_no_args_prints_help(argv, mock_fetcher, capsys):
    argv()
    assert main() == None
    assert "usage:" in capsys.readouterr().out
    mock_fetcher.assert_not_called()


@pytest.mark.parametrize("args", [["--lat=40.7"], ["--lng=-74.0"]])
def test_lat_or_lng_alone_is_a_usage_error(argv, mock_fetcher, capsys, args):
    argv(*args)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 2
    assert "--lat and --lng go together" in capsys.readouterr().err
    mock_fetcher.assert_not_called()


def test_non_numeric_coordinate_is_a_usage_error(argv, mock_fetcher, capsys):
    argv("--lat=abc", "--lng=-74.0")

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 2
    assert "invalid float value" in capsys.readouterr().err
    mock_fetcher.assert_not_called()


# --- flags removed in 3.0.0 ---------------------------------------------------


@pytest.mark.parametrize(
    "args, flag",
    [
        (["-w"], "-w"),
        (["-w", "/path/to/schemas"], "-w"),
        (["-g"], "-g"),
        (["-g", "-c"], "-g"),
        (["-f"], "-f"),
        (["-c", "/path/to/schemas"], "-c SCHEMA_PATH"),
        # checked before --lat/--lng, so nothing is fetched
        (["--lat=1", "--lng=2", "-w", "/path/to/schemas"], "-w"),
    ],
)
def test_removed_flags_say_where_they_went(
    argv, mock_fetcher, capsys, args, flag
):
    argv(*args)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 2  # systemd marks the old unit as failed
    err = capsys.readouterr().err
    assert f"{flag} moved to gnome-night-shift" in err
    assert "gnome-night-shift setup" in err
    mock_fetcher.assert_not_called()


@pytest.mark.parametrize("args", [["--nope"], ["--lat=1", "--lng=2", "x"]])
def test_unknown_arguments_are_a_usage_error(argv, mock_fetcher, capsys, args):
    argv(*args)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err
    mock_fetcher.assert_not_called()


def test_removed_flags_are_hidden_from_help(argv, capsys):
    argv("--help")

    with pytest.raises(SystemExit):
        main()

    out = capsys.readouterr().out
    for flag in ("--watch", "--geoclue", "--force"):
        assert flag not in out
