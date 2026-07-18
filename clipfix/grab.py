"""
Screen capture with Wayland-safe fallbacks.

Qt's grabWindow() only works on X11/Windows.  On Wayland it silently
returns an empty/black pixmap, so we fall back to whatever native
screenshot tool is installed (spectacle on KDE, grim on Hyprland/wlroots,
gnome-screenshot on GNOME, then the X11 classics).
"""

from __future__ import annotations

import os
import shutil
import subprocess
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

# (command, needs_output_path_appended)
_BACKENDS = [
    ["spectacle", "-b", "-n", "-o"],      # KDE
    ["grim"],                              # wlroots (Hyprland, Sway)
    ["gnome-screenshot", "-f"],            # GNOME
    ["scrot", "-o"],                       # X11
    ["import", "-window", "root"],         # ImageMagick / X11
]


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
    return False   # 25 samples, all identical -> almost certainly a dead grab


def _crop_to_screen(pix: QPixmap, geo: QRect, virtual: QRect) -> QPixmap:
    """CLI tools capture ALL monitors; crop out the screen we want."""
    if virtual.width() <= 0 or virtual == geo:
        return pix
    s = pix.width() / virtual.width()
    rect = QRect(
        int((geo.x() - virtual.x()) * s), int((geo.y() - virtual.y()) * s),
        int(geo.width() * s), int(geo.height() * s),
    )
    return pix.copy(rect) if rect.isValid() else pix


def capture_screen() -> tuple[QPixmap | None, QRect]:
    """
    Grab the screen under the mouse cursor.
    Returns (pixmap, screen_geometry); pixmap is None if every backend failed.
    """
    screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
    geo = screen.geometry()

    # 1) Qt native grab (X11 / Windows) — fast path.
    try:
        pix = screen.grabWindow(0)
        if _looks_valid(pix):
            return pix, geo
    except Exception:
        pass

    # 2) Native CLI screenshot tools (Wayland-friendly).
    virtual = screen.virtualGeometry()
    fd, path = tempfile.mkstemp(suffix=".png", prefix="clipfix_grab_")
    os.close(fd)
    try:
        for base in _BACKENDS:
            if not shutil.which(base[0]):
                continue
            try:
                subprocess.run(
                    base + [path], timeout=15,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    check=False,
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
