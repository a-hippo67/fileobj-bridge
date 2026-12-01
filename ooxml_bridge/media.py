"""ooxml_bridge 内部的媒体源解析桥。

把 ``jsontool.sidefile`` 的五模式媒体节点（dict ``{"$media": ...}`` 或
简写字符串）统一转成各图片插入函数已支持的 ``data:...;base64,...`` URI。

懒加载 jsontool：jsontool 不在环境里时保持旧行为（仅路径/bytes/base64），
本包依旧可独立使用。
"""
from __future__ import annotations

import base64
import os
from typing import Any

#: 扩展名 -> MIME
_MIME = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "gif": "image/gif", "bmp": "image/bmp", "webp": "image/webp",
    "svg": "image/svg+xml", "tif": "image/tiff", "tiff": "image/tiff",
    "ico": "image/x-icon", "pdf": "application/pdf",
    "mp3": "audio/mpeg", "wav": "audio/wav", "mp4": "video/mp4",
}


def guess_mime(ext: str) -> str:
    return _MIME.get(ext.lower().lstrip("."), "application/octet-stream")


def resolve_source(source: Any) -> Any:
    """把媒体节点转成 data URI；非媒体输入原样返回。"""
    try:
        from jsontool.sidefile import is_media, load_media
    except Exception:                       # jsontool 不可用 -> 保持旧行为
        return source
    try:
        if not is_media(source):
            return source
        m = load_media(source)
    except Exception:
        # 解析失败时回退旧路径，让下游抛出更贴切的错误
        return source
    mime = m.mime or guess_mime(m.ext)
    return "data:%s;base64,%s" % (mime, base64.b64encode(m.data).decode("ascii"))


def resolve_spec_picture(spec: dict) -> Any:
    """从语义块 spec 里取图片源并解析（兼容 data/src/path 与整块 $media）。"""
    source = spec.get("data") or spec.get("src") or spec.get("path")
    if source is None:
        source = spec                       # 整块就是媒体节点（含 $media）
    return resolve_source(source)
