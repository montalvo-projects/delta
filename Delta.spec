# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec do Delta (aplicativo de desktop).
#   .venv\Scripts\python.exe -m PyInstaller --noconfirm Delta.spec
# Gera dist\Delta\Delta.exe (onefile, sem console, com ícone).

from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [("delta.ico", ".")]
binaries = []
hiddenimports = ["pystray._win32"]

for pacote in ("faster_whisper", "ctranslate2", "edge_tts", "ddgs"):
    d, b, h = collect_all(pacote)
    datas += d
    binaries += b
    hiddenimports += h
hiddenimports += collect_submodules("yt_dlp")

a = Analysis(
    ["delta_app.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["playwright", "pyinstaller"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Delta",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=["delta.ico"],
)
