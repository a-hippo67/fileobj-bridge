"""格式处理器注册表。

协议很简单：每个 handler 实现

* ``probe(head, ext)`` —— 用魔数/扩展名判断能不能吃
* ``parse(path, ctx)`` —— 文件 -> JSON 对象
* ``build(obj, path)`` —— JSON 对象 -> 文件

新增格式 = 写一个 handler + ``register()``，其余交给框架。
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional, Set

from .errors import UnknownFormat
from .blob import sha256


class Context:
    """解析过程的上下文：递归深度、是否拍平、子文件加载回调。"""

    def __init__(self, depth: int = 3, flat: bool = False, loader=None):
        self.depth = depth
        self.flat = flat
        self._loader = loader

    def load_sub(self, data: bytes, name: str, depth_left: int) -> Optional[dict]:
        """把一段字节当作文件继续对象化（zip 套 docx 之类的嵌套）。"""
        if self.flat or depth_left <= 0 or self._loader is None:
            return None
        return self._loader(data, name, depth_left)


class Handler:
    name = "binary"
    kind = "binary"
    extensions: tuple = ()
    lossless = True          # True / "content" / False
    description = ""

    def probe(self, head: bytes, ext: str) -> bool:
        """魔数或扩展名命中即认领。默认只认扩展名。"""
        return ext in self.extensions

    def parse(self, path: str, ctx: Context) -> dict:
        raise NotImplementedError

    def build(self, obj: dict, path: str) -> None:
        raise NotImplementedError

    def __repr__(self) -> str:
        return "<Handler %s %s>" % (self.name, ",".join(self.extensions))


_HANDLERS: List[Handler] = []
_BY_KIND: Dict[str, Handler] = {}


def register(handler: Handler) -> Handler:
    _HANDLERS.append(handler)
    _BY_KIND[handler.kind] = handler
    return handler


def all_handlers() -> List[Handler]:
    return list(_HANDLERS)


def get_handler(ext: str, head: bytes = b"") -> Handler:
    """扩展名优先，魔数校验；不匹配则按魔数全表搜索；最后兜底透传。"""
    ext = ext.lower()
    for handler in _HANDLERS:
        if ext in handler.extensions and handler.probe(head, ext):
            return handler
    for handler in _HANDLERS:
        if handler.probe(head, ext) and ext not in handler.extensions:
            # 扩展名与内容打架时，信内容（改错后缀的文件）
            return handler
    from .formats.misc import BinaryHandler
    return BinaryHandler()


def handler_for_kind(kind: str) -> Handler:
    try:
        return _BY_KIND[kind]
    except KeyError:
        raise UnknownFormat("没有能构建 kind=%r 的处理器" % kind) from None


def handlers_for_ext(ext: str) -> List[Handler]:
    ext = ext.lower()
    return [h for h in _HANDLERS if ext in h.extensions]


def all_extensions() -> Set[str]:
    out: Set[str] = set()
    for h in _HANDLERS:
        out.update(h.extensions)
    return out


ALL_EXTENSIONS = None  # 在 __init__ 里延迟填充


def _norm_ext(ext: str) -> str:
    return ext.lower().lstrip(".")
