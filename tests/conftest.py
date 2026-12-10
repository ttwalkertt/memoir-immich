import os

import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--live", action="store_true", help="enable real, read-only Immich checks"
    )


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--live"):
        for item in items:
            if item.get_closest_marker("live"):
                item.add_marker(pytest.mark.skip(reason="requires --live"))


@pytest.fixture(autouse=True)
def isolate_configuration(request, monkeypatch, tmp_path):
    if not request.node.get_closest_marker("live"):
        for key in os.environ.copy():
            if key.startswith(("IMMICH_", "MEMOIR_")):
                monkeypatch.delenv(key)
        monkeypatch.setenv("MEMOIR_DB", str(tmp_path / "memoir.db"))
