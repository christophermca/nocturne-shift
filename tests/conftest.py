import pytest
import os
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


@pytest.fixture
def argv(monkeypatch):
    def set_args(*args):
        monkeypatch.setattr("sys.argv", ["nocturne-shift", *args])

    return set_args
