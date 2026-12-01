"""Namespace（格式族门面）与 Flow（链式流）。

设计原则：

* 每个方法要么推进状态并返回 ``self``（可继续链），要么是取值终点。
* 不吞错误：命名空间与文件格式不匹配、语义 JSON 不完整，都直接抛，
  消息里说明该怎么改。
* 保真级别不吹：报告里原样带回 ``lossless`` 声明与实测 ``verdict``。
"""
from __future__ import annotations

import os
from typing import Callable, List, Optional, Tuple

from fileobj.core import build as _build, load as _load, roundtrip as _roundtrip, save as _save
from fileobj.errors import BuildError
from fileobj.registry import handlers_for_ext


class Flow:
    """一次转换/编辑链的状态。属性只读，方法返回 ``self`` 继续链。"""

    def __init__(self, ns: "Namespace", obj: Optional[dict] = None,
                 source: Optional[str] = None):
        self._ns = ns
        self._obj = obj
        self._source = source          # 最近一次 load 的文件
        self._outputs: List[str] = []  # 最近一次 tran 的产物
        self._reports: List[dict] = []

    # -------- 只读视图 --------
    @property
    def obj(self) -> Optional[dict]:
        return self._obj

    @property
    def source(self) -> Optional[str]:
        return self._source

    @property
    def outputs(self) -> Tuple[str, ...]:
        return tuple(self._outputs)

    @property
    def report(self) -> Optional[dict]:
        return self._reports[-1] if self._reports else None

    @property
    def reports(self) -> Tuple[dict, ...]:
        return tuple(self._reports)

    def __repr__(self) -> str:
        parts = ["<Flow %s" % self._ns.name]
        if self._source:
            parts.append("src=%s" % os.path.basename(self._source))
        if self._outputs:
            parts.append("out=%s" % os.path.basename(self._outputs[-1]))
        return " ".join(parts) + ">"

    # -------- 终点取值 --------
    def json(self) -> dict:
        """终点：拿到底层 JSON 对象（就是 Flow 内部引用，改动会影响链）。"""
        if self._obj is None:
            raise BuildError("Flow 里还没有对象：先 .open() 或 .tran()")
        return self._obj

    def done(self) -> dict:
        """终点：拿最近一份报告（roundtrip/tran 的结果）。"""
        if not self._reports:
            raise BuildError("还没有可返回的报告：先跑 .tran() / .roundtrip()")
        return self._reports[-1]

    # -------- 链上操作 --------
    def edit(self, fn: Callable[[dict], None]) -> "Flow":
        """``fn(obj)`` 就地改对象；改完保持 kind 完整性检查。"""
        obj = self.json()
        fn(obj)
        if not obj.get("kind"):
            raise BuildError("edit 把 kind 改丢了，对象无法再构建")
        return self

    def set(self, *path: str, value) -> "Flow":
        """按键路径设值：``.set("content", "id3v1", "title", value=...)``。

        也支持一个点分字符串：``.set("content.text", value="hi")``。
        数字键视为列表下标。
        """
        if len(path) == 1 and isinstance(path[0], str) and "." in path[0]:
            keys: list = path[0].split(".")
        else:
            keys = list(path)
        keys = [int(k) if isinstance(k, str) and k.isdigit() else k for k in keys]
        node = self.json()
        for key in keys[:-1]:
            node = node[key]
        node[keys[-1]] = value
        return self

    def tran(self, path: str) -> "Flow":
        """JSON -> 文件（反转换）。产物路径记入 outputs。"""
        if self._obj is None:
            raise BuildError("Flow 里还没有对象")
        out = self._ns.build_obj(self._obj, path)
        self._outputs.append(out)
        self._reports.append({
            "action": "tran",
            "output": out,
            "size": os.path.getsize(out),
            "namespace": self._ns.name,
        })
        return self

    def save(self, path: str, indent: int = 2) -> "Flow":
        """把当前 JSON 存成文件（不构建原格式）。"""
        _save(self.json(), path, indent=indent)
        self._outputs.append(path)
        self._reports.append({"action": "save-json", "output": path,
                              "namespace": self._ns.name})
        return self

    def verify(self) -> "Flow":
        """对最近一次 tran 的产物做无损往返自证，报告里写清 verdict。"""
        if not self._outputs:
            raise BuildError("还没有产物可验证：先 .tran()")
        target = self._outputs[-1]
        result = _roundtrip(target)
        result["action"] = "verify"
        result["claimed_lossless"] = self.json().get("lossless")
        # 校准 verdict：tran 的产物本来就是从对象构建的，roundtrip 是对产物
        # 再做一次 load->build，所以 byte-identical 说明"产物可稳定重建"。
        self._reports.append(result)
        return self

    def roundtrip(self, path: Optional[str] = None) -> "Flow":
        """对源文件（或指定文件）做 load -> build -> 比对。"""
        target = path or self._source
        if not target:
            raise BuildError("没有源文件可往返")
        result = _roundtrip(target)
        result["action"] = "roundtrip"
        self._reports.append(result)
        return self


