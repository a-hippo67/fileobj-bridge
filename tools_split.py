"""一次性构建脚本：把家族文件里的 handler 类抽成单格式文件。

生成的文件在 formats/ 根下，一格式一 py；旧的家族文件保留为源，等验证通过后删除。
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fileobj", "formats")

HEAD = '''"""%s 格式转换器（单一格式模块）。

由 _common 提供共享工具；本文件只包含本格式的 Handler 实现与注册。
"""
from __future__ import annotations

import os
import json
import gzip
import io
import re
import struct
import wave
import tarfile
import zipfile
import email
import email.policy
from typing import List, Optional, Tuple

from ..blob import blob, sha256, unblob
from ..deps import has_ooxml_bridge
from ..probe import sniff
from ..registry import Handler, Context, register
from ._common import (
    decode_text, encode_text, reg_unescape, reg_escape,
    clark_to_prefixed, prefixed_to_clark, element_to_obj, document_to_obj,
    obj_to_element, load_sub_bytes, wrap_entry, entry_bytes, walk_boxes,
    binary_obj, build_markup, BinaryHandler, PILLO,
)

'''


def extract_class(src: str, class_name: str) -> str:
    """从源码里截取 class Xxx: ... 到下一个顶层 class/def（或 EOF）。"""
    pat = re.compile(r"^class %s\b" % re.escape(class_name), re.M)
    m = pat.search(src)
    if not m:
        raise SystemExit("找不到类 %s" % class_name)
    start = m.start()
    nxt = re.search(r"^(?:class|def) \w", src[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(src)
    return src[start:end].rstrip() + "\n"


def read(name: str) -> str:
    with open(os.path.join(OUT, name), encoding="utf-8") as fh:
        return fh.read()


RENAMES = {
    "_wrap_entry": "wrap_entry",
    "_entry_bytes": "entry_bytes",
    "_load_sub_bytes": "load_sub_bytes",
    "_walk_boxes": "walk_boxes",
    "_obj_to_element": "obj_to_element",
    "_clark_to_prefixed": "clark_to_prefixed",
    "_reg_unescape": "reg_unescape",
    "_reg_escape": "reg_escape",
}


def normalize(cls: str) -> str:
    for old, new in RENAMES.items():
        cls = cls.replace(old, new)
    return cls


def write(name: str, cls: str, register_code: str, doc: str) -> None:
    cls = normalize(cls)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HEAD % doc)
        fh.write(cls)
        fh.write("\n\ndef register_format() -> None:\n    register(%s)\n" % register_code)


def main():
    text = read("textfmt.py")
    img = read("image.py")
    arch = read("archive.py")
    aud = read("audio.py")
    vid = read("video.py")
    cad = read("cad.py")
    cell = read("cellular.py")
    docf = read("docfmt.py")
    oox = read("ooxmlfmt.py")
    misc = read("misc.py")

    # 纯文本三兄弟
    for name, label in (("txt", "纯文本"), ("md", "Markdown 文档"), ("tex", "TeX 排版源文件")):
        write(name + ".py", extract_class(text, "TextHandler"),
              'TextHandler("%s", ("%s",), "%s")' % (name, name, label),
              name + " " + label)

    write("json.py", extract_class(text, "JsonHandler"), "JsonHandler()", "JSON 文档")
    write("url.py", extract_class(text, "UrlHandler"), "UrlHandler()", "Internet 快捷方式")
    write("reg.py",
          extract_class(text, "RegHandler").replace("_reg_unescape", "reg_unescape").replace("_reg_escape", "reg_escape"),
          "RegHandler()", "Windows 注册表脚本")
    write("xml.py", extract_class(text, "MarkupHandler"), 'MarkupHandler("xml", ("xml",), with_tree=True)', "XML 文档")
    write("svg.py", extract_class(text, "MarkupHandler"), 'MarkupHandler("svg", ("svg",), "矢量图（XML 方言）", with_tree=True)', "SVG 矢量图")

    # markup 三兄弟：build 用 _common 的 build_markup，不再依赖 MarkupHandler 类
    for cls_name, name, doc in (
        ("HtmlHandler", "html", "HTML 网页"),
        ("RtfHandler", "rtf", "RTF 富文本"),
        ("MhtmlHandler", "mhtml", "MHTML 网页归档"),
    ):
        cls = extract_class(text, cls_name)
        cls = cls.replace("build = MarkupHandler.build", "build = staticmethod(build_markup)")
        write(name + ".py", cls, cls_name + "()", doc)

    # 图片：ImageHandler 单实例（原文件里 Image 是模块全局，单文件里改用 PILLO）
    img_cls = extract_class(img, "ImageHandler").replace("Image.", "PILLO.")
    for name, pil, exts in (("png", "PNG", "png"), ("jpeg", "JPEG", "jpeg jpg"),
                            ("gif", "GIF", "gif"), ("bmp", "BMP", "bmp"),
                            ("webp", "WEBP", "webp"), ("tiff", "TIFF", "tiff tif")):
        exts_tuple = ", ".join('"%s"' % e for e in exts.split())
        write(name + ".py", img_cls,
              'ImageHandler("%s", (%s,), "%s")' % (name, exts_tuple, pil), name + " 图片")

    # 归档
    zip_cls = extract_class(arch, "ZipHandler")
    write("zip.py", zip_cls.replace('extensions = ("zip", "sb3")', 'extensions = ("zip",)'),
          "ZipHandler()", "ZIP 归档")
    write("sb3.py", zip_cls.replace('extensions = ("zip", "sb3")', 'extensions = ("sb3",)'),
          "ZipHandler()", "Scratch 3.0 项目（zip 容器）")
    write("tar.py", extract_class(arch, "TarHandler"), "TarHandler()", "TAR 归档")
    for name in ("gz", "tgz"):
        write(name + ".py", extract_class(arch, "GzipHandler"), "GzipHandler()", name + " gzip 流")

    # 音频
    write("wav.py", extract_class(aud, "WavHandler"), "WavHandler()", "WAV PCM 音频")
    write("mp3.py", extract_class(aud, "Mp3Handler"), "Mp3Handler()", "MP3 音频")
    write("midi.py", extract_class(aud, "MidiHandler"), "MidiHandler()", "MIDI 音乐")

    # 视频：mp4/mov 各自收窄 extensions
    mp4_cls = extract_class(vid, "Mp4FamilyHandler")
    write("mp4.py", mp4_cls.replace('extensions = ("mp4", "mov")', 'extensions = ("mp4",)'),
          "Mp4FamilyHandler()", "MP4 视频")
    write("mov.py", mp4_cls.replace('extensions = ("mp4", "mov")', 'extensions = ("mov",)'),
          "Mp4FamilyHandler()", "MOV 视频")

    # 文档
    write("pdf.py", extract_class(docf, "PdfHandler"), "PdfHandler()", "PDF 文档")
    oox_cls = extract_class(oox, "OoxmlHandler")
    fallback = extract_class(oox, "_FallbackOoxml")
    fallback = fallback.replace('from .misc import binary_obj', 'from ._common import binary_obj')
    fallback = fallback.replace('from .misc import BinaryHandler', 'from ._common import BinaryHandler')
    for name in ("docx", "xlsx", "pptx"):
        write(name + ".py", oox_cls + "\n" + fallback,
              'OoxmlHandler() if has_ooxml_bridge() else _FallbackOoxml()', name + " Office 文档")

    # 3D
    for name, cls, doc in (("obj", "ObjHandler", "Wavefront OBJ 模型"),
                           ("stl", "StlHandler", "STL 网格模型"),
                           ("glb", "GlbHandler", "glTF-Binary 模型")):
        write(name + ".py", extract_class(cad, cls), cls + "()", doc)

    # 元胞
    write("rle.py", extract_class(cell, "RleHandler"), "RleHandler()", "Golly RLE 图案")
    # McHandler 原本继承 TextHandler：单文件改成显式委托 txt.TextHandler
    mc_cls = extract_class(cell, "McHandler")
    mc_cls = mc_cls.replace("class McHandler(TextHandler):", "class McHandler(Handler):")
    mc_cls = mc_cls.replace('super().__init__("mc", ("mc",), "Golly MacroCell 树编码，文本可逆")',
                            'self.name = "mc"\n        self.extensions = ("mc",)\n        self._text = __import__("fileobj.formats.txt", fromlist=["TextHandler"]).TextHandler("mc", ("mc",), "")')
    mc_cls = mc_cls.replace("obj = super().parse(path, ctx)", "obj = self._text.parse(path, ctx)")
    # 原类继承 TextHandler.build，单文件里显式委托
    mc_cls = mc_cls.rstrip() + "\n\n    def build(self, obj: dict, path: str) -> None:\n        self._text.build(obj, path)\n"
    write("mc.py", mc_cls, "McHandler()", "Golly Macrocell 图案")

    # 透传格式：一个格式一个文件
    bin_table = [
        ("psd", b"8BPS", "Photoshop 文档"),
        ("dpx", None, "数字电影交换格式"),
        ("msi", b"\xd0\xcf\x11\xe0", "Windows Installer 包"),
        ("lnk", b"4C\x00\x00\x00\x00", "Windows 快捷方式"),
        ("ldb", None, "LevelDB 排序表"),
        ("mp", None, "Mind+ 项目文件"),
        ("flac", b"fLaC", "FLAC 无损音频"),
        ("aac", None, "AAC 音频流"),
        ("mkv", b"\x1aE\xdf\xa3", "Matroska 容器"),
        ("webm", b"\x1aE\xdf\xa3", "WebM 容器"),
        ("avi", b"RIFF", "AVI 容器"),
        ("flv", b"FLV\x01", "Flash Video"),
        ("fbx", None, "Autodesk FBX 模型"),
        ("3d", None, "泛指 3D 模型（实际格式未定，透传）"),
        ("7z", b"7z\xbc\xaf\x27\x1c", "7-Zip 压缩包"),
        ("rar", b"Rar!", "RAR 压缩包"),
    ]
    bincls = extract_class(misc, "BinaryHandler")
    for name, magic, desc in bin_table:
        mrepr = repr(magic) if magic else "None"
        reg = "BinaryHandler(name=%r, extensions=(%r,), magic=%s, description=%r)" % (
            name, name, mrepr, desc)
        write(name + ".py", bincls, reg, desc)

    print("生成完成")


if __name__ == "__main__":
    main()
