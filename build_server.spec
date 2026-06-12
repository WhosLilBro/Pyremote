# build_server.spec
# PyInstaller spec-файл для серверной части PyRemote.

import sys
import os

block_cipher = None

# Xlib нужен только на Linux
_xlib_imports = [] if sys.platform == 'win32' else [
    'Xlib',
    'Xlib.display',
    'Xlib.ext',
    'Xlib.ext.randr',
    'Xlib.protocol',
    'Xlib.keysymdef',
]

a = Analysis(
    ['run_server.py'],
    pathex=['.'],
    binaries=[],
    datas=[],
    hiddenimports=[
        # cryptography
        'cryptography',
        'cryptography.hazmat.primitives',
        'cryptography.hazmat.primitives.asymmetric.rsa',
        'cryptography.hazmat.primitives.asymmetric.padding',
        'cryptography.hazmat.primitives.hashes',
        'cryptography.hazmat.primitives.serialization',
        'cryptography.hazmat.backends',
        'cryptography.hazmat.backends.openssl',
        'cryptography.hazmat.backends.openssl.backend',
        'cryptography.x509',
        'cryptography.x509.oid',
        # mss
        'mss',
        'mss.windows',
        'mss.linux',
        'mss.darwin',
        # Pillow
        'PIL',
        'PIL.Image',
        'PIL.ImageTk',
        'PIL.JpegImagePlugin',
        # pyautogui
        'pyautogui',
        'pyscreeze',
        'mouseinfo',
        # tkinter
        'tkinter',
        'tkinter.ttk',
        'tkinter.scrolledtext',
        # стандартные
        'ssl',
        'hashlib',
        'threading',
        'json',
        'struct',
        'io',
        'platform',
        'datetime',
    ] + _xlib_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'numpy',
        'scipy',
        'pandas',
        'pytest',
        'IPython',
        'jupyter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PyRemote_Server',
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
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='PyRemote_Server',
)
