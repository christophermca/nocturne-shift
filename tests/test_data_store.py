import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch
import json

import pytest

import nocturne_shift
from nocturne_shift import data_store
from nocturne_shift.data_store import DataStore
from nocturne_shift.bin.get_sunrise_sunset import GetTimeOfSunriseSunset
from nocturne_shift.bin.settings import Settings

SCHEMA_XML = next(
    (Path(nocturne_shift.__file__).parent / "schemas").glob("*.gschema.xml")
)
SUNRISE_TIME = "2026-09-25T06:52:10-04:00"
SUNSET_TIME = "2026-09-25T18:51:30-04:00"

API_PAYLOAD = {
    "sunrise": SUNRISE_TIME,
    "sunset": SUNSET_TIME,
    "tzid": "America/New_York",
}


@pytest.fixture
def store(tmp_path):
    """A DataStore using the package schema, compiled into tmp_path.

    conftest's `_isolated_settings` keeps what it saves in a keyfile in
    tmp_path, so nothing touches your real (dconf) settings.
    """
    if shutil.which("glib-compile-schemas") is None:
        pytest.skip("glib-compile-schemas is not installed")

    shutil.copy(SCHEMA_XML, tmp_path)
    subprocess.run(["glib-compile-schemas", str(tmp_path)], check=True)
    return DataStore(str(tmp_path))


def _mock_response(payload):
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        payload
    ).encode()
    return response


@pytest.mark.parametrize(
    "key, value, expected",
    [
        (
            "times",
            (SUNRISE_TIME, SUNSET_TIME),
            (SUNRISE_TIME, SUNSET_TIME),
        ),
        ("last-known-coordinates", (40.7, -74.0), (40.7, -74.0)),
        ("tzid", "America/New_York", "America/New_York"),
        ("use-geoclue", False, False),  # default is true, so save False
    ],
    # `ids` name the type of each value above
    ids=["tuple-ss", "tuple-dd", "string", "bool"],
)
def test_set_saves_each_type(store, key, value, expected):
    store.set(key, value)

    assert store.get(key) == expected


def test_get_keys_lists_every_key_in_the_schema(store):
    xml_keys = re.findall(r'<key name="([^"]+)"', SCHEMA_XML.read_text())

    assert store.get_keys() == sorted(xml_keys)


def test_set_rejects_unsupported_types(store):
    with pytest.raises(TypeError, match="can't save times: unsupported type"):
        store.set("times", [SUNRISE_TIME, SUNSET_TIME])


@patch("urllib.request.urlopen")
def test_fetched_times_are_saved_through_settings(request, store, capsys):
    """The -w path end to end: fetch -> _save -> Settings -> DataStore."""
    response = Settings
    request.return_value = _mock_response(API_PAYLOAD)
    fetcher = GetTimeOfSunriseSunset(settings=Settings(store))

    fetcher((40.7, -74.0))

    assert "ERROR SAVING" not in capsys.readouterr().err
    assert store.get("times") == (SUNRISE_TIME, SUNSET_TIME)
    assert store.get("tzid") == "America/New_York"


def test_schema_id_picks_which_schema_to_load(tmp_path):
    shutil.copy(SCHEMA_XML, tmp_path)
    subprocess.run(["glib-compile-schemas", str(tmp_path)], check=True)
    package_id = SCHEMA_XML.name.removesuffix(".gschema.xml")

    store = DataStore(str(tmp_path))

    assert store.schema_id == package_id


def test_folder_without_schemas_says_why(tmp_path, caplog):
    store = DataStore(str(tmp_path))

    assert store.available is False
    assert f"no compiled schemas in {tmp_path}" in caplog.text


# DataStore finds the schema by ID, not by which .gschema.xml comes first, so a
# folder that also holds other apps' schemas can't be mistaken for it.
EXTENSION_XML = """<schemalist>
  <schema id="org.gnome.shell.extensions.night-shift"
          path="/org/gnome/shell/extensions/night-shift/">
    <key name="timestamp" type="s"><default>""</default></key>
  </schema>
</schemalist>"""

# Sorts before both Night Shift schemas, so "the first file" would pick it
OTHER_APP_XML = """<schemalist>
  <schema id="com.example.aaa" path="/com/example/aaa/">
    <key name="timestamp" type="s"><default>""</default></key>
  </schema>
</schemalist>"""


def compiled_folder(folder, **schemas):
    """Write {file stem: XML} into `folder` and compile them."""
    if shutil.which("glib-compile-schemas") is None:
        pytest.skip("glib-compile-schemas is not installed")
    folder.mkdir(parents=True, exist_ok=True)
    for stem, xml in schemas.items():
        (folder / f"{stem}.gschema.xml").write_text(xml)
    subprocess.run(["glib-compile-schemas", str(folder)], check=True)
    return str(folder)


