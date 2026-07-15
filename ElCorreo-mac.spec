# -*- mode: python ; coding: utf-8 -*-
# Spec para macOS: genera dist/ElCorreo.app
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = ['flask', 'jinja2', 'werkzeug', 'bs4', 'lxml', 'lxml.etree', 'lxml._elementpath', 'requests', 'charset_normalizer', 'webview', 'webview.platforms.cocoa']
hiddenimports += collect_submodules('webview')


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('templates', 'templates'), ('static', 'static')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ElCorreo',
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
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='ElCorreo',
)

app = BUNDLE(
    coll,
    name='ElCorreo.app',
    icon='elcorreo.icns',
    bundle_identifier='com.vic.elcorreo',
    info_plist={
        'CFBundleName': 'El Correo',
        'CFBundleDisplayName': 'El Correo',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
        # La app carga http://127.0.0.1 (Flask local): permitir tráfico no-HTTPS
        'NSAppTransportSecurity': {'NSAllowsArbitraryLoads': True},
    },
)
