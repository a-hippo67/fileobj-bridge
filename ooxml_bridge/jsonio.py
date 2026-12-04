"""JSON 表示层：语义视图 + 完整包视图。

两种 JSON，用途不同，别混：

* **语义视图**（默认）—— 给人看、给程序改：段落、表格、单元格、形状。
  体积小，可读，但不是逐字节可逆。
* **完整包视图**（``--full``）—— 给机器搬运用：所有 part 的内容 + 关系 + 内容类型，
  二进制走 base64。``from-json`` 能把它还原成**与原文件逐 part 字节相同**的包。

副文件模式（``--media``）：二进制 part 不再内联 base64，而是写成
``<json目录>/media/<part路径>`` 副文件，JSON 里用 ``$media`` 引用
（jsontool.sidefile 协议）。``from-json`` 按引用读回字节，逐 part 还原。
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any, Dict, List, Optional

from .docgen import build_from_semantic
from .errors import JsonSchemaError
from .opc import CONTENT_TYPES_PART, Part, Package

SCHEMA_VERSION = 1


def _sidefile_module():
    """懒加载 jsontool.sidefile（同仓库内可选依赖）。"""
    try:
        from jsontool import sidefile
    except ImportError as exc:
        raise JsonSchemaError(
            "需要 jsontool 副文件支持（pip install -e . 后重试）: %s" % exc) from exc
    return sidefile


def semantic_json(doc) -> Dict[str, Any]:
    data = doc.to_dict()
    data["schema"] = SCHEMA_VERSION
    return data


def _part_path(name: str) -> str:
    """part 名（/word/media/img.png）-> 副文件相对路径（word/media/img.png）。"""
    return name.lstrip("/").replace("\\", "/")


def package_json(pkg: Package, fmt: Optional[str] = None,
                 media_dir: Optional[str] = None) -> Dict[str, Any]:
    """完整包 JSON。

    ``media_dir`` 给定时进入副文件模式：非 XML part 写到该目录（保持 part
    相对路径结构），JSON 里以 ``{"$media": ..., "kind": "binary"}`` 引用。
    """
    parts: List[Dict[str, Any]] = []
    media_root = os.path.abspath(media_dir) if media_dir else None
    if media_root:
        os.makedirs(media_root, exist_ok=True)
    for part in pkg.iter_parts():
        blob = part.bytes
        spec: Dict[str, Any] = {
            "name": part.name,
            "content_type": part.content_type,
            "size": len(blob),
            "sha256": hashlib.sha256(blob).hexdigest(),
        }
        xml_text: Optional[str] = None
        if part.is_xml:
            try:
                xml_text = blob.decode("utf-8")
            except UnicodeDecodeError:
                xml_text = None
        if xml_text is not None:
            spec["encoding"] = "xml"
            spec["data"] = xml_text
        elif media_root is not None:
            rel = _part_path(part.name)
            path = os.path.join(media_root, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(blob)
            spec["encoding"] = "media"
            # 引用相对 JSON 所在目录（media_dir 的上级），如 media/word/media/img.png
            spec["data"] = {
                "$media": os.path.relpath(path, os.path.dirname(media_root)).replace(os.sep, "/"),
                "kind": "binary",
                "mime": part.content_type or None,
            }
        else:
            spec["encoding"] = "base64"
            spec["data"] = base64.b64encode(blob).decode("ascii")
        parts.append(spec)
    return {
        "schema": SCHEMA_VERSION,
        "kind": "package",
        "format": fmt,
        "defaults": dict(pkg.defaults),
        "overrides": dict(pkg.overrides),
        "parts": parts,
    }


def is_package_json(data: Dict[str, Any]) -> bool:
    return data.get("kind") == "package" and "parts" in data


def package_from_json(data: Dict[str, Any]) -> Package:
    if not is_package_json(data):
        raise JsonSchemaError("不是完整包 JSON（缺少 kind=package / parts）")
    specs = data.get("parts") or []
    if not specs:
        raise JsonSchemaError("parts 为空")

    pkg = Package()
    pkg.defaults = {str(k).lower(): str(v) for k, v in (data.get("defaults") or {}).items()}
    pkg.overrides = {str(k): str(v) for k, v in (data.get("overrides") or {}).items()}
    sidefile = _sidefile_module()
    for spec in specs:
        name = spec.get("name")
        if not name:
            raise JsonSchemaError("part 缺少 name")
        encoding = spec.get("encoding", "xml")
        raw = spec.get("data", "")
        if isinstance(raw, dict) and ("$media" in raw or sidefile.is_external(raw)):
            # 外接文件节点（path/type/data）或老 $media 副文件引用
            media = sidefile.load_media(raw)
            blob = media.data
        elif encoding == "base64":
            blob = base64.b64decode(raw)
        elif encoding == "media":
            # 老字段形态：data 是引用字符串
            media = sidefile.load_media({"$media": raw, "kind": "binary"})
            blob = media.data
        else:
            blob = str(raw).encode("utf-8")
        part = Part(pkg, name, spec.get("content_type") or pkg.content_type_for(name), blob)
        pkg.parts[part.name] = part
        pkg._order.append(part.name)
    pkg._ct_dirty = CONTENT_TYPES_PART not in pkg.parts
    return pkg


def package_from_any_json(data: Dict[str, Any]) -> Package:
    if is_package_json(data):
        return package_from_json(data)
    return build_from_semantic(data)


def dumps(data: Any, indent: int = 2) -> str:
    return json.dumps(data, ensure_ascii=False, indent=indent)


def load(path_or_text: str) -> Dict[str, Any]:
    text = path_or_text
    if not text.lstrip().startswith(("{", "[")):
        if text.endswith(".gz"):
            import gzip
            with gzip.open(text, "rt", encoding="utf-8") as fh:
                return json.load(fh)
        with open(text, "r", encoding="utf-8") as fh:
            text = fh.read()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise JsonSchemaError("JSON 解析失败: %s" % exc) from exc