class Namespace:
    """格式族门面：一组扩展名 + 三个入口（json / open / tran / cast / roundtrip）。"""

    def __init__(self, name: str, extensions: Tuple[str, ...]):
        self.name = name
        self.extensions = tuple(e.lower().lstrip(".") for e in extensions)

    def __repr__(self) -> str:
        return "<Namespace %s (%s)>" % (self.name, " ".join(self.extensions))

    # -------- 内部 --------
    def _check_path(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        if ext not in self.extensions:
            raise BuildError(
                "%s 命名空间不认识 .%s（它管的是：%s）"
                % (self.name, ext or "(无)", " ".join(self.extensions)))
        return ext

    def build_obj(self, obj: dict, path: str) -> str:
        """对象 -> 文件。

        * ``kind`` 能被 fileobj 处理且扩展名匹配 -> 直接走 handler；
        * kind 是语义别名（word/sheet/slide…）或 handler 不认识 ->
          Office 三件套落到 ooxml docgen（pptx 语义会在里面给出诚实错误）。
        """
        ext = self._check_path(path)
        kind = obj.get("kind")
        if kind:
            cands = [h for h in handlers_for_ext(ext) if h.kind == kind]
            if cands:
                _build(obj, path)
                return os.path.abspath(path)
            from fileobj.registry import handler_for_kind
            from fileobj.errors import UnknownFormat
            try:
                known = handler_for_kind(kind)
            except UnknownFormat:
                known = None
            if known is not None and ext in known.extensions:
                _build(obj, path)
                return os.path.abspath(path)
            if known is not None:
                raise BuildError(
                    "对象 kind=%r 通常输出 %s，而不是 .%s —— 检查输出扩展名"
                    % (kind, " ".join(known.extensions), ext))
            # kind 无人认领：可能是语义别名，继续往下走 docgen
        if self.name in ("word", "excel", "ppt"):
            from ooxml_bridge import jsonio
            pkg = jsonio.package_from_any_json(obj)   # ppt 语义会在里面抛出诚实错误
            pkg.save(path)
            return os.path.abspath(path)
        raise BuildError(
            "%s 命名空间只接受带 kind 字段的对象（用 jsontool.%s.json(path) 先取一个）"
            % (self.name, self.name))

    # -------- 入口 --------
    def json(self, path: str, depth: int = 3, flat: bool = False) -> dict:
        """文件 -> JSON 对象（直接拿 dict）。"""
        self._check_path(path)
        return _load(path, depth=depth, flat=flat)

    def open(self, path: str, depth: int = 3, flat: bool = False) -> Flow:
        """文件 -> 链式流。"""
        self._check_path(path)
        return Flow(self, obj=_load(path, depth=depth, flat=flat), source=path)

    def tran(self, obj: dict, path: str) -> Flow:
        """JSON -> 文件，返回 Flow（可继续 .verify()）。"""
        out = self.build_obj(obj, path)
        flow = Flow(self, obj=obj)
        flow._outputs.append(out)
        flow._reports.append({"action": "tran", "output": out,
                              "size": os.path.getsize(out), "namespace": self.name})
        return flow

    def cast(self, path: str, out: Optional[str] = None, indent: int = 2) -> Flow:
        """文件 -> JSON 文件（转换落盘）。"""
        obj = self.json(path)
        out = out or os.path.splitext(path)[0] + ".json"
        _save(obj, out, indent=indent)
        flow = Flow(self, obj=obj, source=path)
        flow._outputs.append(out)
        flow._reports.append({"action": "cast", "output": out,
                              "source": path, "namespace": self.name})
        return flow

    def roundtrip(self, path: str) -> Flow:
        """文件 -> 对象 -> 文件 -> 比对，报告保真级别。"""
        self._check_path(path)
        flow = Flow(self, source=path)
        flow.roundtrip(path)
        return flow