def test_a_shared_folder_uses_the_night_shift_schema(tmp_path):
    folder = compiled_folder(
        tmp_path / "shared",
        **{"com.example.aaa": OTHER_APP_XML},
        **{"org.gnome.shell.extensions.night-shift": EXTENSION_XML},
    )

    store = DataStore(folder)

    assert store.schema_id == "org.gnome.shell.extensions.night-shift"


def test_a_folder_with_only_another_apps_schema_is_unavailable(
    tmp_path, caplog
):
    folder = compiled_folder(
        tmp_path / "other", **{"com.example.aaa": OTHER_APP_XML}
    )

    store = DataStore(folder)

    assert store.available is False
    assert f"no Night Shift schema in {folder}" in caplog.text


def test_the_extension_schema_is_preferred_over_nocturne_shifts_own(tmp_path):
    folder = compiled_folder(
        tmp_path / "both",
        **{"com.github.christophermca.night-shift": SCHEMA_XML.read_text()},
        **{"org.gnome.shell.extensions.night-shift": EXTENSION_XML},
    )

    store = DataStore(folder)

    assert store.schema_id == "org.gnome.shell.extensions.night-shift"


def test_a_key_missing_from_the_schema_is_skipped(tmp_path, caplog):
    """An older extension's schema lacks keys a newer nocturne-shift saves.
    `gsettings set` would fail on one ("No such key"), so it's skipped."""
    if shutil.which("glib-compile-schemas") is None:
        pytest.skip("glib-compile-schemas is not installed")
    xml = SCHEMA_XML.read_text()
    old = re.sub(
        r'\s*<key name="backend-version".*?</key>', "", xml, flags=re.S
    )
    assert old != xml  # the package schema has the key; this copy doesn't

    (tmp_path / SCHEMA_XML.name).write_text(old)
    subprocess.run(["glib-compile-schemas", str(tmp_path)], check=True)
    store = DataStore(str(tmp_path))  # after compiling: it reads the keys

    assert "backend-version" not in store.get_keys()
    store.set("backend-version", "0.7.6")
    store.set("tzid", "America/New_York")  # other keys still save

    assert "not saving backend-version" in caplog.text
    assert store.get("tzid") == "America/New_York"


@patch("urllib.request.urlopen")
def test_a_fetch_saves_the_installed_version(request, store):
    request.return_value = _mock_response(API_PAYLOAD)
    fetcher = GetTimeOfSunriseSunset(settings=Settings(store))

    with patch(
        "nocturne_shift.bin.get_sunrise_sunset.version", return_value="0.7.6"
    ):
        fetcher((40.7, -74.0))

    assert store.get("backend-version") == "0.7.6"


# --- Key types --------------------------------------------------------------

KEY_KINDS_XML = """<schemalist>
  <enum id="com.github.christophermca.night-shift.mode">
    <value nick="auto" value="0"/>
    <value nick="manual" value="1"/>
  </enum>
  <flags id="com.github.christophermca.night-shift.days">
    <value nick="weekdays" value="1"/>
  </flags>
  <schema id="com.github.christophermca.night-shift"
          path="/com/github/christophermca/night-shift/">
    <key name="tzid" type="s"><default>""</default></key>
    <key name="mode" enum="com.github.christophermca.night-shift.mode">
      <default>'auto'</default>
    </key>
    <key name="theme" type="s">
      <choices><choice value="light"/><choice value="dark"/></choices>
      <default>'light'</default>
    </key>
    <key name="offset" type="i">
      <range min="0" max="60"/><default>0</default>
    </key>
    <key name="days" flags="com.github.christophermca.night-shift.days">
      <default>[]</default>
    </key>
  </schema>
</schemalist>"""


@pytest.fixture
def kinds_store(tmp_path):
    """A DataStore whose schema has an enum, choices, a range and flags."""
    folder = compiled_folder(
        tmp_path / "kinds",
        **{"com.github.christophermca.night-shift": KEY_KINDS_XML},
    )
    return DataStore(folder)


def test_enums_choices_and_ranges_get_their_saved_type(kinds_store):
    assert kinds_store._types == {
        "tzid": "s",
        "mode": "s",  # enums are saved as their nick, a string
        "theme": "s",  # choices too
        "offset": "i",  # "range i 0 60" -> i
    }

    kinds_store.set("mode", "manual")
    kinds_store.set("offset", 15)

    assert kinds_store.get("mode") == "manual"
    assert kinds_store.get("offset") == 15


