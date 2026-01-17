# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('/Users/zzk/workspace/vibe/formularity/src/calc_graph.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/module_manager.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/persistence.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/layout_store.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/export.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/static', 'static'), ('/Users/zzk/workspace/vibe/formularity/src/sample_grid_formula.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/sample_def.py', '.'), ('/Users/zzk/workspace/vibe/formularity/src/sample_formula.py', '.')]
binaries = []
hiddenimports = ['nicegui', 'nicegui.elements', 'nicegui.native', 'webview', 'uvicorn', 'starlette', 'fastapi', 'httptools', 'websockets', 'watchfiles', 'dataclasses_json', 'engineio.async_drivers.threading', 'socketio']
tmp_ret = collect_all('nicegui')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pywebview')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('uvicorn')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('starlette')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('fastapi')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['/Users/zzk/workspace/vibe/formularity/src/app_v2.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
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
    name='Formularity',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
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
    upx=True,
    upx_exclude=[],
    name='Formularity',
)
app = BUNDLE(
    coll,
    name='Formularity.app',
    icon=None,
    bundle_identifier='com.formularity.app',
)
