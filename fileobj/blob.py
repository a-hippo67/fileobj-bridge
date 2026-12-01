"""字节 <-> JSON 的小工具。"""
from __future__ import annotations

import base64
import hashlib


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(text: str) -> bytes:
    return base64.b64decode(text)


def blob(data: bytes) -> dict:
    """二进制内容的 JSON 形态。"""
    return {"encoding": "base64", "data": b64e(data), "size": len(data)}


def unblob(item: dict) -> bytes:
    if item is None:
        return b""
    enc = item.get("encoding", "base64")
    if enc != "base64":
        raise ValueError("不支持的编码: %r" % enc)
    data = item["data"]
    if isinstance(data, dict):
        # 副文件引用（{"$media": ..., "kind": ...}）——按需从磁盘/网络取回
        if "$media" in data:
            try:
                from jsontool.sidefile import load_media
            except Exception as exc:
                raise ValueError("副文件引用需要 jsontool：pip install -e 后重试") from exc
            return load_media(data).data
        raise ValueError("blob.data 应为 base64 字符串或 $media 引用，得到 %r" % type(data))
    return b64d(data)


def is_blob(item) -> bool:
    return isinstance(item, dict) and item.get("encoding") == "base64" and "data" in item