def test_an_unsupported_key_is_skipped_not_fatal(kinds_store, caplog):
    # A flags key can't be read or saved: skip it, keep the other keys
    assert kinds_store.available
    assert "days" not in kinds_store.get_keys()
    # logged while the fixture built the store
    setup_log = [r.getMessage() for r in caplog.get_records("setup")]
    assert any(
        m.startswith("ignoring days: unexpected range") for m in setup_log
    )

    kinds_store.set("tzid", "America/New_York")
    assert kinds_store.get("tzid") == "America/New_York"


def test_a_key_whose_type_cant_be_read_is_skipped(store, caplog):
    def range_fails_for_tzid(path, *args, **kwargs):
        if args[:1] == ("range",) and args[-1] == "tzid":
            return _completed(returncode=1, stderr="No such key")
        return real_gsettings(path, *args, **kwargs)

    real_gsettings = data_store._gsettings
    with patch.object(data_store, "_gsettings", range_fails_for_tzid):
        types = data_store._key_types(store.schema_path, store.schema_id)

    assert "tzid" not in types
    assert "times" in types
    assert "ignoring tzid: no type for tzid" in caplog.text


def test_a_schema_whose_keys_cant_be_listed_is_unavailable(tmp_path, caplog):
    shutil.copy(SCHEMA_XML, tmp_path)
    subprocess.run(["glib-compile-schemas", str(tmp_path)], check=True)
    real_gsettings = data_store._gsettings

    def list_keys_fails(path, *args, **kwargs):
        if args[:1] == ("list-keys",):
            return _completed(returncode=1, stderr="No such schema")
        return real_gsettings(path, *args, **kwargs)

    with patch.object(data_store, "_gsettings", list_keys_fails):
        store = DataStore(str(tmp_path))

    assert store.available is False
    assert "no keys for com.github.christophermca.night-shift" in caplog.text


# --- When gsettings fails ----------------------------------------------------


def _completed(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess(
        ["gsettings"], returncode, stdout=stdout, stderr=stderr
    )


def test_without_gsettings_the_store_is_unavailable(tmp_path, caplog):
    with patch("subprocess.run", side_effect=FileNotFoundError("gsettings")):
        store = DataStore(str(tmp_path))

    assert store.available is False
    assert "gsettings not found" in caplog.text
    assert "libglib2.0-bin" in caplog.text  # says what to install


def test_a_gsettings_call_that_hangs_times_out(store, caplog):
    timeout = subprocess.TimeoutExpired(["gsettings"], 10)
    with patch("subprocess.run", side_effect=timeout) as run:
        assert store.get("tzid") is None

    assert run.call_args.kwargs["timeout"] == 10
    assert "reading tzid failed: gsettings get timed out" in caplog.text


def test_get_returns_none_when_gsettings_get_fails(store, caplog):
    failed = _completed(returncode=1, stderr="dconf unavailable")
    with patch("subprocess.run", return_value=failed):
        assert store.get("tzid") is None

    assert "reading tzid failed: dconf unavailable" in caplog.text


@pytest.mark.parametrize("output", ["uint32 5", "@as []", "('a'"])
def test_get_returns_none_for_output_it_cant_read(store, caplog, output):
    with patch("subprocess.run", return_value=_completed(stdout=output)):
        assert store.get("tzid") is None

    assert f"can't read tzid: {output!r}" in caplog.text


def test_set_raises_when_gsettings_set_fails(store):
    failed = _completed(returncode=1, stderr="dconf unavailable")
    with patch("subprocess.run", return_value=failed):
        with pytest.raises(
            ValueError, match="saving tzid failed: dconf unavailable"
        ):
            store.set("tzid", "America/New_York")


# --- A store without a schema, and keys it doesn't have -----------------------


def test_an_unavailable_store_reads_none_and_refuses_to_write(tmp_path):
    store = DataStore(str(tmp_path))  # no compiled schemas here

    assert store.get("tzid") is None
    assert store.get_keys() == []
    with pytest.raises(AttributeError):
        store.set("tzid", "America/New_York")


def test_reading_a_key_missing_from_the_schema_returns_none(store, caplog):
    with patch("subprocess.run") as run:
        assert store.get("no-such-key") is None

    run.assert_not_called()  # never asks gsettings for a key it lacks
    assert "no no-such-key in the schema" in caplog.text


def test_strings_survive_a_round_trip_through_gsettings(store):
    # quotes, a backslash, non-ASCII text and control characters
    text = 'it\'s "é" ✓ \\ \t\n'

    store.set("tzid", text)

    assert store.get("tzid") == text
