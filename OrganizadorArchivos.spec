# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs

datas = [
    ('iconos', 'iconos'),
    ('version.txt', '.'),
]

binaries = collect_dynamic_libs('cv2')
hiddenimports = ['PIL._tkinter_finder']
tmp_ret = collect_all('deepface')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('retinaface')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('tf_keras')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pillow_heif')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('imageio_ffmpeg')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo,
    FixedFileInfo,
    StringFileInfo,
    StringTable,
    StringStruct,
    VarFileInfo,
    VarStruct,
)

with open("version.txt", "r", encoding = "utf-8") as archivo:
    textoVersion = archivo.read().strip()

# Windows exige exactamente 4 números enteros para filevers y prodvers
partesVersion = [int(numero) for numero in textoVersion.split(".")]
while len(partesVersion) < 4:
    partesVersion.append(0)
tuplaVersion = tuple(partesVersion[:4])

infoVersion = VSVersionInfo(
    ffi = FixedFileInfo(
        filevers = tuplaVersion,
        prodvers = tuplaVersion,
        mask = 0x3F,
        flags = 0x0,
        OS = 0x40004,
        fileType = 0x1,
        subtype = 0x0,
        date = (0, 0),
    ),
    kids = [
        StringFileInfo(
            [
                StringTable(
                    "0c0a04b0",
                    [
                        StringStruct("CompanyName", "Diego Arroyo Palacios"),
                        StringStruct("FileDescription", "Organizador de Archivos"),
                        StringStruct("FileVersion", textoVersion),
                        StringStruct("InternalName", "OrganizadorArchivos"),
                        StringStruct("OriginalFilename", "OrganizadorArchivos.exe"),
                        StringStruct("ProductName", "Organizador de Archivos"),
                        StringStruct("ProductVersion", textoVersion),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [3082, 1200])]),
    ],
)

a = Analysis(
    ['OrganizadorArchivos.py'],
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
    exclude_binaries = True,
    name = 'OrganizadorArchivos',
    debug = False,
    bootloader_ignore_signals = False,
    strip = False,
    upx = False,
    console = False,
    icon = ['iconos\\app.ico'],
    version = infoVersion,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip = False,
    upx = False,
    upx_exclude = [],
    name = 'OrganizadorArchivos',
)