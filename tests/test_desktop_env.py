import os

import pytest

from backend import desktop_env


@pytest.fixture
def bundled_linux(monkeypatch):
    monkeypatch.setattr(desktop_env.sys, "frozen", True, raising=False)
    monkeypatch.setattr(desktop_env.sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/app/_internal")


def test_restores_original_value(bundled_linux, monkeypatch):
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/opt/lib")

    desktop_env.restore_system_library_path()

    assert os.environ["LD_LIBRARY_PATH"] == "/opt/lib"
    assert "LD_LIBRARY_PATH_ORIG" not in os.environ


def test_removes_value_without_original(bundled_linux, monkeypatch):
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)

    desktop_env.restore_system_library_path()

    assert "LD_LIBRARY_PATH" not in os.environ


def test_leaves_development_environment_alone(monkeypatch):
    monkeypatch.setenv("LD_LIBRARY_PATH", "/custom")

    desktop_env.restore_system_library_path()

    assert os.environ["LD_LIBRARY_PATH"] == "/custom"
