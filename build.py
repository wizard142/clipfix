"""Build a standalone ClipFix executable for the current operating system.

Run this script on the operating system you want to target. PyInstaller builds
native binaries, so Windows releases must be built on Windows and Linux
releases must be built on Linux.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
ICON = ASSETS / "icon.png"
APP_NAME = "ClipFix"


def main() -> None:
    if not ASSETS.exists():
        raise SystemExit("Missing assets directory; cannot create a branded build.")

    separator = ";" if platform.system() == "Windows" else ":"
    for directory in (ROOT / "build", ROOT / "dist"):
        shutil.rmtree(directory, ignore_errors=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        APP_NAME,
        "--add-data",
        f"{ASSETS}{separator}assets",
        "--collect-all",
        "pynput",
        "--collect-all",
        "platformdirs",
    ]
    if ICON.exists():
        command.extend(["--icon", str(ICON)])
    command.append("main.py")

    print("Building ClipFix for", platform.system())
    subprocess.run(command, cwd=ROOT, check=True)

    suffix = ".exe" if platform.system() == "Windows" else ""
    output = ROOT / "dist" / f"{APP_NAME}{suffix}"
    if not output.exists():
        raise SystemExit(f"Build finished but {output} was not created.")
    print(f"\nBuild complete: {output}")
    print("Tesseract OCR remains a required system dependency for image and screen OCR.")


if __name__ == "__main__":
    main()
