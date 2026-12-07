"""Prints VERSION from photo_grabber.py (used by the release workflow)."""
import re
from pathlib import Path

src = (Path(__file__).resolve().parent.parent / "photo_grabber.py").read_text(encoding="utf-8")
m = re.search(r'^VERSION\s*=\s*"(\d+\.\d+\.\d+)"', src, re.M)
if not m:
    raise SystemExit("VERSION not found in photo_grabber.py")
print(m.group(1))
