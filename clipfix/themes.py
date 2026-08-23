"""Visual tokens and shared QSS for ClipFix."""

from string import Template


PALETTES = {
    "Midnight": dict(
        bg="#0d1117", panel="#111827", panel2="#151e2d", input="#111a28",
        item="#151e2d", border="#243044", border2="#2d3b52",
        text="#e8eef8", subtext="#8b9ab2", brand="#f7fbff",
        accent="#4f9cff", accent_hover="#6baeff", accent_text="#07111f",
        hover="#1b283a", pressed="#142034", sel_bg="#1a3455",
        text_sel="#294b75", check_border="#3b4c66",
        scroll="#34445d", scroll_hover="#49607e", chip="#17253a",
    ),
    "Daylight": dict(
        bg="#f7f9fc", panel="#f0f3f8", panel2="#ffffff", input="#ffffff",
        item="#ffffff", border="#e1e7f0", border2="#ccd6e4",
        text="#172033", subtext="#6d7a8c", brand="#101827",
        accent="#2477e8", accent_hover="#428def", accent_text="#ffffff",
        hover="#f2f6fb", pressed="#e8eef7", sel_bg="#e1efff",
        text_sel="#cfe4ff", check_border="#b7c4d5",
        scroll="#c7d1de", scroll_hover="#acbacb", chip="#e8f2ff",
    ),
    "Nord": dict(
        bg="#252c39", panel="#2d3645", panel2="#354052", input="#2c3544",
        item="#364254", border="#46536a", border2="#57647b",
        text="#edf2f7", subtext="#9eb3cc", brand="#f2f6fa",
        accent="#87c1d2", accent_hover="#a0d2df", accent_text="#1e2b39",
        hover="#425067", pressed="#303a4c", sel_bg="#3a516a",
        text_sel="#4c6887", check_border="#5a6780",
        scroll="#56647c", scroll_hover="#6d7c96", chip="#354758",
    ),
    "Dracula": dict(
        bg="#20212c", panel="#282a37", panel2="#303342", input="#282a38",
        item="#333646", border="#424656", border2="#515668",
        text="#f8f8f2", subtext="#a2a7c4", brand="#fafafa",
        accent="#bd93f9", accent_hover="#cca9fc", accent_text="#201f2b",
        hover="#3b3f51", pressed="#303344", sel_bg="#4a4264",
        text_sel="#63577e", check_border="#5b6073",
        scroll="#555a6e", scroll_hover="#6c7186", chip="#393147",
    ),
    "Catppuccin": dict(
        bg="#181825", panel="#1e1e2e", panel2="#25263a", input="#202134",
        item="#292a40", border="#3b3c55", border2="#4b4c68",
        text="#cdd6f4", subtext="#a6adc8", brand="#f5e0dc",
        accent="#89b4fa", accent_hover="#a5c8fc", accent_text="#11111b",
        hover="#34354d", pressed="#292a40", sel_bg="#3a4767",
        text_sel="#4c6288", check_border="#5c5d77",
        scroll="#555670", scroll_hover="#6c6e8d", chip="#293752",
    ),
    "Solarized": dict(
        bg="#f6f1df", panel="#eee7d3", panel2="#fffaf0", input="#fffdf7",
        item="#fffaf0", border="#ddd2b9", border2="#cfc2a5",
        text="#425b61", subtext="#7e8c87", brand="#173c45",
        accent="#268bd2", accent_hover="#429dde", accent_text="#fdf6e3",
        hover="#f8f0df", pressed="#ede3ce", sel_bg="#d9ebf4",
        text_sel="#c4e0ed", check_border="#c1b492",
        scroll="#c8bea7", scroll_hover="#afa587", chip="#e5f0f2",
    ),
}

DEFAULT_THEME = "Midnight"

