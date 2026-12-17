import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Fail any test that would make a real HTTP request.

    Tests that patch `urllib.request.urlopen` never reach this.
    """

    def refuse(*args, **kwargs):
        raise RuntimeError(
            "test tried to reach the network; patch urllib.request.urlopen"
        )

    monkeypatch.setattr("urllib.request.urlopen", refuse)


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch, tmp_path):
    """Keep every test away from your real settings.

    DataStore runs `gsettings` with data_store.GSETTINGS_ENV. The keyfile
    backend saves to $XDG_CONFIG_HOME/glib-2.0/settings/keyfile, here in
    tmp_path, instead of dconf; and each `gsettings` call, a new process,
    sees what the last one saved (the memory backend wouldn't).
    """
    from nocturne_shift import data_store

    env = data_store.GSETTINGS_ENV
    monkeypatch.setitem(env, "GSETTINGS_BACKEND", "keyfile")
    monkeypatch.setitem(env, "XDG_CONFIG_HOME", str(tmp_path / "config"))


@pytest.fixture(autouse=True)
def _patch_settings(mock_settings):
    with patch(
        "nocturne_shift.bin.get_sunrise_sunset.Settings"
    ) as mock_settings_class:
        mock_settings_class.return_value.return_value = mock_settings
        yield mock_settings_class


@pytest.fixture
def mock_settings():
    """Mock Settings object"""
    settings = MagicMock()
    settings.get_string.return_value = ""
    settings.get_boolean.return_value = (
        False  # defaults to using "static location"
    )
    settings.get_value.return_value = (0.0, 0.0)
    return settings


@pytest.fixture
def argv(monkeypatch):
    def set_args(*args):
        monkeypatch.setattr("sys.argv", ["nocturne-shift", *args])

    return set_args


@pytest.fixture
def fake_where_am_i():
    def make(lines):
        proc = MagicMock()
        proc.stdout.readline.side_effect = [*lines, ""]
        return proc

    return make
