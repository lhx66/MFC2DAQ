# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['modular_control_combined.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('libdaq-2.0.0.dll', '.'),
        ('Lockzhiner_DAQ122_CPP_Api_CN.md', '.')
    ],
    hiddenimports=[
        'numpy',
        'pandas',
        'serial',
        'serial.tools.list_ports',
        'PyQt5',
        'PyQt5.QtCore',
        'PyQt5.QtWidgets',
        'PyQt5.QtGui',
        'ctypes',
        'threading'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy'],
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
    name='modular_control_combined',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
