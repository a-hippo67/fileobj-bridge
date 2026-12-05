# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec：jsonbridge 单文件 exe。

build:  pyinstaller packaging/jsonbridge.spec --noconfirm
产物:   dist/jsonbridge.exe
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(SPEC)))  # 仓库根
SIB = os.path.dirname(ROOT)  # 兄弟目录（ooxml-bridge / note-encode）

hidden = [
    # fileobj.formats 动态导入，全部显式列出
    "fileobj.formats." + n
    for n in (
        "txt", "md", "tex", "json", "url", "reg", "xml", "svg", "html", "rtf",
        "mhtml", "zip", "sb3", "tar", "gz", "tgz", "docx", "xlsx", "pptx",
        "png", "jpeg", "gif", "bmp", "webp", "tiff", "ico", "wav", "mp3",
        "midi", "ogg", "mp4", "mov", "pdf", "obj", "stl", "glb", "ply", "off",
        "3mf", "rle", "mc", "psd", "dpx", "msi", "lnk", "ldb", "mp", "flac",
        "aac", "mkv", "webm", "avi", "flv", "fbx", "3d", "7z", "rar",
    )
] + [
    "jsontool", "jsontool.anim", "jsontool.anim3d", "jsontool.animrender",
    "jsontool.tts", "jsontool.spill", "jsontool.sidefile", "jsontool.external",
    "web", "web.service", "web.server",
    "qtgui", "qtgui.app", "qtgui.tools", "qtgui.workbench",
    "qtgui.toolbrowser", "qtgui.filepreview", "qtgui.inspect",
    "qtgui.graphview", "qtgui.viewer3d",
    "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets",
    "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore",
    "ooxml_bridge", "ooxml_bridge.jsonio", "ooxml_bridge.docgen",
    "ooxml_bridge.opc", "notesbridge",
    "pyttsx3", "pyttsx3.drivers", "pyttsx3.drivers.sapi5",
    "comtypes",
]

a = Analysis(
    [os.path.join(ROOT, "packaging", "entry.py")],
    pathex=[ROOT, SIB],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)

# imageio-ffmpeg 的 ffmpeg.exe 必须随包（anim/anim3d 的 MP4 输出依赖）。
# 冻结环境 imageio_ffmpeg 找不到包目录，entry.py 用 IMAGEIO_FFMPEG_EXE 指路。
try:
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    a.binaries.append(("ffmpeg.exe", ffmpeg_exe, "BINARY"))
except Exception as _exc:  # 没有 imageio_ffmpeg 就退化为无 MP4
    print("WARN: imageio_ffmpeg not bundled:", _exc)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="jsonbridge",
    console=True,
    upx=False,
)
