"""Writes version.json for a freshly published release. Usage: bump_manifest.py 4.1.0"""
import json
import sys
from datetime import date
from pathlib import Path

root = Path(__file__).resolve().parent.parent
ver = sys.argv[1]
base = f"https://github.com/alegawhats-del/PhotoGrabber/releases/download/v{ver}"
notes = (root / "NOTES.md").read_text(encoding="utf-8").strip()
data = {
    "version": ver,
    "date": date.today().isoformat(),
    "notes": notes,
    "setup": f"{base}/PhotoGrabber-Setup-{ver}.exe",
    "setup_free": f"{base}/PhotoGrabberFree-Setup-{ver}.exe",
}
(root / "version.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("version.json ->", ver)
