"""低内存转换的落盘工具。

思路（用户口诀：“写 json 再读 json”、“写 xml 再压缩”）：

- ``spill(obj, path, gzip=True)``  把中间 JSON 流式写盘（可 gzip 压缩），
  调用方随后 ``del obj`` + ``gc.collect()`` 释放内存；
- ``unspill(path)``                按需读回；
- ``MemoryWatch``                  tracemalloc 峰值统计（开启有开销，只在
  低内存模式下启用），让“省了多少”有数字可查。

略慢（多一次磁盘 IO + 压缩），换更低的峰值内存 —— 可在 CLI/GUI 用
``--low-mem`` / 复选框选择。
"""
from __future__ import annotations

import gc
import gzip
import json
import os
import tempfile
import tracemalloc
from typing import Any, Optional

__all__ = ["spill", "unspill", "MemoryWatch", "spilled_temp", "low_mem_roundtrip"]


def spill(obj: Any, path: Optional[str] = None, *, gzip_on: bool = True,
          indent: Optional[int] = None) -> str:
    """把对象流式写盘（不整块转字符串），返回落盘路径。

    ``path=None`` 时写临时文件；``gzip_on=True`` 自动加 ``.json.gz`` 后缀。
    """
    if path is None:
        fd, path = tempfile.mkstemp(prefix="jsontool-spill-", suffix=".json")
        os.close(fd)
    if gzip_on and not path.endswith(".gz"):
        path += ".json.gz"
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "wt", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=indent)
    return path


def unspill(path: str) -> Any:
    """读回落盘的 JSON。gzip 由扩展名自动识别。"""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def spilled_temp(suffix: str = ".json.gz") -> str:
    """给调用方一个受管临时路径（不自动创建文件）。"""
    fd, path = tempfile.mkstemp(prefix="jsontool-spill-", suffix=suffix)
    os.close(fd)
    return path


class MemoryWatch:
    """tracemalloc 峰值统计。``report()`` 产出 {"peak_mb": ...}。

    注意：tracemalloc 只统计 Python 层分配，且自身有开销（约 2 倍慢），
    所以只在低内存模式下开启。
    """

    def __init__(self) -> None:
        self._peak = 0

    def __enter__(self) -> "MemoryWatch":
        gc.collect()
        tracemalloc.start()
        return self

    def __exit__(self, *exc) -> None:
        _, peak = tracemalloc.get_traced_memory()
        self._peak = peak
        tracemalloc.stop()
        gc.collect()

    @property
    def peak_mb(self) -> float:
        return round(self._peak / 1024 / 1024, 2)

    def report(self) -> dict:
        return {"peak_mb": self.peak_mb}


def low_mem_roundtrip(path: str, out: Optional[str] = None, depth: int = 3,
                      gzip_on: bool = True) -> dict:
    """分阶段落盘的往返自证（``--low-mem`` 的核心实现）。

    阶段边界显式释放：load → spill(写 json+压缩) → 释放 → unspill(再读 json)
    → build → 释放 → 字节比对。比常驻版略慢（多一次压缩盘 IO + gc），
    但对象树与产物不再同时全量常驻。
    """
    from fileobj.core import build as _build, load as _load
    from fileobj.blob import sha256

    if out is None:
        out = os.path.join(tempfile.gettempdir(),
                           "fileobj-roundtrip-" + os.path.basename(path))
    if os.path.abspath(out) == os.path.abspath(path):
        out = out + ".new"
    rep_extra: dict = {}
    with MemoryWatch() as watch:
        obj = _load(path, depth=depth)
        claimed = obj.get("lossless")
        fmt = obj.get("format")
        kind = obj.get("kind")
        stage = spill(obj, gzip_on=gzip_on)       # 写 json（可压缩）
        del obj
        gc.collect()
        obj = unspill(stage)                       # 再读 json
        _build(obj, out)
        del obj
        gc.collect()
        os.remove(stage)
        with open(path, "rb") as fh:
            src = fh.read()
        with open(out, "rb") as fh:
            dst = fh.read()
    rep_extra.update(watch.report())
    if src == dst:
        verdict = "byte-identical"
    elif claimed == "content":
        verdict = "content-level"
    else:
        verdict = "rebuilt"
    return {
        "source": path,
        "rebuilt": out,
        "source_sha256": sha256(src),
        "rebuilt_sha256": sha256(dst),
        "byte_identical": src == dst,
        "claimed_lossless": claimed,
        "verdict": verdict,
        "format": fmt,
        "kind": kind,
        **rep_extra,
    }
