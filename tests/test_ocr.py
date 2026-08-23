from types import SimpleNamespace

from PIL import Image

from clipfix import ocr


def test_ocr_runs_system_tesseract_with_clean_environment(monkeypatch):
    seen = {}

    monkeypatch.setattr(ocr, "_tesseract_path", lambda: "/usr/bin/tesseract")
    monkeypatch.setattr(
        ocr,
        "_tool_environment",
        lambda: {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/usr/lib"},
    )

    def fake_run(command, **kwargs):
        seen["command"] = command
        seen["environment"] = kwargs["env"]
        output_path = command[2] + ".txt"
        with open(output_path, "w", encoding="utf-8") as output:
            output.write("Recovered text\n")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(ocr.subprocess, "run", fake_run)

    result = ocr.image_to_text(Image.new("RGB", (20, 20), "white"))

    assert result == "Recovered text"
    assert seen["command"][0] == "/usr/bin/tesseract"
    assert seen["environment"]["LD_LIBRARY_PATH"] == "/usr/lib"
