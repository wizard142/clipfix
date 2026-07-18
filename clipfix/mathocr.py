"""
Math OCR for ClipFix — turns images of equations into LaTeX.

Uses the pix2tex (LaTeX-OCR) model.  It's an optional, heavyweight
dependency (PyTorch), so everything here degrades gracefully when it
isn't installed: `available()` returns False and the GUI shows install
instructions instead of crashing.
"""

from __future__ import annotations

from PIL import Image

INSTALL_HINT = (
    "Math OCR needs the pix2tex model (a one-time ~1 GB install).\n\n"
    "In your ClipFix folder, with the venv active:\n\n"
    "  python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu\n"
    "  python -m pip install pix2tex\n\n"
    "(torch and torchvision MUST come from the same index — installing\n"
    "them separately causes 'operator torchvision::nms does not exist'.)\n\n"
    "The model weights (~65 MB) download automatically on first use.\n"
    "Regular text OCR keeps working without any of this."
)

_MODEL = None          # lazy singleton; tests may inject a fake here
_LOAD_ERROR: str | None = None
_IMPORT_ERROR: str | None = None   # traceback if pix2tex is installed but broken


def available() -> bool:
    """True if pix2tex imports cleanly.  Distinguishes 'not installed'
    (import_error() → None) from 'installed but broken' (→ traceback)."""
    global _IMPORT_ERROR
    if _MODEL is not None:          # injected/loaded model counts as available
        return True
    import traceback as tb
    try:
        import pix2tex.cli  # noqa: F401
        _IMPORT_ERROR = None
        return True
    except ModuleNotFoundError as e:
        # A missing module = genuinely not installed (pix2tex itself or a
        # dependency like torch) → the install hint is the right message.
        _IMPORT_ERROR = None if e.name in (None, "pix2tex", "torch") else tb.format_exc()
        return False
    except Exception:
        _IMPORT_ERROR = tb.format_exc()
        return False


def import_error() -> str | None:
    """Traceback string if pix2tex is installed but fails to import."""
    return _IMPORT_ERROR


def _load_model():
    """Load the LaTeX-OCR model once.  Handles newer-PyTorch pickle rules."""
    global _MODEL, _LOAD_ERROR
    if _MODEL is not None:
        return _MODEL
    import torch
    from pix2tex.cli import LatexOCR

    try:
        _MODEL = LatexOCR()
    except Exception as first_err:
        # PyTorch >= 2.6 defaults torch.load(weights_only=True), which the
        # pix2tex checkpoint (a full pickle from the official repo) fails.
        # Retry with the pre-2.6 behavior for this trusted checkpoint only.
        orig_load = torch.load
        try:
            torch.load = lambda *a, **k: orig_load(*a, **{**k, "weights_only": False})
            _MODEL = LatexOCR()
        except Exception:
            _LOAD_ERROR = str(first_err)
            raise
        finally:
            torch.load = orig_load
    return _MODEL


def image_to_latex(source) -> str:
    """
    OCR an image of math into a LaTeX string.
    `source` may be a file path or a PIL Image.
    Raises ImportError (not installed) or RuntimeError (load failure).
    """
    if not available():
        raise ImportError(INSTALL_HINT)
    img = source if isinstance(source, Image.Image) else Image.open(source)
    if img.mode != "RGB":
        img = img.convert("RGB")
    model = _load_model()
    latex = (model(img) or "").strip()
    return latex


def format_for_clipboard(latex: str) -> str:
    """Wrap bare LaTeX in $…$ so it pastes cleanly into AI chats/Markdown."""
    if not latex:
        return latex
    if latex.startswith("$") or "\\begin" in latex:
        return latex
    return f"${latex}$"
