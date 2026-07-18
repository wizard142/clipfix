"""
ClipFix main window — paste & clean, OCR drag-and-drop, screen snip,
clipboard history, six themes, system-tray background mode.

Run `python main.py --snip` to trigger a snip directly (bind this to a
system shortcut on Wayland).  A single-instance socket makes sure the
command reaches the already-running app instead of starting a second one.
"""

from __future__ import annotations

import os
import sys

from PyQt6.QtCore import Qt, QSettings, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QStatusBar,
    QSystemTrayIcon, QVBoxLayout, QWidget,
)

from . import cleaner, grab, mathocr, ocr, themes
from .history import History
from .hotkey import HotkeyListener, DEFAULT_HOTKEY
from .snip import SnipOverlay

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")
_SOCKET_NAME = "clipfix-single-instance"


class DropTextEdit(QPlainTextEdit):
    """Text pane that also accepts image files dropped onto it (→ OCR)."""

    imageDropped = pyqtSignal(str)

    def __init__(self, placeholder: str):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setAcceptDrops(True)

    def _image_path(self, e) -> str | None:
        if e.mimeData().hasUrls():
            for url in e.mimeData().urls():
                p = url.toLocalFile()
                if p.lower().endswith(IMAGE_EXTS):
                    return p
        return None

    def dragEnterEvent(self, e) -> None:
        if self._image_path(e):
            e.acceptProposedAction()
            self.setProperty("dragOver", True)
            self.style().polish(self)
        else:
            super().dragEnterEvent(e)

    def dragLeaveEvent(self, e) -> None:
        self.setProperty("dragOver", False)
        self.style().polish(self)
        super().dragLeaveEvent(e)

    def dropEvent(self, e) -> None:
        path = self._image_path(e)
        self.setProperty("dragOver", False)
        self.style().polish(self)
        if path:
            e.acceptProposedAction()
            self.imageDropped.emit(path)
        else:
            super().dropEvent(e)


