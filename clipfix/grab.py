"""Screen capture with Wayland-safe fallbacks.

Qt's ``grabWindow()`` works on X11 and Windows but can return an empty or black
pixmap on Wayland. ClipFix therefore falls back to native screenshot tools:
Spectacle on KDE Plasma, Grim on wlroots compositors, and GNOME Screenshot.

A PyInstaller one-file app temporarily changes library/plugin environment
variables. Those variables can prevent a system Qt application such as
Spectacle from launching correctly, so external capture tools are always run
with their normal system environment restored.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

from PyQt6.QtCore import QRect
from PyQt6.QtGui import QCursor, QGuiApplication, QPixmap

FAIL_HINT = (
    "Couldn't capture the screen.\n\n"
    "You appear to be on Wayland, where apps can't read the screen "
    "directly. Install one of these native screenshot tools and try again:\n\n"
    "  • KDE Plasma:            sudo pacman -S spectacle\n"
    "  • Hyprland / Sway:       sudo pacman -S grim\n"
    "  • GNOME:                 gnome-screenshot\n\n"
    "(ClipFix auto-detects them — no configuration needed.)"
)

# (program name, CLI arguments before the generated output path)
_BACKENDS = (
    ("spectacle", ("-b", "-n", "-o")),  # KDE Plasma
    ("grim", ()),                           # wlroots: Grim accepts an output path
    ("gnome-screenshot", ("-f",)),         # GNOME
    ("scrot", ("-o",)),                    # X11
    ("import", ("-window", "root")),       # ImageMagick / X11
)

# A graphical launcher can start with a minimal PATH. Check normal system
# locations as well as PATH so a packaged ClipFix app finds Pacman-installed
# tools exactly as the source version does from a terminal.
_SYSTEM_BIN_DIRS = (
    "/usr/local/bin", "/usr/local/sbin", "/usr/bin", "/usr/sbin", "/bin", "/sbin",
)


def _find_tool(name: str) -> str | None:
    """Find a system capture tool even if a GUI launcher supplied a slim PATH."""
    found = shutil.which(name)
    if found:
        return found
    for directory in _SYSTEM_BIN_DIRS:
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _tool_environment() -> dict[str, str]:
    """Return a safe environment for a system screenshot application.

    PyInstaller prepends its extraction directory to ``LD_LIBRARY_PATH``. A
    child system Qt program can then load ClipFix's bundled Qt libraries/plugins
    rather than its own, which makes tools such as Spectacle fail silently.
    ``LD_LIBRARY_PATH_ORIG`` is provided by PyInstaller specifically for
    restoring the caller's original loader environment.
    """
    env = os.environ.copy()
    if getattr(sys, "frozen", False):
        original_loader_path = env.get("LD_LIBRARY_PATH_ORIG")
        if original_loader_path is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original_loader_path
        for variable in (
            "LD_LIBRARY_PATH_ORIG",
            "QT_PLUGIN_PATH",
            "QT_QPA_PLATFORM_PLUGIN_PATH",
            "PYTHONHOME",
            "PYTHONPATH",
        ):
            env.pop(variable, None)

    # Make standard tool locations available even when Plasma supplied a small
    # GUI-launcher PATH. Keep any user path entries after the system directories.
    path_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    ordered = list(_SYSTEM_BIN_DIRS)
    for part in path_parts:
        if part not in ordered:
            ordered.append(part)
    env["PATH"] = os.pathsep.join(ordered)
    return env


def _looks_valid(pix: QPixmap) -> bool:
    """Reject null, tiny, or uniformly-colored (black Wayland grab) pixmaps."""
    if pix.isNull() or pix.width() < 10 or pix.height() < 10:
        return False
    img = pix.toImage()
    colors = set()
    for fx in (0.1, 0.3, 0.5, 0.7, 0.9):
        for fy in (0.1, 0.3, 0.5, 0.7, 0.9):
            colors.add(img.pixel(int(img.width() * fx), int(img.height() * fy)))
            if len(colors) > 1:
                return True
    return False  # 25 samples, all identical -> almost certainly a dead grab


def _crop_to_screen(pix: QPixmap, geo: QRect, virtual: QRect) -> QPixmap:
    """CLI tools capture all monitors; crop out the screen under the cursor."""
    if virtual.width() <= 0 or virtual == geo:
        return pix
    scale = pix.width() / virtual.width()
    rect = QRect(
        int((geo.x() - virtual.x()) * scale),
        int((geo.y() - virtual.y()) * scale),
        int(geo.width() * scale),
        int(geo.height() * scale),
    )
    return pix.copy(rect) if rect.isValid() else pix


def capture_screen() -> tuple[QPixmap | None, QRect]:
    """Grab the screen under the mouse cursor using Qt or a native fallback."""
    screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
    geo = screen.geometry()

    # 1) Qt native grab: fast on X11 and Windows.
    try:
        pix = screen.grabWindow(0)
        if _looks_valid(pix):
            return pix, geo
    except Exception:
        pass

    # 2) Native Wayland/X11 capture programs.
    virtual = screen.virtualGeometry()
    fd, path = tempfile.mkstemp(suffix=".png", prefix="clipfix_grab_")
    os.close(fd)
    try:
        for name, args in _BACKENDS:
            executable = _find_tool(name)
            if not executable:
                continue
            try:
                subprocess.run(
                    [executable, *args, path],
                    timeout=20,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                    env=_tool_environment(),
                )
            except (subprocess.TimeoutExpired, OSError):
                continue
            if os.path.exists(path) and os.path.getsize(path) > 0:
                pix = QPixmap(path)
                if _looks_valid(pix):
                    return _crop_to_screen(pix, geo, virtual), geo
    finally:
        try:
            os.remove(path)
        except OSError:
            pass

    return None, geo
