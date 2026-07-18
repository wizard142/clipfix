"""
Screen-snip OCR overlay.

Triggered by the global hotkey (or the "Snip" button):  the screen freezes
(a screenshot is taken and displayed fullscreen), the user drags a box,
and the text inside the box is OCR'd and copied to the clipboard.
"""

from __future__ import annotations

import io

from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPixmap, QCursor
from PyQt6.QtWidgets import QWidget

from PIL import Image


def _pixmap_to_pil(pix: QPixmap) -> Image.Image:
    from PyQt6.QtCore import QBuffer, QIODevice

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.ReadWrite)
    pix.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data())))


class SnipOverlay(QWidget):
    """Fullscreen frozen-screen overlay with a drag-to-select box."""

    finished = pyqtSignal(object)   # emits PIL.Image or None if cancelled

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self._shot: QPixmap | None = None

    # -- lifecycle ----------------------------------------------------------

    def start(self, shot: QPixmap, geo: QRect) -> None:
        """Show the overlay over `geo` displaying the frozen screenshot `shot`."""
        self._shot = shot
        self._dpr = shot.width() / max(geo.width(), 1)
        self.setGeometry(geo)
        self._origin = self._current = None
        self.showFullScreen()
        self.activateWindow()
        self.raise_()
        self.setFocus()

    # -- painting -----------------------------------------------------------

    def paintEvent(self, _event) -> None:
        if self._shot is None:
            return
        p = QPainter(self)
        # Frozen screenshot as the backdrop.
        p.drawPixmap(self.rect(), self._shot)
        # Dim everything…
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        # …except the selection, which shows the crisp screenshot again.
        if self._origin is not None and self._current is not None:
            sel = QRect(self._origin, self._current).normalized()
            src = QRect(
                int(sel.x() * self._dpr), int(sel.y() * self._dpr),
                int(sel.width() * self._dpr), int(sel.height() * self._dpr),
            )
            p.drawPixmap(sel, self._shot, src)
            pen = QPen(QColor(64, 156, 255), 2)
            p.setPen(pen)
            p.drawRect(sel)
            # Size badge
            label = f"{sel.width()}×{sel.height()}"
            p.setPen(QColor(255, 255, 255))
            p.drawText(sel.x(), max(14, sel.y() - 6), label)
        else:
            p.setPen(QColor(255, 255, 255, 220))
            f = p.font(); f.setPointSize(13); p.setFont(f)
            p.drawText(
                self.rect().adjusted(0, 24, 0, 0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                "Drag to select text  ·  Esc to cancel",
            )
        p.end()

    # -- input --------------------------------------------------------------

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.close()
            self.finished.emit(None)

    def mousePressEvent(self, e) -> None:
        self._origin = self._current = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e) -> None:
        if self._origin is not None:
            self._current = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if self._origin is None or self._shot is None:
            return
        sel = QRect(self._origin, e.position().toPoint()).normalized()
        self.close()
        if sel.width() < 8 or sel.height() < 8:
            self.finished.emit(None)
            return
        src = QRect(
            int(sel.x() * self._dpr), int(sel.y() * self._dpr),
            int(sel.width() * self._dpr), int(sel.height() * self._dpr),
        )
        cropped = self._shot.copy(src)
        self.finished.emit(_pixmap_to_pil(cropped))