_TEMPLATE = Template("""
* {
    font-family: 'Inter', 'Segoe UI Variable', 'Segoe UI', 'Ubuntu', 'Noto Sans', sans-serif;
}
QMainWindow, QWidget#Root { background: $bg; }
QWidget { color: $text; font-size: 13px; }

QFrame#Sidebar {
    background: $panel;
    border-right: 1px solid $border;
}
QWidget#Workspace { background: $bg; }
QLabel#Brand {
    color: $brand;
    font-size: 23px;
    font-weight: 700;
    letter-spacing: -0.4px;
}
QLabel#BrandSub, QLabel#SectionLabel, QLabel#PaneTitle, QLabel#OptionsTitle {
    color: $subtext;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.15px;
}
QLabel#BrandSub { font-size: 9px; }
QLabel#ShortcutHint {
    background: $panel2;
    color: $subtext;
    border: 1px solid $border;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 600;
    padding: 6px 9px;
    min-height: 15px;
}
QFrame#Divider { background: $border; border: none; max-height: 1px; }

QLabel#HeroTitle {
    color: $brand;
    font-family: 'Noto Serif Display', 'Georgia', 'DejaVu Serif', serif;
    font-size: 26px;
    font-weight: 700;
    letter-spacing: -0.7px;
}
QLabel#HeroSub, QLabel#PaneHint {
    color: $subtext;
    font-size: 12px;
}
QLabel#StatusChip {
    background: $chip;
    color: $accent;
    border: 1px solid $border;
    border-radius: 10px;
    font-size: 11px;
    font-weight: 700;
    padding: 5px 9px;
}

QFrame#ActionBar, QFrame#OptionsCard {
    background: $panel;
    border: 1px solid $border;
    border-radius: 12px;
}
QFrame#OptionsCard { border-radius: 10px; }

QLineEdit#Search {
    background: $panel2;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 8px 10px;
    color: $text;
}
QLineEdit#Search:focus { border: 1px solid $accent; }

QListWidget#HistoryList {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget#HistoryList::item {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    margin: 2px 0;
    padding: 9px 9px;
}
QListWidget#HistoryList::item:hover { background: $hover; }
QListWidget#HistoryList::item:selected {
    background: $sel_bg;
    border: 1px solid $border2;
}

QPlainTextEdit {
    background: $input;
    border: 1px solid $border;
    border-radius: 12px;
    padding: 13px;
    color: $text;
    font-size: 13.5px;
    line-height: 1.45;
    selection-background-color: $text_sel;
}
QPlainTextEdit#OutputEditor { background: $panel2; }
QPlainTextEdit:focus { border: 1px solid $accent; }
QPlainTextEdit[dragOver="true"] {
    background: $hover;
    border: 2px dashed $accent;
}

QPushButton {
    background: $panel2;
    color: $text;
    border: 1px solid $border2;
    border-radius: 8px;
    padding: 8px 13px;
    font-weight: 600;
}
QPushButton:hover { background: $hover; border-color: $accent; }
QPushButton:pressed { background: $pressed; }
QPushButton#Primary, QPushButton#SidebarAction {
    background: $accent;
    color: $accent_text;
    border: 1px solid $accent;
    font-weight: 700;
}
QPushButton#Primary:hover, QPushButton#SidebarAction:hover {
    background: $accent_hover;
    border-color: $accent_hover;
}
QPushButton#SidebarAction { text-align: left; padding-left: 12px; }
QPushButton#Secondary { background: $panel2; }
QPushButton#MathMode { color: $subtext; }
QPushButton#MathMode:checked {
    background: $sel_bg;
    color: $accent;
    border-color: $accent;
}
QPushButton#Ghost, QPushButton#GhostAction {
    background: transparent;
    border: none;
    color: $subtext;
}
QPushButton#Ghost { text-align: left; padding-left: 2px; }
QPushButton#Ghost:hover, QPushButton#GhostAction:hover {
    background: transparent;
    color: $text;
    border: none;
}

QComboBox#ThemePicker {
    background: $panel2;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 7px 10px;
    font-weight: 600;
}
QComboBox#ThemePicker:hover, QComboBox#ThemePicker:focus { border: 1px solid $accent; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid $subtext;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background: $panel;
    color: $text;
    border: 1px solid $border2;
    selection-background-color: $sel_bg;
    selection-color: $text;
    outline: none;
    padding: 4px;
}

QCheckBox { color: $subtext; spacing: 6px; font-size: 11px; }
QCheckBox:hover { color: $text; }
QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border-radius: 4px;
    border: 1px solid $check_border;
    background: $input;
}
QCheckBox::indicator:checked { background: $accent; border-color: $accent; }

QMenu {
    background: $panel;
    color: $text;
    border: 1px solid $border2;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item { padding: 7px 22px; border-radius: 5px; }
QMenu::item:selected { background: $sel_bg; }

QStatusBar {
    background: $panel;
    color: $subtext;
    border-top: 1px solid $border;
    font-size: 11px;
    padding-left: 10px;
}
QToolTip {
    background: $panel2;
    color: $text;
    border: 1px solid $border2;
    border-radius: 6px;
    padding: 5px;
}

QScrollBar:vertical { background: transparent; width: 9px; margin: 3px; }
QScrollBar::handle:vertical { background: $scroll; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: $scroll_hover; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { height: 0; }
QSplitter::handle { background: $border; width: 1px; }
QMessageBox { background: $panel; }
""")


def names() -> list[str]:
    return list(PALETTES)


def qss(name: str) -> str:
    return _TEMPLATE.substitute(PALETTES.get(name, PALETTES[DEFAULT_THEME]))
