# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

project_root = Path(SPECPATH)
datas = [
    (str(project_root / "assets"), "assets"),
    (str(project_root / "browser_extension"), "browser_extension"),
]
binaries = []
hiddenimports = [
    "yt_dlp",
    "yt_dlp.extractor",
    "yt_dlp.postprocessor",
    "mutagen",
    "mutagen.id3",
    "mutagen.mp3",
    "mutagen.mp4",
    "mutagen.flac",
    "mutagen.oggopus",
    "qrcode",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
]

for pkg in ("yt_dlp_ejs", "curl_cffi", "gallery_dl"):
    try:
        pkg_datas, pkg_bins, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_bins
        hiddenimports += pkg_hidden
    except Exception:
        pass

bin_dir = project_root / "bin"
if bin_dir.is_dir():
    for name in ("ffmpeg.exe", "ffprobe.exe", "deno.exe", "ffmpeg", "ffprobe", "deno"):
        candidate = bin_dir / name
        if candidate.is_file():
            binaries.append((str(candidate), "bin"))

a = Analysis(
    ["main.py"],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "scipy", "pandas"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KHUNDownloadManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(project_root / "assets" / "icon.ico") if (project_root / "assets" / "icon.ico").is_file() else None,
)

# Native Messaging Host (console stdio executable for Chrome/Edge/Brave/Firefox)
host_a = Analysis(
    ["khun_native_host.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6", "tkinter", "matplotlib", "numpy", "scipy", "pandas", "PIL"],
    noarchive=False,
)
host_pyz = PYZ(host_a.pure)
host_exe = EXE(
    host_pyz,
    host_a.scripts,
    [],
    exclude_binaries=True,
    name="khun_native_host",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    host_exe,
    host_a.binaries,
    host_a.zipfiles,
    host_a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="KHUNDownloadManager",
)
