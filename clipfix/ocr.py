"""OCR helpers for ClipFix using the system Tesseract executable.

Tesseract is intentionally started as a clean external process. A packaged
PyInstaller app can carry its own OpenSSL and Qt libraries; letting those leak
into CachyOS's system Tesseract process causes version-conflict failures.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

from .grab import _find_tool, _tool_environment


class TesseractMissing(RuntimeError):
    pass


class TesseractFailed(RuntimeError):
    pass


INSTALL_HINT = (
    "Tesseract OCR engine not found.\n\n"
    "CachyOS / Arch:  sudo pacman -S tesseract\n"
    "Debian / Ubuntu: sudo apt install tesseract-ocr\n"
    "Windows: install from https://github.com/UB-Mannheim/tesseract/wiki\n"
    "         (the default path is detected automatically)"
)


def _tesseract_path() -> str | None:
    """Find Tesseract independently of a graphical launcher's PATH."""
    found = _find_tool("tesseract")
    if found:
        return found
    default = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    return default if os.path.exists(default) else None


def tesseract_available() -> bool:
    return _tesseract_path() is not None


def _preprocess(img: Image.Image) -> Image.Image:
    """Light preprocessing that helps Tesseract on screenshots."""
    img = img.convert("L")
    img = ImageOps.autocontrast(img)
    if img.width < 1000:
        scale = max(2, 1000 // max(img.width, 1))
        img = img.resize((img.width * scale, img.height * scale), Image.Resampling.LANCZOS)
    return img


def image_to_text(source) -> str:
    """Read text from a path or PIL image using a system Tesseract process."""
    executable = _tesseract_path()
    if not executable:
        raise TesseractMissing(INSTALL_HINT)

    image = source if isinstance(source, Image.Image) else Image.open(source)
    image = _preprocess(image)

    with tempfile.TemporaryDirectory(prefix="clipfix_ocr_") as directory:
        root = Path(directory)
        input_path = root / "input.png"
        output_base = root / "result"
        output_path = root / "result.txt"
        image.save(input_path, "PNG")

        try:
            process = subprocess.run(
                [executable, str(input_path), str(output_base)],
                env=_tool_environment(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=45,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise TesseractFailed("Tesseract took too long to finish. Try a smaller selection.") from exc
        except OSError as exc:
            raise TesseractFailed(f"Could not start Tesseract: {exc}") from exc

        if process.returncode != 0:
            details = process.stderr.strip() or "No technical details were provided."
            raise TesseractFailed(f"Tesseract could not read this image.\n\n{details}")
        if not output_path.exists():
            raise TesseractFailed("Tesseract finished without producing text.")
        return output_path.read_text(encoding="utf-8", errors="replace").strip()
