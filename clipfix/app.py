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
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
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
        self.resize(1160, 740)
        self.setMinimumSize(920, 620)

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
        splitter.setHandleWidth(1)
        outer.addWidget(splitter)

        # ---------- Sidebar ----------
        side = QFrame(objectName="Sidebar")
        sv = QVBoxLayout(side)
        sv.setContentsMargins(18, 20, 18, 16)
        sv.setSpacing(12)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(2)
        brand_box.addWidget(QLabel("ClipFix", objectName="Brand"))
        brand_box.addWidget(QLabel("TEXT, UNSTUCK.", objectName="BrandSub"))
        sv.addLayout(brand_box)

        side_divider = QFrame(objectName="Divider")
        side_divider.setFrameShape(QFrame.Shape.HLine)
        sv.addWidget(side_divider)

        self.sidebar_snip = QPushButton("Screen snip", objectName="SidebarAction")
        self.sidebar_snip.setToolTip("Capture any text on screen")
        self.sidebar_snip.clicked.connect(self.start_snip)
        sv.addWidget(self.sidebar_snip)
        sv.addWidget(QLabel("Shortcut  ·  Ctrl + Shift + X", objectName="ShortcutHint"))

        sv.addSpacing(8)
        sv.addWidget(QLabel("RECENT", objectName="SectionLabel"))

        self.search = QLineEdit(objectName="Search")
        self.search.setPlaceholderText("Search history")
        self.search.setClearButtonEnabled(True)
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

        sv.addWidget(QLabel("APPEARANCE", objectName="SectionLabel"))
        self.theme_combo = QComboBox(objectName="ThemePicker")
        self.theme_combo.addItems(themes.names())
        self.theme_combo.setToolTip("Change the application theme")
        sv.addWidget(self.theme_combo)

        clear_btn = QPushButton("Clear unpinned history", objectName="Ghost")
        clear_btn.clicked.connect(self._clear_history)
        sv.addWidget(clear_btn)

        splitter.addWidget(side)

        # ---------- Main workspace ----------
        main = QWidget(objectName="Workspace")
        mv = QVBoxLayout(main)
        mv.setContentsMargins(28, 24, 28, 18)
        mv.setSpacing(12)

        hero = QHBoxLayout()
        hero_copy = QVBoxLayout()
        hero_copy.setSpacing(3)
        hero_copy.addWidget(QLabel("Turn any text into usable text.", objectName="HeroTitle"))
        hero_copy.addWidget(QLabel(
            "Paste it, capture it, or drop an image. ClipFix cleans the rest.",
            objectName="HeroSub",
        ))
        hero.addLayout(hero_copy, 1)
        self.new_capture_btn = QPushButton("New capture", objectName="Secondary")
        self.new_capture_btn.setToolTip("Clear the workspace and begin a new capture")
        self.new_capture_btn.clicked.connect(self.start_fresh)
        hero.addWidget(self.new_capture_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.status_chip = QLabel("Ready", objectName="StatusChip")
        hero.addWidget(self.status_chip, 0, Qt.AlignmentFlag.AlignTop)
        mv.addLayout(hero)

        action_bar = QFrame(objectName="ActionBar")
        av = QHBoxLayout(action_bar)
        av.setContentsMargins(12, 12, 12, 12)
        av.setSpacing(8)
        self.snip_btn = QPushButton("Screen snip", objectName="Primary")
        self.snip_btn.setToolTip("Capture and copy text from anywhere on your screen")
        self.snip_btn.clicked.connect(self.start_snip)
        self.paste_btn = QPushButton("Paste & clean", objectName="Secondary")
        self.paste_btn.clicked.connect(self.paste_and_clean)
        self.open_image_btn = QPushButton("Open image", objectName="Secondary")
        self.open_image_btn.setToolTip("Extract text from an image or screenshot")
        self.open_image_btn.clicked.connect(self._choose_image)
        self.math_btn = QPushButton("Math mode", objectName="MathMode")
        self.math_btn.setCheckable(True)
        self.math_btn.setToolTip(
            "Read snips and images as equations and copy them as LaTeX."
        )
        av.addWidget(self.snip_btn)
        av.addWidget(self.paste_btn)
        av.addWidget(self.open_image_btn)
        av.addStretch(1)
        av.addWidget(self.math_btn)
        mv.addWidget(action_bar)

        input_header = QHBoxLayout()
        input_header.addWidget(QLabel("INPUT", objectName="PaneTitle"))
        input_header.addStretch(1)
        input_header.addWidget(QLabel("Paste text or drop an image", objectName="PaneHint"))
        mv.addLayout(input_header)

        self.input = DropTextEdit(
            "Paste hard-to-copy text here…\n\n"
            "You can also drop a screenshot or image here."
        )
        self.input.setObjectName("InputEditor")
        self.input.setMinimumHeight(170)
        self.input.imageDropped.connect(self._ocr_file)
        mv.addWidget(self.input, 3)

        options_card = QFrame(objectName="OptionsCard")
        ov = QHBoxLayout(options_card)
        ov.setContentsMargins(12, 8, 12, 8)
        ov.setSpacing(14)
        ov.addWidget(QLabel("CLEANUP", objectName="OptionsTitle"))
        self.opt_boxes: dict[str, QCheckBox] = {}
        for key in ("encoding", "linebreaks", "whitespace", "quotes", "urls"):
            cb = QCheckBox(cleaner.STEP_LABELS[key].replace("&", "&&"))
            cb.setChecked(key in cleaner.DEFAULT_STEPS)
            self.opt_boxes[key] = cb
            ov.addWidget(cb)
        ov.addStretch(1)
        mv.addWidget(options_card)

        result_header = QHBoxLayout()
        result_header.addWidget(QLabel("RESULT", objectName="PaneTitle"))
        result_header.addStretch(1)
        self.result_hint = QLabel("Cleaned text appears here", objectName="PaneHint")
        result_header.addWidget(self.result_hint)
        mv.addLayout(result_header)

        self.output = QPlainTextEdit(objectName="OutputEditor")
        self.output.setPlaceholderText("Your cleaned text will appear here.")
        self.output.setMinimumHeight(170)
        mv.addWidget(self.output, 3)

        out_actions = QHBoxLayout()
        self.copy_btn = QPushButton("Copy", objectName="Primary")
        self.copy_btn.setToolTip("Copy result to clipboard (Ctrl+Shift+C)")
        self.copy_btn.clicked.connect(self.copy_result)
        save_btn = QPushButton("Save capture", objectName="Secondary")
        save_btn.setToolTip("Save this capture to History")
        save_btn.clicked.connect(self.save_result)
        clear_btn = QPushButton("Clear", objectName="GhostAction")
        clear_btn.setToolTip("Clear the current capture without saving")
        clear_btn.clicked.connect(self.clear_workspace)
        clean_btn = QPushButton("Clean text", objectName="GhostAction")
        clean_btn.setToolTip("Clean the input text (Ctrl+Enter)")
        clean_btn.clicked.connect(self.clean_now)
        out_actions.addWidget(self.copy_btn)
        out_actions.addWidget(save_btn)
        out_actions.addWidget(clear_btn)
        out_actions.addStretch(1)
        out_actions.addWidget(clean_btn)
        mv.addLayout(out_actions)

        splitter.addWidget(main)
        splitter.setSizes([282, 878])
        splitter.setCollapsible(1, False)

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.messageChanged.connect(self._update_status_chip)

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

    def _update_status_chip(self, message: str) -> None:
        """Keep the visible workspace status short while retaining full detail below."""
        text = message.lower()
        if not message or text.startswith("ready"):
            label = "Ready"
        elif "copied" in text:
            label = "Copied"
        elif "saved" in text:
            label = "Saved"
        elif "ocr" in text or "reading" in text:
            label = "Reading"
        elif "cleaned" in text:
            label = "Cleaned"
        elif "cancel" in text:
            label = "Cancelled"
        elif "failed" in text or "unavailable" in text:
            label = "Needs attention"
        else:
            label = "Working"
        self.status_chip.setText(label)

    def _steps(self) -> tuple[str, ...]:
        return tuple(k for k, cb in self.opt_boxes.items() if cb.isChecked())

    def clean_now(self) -> None:
        raw = self.input.toPlainText()
        if not raw.strip():
            self.status.showMessage("Nothing to clean — paste some text first")
            return
        result = cleaner.clean(raw, self._steps())
        self.output.setPlainText(result)
        self.result_hint.setText("Ready to copy")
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
        self.result_hint.setText("Copied to clipboard")
        self.status.showMessage("Copied to clipboard" + ("  ·  saved to history" if save else ""))

    def _capture_text(self) -> str:
        """Return the useful text in the workspace, favouring the cleaned result."""
        output = self.output.toPlainText().strip()
        return output or self.input.toPlainText().strip()

    def save_result(self) -> bool:
        """Save the current capture, whether it has been cleaned yet or not."""
        text = self._capture_text()
        if not text:
            self.status.showMessage("Nothing to save yet")
            return False
        self.history.add(text, "manual")
        self._reload_history()
        self.result_hint.setText("Saved to History")
        self.status.showMessage("Saved to History")
        return True

    def clear_workspace(self) -> None:
        """Clear capture text while keeping the user's cleanup preferences intact."""
        self.input.clear()
        self.output.clear()
        self.result_hint.setText("Cleaned text appears here")
        self.status.showMessage("Workspace cleared")
        self.input.setFocus()

    def start_fresh(self) -> None:
        """Offer to save the active capture before starting over."""
        if not self._capture_text():
            self.clear_workspace()
            return

        prompt = QMessageBox(self)
        prompt.setIcon(QMessageBox.Icon.Question)
        prompt.setWindowTitle("Start a fresh capture?")
        prompt.setText("Would you like to save the current capture first?")
        prompt.setInformativeText(
            "Saved captures stay available in History. Your cleanup settings will stay as they are."
        )
        save_btn = prompt.addButton("Save & start fresh", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = prompt.addButton("Start fresh", QMessageBox.ButtonRole.DestructiveRole)
        prompt.addButton(QMessageBox.StandardButton.Cancel)
        prompt.setDefaultButton(save_btn)
        prompt.exec()

        chosen = prompt.clickedButton()
        if chosen is save_btn:
            if not self.save_result():
                return
        elif chosen is not discard_btn:
            return
        self.clear_workspace()
        self.status.showMessage("Ready for a new capture")

    def _choose_image(self) -> None:
        """Open a local image for OCR without requiring drag and drop."""
        image_filter = "Images (" + " ".join(f"*{ext}" for ext in IMAGE_EXTS) + ")"
        path, _ = QFileDialog.getOpenFileName(self, "Choose an image", "", image_filter)
        if path:
            self._ocr_file(path)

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
        self.math_btn.setText("Math mode: on" if on else "Math mode")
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

    _SOURCE_LABEL = {
        "clean": "Cleaned text", "ocr": "Image OCR", "snip": "Screen snip",
        "manual": "Saved result", "math": "Math OCR",
    }

    def _reload_history(self) -> None:
        self.hist_list.clear()
        for item in self.history.all(self.search.text()):
            source = self._SOURCE_LABEL.get(item.source, "ClipFix")
            pin = "Pinned · " if item.pinned else ""
            li = QListWidgetItem(f"{pin}{source}\n{item.preview}\n{item.when}")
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
