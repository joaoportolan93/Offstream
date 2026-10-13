# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [
    ('assets', 'assets'),
]
binaries = []
hiddenimports = [
    'storage',
    'config',
    'download_manager',
    'utils',
    'downloaders',
    'downloaders.youtube_downloader',
    'downloaders.spotify_downloader',
    'ui',
    'ui.widgets',
    'ui.dialogs',
    'ui.pages',
    'ui.pages.home_page',
    'ui.pages.history_page',
    'ui.pages.favorites_page',
    'ui.pages.settings_page',
]

# Coleta completa de yt-dlp e spotdl (extratores, plugins, templates e configs)
for pkg in ('yt_dlp', 'spotdl'):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'test'],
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
    name='Offstream',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icon.ico'],
)
