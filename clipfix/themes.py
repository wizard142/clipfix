"""
Palette-driven themes for ClipFix.

Each theme is a small color dictionary; one shared QSS template is filled
in with those colors.  Adding a new theme = adding one dict.
"""

from string import Template

PALETTES = {
    "Midnight": dict(
        bg="#15171c", panel="#1b1e25", panel2="#23272f", input="#1b1e25",
        item="#21252e", border="#2a2f3a", border2="#313847",
        text="#e6e9ef", subtext="#7b8496", brand="#ffffff",
        accent="#409cff", accent_hover="#5babff", accent_text="#0b1220",
        hover="#262b36", pressed="#222733", sel_bg="#24344d",
        text_sel="#2d4a75", check_border="#3a4152",
        scroll="#333a48", scroll_hover="#3f4757",
    ),
    "Daylight": dict(
        bg="#f5f6f8", panel="#eceef2", panel2="#ffffff", input="#ffffff",
        item="#ffffff", border="#e2e5eb", border2="#d4d8e0",
        text="#1f2430", subtext="#6b7280", brand="#101420",
        accent="#2f7de1", accent_hover="#4a90e8", accent_text="#ffffff",
        hover="#f0f3f8", pressed="#e6eaf2", sel_bg="#e3efff",
        text_sel="#cfe3ff", check_border="#c3c9d4",
        scroll="#c9cfda", scroll_hover="#b6bdcb",
    ),
    "Nord": dict(
        bg="#242933", panel="#2e3440", panel2="#3b4252", input="#2e3440",
        item="#3b4252", border="#434c5e", border2="#4c566a",
        text="#eceff4", subtext="#81a1c1", brand="#eceff4",
        accent="#88c0d0", accent_hover="#9fd0dd", accent_text="#2e3440",
        hover="#434c5e", pressed="#333b4a", sel_bg="#39485e",
        text_sel="#4c6a88", check_border="#4c566a",
        scroll="#4c566a", scroll_hover="#5e6a80",
    ),
    "Dracula": dict(
        bg="#21222c", panel="#282a36", panel2="#343746", input="#282a36",
        item="#343746", border="#3c3f51", border2="#44475a",
        text="#f8f8f2", subtext="#8b93b8", brand="#f8f8f2",
        accent="#bd93f9", accent_hover="#caa4fc", accent_text="#1e1f29",
        hover="#3c3f51", pressed="#2c2e3a", sel_bg="#44475a",
        text_sel="#5a5d78", check_border="#44475a",
        scroll="#44475a", scroll_hover="#565a75",
    ),
    "Catppuccin": dict(
        bg="#181825", panel="#1e1e2e", panel2="#313244", input="#1e1e2e",
        item="#26263a", border="#313244", border2="#45475a",
        text="#cdd6f4", subtext="#a6adc8", brand="#f5e0dc",
        accent="#89b4fa", accent_hover="#a5c4fc", accent_text="#11111b",
        hover="#313244", pressed="#26263a", sel_bg="#33415c",
        text_sel="#3b5079", check_border="#45475a",
        scroll="#45475a", scroll_hover="#585b70",
    ),
    "Solarized": dict(
        bg="#eee8d5", panel="#e4ddc6", panel2="#fdf6e3", input="#fdf6e3",
        item="#fdf6e3", border="#d9d2bc", border2="#ccc4ab",
        text="#586e75", subtext="#839496", brand="#073642",
        accent="#268bd2", accent_hover="#3f9ce0", accent_text="#fdf6e3",
        hover="#f6f0dd", pressed="#e8e1cc", sel_bg="#d5e8f5",
        text_sel="#c3ddf0", check_border="#bcb391",
        scroll="#c9c2a9", scroll_hover="#b5ad92",
    ),
}

DEFAULT_THEME = "Midnight"

_TEMPLATE = Template("""
* { font-family: 'Segoe UI', 'Ubuntu', 'Noto Sans', sans-serif; }
QMainWindow, QWidget#Root { background: $bg; }
QWidget { color: $text; font-size: 13px; }

QFrame#Sidebar { background: $panel; border-right: 1px solid $border; }
QLabel#Brand { font-size: 17px; font-weight: 700; color: $brand; padding: 2px; }
QLabel#BrandSub { color: $subtext; font-size: 11px; }

QLineEdit#Search {
    background: $panel2; border: 1px solid $border2; border-radius: 8px;
    padding: 7px 10px; color: $text;
}
QLineEdit#Search:focus { border: 1px solid $accent; }

QListWidget#HistoryList { background: transparent; border: none; outline: none; }
QListWidget#HistoryList::item {
    background: $item; border: 1px solid $border;
    border-radius: 9px; margin: 3px 2px; padding: 8px;
}
QListWidget#HistoryList::item:hover { background: $hover; }
QListWidget#HistoryList::item:selected { background: $sel_bg; border: 1px solid $accent; }

QLabel.paneTitle { color: $subtext; font-size: 11px; font-weight: 700; letter-spacing: 1px; }

QPlainTextEdit {
    background: $input; border: 1px solid $border; border-radius: 10px;
    padding: 10px; color: $text; font-size: 13.5px;
    selection-background-color: $text_sel;
}
QPlainTextEdit:focus { border: 1px solid $accent; }
QPlainTextEdit[dragOver="true"] { border: 2px dashed $accent; }

QPushButton {
    background: $panel2; color: $text; border: 1px solid $border2;
    border-radius: 8px; padding: 8px 14px; font-weight: 600;
}
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton#Primary { background: $accent; color: $accent_text; border: none; }
QPushButton#Primary:hover { background: $accent_hover; }
QPushButton#Ghost { background: transparent; border: none; color: $subtext; }
QPushButton#Ghost:hover { color: $text; }

QComboBox {
    background: $panel2; color: $text; border: 1px solid $border2;
    border-radius: 8px; padding: 6px 10px; font-weight: 600;
}
QComboBox:hover { border: 1px solid $accent; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    image: none; border-left: 5px solid transparent; border-right: 5px solid transparent;
    border-top: 6px solid $subtext; margin-right: 8px;
}
QComboBox QAbstractItemView {
    background: $panel; color: $text; border: 1px solid $border2;
    border-radius: 8px; selection-background-color: $sel_bg;
    selection-color: $text; outline: none; padding: 4px;
}

QMenu { background: $panel; color: $text; border: 1px solid $border2; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 5px; }
QMenu::item:selected { background: $sel_bg; }

QCheckBox { color: $subtext; spacing: 6px; }
QCheckBox::indicator { width: 15px; height: 15px; border-radius: 4px;
                       border: 1px solid $check_border; background: $input; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; }

QStatusBar { background: $panel; color: $subtext; border-top: 1px solid $border; }
QToolTip { background: $panel2; color: $text; border: 1px solid $border2; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $scroll; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $scroll_hover; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { height: 0px; }
QSplitter::handle { background: $border; width: 2px; }

QMessageBox { background: $panel; }
""")


def names() -> list[str]:
    return list(PALETTES)


def qss(name: str) -> str:
    return _TEMPLATE.substitute(PALETTES.get(name, PALETTES[DEFAULT_THEME]))
