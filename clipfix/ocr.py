"""
OCR helpers for ClipFix — wraps pytesseract with friendly error messages.
"""

from __future__ import annotations

import shutil

from PIL import Image, ImageOps


class TesseractMissing(RuntimeError):
    pass


def tesseract_available() -> bool:
    import pytesseract
    if shutil.which("tesseract"):
        return True
    # On Windows, check the default install location.
    import os
    default = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(default):
        pytesseract.pytesseract.tesseract_cmd = default
        return True
    return False


INSTALL_HINT = (
    "Tesseract OCR engine not found.\n\n"
    "Linux:   sudo apt install tesseract-ocr\n"
    "Windows: install from https://github.com/UB-Mannheim/tesseract/wiki\n"
    "         (default path C:\\Program Files\\Tesseract-OCR is auto-detected)"
)


def _preprocess(img: Image.Image) -> Image.Image:
    """Light preprocessing that helps tesseract on screenshots."""
    img = img.convert("L")                      # grayscale
    img = ImageOps.autocontrast(img)
    if img.width < 1000:                        # upscale small crops
        scale = max(2, 1000 // max(img.width, 1))
        img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    return img


def image_to_text(source) -> str:
    """
    OCR an image.  `source` may be a file path or a PIL Image.
    Raises TesseractMissing if the engine isn't installed.
    """
    import pytesseract

    if not tesseract_available():
        raise TesseractMissing(INSTALL_HINT)

    img = source if isinstance(source, Image.Image) else Image.open(source)
    text = pytesseract.image_to_string(_preprocess(img))
    return text.strip()
