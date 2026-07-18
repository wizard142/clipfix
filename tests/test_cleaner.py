"""Unit tests for the ClipFix cleaning engine.  Run:  python -m pytest tests/"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from clipfix import cleaner


def test_mojibake():
    assert cleaner.fix_encoding("donâ€™t") == "don\u2019t"
    assert cleaner.fix_encoding("â€œhiâ€") == "\u201chi\u201d"
    assert cleaner.fix_encoding("cafÃ©") == "café"


def test_ligatures_and_invisibles():
    assert cleaner.fix_encoding("eﬃcient") == "efficient"
    assert cleaner.fix_encoding("a​b­c") == "abc"
    assert cleaner.fix_encoding("a b") == "a b"


def test_dehyphenation():
    src = "This is an inter-\nnational agreement."
    assert cleaner.repair_linebreaks(src) == "This is an international agreement."


def test_pdf_linebreak_join():
    src = "The quick brown fox jumps over\nthe lazy dog and keeps on\nrunning."
    assert cleaner.repair_linebreaks(src) == (
        "The quick brown fox jumps over the lazy dog and keeps on running."
    )


def test_paragraphs_preserved():
    src = "First paragraph line one\ncontinues here.\n\nSecond paragraph."
    out = cleaner.repair_linebreaks(src)
    assert out == "First paragraph line one continues here.\n\nSecond paragraph."


def test_bullets_preserved():
    src = "Shopping list:\n- apples\n- bread\n1. first\n2. second"
    out = cleaner.repair_linebreaks(src)
    for token in ("- apples", "- bread", "1. first", "2. second"):
        assert token in out.split("\n"), out


def test_whitespace():
    assert cleaner.normalize_whitespace("a   b\t\tc") == "a b c"
    assert cleaner.normalize_whitespace("word ,  next .") == "word, next."
    assert cleaner.normalize_whitespace("a\n\n\n\n\nb") == "a\n\nb"


def test_quotes():
    assert cleaner.normalize_quotes("‘hi’ “there”") == "'hi' \"there\""


def test_url_tracking():
    src = "see https://x.com/page?utm_source=nl&utm_medium=email&id=7 now"
    out = cleaner.strip_urls_tracking(src)
    assert "utm_" not in out and "id=7" in out


def test_full_pipeline():
    src = "Itâ€™s a  test of the\ncleaning   pipeline.\n\n\n\nNew para."
    out = cleaner.clean(src)
    assert out == "It\u2019s a test of the cleaning pipeline.\n\nNew para."


def test_double_mojibake():
    assert cleaner.fix_encoding("ItÃ¢Â€Â™s fine") == "It\u2019s fine"