def _app_icon() -> QIcon:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(here, "assets", "icon.png")
    return QIcon(path) if os.path.exists(path) else QIcon()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ClipFix")
        self.setWindowIcon(_app_icon())
        self.resize(1080, 680)

        self.settings = QSettings("ClipFix", "ClipFix")
        self.history = History()
        self.snip_overlay = SnipOverlay()
        self.snip_overlay.finished.connect(self._on_snip_done)
        self._really_quit = False
        self._was_visible = True
        self._tray_notice_shown = False

        self._build_ui()

        theme = self.settings.value("theme", themes.DEFAULT_THEME)
        theme = {"dark": "Midnight", "light": "Daylight"}.get(theme, theme)
        if theme not in themes.PALETTES:
            theme = themes.DEFAULT_THEME
        self.theme_combo.setCurrentText(theme)
        self._apply_theme(theme)
        self.theme_combo.currentTextChanged.connect(self._apply_theme)

        self._reload_history()
        self._setup_tray()

        # Global hotkey (works on X11/Windows; on Wayland bind a system
        # shortcut to `python main.py --snip` instead — see README).
        self.hotkey = HotkeyListener(DEFAULT_HOTKEY)
        self.hotkey.triggered.connect(self.start_snip)
        hk_ok = self.hotkey.start()
        hk_msg = ("Ctrl+Shift+X → snip any text on screen"
                  if hk_ok else
                  "Wayland: bind Ctrl+Shift+X to `clipfix --snip` in System Settings (see README)")
        self.status.showMessage("Ready  ·  " + hk_msg)

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QWidget(objectName="Root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        splitter = QSplitter()
        outer.addWidget(splitter)

        # ---------- Sidebar ----------
        side = QFrame(objectName="Sidebar")
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 14, 12, 10)
        sv.setSpacing(8)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(0)
        brand_box.addWidget(QLabel("⚡ ClipFix", objectName="Brand"))
        brand_box.addWidget(QLabel("clean text · OCR · history", objectName="BrandSub"))
        sv.addLayout(brand_box)

        self.search = QLineEdit(objectName="Search")
        self.search.setPlaceholderText("Search history…")
        self.search.textChanged.connect(self._reload_history)
        sv.addWidget(self.search)

        self.hist_list = QListWidget(objectName="HistoryList")
        self.hist_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.hist_list.setWordWrap(True)
        self.hist_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.hist_list.customContextMenuRequested.connect(self._history_menu)
        self.hist_list.itemClicked.connect(self._load_history_item)
        self.hist_list.itemDoubleClicked.connect(self._copy_history_item)
        sv.addWidget(self.hist_list, 1)

        # ---------- theme bar ----------
        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("🎨"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(themes.names())
        self.theme_combo.setToolTip("Pick a theme")
        theme_row.addWidget(self.theme_combo, 1)
        sv.addLayout(theme_row)

        clear_btn = QPushButton("Clear unpinned", objectName="Ghost")
        clear_btn.clicked.connect(self._clear_history)
        sv.addWidget(clear_btn)

        splitter.addWidget(side)

        # ---------- Main ----------
        main = QWidget()
        mv = QVBoxLayout(main)
        mv.setContentsMargins(16, 14, 16, 10)
        mv.setSpacing(8)

        in_title = QLabel("MESSY INPUT — paste text or drop an image")
        in_title.setProperty("class", "paneTitle")
        mv.addWidget(in_title)

        self.input = DropTextEdit(
            "Paste broken text here (Ctrl+V)…\n\n"
            "…or drag an image / screenshot into this box to OCR it.\n"
            "…or press Ctrl+Shift+X to snip text straight from your screen."
        )
        self.input.imageDropped.connect(self._ocr_file)
        mv.addWidget(self.input, 3)

        opts = QHBoxLayout()
        self.opt_boxes: dict[str, QCheckBox] = {}
        for key in ("encoding", "linebreaks", "whitespace", "quotes", "urls"):
            cb = QCheckBox(cleaner.STEP_LABELS[key].replace("&", "&&"))
            cb.setChecked(key in cleaner.DEFAULT_STEPS)
            self.opt_boxes[key] = cb
            opts.addWidget(cb)
        opts.addStretch(1)
        mv.addLayout(opts)

        actions = QHBoxLayout()
        clean_btn = QPushButton("✨ Clean it   (Ctrl+Enter)", objectName="Primary")
        clean_btn.clicked.connect(self.clean_now)
        paste_btn = QPushButton("📋 Paste && clean")
        paste_btn.clicked.connect(self.paste_and_clean)
        snip_btn = QPushButton("✂ Snip screen (Ctrl+Shift+X)")
        snip_btn.clicked.connect(self.start_snip)
        self.math_btn = QPushButton("∑ Math mode: OFF")
        self.math_btn.setCheckable(True)
        self.math_btn.setToolTip(
            "When ON, snips and dropped images are read as MATH and\n"
            "converted to LaTeX — perfect for equations, fractions,\n"
            "integrals… Paste the result straight into any AI assistant."
        )
        # (restored state is applied at the end of _build_ui, after the
        #  status bar exists — the toggled signal needs it)
        actions.addWidget(clean_btn)
        actions.addWidget(paste_btn)
        actions.addWidget(snip_btn)
        actions.addWidget(self.math_btn)
        actions.addStretch(1)
        mv.addLayout(actions)

        out_title = QLabel("CLEAN OUTPUT")
        out_title.setProperty("class", "paneTitle")
        mv.addWidget(out_title)

        self.output = QPlainTextEdit()
        self.output.setPlaceholderText("Cleaned text appears here…")
        mv.addWidget(self.output, 3)

        out_actions = QHBoxLayout()
        copy_btn = QPushButton("⧉ Copy result", objectName="Primary")
        copy_btn.clicked.connect(self.copy_result)
        save_btn = QPushButton("＋ Save to history")
        save_btn.clicked.connect(self.save_result)
        out_actions.addWidget(copy_btn)
        out_actions.addWidget(save_btn)
        out_actions.addStretch(1)
        mv.addLayout(out_actions)

        splitter.addWidget(main)
        splitter.setSizes([300, 780])
        splitter.setCollapsible(1, False)

        self.status = QStatusBar()
        self.setStatusBar(self.status)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.clean_now)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, activated=self.copy_result)

        # Restore math mode now that every widget it touches exists.
        self.math_btn.toggled.connect(self._toggle_math_mode)
        if self.settings.value("math_mode", "false") == "true" and mathocr.available():
            self.math_btn.setChecked(True)

    # ---------------------------------------------------------------- tray

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        self.tray = QSystemTrayIcon(_app_icon(), self)
        self.tray.setToolTip("ClipFix — Ctrl+Shift+X to snip")
        menu = QMenu()
        menu.addAction("Open ClipFix", self.show_window)
        menu.addAction("✂ Snip screen", self.start_snip)
        menu.addSeparator()
        menu.addAction("Quit", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def show_window(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _notify(self, title: str, body: str) -> None:
        if self.tray is not None:
            self.tray.showMessage(title, body, _app_icon(), 3000)

    def _quit(self) -> None:
        self._really_quit = True
        self.close()
        QApplication.quit()

    def closeEvent(self, e) -> None:
        # Closing the window keeps ClipFix in the tray so the hotkey works.
        if self.tray is not None and not self._really_quit:
            e.ignore()
            self.hide()
            if not self._tray_notice_shown:
                self._tray_notice_shown = True
                self._notify(
                    "ClipFix is still running",
                    "Ctrl+Shift+X still snips. Right-click the tray icon to quit.",
                )
            return
        try:
            self.hotkey.stop()
        except Exception:
            pass
        self.history.close()
        super().closeEvent(e)

    # ------------------------------------------------------------- actions

    def _steps(self) -> tuple[str, ...]:
        return tuple(k for k, cb in self.opt_boxes.items() if cb.isChecked())

    def clean_now(self) -> None:
        raw = self.input.toPlainText()
        if not raw.strip():
            self.status.showMessage("Nothing to clean — paste some text first")
            return
        result = cleaner.clean(raw, self._steps())
        self.output.setPlainText(result)
        self.status.showMessage("Cleaned  ·  " + cleaner.stats(raw, result))

    def paste_and_clean(self) -> None:
        self.input.setPlainText(QApplication.clipboard().text())
        self.clean_now()
        if self.output.toPlainText().strip():
            self.copy_result(save=False)

    def copy_result(self, save: bool = True) -> None:
        text = self.output.toPlainText()
        if not text.strip():
            self.status.showMessage("Nothing to copy yet")
            return
        QApplication.clipboard().setText(text)
        if save:
            self.history.add(text, "clean")
            self._reload_history()
        self.status.showMessage("✔ Copied to clipboard" + ("  ·  saved to history" if save else ""))

    def save_result(self) -> None:
        text = self.output.toPlainText()
        if not text.strip():
            self.status.showMessage("Nothing to save yet")
            return
        self.history.add(text, "manual")
        self._reload_history()
        self.status.showMessage("✔ Saved to history")

    # ---------------------------------------------------------------- OCR

    def _toggle_math_mode(self, on: bool) -> None:
        if on and not mathocr.available():
            self.math_btn.setChecked(False)
            broken = mathocr.import_error()
            if broken:
                tail = "\n".join(broken.strip().splitlines()[-6:])
                QMessageBox.warning(
                    self, "Math OCR failed to load",
                    "pix2tex is installed but crashed while loading.\n"
                    "This usually means a dependency doesn't support your "
                    "Python version yet.\n\nTechnical details (last lines):\n\n"
                    + tail,
                )
            else:
                QMessageBox.information(self, "Math OCR not installed", mathocr.INSTALL_HINT)
            return
        self.math_btn.setText("∑ Math mode: ON" if on else "∑ Math mode: OFF")
        self.settings.setValue("math_mode", "true" if on else "false")
        if on and self.settings.value("math_tip_shown", "false") != "true":
            self.settings.setValue("math_tip_shown", "true")
            QMessageBox.information(
                self, "Math mode — quick tips",
                "∑ Math mode reads equations and turns them into LaTeX.\n\n"
                "For best results:\n\n"
                "  •  Snip ONE equation at a time — the model is trained on\n"
                "      single formulas, not whole worksheets.\n"
                "  •  Include the full equation in your box, but as little\n"
                "      surrounding text as possible.\n"
                "  •  The first conversion takes ~10 s (the model loads once,\n"
                "      and downloads its weights on first ever use).\n\n"
                "The LaTeX result is copied automatically — paste it straight\n"
                "into ChatGPT, Claude, or any Markdown editor.",
            )
        if on:
            self.status.showMessage(
                "Math mode ON — snips & dropped images become LaTeX "
                "(first use loads the model, ~10s)"
            )

    def _math_mode(self) -> bool:
        return self.math_btn.isChecked()

    def _run_math_ocr(self, source) -> str | None:
        """Image → LaTeX with friendly errors.  Returns None on failure."""
        self.status.showMessage("Reading math… (first run loads the model)")
        QApplication.processEvents()
        try:
            latex = mathocr.image_to_latex(source)
        except ImportError as e:
            QMessageBox.information(self, "Math OCR not installed", str(e))
            return None
        except Exception as e:
            QMessageBox.warning(self, "Math OCR failed", str(e))
            return None
        if not latex:
            self.status.showMessage("No math found in that image")
            return None
        return latex

    def _ocr_file(self, path: str) -> None:
        if self._math_mode():
            latex = self._run_math_ocr(path)
            if latex is None:
                return
            clip = mathocr.format_for_clipboard(latex)
            self.input.setPlainText("")
            self.output.setPlainText(clip)
            QApplication.clipboard().setText(clip)
            self.history.add(clip, "math")
            self._reload_history()
            self.status.showMessage("✔ LaTeX copied to clipboard — paste it into any AI chat")
            return
        self.status.showMessage("Running OCR…")
        QApplication.processEvents()
        try:
            text = ocr.image_to_text(path)
        except ocr.TesseractMissing as e:
            QMessageBox.warning(self, "Tesseract not found", str(e))
            self.status.showMessage("OCR unavailable — install Tesseract")
            return
        except Exception as e:
            QMessageBox.warning(self, "OCR failed", str(e))
            return
        if not text:
            self.status.showMessage("No text found in that image")
            return
        self.input.setPlainText(text)
        self.clean_now()
        self.status.showMessage(f"OCR done — {len(text)} chars extracted, cleaned below")

    # ---------------------------------------------------------------- snip

    def start_snip(self) -> None:
        if self.snip_overlay.isVisible():
            return
        self._was_visible = self.isVisible()
        self.hide()                       # get ClipFix out of the screenshot
        QTimer.singleShot(260, self._begin_capture)

    def _begin_capture(self) -> None:
        try:
            pix, geo = grab.capture_screen()
        except Exception as e:            # belt & braces: never crash here
            pix, geo = None, None
            print("capture error:", e, file=sys.stderr)
        if pix is None:
            self._restore_after_snip()
            QMessageBox.warning(self, "Screen capture failed", grab.FAIL_HINT)
            return
        self.snip_overlay.start(pix, geo)

    def _restore_after_snip(self) -> None:
        if self._was_visible:
            self.show_window()

    def _on_snip_done(self, img) -> None:
        if img is None:
            self._restore_after_snip()
            self.status.showMessage("Snip cancelled")
            return
        if self._math_mode():
            latex = self._run_math_ocr(img)
            if latex is None:
                self._restore_after_snip()
                return
            clip = mathocr.format_for_clipboard(latex)
            QApplication.clipboard().setText(clip)
            self.history.add(clip, "math")
            self._reload_history()
            self.output.setPlainText(clip)
            if self._was_visible:
                self.show_window()
                self.status.showMessage("✔ LaTeX copied — paste it into any AI chat")
            else:
                self._notify("✔ Math copied as LaTeX", clip[:120])
            return
        try:
            text = ocr.image_to_text(img)
        except ocr.TesseractMissing as e:
            self._restore_after_snip()
            QMessageBox.warning(self, "Tesseract not found", str(e))
            return
        except Exception as e:
            self._restore_after_snip()
            QMessageBox.warning(self, "OCR failed", str(e))
            return
        if not text:
            self._restore_after_snip()
            self.status.showMessage("No text found in the selection")
            self._notify("ClipFix", "No text found in that selection.")
            return
        cleaned = cleaner.clean(text, self._steps())
        QApplication.clipboard().setText(cleaned)
        self.history.add(cleaned, "snip")
        self._reload_history()
        self.input.setPlainText(text)
        self.output.setPlainText(cleaned)
        if self._was_visible:
            self.show_window()
            self.status.showMessage("✔ Snipped text copied to clipboard & saved to history")
        else:
            # Snipped from the background — stay out of the way.
            preview = cleaned[:120] + ("…" if len(cleaned) > 120 else "")
            self._notify("✔ Copied to clipboard", preview)

    # ------------------------------------------------------------ history

    _SOURCE_ICON = {"clean": "✨", "ocr": "🖼", "snip": "✂", "manual": "＋", "math": "∑"}

    def _reload_history(self) -> None:
        self.hist_list.clear()
        for item in self.history.all(self.search.text()):
            icon = self._SOURCE_ICON.get(item.source, "•")
            pin = "📌 " if item.pinned else ""
            li = QListWidgetItem(f"{pin}{icon}  {item.preview}\n{item.when}")
            li.setData(Qt.ItemDataRole.UserRole, item.id)
            li.setToolTip(item.text[:600])
            self.hist_list.addItem(li)

    def _load_history_item(self, li: QListWidgetItem) -> None:
        item = self.history.get(li.data(Qt.ItemDataRole.UserRole))
        self.output.setPlainText(item.text)
        self.status.showMessage("Loaded from history — double-click an item to copy instantly")

    def _copy_history_item(self, li: QListWidgetItem) -> None:
        item = self.history.get(li.data(Qt.ItemDataRole.UserRole))
        QApplication.clipboard().setText(item.text)
        self.status.showMessage("✔ Copied history item to clipboard")

    def _history_menu(self, pos) -> None:
        it = self.hist_list.currentItem()
        if it is None:
            return
        item_id = it.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.addAction("Copy", lambda: self._copy_history_item(it))
        menu.addAction("Pin / Unpin", lambda: (self.history.toggle_pin(item_id), self._reload_history()))
        menu.addAction("Delete", lambda: (self.history.delete(item_id), self._reload_history()))
        menu.exec(self.hist_list.mapToGlobal(pos))

    def _clear_history(self) -> None:
        if QMessageBox.question(
            self, "Clear history", "Delete all unpinned history items?"
        ) == QMessageBox.StandardButton.Yes:
            self.history.clear_unpinned()
            self._reload_history()

    # -------------------------------------------------------------- theme

    def _apply_theme(self, name: str) -> None:
        QApplication.instance().setStyleSheet(themes.qss(name))
        self.settings.setValue("theme", name)


# ---------------------------------------------------------------- startup

def run() -> None:
    want_snip = "--snip" in sys.argv

    # If ClipFix is already running, hand the command to that instance.
    probe = QLocalSocket()
    probe.connectToServer(_SOCKET_NAME)
    if probe.waitForConnected(300):
        probe.write(b"snip" if want_snip else b"show")
        probe.flush()
        probe.waitForBytesWritten(500)
        probe.disconnectFromServer()
        return

    app = QApplication(sys.argv)
    app.setApplicationName("ClipFix")
    app.setWindowIcon(_app_icon())

    win = MainWindow()

    # Single-instance server: `clipfix --snip` from a system shortcut
    # reaches this running instance.
    QLocalServer.removeServer(_SOCKET_NAME)
    server = QLocalServer()
    server.listen(_SOCKET_NAME)

    def _on_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def _read() -> None:
            msg = bytes(conn.readAll()).decode(errors="ignore")
            if "snip" in msg:
                win.start_snip()
            else:
                win.show_window()

        conn.readyRead.connect(_read)

    server.newConnection.connect(_on_connection)
    app._clipfix_server = server          # keep a reference alive

    if win.tray is not None:
        app.setQuitOnLastWindowClosed(False)

    if want_snip:
        # Started fresh just to snip: stay hidden, snip immediately.
        win._was_visible = False
        QTimer.singleShot(350, win.start_snip)
        if win.tray is None:
            win.show()                    # no tray to live in — show the app
    else:
        win.show()

    sys.exit(app.exec())
