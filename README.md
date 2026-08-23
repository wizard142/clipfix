# ⚡ ClipFix

**Text extraction & cleanup tool for Linux and Windows.**

## Download ClipFix

> **Latest stable release: [ClipFix v1.1.1](https://github.com/wizard142/clipfix/releases/tag/v1.1.1)**
>
> **[Download for Windows](https://github.com/wizard142/clipfix/releases/download/v1.1.1/clipfix-windows-x86_64.zip)** · **[Download for Linux](https://github.com/wizard142/clipfix/releases/download/v1.1.1/clipfix-linux-x86_64.tar.gz)**
>
> Extract the download and launch `ClipFix` (`ClipFix.exe` on Windows). Python is not required.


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

## Download & install

**ClipFix is a real desktop application.** The code in this repository is the
source version; GitHub Releases is where people should get normal Windows and
Linux downloads. Once a version tag is published, the included release workflow
builds those downloads automatically.

| Platform | Download | One-time OCR requirement |
|---|---|---|
| Windows 10/11 | `clipfix-windows-x86_64.zip` from **Releases** | Install [Tesseract for Windows](https://github.com/UB-Mannheim/tesseract/wiki). The default `C:\\Program Files\\Tesseract-OCR` location is detected automatically. |
| Linux x86_64 | `clipfix-linux-x86_64.tar.gz` from **Releases** | Install `tesseract-ocr` using your distribution's package manager. |

After extracting the download, launch `ClipFix` (`ClipFix.exe` on Windows).
Python is **not** required for people using these release builds. Tesseract is
still needed for image and screen OCR; paste-and-clean works without it.

> **Wayland note:** Wayland limits direct screen capture and global keyboard
> shortcuts. ClipFix automatically tries your desktop's native screenshot tool.
> Register **Ctrl+Shift+X** as a system shortcut that runs
> `ClipFix --snip` to keep the screen snip action available from anywhere.

## Run from source

Use this only if you want to develop or test ClipFix. Python 3.10+ and Tesseract
are required.

### Linux

```bash
sudo apt install tesseract-ocr        # Fedora: sudo dnf install tesseract
git clone <this repo> && cd clipfix
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Windows

```bat
git clone <this repo> && cd clipfix
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

Install [Tesseract for Windows](https://github.com/UB-Mannheim/tesseract/wiki)
before using image or screen OCR.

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

## Create releases

The repository includes a native build script and a GitHub Actions release
workflow. PyInstaller creates binaries for the **current operating system**, so
build Windows on Windows and Linux on Linux.

```bash
python -m pip install -r requirements.txt -r requirements-build.txt
python build.py
```

The native executable is written to `dist/ClipFix` (`dist/ClipFix.exe` on
Windows). Tesseract remains a separate system dependency for OCR.

To publish installers automatically through GitHub, push the changed files and
then create a version tag:

```bash
git add .
git commit -m "Prepare ClipFix v1.1.0"
git push origin main
git tag v1.1.0
git push origin v1.1.0
```

GitHub will build both platforms and attach the `.zip` and `.tar.gz` downloads
to a new **Releases** page.

## License

MIT
