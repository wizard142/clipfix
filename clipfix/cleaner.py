"""
ClipFix text cleaning engine.

Turns messy copy-pasted text (from PDFs, ebooks, OCR, websites) into
clean, usable text. Each fixer is a small pure function so they can be
toggled individually from the GUI and unit-tested in isolation.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Mojibake / encoding corruption
# ---------------------------------------------------------------------------

# Common UTF-8-decoded-as-Latin-1/Windows-1252 sequences seen in the wild.
_MOJIBAKE_MAP = {
    "\u00e2\u20ac\u2122": "\u2019",  # right single quote
    "\u00e2\u20ac\u02dc": "\u2018",  # left single quote
    "\u00e2\u20ac\u0153": "\u201c",  # left double quote
    "\u00e2\u20ac\u009d": "\u201d",  # right double quote
    "\u00e2\u20ac\u201d": "\u2014",  # em dash
    "\u00e2\u20ac\u201c": "\u2013",  # en dash
    "\u00e2\u20ac\u00a6": "\u2026",  # ellipsis
    "\u00e2\u20ac\u00a2": "\u2022",  # bullet
    "\u00c2\u00a0": " ",          # non-breaking space mojibake
    "\u00c3\u00a9": "\u00e9",
    "\u00c3\u00a8": "\u00e8",
    "\u00c3\u00a1": "\u00e1",
    "\u00c3\u00b3": "\u00f3",
    "\u00c3\u00ba": "\u00fa",
    "\u00c3\u00b1": "\u00f1",
    "\u00c3\u00bc": "\u00fc",
    "\u00c3\u00b6": "\u00f6",
    "\u00c3\u00a4": "\u00e4",
    "\u00ef\u00bb\u00bf": "",    # stray BOM as mojibake
    "\u00e2\u20ac": "\u201d",     # bare fallback, must stay LAST
}

_LIGATURES = {
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
}

# Characters that should simply vanish.
_INVISIBLES = re.compile(
    "["
    "​‌‍"   # zero-width space / non-joiner / joiner
    "⁠"               # word joiner
    "﻿"               # BOM
    "­"               # soft hyphen
    "\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f"  # control chars (keep tab/newline/CR)
    "]"
)


def _mojibake_score(text: str) -> int:
    """Count characters that strongly suggest mis-decoded UTF-8."""
    score = sum(text.count(m) for m in ("Ã", "Â", "â"))
    score += sum(1 for ch in text if "\x80" <= ch <= "\x9f")
    return score


def _redecode(text: str) -> str:
    """One repair attempt on a chunk: re-encode as CP1252/Latin-1, re-decode
    as UTF-8, repeated while it keeps removing mojibake markers."""
    for _ in range(3):
        score = _mojibake_score(text)
        if score == 0:
            break
        for enc in ("cp1252", "latin-1"):
            try:
                candidate = text.encode(enc).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
            if candidate != text and _mojibake_score(candidate) <= score:
                text = candidate
                break
        else:
            break
    return text


def _demojibake(text: str) -> str:
    """
    Generic repair for UTF-8 text mis-decoded as Latin-1/CP1252 — including
    the doubly-encoded case ("Ã¢Â€Â™").

    Tries the whole text first; if corruption remains, retries token by
    token so one unrepairable spot doesn't block fixing the rest.
    """
    text = _redecode(text)
    if _mojibake_score(text) == 0:
        return text
    parts = re.split(r"(\s+)", text)
    return "".join(
        _redecode(p) if p.strip() and _mojibake_score(p) else p for p in parts
    )


def fix_encoding(text: str) -> str:
    """Repair common mojibake, ligatures, exotic spaces and invisible chars."""
    # Known-sequence map first (clears invalid/truncated single-mojibake that
    # would make a whole-text re-decode fail), then the generic re-decode for
    # anything left (incl. doubly-encoded text), then the map once more.
    for _ in range(2):
        for bad, good in _MOJIBAKE_MAP.items():
            text = text.replace(bad, good)
        text = _demojibake(text)
    for bad, good in _LIGATURES.items():
        text = text.replace(bad, good)
    # Normalize the many unicode space variants to a plain space.
    text = re.sub(r"[   -   　]", " ", text)
    text = _INVISIBLES.sub("", text)
    return text


def normalize_quotes(text: str) -> str:
    """Convert curly quotes and odd dashes to plain ASCII equivalents."""
    replacements = {
        "‘": "'", "’": "'", "‚": "'", "‛": "'",
        "“": '"', "”": '"', "„": '"', "‟": '"',
        "′": "'", "″": '"',
        "–": "-", "—": " - ", "―": " - ",
        "…": "...",
    }
    for bad, good in replacements.items():
        text = text.replace(bad, good)
    return text


# ---------------------------------------------------------------------------
# Line-break repair (the PDF nightmare)
# ---------------------------------------------------------------------------

_BULLET = re.compile(r"^\s*([\-\*•▪●◦⁃∙]|\d+[\.\)]|[a-zA-Z][\.\)])\s+")
_HEADING_LIKE = re.compile(r"^\s*(#{1,6}\s|[A-Z0-9][A-Z0-9 \t:\-]{6,}$)")


def _looks_like_new_block(line: str) -> bool:
    """Heuristic: does this line start a new logical block (don't merge)?"""
    if not line.strip():
        return True
    if _BULLET.match(line):
        return True
    if _HEADING_LIKE.match(line):
        return True
    return False


def _ends_sentence(line: str) -> bool:
    return bool(re.search(r"[.!?:;…]['\")\]]?\s*$", line))


def repair_linebreaks(text: str) -> str:
    """
    Rejoin lines that were hard-wrapped by a PDF/ebook while keeping real
    paragraph breaks, bullets and headings intact.

    Rules of thumb:
      * blank line            -> paragraph break (kept)
      * line ends with hyphen -> word was split, glue directly
      * line doesn't end a sentence AND next line continues in lowercase
        or the line is "full width" -> join with a space
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    out: list[str] = []
    buffer = ""

    def flush() -> None:
        nonlocal buffer
        if buffer:
            out.append(buffer)
            buffer = ""

    for i, raw in enumerate(lines):
        line = raw.rstrip()
        if not line.strip():
            flush()
            out.append("")           # preserve paragraph break
            continue

        if not buffer:
            buffer = line.strip()
            continue

        nxt = line.strip()
        if _looks_like_new_block(raw):
            flush()
            buffer = nxt
            continue

        # De-hyphenate words split across lines: "inter-\nnational"
        if re.search(r"[a-z]-$", buffer) and re.match(r"^[a-z]", nxt):
            buffer = buffer[:-1] + nxt
            continue

        # Sentence clearly over AND next line starts a new sentence -> break.
        if _ends_sentence(buffer) and re.match(r"^[A-Z\"'“(\[]", nxt):
            flush()
            buffer = nxt
            continue

        buffer += " " + nxt

    flush()

    # Collapse 3+ consecutive blank lines to a single blank line.
    result = "\n".join(out)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip("\n")


# ---------------------------------------------------------------------------
# Whitespace
# ---------------------------------------------------------------------------

def normalize_whitespace(text: str) -> str:
    """Collapse runs of spaces/tabs, strip trailing space, tidy blank lines."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [re.sub(r"[ \t]{2,}", " ", ln).rstrip() for ln in lines]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # No space before punctuation, one space after.
    text = re.sub(r" +([,.;:!?%\)])", r"\1", text)
    text = re.sub(r"([,;:!?])(?=[^\s\d\)\]\}'\".,;:!?])", r"\1 ", text)
    return text.strip()


def strip_urls_tracking(text: str) -> str:
    """Remove tracking junk (utm_*, fbclid…) from URLs found in the text."""
    def _clean_url(m: re.Match) -> str:
        url = m.group(0)
        url = re.sub(r"[?&](utm_[a-z]+|fbclid|gclid|igshid|mc_eid|ref)=[^&\s]*", "", url)
        url = re.sub(r"\?&", "?", url).rstrip("?&")
        return url
    return re.sub(r"https?://\S+", _clean_url, text)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

DEFAULT_STEPS = ("encoding", "linebreaks", "whitespace")

STEP_FUNCS = {
    "encoding": fix_encoding,
    "linebreaks": repair_linebreaks,
    "whitespace": normalize_whitespace,
    "quotes": normalize_quotes,
    "urls": strip_urls_tracking,
}

STEP_LABELS = {
    "encoding": "Fix encoding & invisible chars",
    "linebreaks": "Repair broken line breaks",
    "whitespace": "Normalize whitespace",
    "quotes": "Straighten curly quotes",
    "urls": "Strip URL tracking params",
}


def clean(text: str, steps: tuple[str, ...] = DEFAULT_STEPS) -> str:
    """Run the selected cleaning steps, in canonical order."""
    order = ["encoding", "quotes", "linebreaks", "whitespace", "urls"]
    for name in order:
        if name in steps:
            text = STEP_FUNCS[name](text)
    return text


def stats(before: str, after: str) -> str:
    """Small human-readable summary shown in the status bar."""
    return (
        f"{len(before):,} → {len(after):,} chars · "
        f"{before.count(chr(10)) + 1} → {after.count(chr(10)) + 1} lines"
    )
