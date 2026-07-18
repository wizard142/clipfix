#!/usr/bin/env python3
"""ClipFix — text extraction & cleanup tool.  Run:  python main.py"""
import sys

try:
    from clipfix.app import run
except ModuleNotFoundError as e:
    print(f"\n  Missing dependency: {e.name}\n")
    print("  Did you activate the virtual environment first?\n")
    print("      source .venv/bin/activate        (Linux)")
    print("      .venv\\Scripts\\activate           (Windows)\n")
    print("  If you haven't installed dependencies yet:\n")
    print("      python -m pip install -r requirements.txt\n")
    sys.exit(1)

if __name__ == "__main__":
    run()
