# ⚡ ClipFix

**Text extraction & cleanup tool for Linux and Windows.**

Text from PDFs, images, websites and ebooks often doesn't copy cleanly — line
breaks land mid-sentence, encoding gets mangled (`â€™` instead of `'`), or the
text can't be selected at all. ClipFix fixes all of that:

- **Paste & Clean** — paste messy text, get clean text. Repairs broken line
  breaks (PDF-style hard wraps), de-hyphenates split words, fixes mojibake /
  encoding corruption (even doubly-encoded), strips invisible characters,
  normalizes whitespace.
- **Screen Snip OCR** — press **Ctrl+Shift+X** anywhere, your screen freezes,
  drag a box over *any* text (even uncopyable text in images, videos, locked
  PDFs) → it's OCR'd, cleaned, and put on your clipboard automatically.
- **Image OCR** — drag any image or screenshot into the app to extract its text.
- **∑ Math mode** — flip the Math toggle and the snip tool reads *equations*
  instead of plain text: fractions, integrals, exponents, Greek letters…
  converted to LaTeX and copied, ready to paste into ChatGPT/Claude/any AI
  assistant or a Markdown doc. Made for students stuck with unselectable
  worksheet problems. (Optional install — see below.)
- **Clipboard history** — every cleaned snippet is saved locally (SQLite).
  Search it, pin favorites, double-click to re-copy.
- **Runs in the background** — closing the window keeps ClipFix in the
  system tray, so the snip shortcut works even with the app "closed".
  Snips taken from the background just land on your clipboard with a
  notification — no window popping up in your way.
- **Six themes** — Midnight, Daylight, Nord, Dracula, Catppuccin, and
  Solarized, switchable from the 🎨 selector in the sidebar.

![dark theme](assets/screenshot_dark.png)
![light theme](assets/screenshot_light.png)

## Install & run

Requires **Python 3.10+** and the **Tesseract** OCR engine (for the OCR features).

### Linux

```bash
sudo apt install tesseract-ocr        # Debian/Ubuntu (Fedora: sudo dnf install tesseract)
git clone <this repo> && cd clipfix
python -m pip install -r requirements.txt
python main.py
```

> **Wayland note:** on Wayland, apps can't read the screen or listen for
> global hotkeys directly, so ClipFix does two things:
>
> 1. **Screen capture** falls back to your desktop's native screenshot tool
>    automatically — `spectacle` (KDE Plasma, usually preinstalled), `grim`
>    (Hyprland/Sway), or `gnome-screenshot` (GNOME).
> 2. **The Ctrl+Shift+X hotkey** should be registered as a system shortcut
>    that runs `python main.py --snip`. Thanks to ClipFix's single-instance
>    socket, that command triggers the already-running app (or starts it
>    in the tray). On KDE Plasma:
>    *System Settings → Keyboard → Shortcuts → Add New → Command*, enter
>    `/path/to/clipfix/.venv/bin/python /path/to/clipfix/main.py --snip`,
>    then assign **Ctrl+Shift+X**.
>
> On X11 sessions (and Windows) none of this is needed — the built-in
> global hotkey and capture just work.

### Windows

1. Install [Python](https://www.python.org/downloads/) (tick *Add to PATH*).
2. Install [Tesseract for Windows](https://github.com/UB-Mannheim/tesseract/wiki)
   — the default location `C:\Program Files\Tesseract-OCR` is auto-detected.
3. Then:

```bat
git clone <this repo> && cd clipfix
python -m pip install -r requirements.txt
python main.py
```

### Optional: Math OCR (∑ Math mode)

Math mode uses the [pix2tex / LaTeX-OCR](https://github.com/lukas-blecher/LaTeX-OCR)
model. It's a bigger install (~1 GB, one time) because it ships a neural
network — everything else in ClipFix works fine without it.

```bash
# inside the clipfix folder, with the venv active:
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install pix2tex
```

> torch and torchvision must be installed **together, from the same index**.
> Mixing them (one from PyPI, one from the PyTorch index) causes
> `RuntimeError: operator torchvision::nms does not exist` — fix it with:
> `python -m pip install --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cpu`

The model weights (~65 MB) download automatically the first time you use
Math mode. First conversion takes ~10 s (model loading); after that it's
fast. Tip: snip ONE equation at a time — the model is trained on single
formulas, not whole pages.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+Shift+X` | **Global** — freeze screen, drag a box, OCR → clipboard |
| `Ctrl+Enter` | Clean the input text |
| `Ctrl+Shift+C` | Copy the cleaned result |

## How it works

```
clipfix/
├── main.py            entry point (also handles `--snip`)
└── clipfix/
    ├── app.py         main window, tray, single-instance socket, wiring
    ├── cleaner.py     text cleaning engine (pure functions, unit-tested)
    ├── ocr.py         pytesseract wrapper + image preprocessing
    ├── mathocr.py     equation → LaTeX via pix2tex (optional)
    ├── grab.py        screen capture with Wayland-safe fallbacks
    ├── snip.py        fullscreen frozen-screen selection overlay
    ├── hotkey.py      global hotkey via pynput (X11/Windows)
    ├── history.py     SQLite clipboard history
    └── themes.py      palette-driven themes (6 built in — add your own!)
```

The cleaning engine is a pipeline of independent, toggleable steps:
encoding repair → quote normalization → line-break repair → whitespace
normalization → URL tracking-param stripping. Line-break repair uses
heuristics (sentence-ending punctuation, capitalization, bullets, headings,
trailing hyphens) to tell *real* paragraph breaks from PDF hard wraps.

History is stored per-user: `~/.local/share/ClipFix/history.db` on Linux,
`%APPDATA%\ClipFix\history.db` on Windows.

## Troubleshooting

**`ModuleNotFoundError: No module named 'PyQt6'` (or `PIL`)** — you forgot to
activate the venv. Run `source .venv/bin/activate` first (you should see
`(.venv)` in your prompt), then `python main.py`.

**`bad interpreter: ...no such file or directory` when running pip** — the
project folder was moved after the venv was created (venvs hard-code their
path). Either use `python -m pip ...` instead of `pip ...`, or rebuild:
`rm -rf .venv && python -m venv .venv`, reactivate, reinstall.

**`externally-managed-environment`** — you're using the system pip on
Arch/Debian instead of the venv's. Activate the venv first; the error
disappears.

**`RuntimeError: operator torchvision::nms does not exist`** — torch and
torchvision are mismatched builds. Reinstall both from the same index:
`python -m pip install --force-reinstall torch torchvision --index-url
https://download.pytorch.org/whl/cpu`

**Math mode gives weird LaTeX** — snip a single equation, tightly cropped.
Whole paragraphs or multiple equations confuse the model.

## Tests

```bash
python -m pytest tests/
```

## Build a standalone executable (optional)

```bash
python -m pip install pyinstaller
pyinstaller --noconsole --name ClipFix --onefile main.py
```

(Tesseract still needs to be installed separately on the target machine.)

## License

MIT
