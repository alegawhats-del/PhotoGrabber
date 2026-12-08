# -*- mode: python ; coding: utf-8 -*-
# Build:  set PG_EDITION=pro|free  ->  pyinstaller photo_grabber.spec --noconfirm
# Output: dist/PhotoGrabber (pro) or dist/PhotoGrabberFree (free), one-folder build.
# The installer (installer.iss) packs that folder into a single Setup exe.

import os
from PyInstaller.utils.hooks import collect_all

edition = os.environ.get("PG_EDITION", "pro")
folder = "PhotoGrabberFree" if edition == "free" else "PhotoGrabber"

datas, binaries, hiddenimports = [], [], []
# selenium: its bundled Selenium Manager picks the right driver for Chrome/Edge
for pkg in ("customtkinter", "CTkToolTip", "onnxruntime", "selenium"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

hiddenimports += ["PIL._tkinter_finder", "regex", "_edition"]
try:
    import undetected_chromedriver  # noqa: F401
    hiddenimports.append("undetected_chromedriver")
except Exception:
    pass

datas += [
    ("guide", "guide"),
    ("models/clip_visual_int8.onnx", "models"),
    ("models/text_embeddings.npz", "models"),
    ("icon_luxury_car.ico", "."),
]
# artwork: splash/activation background, sidebar header, logo
for bg in ("fon.webp", "fon.png", "fon.jpg", "side_hero.jpg", "logo.png"):
    if os.path.exists(bg):
        datas.append((bg, "."))

a = Analysis(
    ["photo_grabber.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["torch", "torchvision", "transformers", "scipy", "matplotlib", "pandas", "pytest", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Photo Grabber PRO",
    console=False,
    upx=False,
    icon=["icon_luxury_car.ico"],
)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name=folder)
