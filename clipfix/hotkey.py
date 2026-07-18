"""
Global hotkey listener (works even when ClipFix is in the background).

Uses pynput, which supports Windows and Linux/X11.  On Wayland, global
hotkeys are restricted by the compositor — the in-app Snip button still
works there.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

DEFAULT_HOTKEY = "<ctrl>+<shift>+x"


class HotkeyListener(QObject):
    """Emits `triggered` (on the Qt main thread) when the hotkey is pressed."""

    triggered = pyqtSignal()

    def __init__(self, combo: str = DEFAULT_HOTKEY):
        super().__init__()
        self.combo = combo
        self._listener = None

    def start(self) -> bool:
        try:
            from pynput import keyboard

            self._listener = keyboard.GlobalHotKeys(
                {self.combo: self._on_hotkey}
            )
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception:
            return False   # e.g. Wayland without X access, or no display

    def _on_hotkey(self) -> None:
        # pynput calls this from its own thread; the signal/slot connection
        # (queued automatically across threads) hops us to the Qt main thread.
        self.triggered.emit()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
