"""格式注册总入口：一格式一模块。

每个 .py 只负责一种格式，模块里的 ``register_format()`` 完成注册。
注册顺序 = 语义优先、透传兜底；魔数兜底搜索时不会被透传抢先认领。
"""
from __future__ import annotations

# 语义级（结构化/采样/像素/包）——顺序与原家族文件一致
_SEMANTIC = [
    "txt", "md", "tex", "json", "url", "reg", "xml", "svg",
    "html", "rtf", "mhtml",
    "zip", "sb3", "tar", "gz", "tgz",
    "docx", "xlsx", "pptx",
    "png", "jpeg", "gif", "bmp", "webp", "tiff", "ico",
    "wav", "mp3", "midi", "ogg",
    "mp4", "mov",
    "pdf",
    "obj", "stl", "glb", "ply", "off", "3mf",
    "rle", "mc",
]

# 透传级（元数据 + base64）
_BINARY = [
    "psd", "dpx", "msi", "lnk", "ldb", "mp", "flac", "aac",
    "mkv", "webm", "avi", "flv", "fbx", "3d", "7z", "rar",
]

import importlib as _il
from ..registry import all_extensions as _all_ext  # noqa: E402

for _name in _SEMANTIC + _BINARY:
    _il.import_module(__name__ + "." + _name).register_format()

ALL_EXTENSIONS = _all_ext()
