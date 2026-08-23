import os
import stat

from clipfix import grab


def test_find_tool_uses_system_directory_when_path_is_minimal(monkeypatch, tmp_path):
    spectacle = tmp_path / "spectacle"
    spectacle.write_text("#!/bin/sh\nexit 0\n")
    spectacle.chmod(spectacle.stat().st_mode | stat.S_IXUSR)

    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(grab, "_SYSTEM_BIN_DIRS", (str(tmp_path),))

    assert grab._find_tool("spectacle") == str(spectacle)


def test_packaged_tool_environment_restores_system_loader(monkeypatch):
    monkeypatch.setattr(grab.sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/clipfix-bundled-libs")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/lib:/usr/local/lib")
    monkeypatch.setenv("QT_PLUGIN_PATH", "/tmp/clipfix-plugins")
    monkeypatch.setenv("PYTHONHOME", "/tmp/clipfix-python")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1000/bus")

    env = grab._tool_environment()

    assert env["LD_LIBRARY_PATH"] == "/usr/lib:/usr/local/lib"
    assert "LD_LIBRARY_PATH_ORIG" not in env
    assert "QT_PLUGIN_PATH" not in env
    assert "PYTHONHOME" not in env
    assert env["WAYLAND_DISPLAY"] == "wayland-0"
    assert env["DBUS_SESSION_BUS_ADDRESS"] == "unix:path=/run/user/1000/bus"
    assert "/usr/bin" in env["PATH"].split(os.pathsep)


def test_packaged_tool_environment_drops_bundled_loader_when_no_original(monkeypatch):
    monkeypatch.setattr(grab.sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/clipfix-bundled-libs")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)

    env = grab._tool_environment()

    assert "LD_LIBRARY_PATH" not in env
