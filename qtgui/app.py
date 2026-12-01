"""PySide6 网页门户式文件工作台：view/edit/transform + 文档/图片/3D/MD 工具。

首页是分组功能卡片（仿网页导航），点击进入对应功能页；每页右上角『返回首页』。

功能分组：
  图片工具  —— 图片转换 / 图片压缩
  文档工具  —— json转office / html工具 / md工具
  查看与其他 —— JSON 工作台 / 文档摘要 / 3D 查看

启动：python -m qtgui  或  python -m jsontool qt
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QStackedWidget, QTabWidget, QToolBar,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import tools
from .viewer3d import Viewer3D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import jsontool  # noqa: E402


def _err(e: BaseException) -> str:
    return "%s: %s" % (type(e).__name__, e)


def _browse(save: bool = False, pattern: str = "*.*") -> Optional[str]:
    dlg = QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
    path, _ = dlg(None, "保存" if save else "打开文件", "", pattern)
    return path or None


# ---------------------------------------------------------------- 网页门户样式

PORTAL_QSS = """
QWidget#home { background: #f5f7fa; }
QLabel#brand { font-size: 30px; font-weight: 700; color: #1a202c; }
QLabel#subtitle { font-size: 14px; color: #718096; }
QFrame.group {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;
}
QLabel.groupTitle { font-size: 18px; font-weight: 700; padding: 4px 0; }
QPushButton.card {
    background: #ffffff; border: 1px solid #dbe3ee; border-radius: 10px;
    text-align: left; padding: 10px 14px; min-height: 84px;
}
QPushButton.card:hover { background: #eef4ff; border: 1px solid #90b4f0; }
QPushButton.card:pressed { background: #dceaff; }
QLabel.cardIcon { font-size: 26px; }
QLabel.cardTitle { font-size: 15px; font-weight: 700; color: #1a202c; }
QLabel.cardDesc { font-size: 11px; color: #718096; }
QPushButton.back { background: #edf2f7; border: 1px solid #cbd5e0;
    border-radius: 6px; padding: 6px 14px; }
QPushButton.back:hover { background: #e2e8f0; }
QLabel.pageTitle { font-size: 20px; font-weight: 700; color: #1a202c; }
"""


class NavCard(QPushButton):
    """首页功能卡片：图标 + 标题 + 描述，点击导航。"""

    def __init__(self, icon: str, title: str, desc: str, accent: str):
        super().__init__()
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(2)
        ic = QLabel(icon)
        ic.setObjectName("cardIcon")
        ic.setStyleSheet("color: %s;" % accent)
        tt = QLabel(title)
        tt.setObjectName("cardTitle")
        dc = QLabel(desc)
        dc.setObjectName("cardDesc")
        dc.setWordWrap(True)
        lay.addWidget(ic)
        lay.addWidget(tt)
        lay.addWidget(dc)
        lay.addStretch(1)
        self.setFixedSize(180, 104)


class HomePage(QWidget):
    """门户首页：分组卡片导航。navigate(key) 由主窗口注入。"""

    #: 分组定义：(组名, 强调色, [(key, 图标, 标题, 描述), ...])
    GROUPS = [
        ("图片工具", "#2b6cb0", [
            ("image_convert", "🖼", "图片转换", "格式互转 / 缩放尺寸"),
            ("image_compress", "📦", "图片压缩", "按目标体积压缩"),
        ]),
        ("文档工具", "#2f855a", [
            ("json_to_office", "🔄", "json转office", "语义 JSON 生成 docx/xlsx/pptx"),
            ("html", "🌐", "html工具", "预览 / 转 docx、PDF、PNG"),
            ("md", "📝", "md工具", "Markdown 转 docx/PDF/PNG，反向转 MD"),
        ]),
        ("小工具（百宝箱）", "#c05621", [
            ("encode_kit", "🔐", "编码与加密", "Base64/URL/哈希/进制/时间戳/UUID/密码/JSON"),
            ("text_kit", "🔤", "文本工具", "去重/排序/提取/统计/大小写/替换"),
            ("image_kit", "🧰", "图片百宝箱", "缩放/旋转/裁切/水印/ICO/Base64"),
        ]),
        ("查看与其他", "#6b46c1", [
            ("json", "🧩", "JSON 工作台", "view / edit / transform"),
            ("doc", "📄", "文档摘要", "Office 文档结构摘要"),
            ("model", "🧊", "3D 查看", "obj/stl/ply/off/3mf/glb 查看与互转"),
            ("anim", "🎬", "动画工坊", "场景 JSON -> 课堂动画（TTS 旁白）/ GIF"),
        ]),
    ]

    def __init__(self, navigate: Callable[[str], None]):
        super().__init__()
        self.setObjectName("home")
        self.cards: Dict[str, NavCard] = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 30, 36, 30)
        outer.setSpacing(18)

        brand = QLabel("砚 · 文件工作台")
        brand.setObjectName("brand")
        sub = QLabel("view / edit / transform　·　选择一个工具开始")
        sub.setObjectName("subtitle")
        outer.addWidget(brand)
        outer.addWidget(sub)
        outer.addSpacing(6)

        for group_name, accent, items in self.GROUPS:
            frame = QFrame()
            frame.setObjectName("group")
            gl = QVBoxLayout(frame)
            gl.setContentsMargins(20, 14, 20, 18)
            gl.setSpacing(10)
            gt = QLabel(group_name)
            gt.setObjectName("groupTitle")
            gt.setStyleSheet("color: %s;" % accent)
            gl.addWidget(gt)
            row = QHBoxLayout()
            row.setSpacing(14)
            for key, icon, title, desc in items:
                card = NavCard(icon, title, desc, accent)
                card.clicked.connect(lambda _=False, k=key: navigate(k))
                row.addWidget(card)
                self.cards[key] = card
            row.addStretch(1)
            gl.addLayout(row)
            outer.addWidget(frame)
        outer.addStretch(1)


class ToolPage(QWidget):
    """功能页容器：顶部『返回首页』+ 标题，下方是实际工具 widget。"""

    def __init__(self, title: str, content: QWidget, on_home: Callable[[], None]):
        super().__init__()
        self.content = content
        head = QHBoxLayout()
        back = QPushButton("← 返回首页")
        back.setObjectName("back")
        back.setCursor(Qt.PointingHandCursor)
        back.clicked.connect(on_home)
        pt = QLabel(title)
        pt.setObjectName("pageTitle")
        head.addWidget(back)
        head.addSpacing(12)
        head.addWidget(pt)
        head.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 16)
        lay.setSpacing(10)
        lay.addLayout(head)
        lay.addWidget(content, 1)


# ---------------------------------------------------------------- 通用：报告区 / Web 导出

class ReportMixin:
    def _make_report(self) -> QPlainTextEdit:
        box = QPlainTextEdit()
        box.setReadOnly(True)
        box.setMaximumBlockCount(500)
        box.setPlaceholderText("执行报告会显示在这里")
        return box

    def _report(self, box: QPlainTextEdit, text: str) -> None:
        box.appendPlainText(text)
        box.moveCursor(QTextCursor.End)

    def _guard(self, box: QPlainTextEdit, fn: Callable[[], Any]) -> Optional[Any]:
        try:
            result = fn()
            self._report(box, json.dumps(result, ensure_ascii=False, indent=2)
                         if isinstance(result, (dict, list)) else str(result))
            return result
        except Exception as e:
            self._report(box, "✗ " + _err(e))
            QMessageBox.warning(None, "操作失败", _err(e))
            return None


class WebExportMixin:
    """QWebEngineView → PDF / PNG 的异步导出（供 HtmlTools / MdTools 复用）。"""

    def _web_ok(self) -> bool:
        return bool(getattr(self, "_has_web", False))

    def _make_web(self):
        try:
            from PySide6.QtWebEngineWidgets import QWebEngineView
            self.web = QWebEngineView()
            self.web.setHtml("<h3>预览</h3><p>渲染后可实现 PDF / PNG 导出。</p>")
            self._has_web = True
        except Exception as e:
            self._has_web = False
            self.web = QPlainTextEdit()
            self.web.setReadOnly(True)
            self.web.setPlainText("QtWebEngine 不可用：%s\nPDF/PNG 导出需要 WebEngine。" % e)

    def export_pdf(self, web, dst: str) -> Dict[str, Any]:
        from PySide6.QtCore import QEventLoop, QTimer
        done = []
        web.page().printToPdf(lambda data: done.append(bytes(data)))
        loop = QEventLoop()
        timer = QTimer(); timer.setSingleShot(True); timer.timeout.connect(loop.quit)
        timer.start(15000)
        check = QTimer(); check.timeout.connect(lambda: (done and loop.quit()))
        check.start(50)
        loop.exec()
        timer.stop(); check.stop()
        if not done:
            raise RuntimeError("printToPdf 超时")
        with open(dst, "wb") as fh:
            fh.write(done[0])
        return {"dst": dst, "bytes": len(done[0])}

    def export_png(self, web, dst: str) -> Dict[str, Any]:
        # QWebEnginePage 没有 grabWindow()，截图统一走 view.grab()
        pix = web.grab()
        if pix.isNull():
            raise RuntimeError("WebEngine 视图截图为空，请先渲染预览")
        if not pix.save(dst, "PNG"):
            raise RuntimeError("PNG 保存失败: %s" % dst)
        return {"dst": dst, "size": [pix.width(), pix.height()],
                "bytes": os.path.getsize(dst)}


# ---------------------------------------------------------------- 1. JSON 工作台

class JsonWorkbench(QWidget, ReportMixin):
    """图形化 <-> JSON <-> 文件 三态工作台。

    编辑视图：对象树 + JSON 文本编辑器（互相同步）。
    图形化视图：节点图，双击叶子改值，改完回写 JSON。
    功能：压缩(spill gzip) / 还原(unspill) / 转换(任意注册格式) /
    预览（内置图像/文本 + 调系统已知软件运行）。
    能力全部来自 jsontool.Flow 与 jsontool.spill。
    """

    def __init__(self):
        super().__init__()
        self.flow: Optional[Any] = None
        self.source: Optional[str] = None
        self.last_output: Optional[str] = None

        toolbar = QHBoxLayout()
        for text, slot in (("打开文件", self.on_open), ("保存 JSON", self.on_save_json),
                           ("应用编辑", self.on_apply), ("构建文件 (tran)", self.on_tran),
                           ("往返验证", self.on_roundtrip), ("压缩", self.on_spill),
                           ("还原", self.on_unspill), ("转换为格式", self.on_convert),
                           ("预览", self.on_preview), ("用系统软件运行", self.on_run)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            toolbar.addWidget(b)
        toolbar.addStretch(1)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["路径", "值"])
        self.tree.setColumnWidth(0, 340)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("打开的文件 JSON 显示在这里；可直接编辑后点『应用编辑』")
        self.editor.setFont(QFont("Consolas", 10))
        self.report_box = self._make_report()

        edit_split = QSplitter(Qt.Horizontal)
        edit_split.addWidget(self.tree)
        edit_split.addWidget(self.editor)
        edit_split.setStretchFactor(0, 1)
        edit_split.setStretchFactor(1, 2)

        from .graphview import GraphView
        self.graph = GraphView()
        self.graph.valueEdited.connect(self._on_graph_edit)
        graph_wrap = QWidget()
        graph_layout = QVBoxLayout(graph_wrap)
        graph_layout.addWidget(QLabel("双击叶子节点编辑其值（图形化 -> JSON 自动回写）；"
                                      "顶层容器在左上角 $。"))
        graph_layout.addWidget(self.graph, 1)

        self.preview_img = QLabel("预览区：图像文件显示在这里")
        self.preview_img.setAlignment(Qt.AlignCenter)
        self.preview_text = QPlainTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setFont(QFont("Consolas", 9))
        prev_split = QSplitter(Qt.Vertical)
        prev_split.addWidget(self.preview_img)
        prev_split.addWidget(self.preview_text)
        prev_split.setStretchFactor(0, 2)
        prev_split.setStretchFactor(1, 1)

        self.tabs = QTabWidget()
        self.tabs.addTab(edit_split, "JSON 编辑")
        self.tabs.addTab(graph_wrap, "图形化")
        self.tabs.addTab(prev_split, "预览")

        layout = QVBoxLayout(self)
        layout.addLayout(toolbar)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(QLabel("报告："))
        layout.addWidget(self.report_box, 1)

    # ------------------------------------------------------------ 数据刷新
    def _current_obj(self) -> dict:
        """编辑器文本 -> 对象（校验 kind），并同步到 flow。"""
        obj = json.loads(self.editor.toPlainText())
        if not isinstance(obj, dict) or "kind" not in obj:
            raise ValueError("顶层必须是带 kind 字段的对象")
        if self.flow is not None:
            self.flow._obj = obj
        return obj

    def _refresh_views(self, obj: dict) -> None:
        self._fill_tree(obj)
        from .graphview import layout_graph
        self.graph.set_graph(layout_graph(obj))

    def load_path(self, path: str):
        self.source = path
        self.flow = jsontool.open_flow(path)
        obj = self.flow.json()
        self.editor.setPlainText(json.dumps(obj, ensure_ascii=False, indent=2))
        self._refresh_views(obj)
        self._preview_file(path)
        self._report(self.report_box, "已打开 %s（%d 字节）" % (path, os.path.getsize(path)))
        return self.flow

    def _fill_tree(self, obj, parent: Optional[QTreeWidgetItem] = None, path: str = "$") -> None:
        def add(key, value, prefix):
            item = QTreeWidgetItem([str(key), ""])
            (parent.addChild if parent else self.tree.addTopLevelItem)(item)
            loc = "%s.%s" % (prefix, key)
            if isinstance(value, dict):
                item.setText(1, "{%d keys}" % len(value))
                for k, v in value.items():
                    add(k, v, loc)
            elif isinstance(value, list):
                item.setText(1, "[%d items]" % len(value))
                for i, v in enumerate(value[:200]):
                    add(i, v, loc)
            else:
                s = str(value)
                item.setText(1, s if len(s) <= 120 else s[:120] + "…")
        self.tree.clear()
        if isinstance(obj, dict):
            for k, v in obj.items():
                add(k, v, path)

    def on_open(self):
        path = _browse(False, "所有支持的文件 (*.docx *.xlsx *.pptx *.pdf *.png *.jpg *.mp3 *.mp4 *.zip *.txt *.html *.json);;所有文件 (*.*)")
        if path:
            try:
                self.load_path(path)
            except Exception as e:
                QMessageBox.warning(self, "打开失败", _err(e))

    def on_save_json(self):
        if self.flow is None:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        path = _browse(True, "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.editor.toPlainText())
            self._report(self.report_box, "已保存 JSON → " + path)
        except Exception as e:
            QMessageBox.warning(self, "保存失败", _err(e))

    def on_apply(self):
        if self.flow is None:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        def work():
            obj = self._current_obj()
            self._refresh_views(obj)
            return {"applied": True, "keys": list(obj.keys())}
        self._guard(self.report_box, work)

    def on_tran(self):
        if self.flow is None:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        path = _browse(True)
        if not path:
            return
        def work():
            import copy
            obj = self._current_obj()
            flow = type(self.flow)(self.flow._ns, copy.deepcopy(obj), source=self.source)
            flow.tran(path).verify()
            self.last_output = os.path.abspath(path)
            self._report(self.report_box, "构建完成：" + path)
            return flow.done()
        self._guard(self.report_box, work)

    def on_roundtrip(self):
        if not self.source:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        def work():
            return jsontool.open_flow(self.source).roundtrip().done()
        self._guard(self.report_box, work)

    # -------------------------------------------------------- 压缩 / 还原
    def spill_json(self, path: str) -> dict:
        """当前 JSON -> gzip 落盘（spill）。返回压缩前后大小。"""
        obj = self._current_obj()
        import copy
        spilled = jsontool.spill.spill(copy.deepcopy(obj), path, gzip_on=True)
        raw = os.path.getsize(spilled)
        plain = len(self.editor.toPlainText().encode("utf-8"))
        self.last_output = os.path.abspath(spilled)
        rep = {"spilled": spilled, "gz_size": raw, "plain_size": plain}
        self._report(self.report_box, "压缩落盘 %s（%.1f%% of 明文 %d B）"
                     % (os.path.basename(spilled), 100.0 * raw / max(plain, 1), plain))
        return rep

    def unspill_path(self, path: str) -> dict:
        """.json.gz / .json -> 编辑器 + 树 + 图形化。"""
        obj = jsontool.spill.unspill(path)
        self.editor.setPlainText(json.dumps(obj, ensure_ascii=False, indent=2))
        self._refresh_views(obj)
        self._report(self.report_box, "已还原 %s（kind=%s）"
                     % (os.path.basename(path), obj.get("kind")))
        return obj

    def on_spill(self):
        if self.flow is None:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        path = _browse(True, "gzip JSON (*.json.gz)")
        if path:
            try:
                self.spill_json(path)
            except Exception as e:
                QMessageBox.warning(self, "压缩失败", _err(e))

    def on_unspill(self):
        path = _browse(False, "gzip JSON (*.json.gz);;JSON (*.json)")
        if path:
            try:
                self.unspill_path(path)
            except Exception as e:
                QMessageBox.warning(self, "还原失败", _err(e))

    # ------------------------------------------------------------ 转换
    def convert_to(self, path: str) -> dict:
        """当前对象 -> 任意已注册格式（按扩展名自动选命名空间）。"""
        import copy
        obj = self._current_obj()
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        ns = jsontool._find(ext)
        flow = type(self.flow)(ns, copy.deepcopy(obj), source=self.source)
        flow.tran(path).verify()
        self.last_output = os.path.abspath(path)
        rep = flow.done()
        self._report(self.report_box, "转换为 %s（kind=%s）"
                     % (os.path.basename(path), obj.get("kind")))
        return rep

    def on_convert(self):
        if self.flow is None:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        path = _browse(True)
        if not path:
            return
        try:
            self.convert_to(path)
        except Exception as e:
            QMessageBox.warning(self, "转换失败", _err(e))

    # ------------------------------------------------------------ 预览
    _IMG_EXT = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico")
    _TXT_EXT = (".txt", ".md", ".json", ".xml", ".html", ".htm", ".svg",
                ".tex", ".url", ".reg", ".rtf", ".csv", ".py", ".js")

    def _preview_file(self, path: str) -> dict:
        from PySide6.QtGui import QPixmap
        ext = os.path.splitext(path)[1].lower()
        if ext in self._IMG_EXT:
            self.preview_img.setPixmap(QPixmap(path).scaled(
                self.preview_img.size(), Qt.KeepAspectRatio,
                Qt.SmoothTransformation))
            return {"preview": "image", "path": path}
        self.preview_img.setPixmap(QPixmap())   # 清掉旧图
        if ext in self._TXT_EXT:
            with open(path, "rb") as fh:
                raw = fh.read(64 * 1024)
            self.preview_text.setPlainText(raw.decode("utf-8", "replace"))
            return {"preview": "text", "path": path}
        self.preview_text.setPlainText(
            "（%s 无内置预览：可用『用系统软件运行』调起已知软件）" % ext)
        return {"preview": "none", "path": path}

    def on_preview(self):
        """预览当前源文件或最近产物（内置预览）。"""
        target = self.last_output or self.source
        if not target:
            QMessageBox.information(self, "提示", "请先打开文件")
            return
        try:
            self._preview_file(target)
            self.tabs.setCurrentIndex(2)
            self._report(self.report_box, "预览：" + target)
        except Exception as e:
            QMessageBox.warning(self, "预览失败", _err(e))

    def on_run(self, path: Optional[str] = None):
        """调系统已知软件运行/打开文件（os.startfile）。"""
        target = path or self.last_output or self.source
        if not target or not os.path.isfile(target):
            QMessageBox.information(self, "提示", "没有可运行的文件（先打开或构建一个）")
            return
        self._report(self.report_box, "系统软件运行：" + target)
        os.startfile(target)  # noqa: S606  Windows 关联程序打开
        return {"ran": target}

    def _on_graph_edit(self, path: str, text: str) -> None:
        from .graphview import apply_edit, parse_scalar
        def work():
            obj = self._current_obj()
            apply_edit(obj, path, parse_scalar(text))
            self.editor.setPlainText(json.dumps(obj, ensure_ascii=False, indent=2))
            self._refresh_views(obj)
            return {"graph_edit": path, "value": text}
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 2. 文档摘要

class DocTools(QWidget, ReportMixin):
    def __init__(self):
        super().__init__()
        self.path_edit = QLineEdit(); self.path_edit.setReadOnly(True)
        btn = QPushButton("选择文档…"); btn.clicked.connect(self.on_pick)
        summary = QPushButton("生成摘要"); summary.clicked.connect(self.on_summary)
        bar = QHBoxLayout()
        bar.addWidget(self.path_edit, 1); bar.addWidget(btn); bar.addWidget(summary)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["字段", "值"])
        self.report_box = self._make_report()
        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.tree, 2)
        lay.addWidget(QLabel("报告："))
        lay.addWidget(self.report_box, 1)

    def on_pick(self):
        p = _browse(False, "Office 文档 (*.docx *.xlsx *.pptx *.docm *.xlsm *.pptm);;所有文件 (*.*)")
        if p:
            self.path_edit.setText(p)

    def on_summary(self):
        if not self.path_edit.text():
            QMessageBox.information(self, "提示", "请先选择文档")
            return
        def work():
            rep = tools.office_summary(self.path_edit.text())
            self.tree.clear()
            for k, v in rep.items():
                item = QTreeWidgetItem([k, json.dumps(v, ensure_ascii=False)
                                        if isinstance(v, (list, dict)) else str(v)])
                self.tree.addTopLevelItem(item)
            return rep
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 3. 图片转换

class ImageTools(QWidget, ReportMixin):
    def __init__(self):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox()
        self.fmt.addItems(["png", "jpg", "webp", "bmp", "gif", "tiff"])
        self.w = QSpinBox(); self.h = QSpinBox()
        for s in (self.w, self.h):
            s.setRange(0, 10000); s.setSuffix(" px")
        self.w.setValue(0); self.h.setValue(0)
        self.preview = QLabel("（预览）")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(180)
        self.report_box = self._make_report()

        form = QFormLayout()
        src_row = QHBoxLayout()
        src_row.addWidget(self.src, 1)
        b1 = QPushButton("选择…"); b1.clicked.connect(self.on_pick); src_row.addWidget(b1)
        form.addRow("源图片：", src_row)
        dst_row = QHBoxLayout()
        dst_row.addWidget(self.dst, 1)
        b2 = QPushButton("保存到…"); b2.clicked.connect(self.on_dst); dst_row.addWidget(b2)
        form.addRow("目标：", dst_row)
        form.addRow("输出格式：", self.fmt)
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("最大宽")); size_row.addWidget(self.w)
        size_row.addWidget(QLabel("最大高")); size_row.addWidget(self.h)
        form.addRow("缩放：", size_row)
        btn = QPushButton("转换")
        btn.clicked.connect(self.on_convert)
        form.addRow("", btn)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.preview, 1)
        lay.addWidget(QLabel("报告："))
        lay.addWidget(self.report_box, 1)

    def on_pick(self):
        from PySide6.QtGui import QPixmap
        p = _browse(False, "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tiff);;所有文件 (*.*)")
        if not p:
            return
        self.src.setText(p)
        if not self.dst.text():
            self.dst.setText(os.path.splitext(p)[0] + "." + self.fmt.currentText())
        pm = QPixmap(p)
        if not pm.isNull():
            self.preview.setPixmap(pm.scaled(360, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def on_dst(self):
        p = _browse(True, "图片 (*.*)")
        if p:
            self.dst.setText(p)

    def on_convert(self):
        if not self.src.text() or not self.dst.text():
            QMessageBox.information(self, "提示", "请选择源图片和目标路径")
            return
        size = (self.w.value(), self.h.value()) if self.w.value() or self.h.value() else None
        def work():
            return tools.image_convert(self.src.text(), self.dst.text(), max_size=size)
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 4. 图片压缩

class ImageCompressTools(QWidget, ReportMixin):
    def __init__(self):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox(); self.fmt.addItems(["jpg", "webp", "png"])
        self.target_kb = QSpinBox(); self.target_kb.setRange(0, 102400); self.target_kb.setSuffix(" KB")
        self.target_kb.setValue(0)
        self.quality = QSpinBox(); self.quality.setRange(10, 95); self.quality.setValue(85)
        self.preview = QLabel("（预览）")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(160)
        self.report_box = self._make_report()

        form = QFormLayout()
        sr = QHBoxLayout(); sr.addWidget(self.src, 1)
        b1 = QPushButton("选择…"); b1.clicked.connect(self.on_pick); sr.addWidget(b1)
        form.addRow("源图片：", sr)
        dr = QHBoxLayout(); dr.addWidget(self.dst, 1)
        b2 = QPushButton("保存到…"); b2.clicked.connect(self.on_dst); dr.addWidget(b2)
        form.addRow("目标：", dr)
        form.addRow("输出格式：", self.fmt)
        form.addRow("目标体积 (0=不限)：", self.target_kb)
        form.addRow("初始质量：", self.quality)
        btn = QPushButton("压缩"); btn.clicked.connect(self.on_compress)
        form.addRow("", btn)
        note = QLabel("JPEG/WebP 自动逐级降质到目标体积；PNG 用减色优化。")
        note.setStyleSheet("color:#718096; font-size:11px;")

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(note)
        lay.addWidget(self.preview, 1)
        lay.addWidget(QLabel("报告："))
        lay.addWidget(self.report_box, 1)

    def on_pick(self):
        from PySide6.QtGui import QPixmap
        p = _browse(False, "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tiff);;所有文件 (*.*)")
        if not p:
            return
        self.src.setText(p)
        if not self.dst.text():
            self.dst.setText(os.path.splitext(p)[0] + "_small." + self.fmt.currentText())
        pm = QPixmap(p)
        if not pm.isNull():
            self.preview.setPixmap(pm.scaled(360, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def on_dst(self):
        p = _browse(True, "图片 (*.*)")
        if p:
            self.dst.setText(p)

    def on_compress(self):
        if not self.src.text() or not self.dst.text():
            QMessageBox.information(self, "提示", "请选择源图片和目标路径")
            return
        target = float(self.target_kb.value()) if self.target_kb.value() else None
        def work():
            return tools.image_compress(self.src.text(), self.dst.text(),
                                        target_kb=target, quality=self.quality.value())
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 5. json转office

class JsonToOfficeTools(QWidget, ReportMixin):
    NS_MAP = {"docx": "word", "xlsx": "excel", "pptx": "ppt"}

    def __init__(self):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox(); self.fmt.addItems(["docx", "xlsx", "pptx"])
        self.lowmem = QCheckBox("低内存（落盘+压缩后转换，稍慢）")
        self.report_box = self._make_report()

        # 反向：Office -> JSON
        self.osrc = QLineEdit(); self.osrc.setReadOnly(True)
        self.oout = QLineEdit()
        self.ofull = QCheckBox("完整包（可无损还原）")
        self.omedia = QCheckBox("二进制 part 走 media/ 副文件（JSON 瘦身）")
        self.ogz = QCheckBox("gzip 压缩输出（.json.gz）")

        form = QFormLayout()
        sr = QHBoxLayout(); sr.addWidget(self.src, 1)
        b1 = QPushButton("选择 JSON…"); b1.clicked.connect(self.on_pick); sr.addWidget(b1)
        form.addRow("语义 JSON：", sr)
        dr = QHBoxLayout(); dr.addWidget(self.dst, 1)
        b2 = QPushButton("保存到…"); b2.clicked.connect(self.on_dst); dr.addWidget(b2)
        form.addRow("输出文件：", dr)
        form.addRow("输出格式：", self.fmt)
        form.addRow("", self.lowmem)
        btn = QPushButton("生成 Office 文件"); btn.clicked.connect(self.on_convert)
        form.addRow("", btn)

        orow = QHBoxLayout(); orow.addWidget(self.osrc, 1)
        ob1 = QPushButton("选择 Office 文件…"); ob1.clicked.connect(self.on_office_pick); orow.addWidget(ob1)
        form.addRow("Office 文件：", orow)
        odr = QHBoxLayout(); odr.addWidget(self.oout, 1)
        ob2 = QPushButton("保存到…"); ob2.clicked.connect(self.on_office_dst); odr.addWidget(ob2)
        form.addRow("输出 JSON：", odr)
        opts = QHBoxLayout()
        opts.addWidget(self.ofull); opts.addWidget(self.omedia); opts.addWidget(self.ogz); opts.addStretch(1)
        form.addRow("", opts)
        obtn = QPushButton("导出 JSON"); obtn.clicked.connect(self.on_office_to_json)
        form.addRow("", obtn)

        note = QLabel("JSON 可以是语义结构（kind=word/sheet/slide）或包结构（kind=package）；"
                      "导出的 JSON 若含 $media 副文件，反向转换时相对 JSON 所在目录解析。")
        note.setStyleSheet("color:#718096; font-size:11px;")

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(note)
        lay.addStretch(1)
        lay.addWidget(QLabel("报告："))
        lay.addWidget(self.report_box, 1)

    def on_pick(self):
        p = _browse(False, "JSON (*.json);;所有文件 (*.*)")
        if not p:
            return
        self.src.setText(p)
        if not self.dst.text():
            self.dst.setText(os.path.splitext(p)[0] + "." + self.fmt.currentText())

    def on_dst(self):
        p = _browse(True, "Office 文件 (*.docx *.xlsx *.pptx)")
        if p:
            self.dst.setText(p)

    def on_convert(self):
        if not self.src.text() or not self.dst.text():
            QMessageBox.information(self, "提示", "请选择 JSON 与输出路径")
            return
        low = self.lowmem.isChecked()

        def work():
            import gc
            from jsontool import sidefile, spill
            with open(self.src.text(), "r", encoding="utf-8") as fh:
                obj = json.load(fh)
            ext = self.fmt.currentText()
            ns = getattr(jsontool, self.NS_MAP[ext])
            # 副文件媒体：相对路径相对 JSON 所在目录解析
            with sidefile.base_dir_context(os.path.dirname(os.path.abspath(self.src.text()))), \
                    spill.MemoryWatch() as watch:
                if low:
                    stage = spill.spill(obj, gzip_on=True)
                    del obj
                    gc.collect()
                    obj = spill.unspill(stage)
                    os.remove(stage)
                rep = ns.tran(obj, self.dst.text()).done()
            rep = dict(rep)
            rep["peak_mb"] = watch.peak_mb
            if low:
                rep["low_mem"] = True
            return rep
        self._guard(self.report_box, work)

    # ---- 反向：Office -> JSON ----

    def on_office_pick(self):
        p = _browse(False, "Office 文件 (*.docx *.xlsx *.pptx)")
        if not p:
            return
        self.osrc.setText(p)
        if not self.oout.text():
            self.oout.setText(os.path.splitext(p)[0] + ".json")

    def on_office_dst(self):
        p = _browse(True, "JSON (*.json *.json.gz)")
        if p:
            self.oout.setText(p)

    def on_office_to_json(self):
        if not self.osrc.text() or not self.oout.text():
            QMessageBox.information(self, "提示", "请选择 Office 文件与输出 JSON 路径")
            return
        if self.omedia.isChecked() and not self.ofull.isChecked():
            QMessageBox.information(self, "提示", "副文件模式需要勾选『完整包』")
            return
        full, media, gz = self.ofull.isChecked(), self.omedia.isChecked(), self.ogz.isChecked()

        def work():
            return tools.office_to_json(self.osrc.text(), self.oout.text(),
                                        full=full, media=media, gzip_out=gz)
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 6. HTML 工具

class HtmlTools(QWidget, ReportMixin, WebExportMixin):
    def __init__(self):
        super().__init__()
        self._make_web()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.code = QPlainTextEdit()
        self.code.setPlaceholderText("在此粘贴 HTML 源码（或点『打开 HTML』载入文件）")
        self.code.setFont(QFont("Consolas", 10))
        b1 = QPushButton("打开 HTML…"); b1.clicked.connect(self.on_open)
        b2 = QPushButton("渲染预览"); b2.clicked.connect(self.on_preview)
        b3 = QPushButton("转 docx"); b3.clicked.connect(self.on_docx)
        b4 = QPushButton("转 PDF"); b4.clicked.connect(self.on_pdf)
        b5 = QPushButton("转 PNG"); b5.clicked.connect(self.on_png)
        bar = QHBoxLayout()
        bar.addWidget(self.src, 1); bar.addWidget(b1); bar.addWidget(b2)
        bar2 = QHBoxLayout()
        for b in (b3, b4, b5):
            bar2.addWidget(b)
        bar2.addStretch(1)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addLayout(bar)
        ll.addWidget(self.code, 2)
        ll.addLayout(bar2)
        self.report_box = self._make_report()
        ll.addWidget(QLabel("报告："))
        ll.addWidget(self.report_box, 1)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(self.web)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        lay = QVBoxLayout(self)
        lay.addWidget(split, 1)

    def _source(self):
        if self.src.text() and os.path.isfile(self.src.text()):
            return self.src.text(), True
        return self.code.toPlainText(), False

    def on_open(self):
        p = _browse(False, "HTML (*.html *.htm *.mhtml);;所有文件 (*.*)")
        if p:
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                self.code.setPlainText(fh.read())
            self.src.setText(p)

    def on_preview(self):
        src, is_file = self._source()
        if not str(src).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 HTML")
            return
        if is_file:
            self.web.load(QUrl.fromLocalFile(os.path.abspath(src)))
        else:
            self.web.setHtml(str(src), QUrl("file:///"))
        self._report(self.report_box, "已渲染预览")

    def on_docx(self):
        src, is_file = self._source()
        if not str(src).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 HTML")
            return
        dst = _browse(True, "Word 文档 (*.docx)")
        if not dst:
            return
        self._guard(self.report_box,
                    lambda: tools.html_to_docx(src, dst, is_file,
                                               os.path.dirname(os.path.abspath(src))
                                               if is_file else None))

    def on_pdf(self):
        if not self._web_ok():
            QMessageBox.warning(self, "不可用", "QtWebEngine 未加载，无法生成 PDF")
            return
        dst = _browse(True, "PDF (*.pdf)")
        if not dst:
            return
        self._guard(self.report_box, lambda: self.export_pdf(self.web, dst))

    def on_png(self):
        if not self._web_ok():
            QMessageBox.warning(self, "不可用", "QtWebEngine 未加载，无法截图")
            return
        dst = _browse(True, "PNG 图片 (*.png)")
        if not dst:
            return
        self._guard(self.report_box, lambda: self.export_png(self.web, dst))


# ---------------------------------------------------------------- 7. Markdown 工具

class MdTools(QWidget, ReportMixin, WebExportMixin):
    def __init__(self):
        super().__init__()
        self._make_web()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.code = QPlainTextEdit()
        self.code.setPlaceholderText("粘贴 Markdown 源码，或点『打开 .md』载入文件")
        self.code.setFont(QFont("Consolas", 10))
        self.b1 = QPushButton("打开 .md"); self.b1.clicked.connect(self.on_open)
        self.b2 = QPushButton("渲染预览"); self.b2.clicked.connect(self.on_preview)
        self.b3 = QPushButton("转 docx"); self.b3.clicked.connect(self.on_docx)
        self.b4 = QPushButton("转 PDF"); self.b4.clicked.connect(self.on_pdf)
        self.b5 = QPushButton("转 PNG"); self.b5.clicked.connect(self.on_png)
        self.b6 = QPushButton("转 HTML"); self.b6.clicked.connect(self.on_html)
        self.b7 = QPushButton("HTML→MD"); self.b7.clicked.connect(self.on_html_to_md)
        self.b8 = QPushButton("docx→MD"); self.b8.clicked.connect(self.on_docx_to_md)
        bar = QHBoxLayout(); bar.addWidget(self.src, 1)
        bar.addWidget(self.b1); bar.addWidget(self.b2)
        bar2 = QHBoxLayout()
        for b in (self.b3, self.b4, self.b5, self.b6):
            bar2.addWidget(b)
        bar2.addStretch(1)
        bar3 = QHBoxLayout()
        for b in (self.b7, self.b8):
            bar3.addWidget(b)
        bar3.addStretch(1)

        left = QWidget(); ll = QVBoxLayout(left)
        ll.addLayout(bar)
        ll.addWidget(self.code, 2)
        ll.addLayout(bar2)
        ll.addLayout(bar3)
        self.report_box = self._make_report()
        ll.addWidget(QLabel("报告："))
        ll.addWidget(self.report_box, 1)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(left); split.addWidget(self.web)
        split.setStretchFactor(0, 1); split.setStretchFactor(1, 1)
        lay = QVBoxLayout(self); lay.addWidget(split, 1)

    def _md(self):
        if self.src.text() and os.path.isfile(self.src.text()):
            return self.src.text(), True
        return self.code.toPlainText(), False

    def on_open(self):
        p = _browse(False, "Markdown (*.md *.markdown *.txt);;所有文件 (*.*)")
        if p:
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                self.code.setPlainText(fh.read())
            self.src.setText(p)

    def on_preview(self):
        md, is_file = self._md()
        if not str(md).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 Markdown")
            return
        self.web.setHtml(tools.md_to_html(md, is_file, full=True), QUrl("file:///"))
        self._report(self.report_box, "已渲染 Markdown 预览")

    def on_docx(self):
        md, is_file = self._md()
        if not str(md).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 Markdown")
            return
        dst = _browse(True, "Word 文档 (*.docx)")
        if dst:
            self._guard(self.report_box, lambda: tools.md_to_docx(md, dst, is_file))

    def on_html(self):
        md, is_file = self._md()
        if not str(md).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 Markdown")
            return
        dst = _browse(True, "HTML (*.html)")
        if not dst:
            return
        def work():
            html = tools.md_to_html(md, is_file, full=True)
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write(html)
            return {"dst": dst, "bytes": os.path.getsize(dst)}
        self._guard(self.report_box, work)

    def on_pdf(self):
        if not self._web_ok():
            QMessageBox.warning(self, "不可用", "QtWebEngine 未加载，无法生成 PDF")
            return
        md, is_file = self._md()
        if not str(md).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 Markdown")
            return
        dst = _browse(True, "PDF (*.pdf)")
        if not dst:
            return
        def work():
            self.web.setHtml(tools.md_to_html(md, is_file, full=True), QUrl("file:///"))
            from PySide6.QtCore import QEventLoop, QTimer
            loop = QEventLoop(); QTimer.singleShot(800, loop.quit); loop.exec()
            return self.export_pdf(self.web, dst)
        self._guard(self.report_box, work)

    def on_png(self):
        if not self._web_ok():
            QMessageBox.warning(self, "不可用", "QtWebEngine 未加载，无法截图")
            return
        md, is_file = self._md()
        if not str(md).strip():
            QMessageBox.information(self, "提示", "请先打开或粘贴 Markdown")
            return
        dst = _browse(True, "PNG 图片 (*.png)")
        if not dst:
            return
        def work():
            self.web.setHtml(tools.md_to_html(md, is_file, full=True), QUrl("file:///"))
            from PySide6.QtCore import QEventLoop, QTimer
            loop = QEventLoop(); QTimer.singleShot(800, loop.quit); loop.exec()
            return self.export_png(self.web, dst)
        self._guard(self.report_box, work)

    def on_html_to_md(self):
        p = _browse(False, "HTML (*.html *.htm);;所有文件 (*.*)")
        if not p:
            return
        def work():
            md = tools.html_to_md(p, is_file=True)
            self.code.setPlainText(md)
            self.src.clear()
            return {"chars": len(md), "preview": md[:200]}
        self._guard(self.report_box, work)

    def on_docx_to_md(self):
        p = _browse(False, "Word 文档 (*.docx)")
        if not p:
            return
        def work():
            md = tools.docx_to_md(p)
            self.code.setPlainText(md)
            self.src.clear()
            return {"chars": len(md), "preview": md[:200]}
        self._guard(self.report_box, work)


# ---------------------------------------------------------------- 3D 查看

class ModelTools(QWidget, ReportMixin):
    FILTER_3D = "*.obj *.stl *.ply *.off *.3mf *.glb *.gltf"

    def __init__(self):
        super().__init__()
        self.path = QLineEdit(); self.path.setReadOnly(True)
        self.exp = QLineEdit()
        b1 = QPushButton("打开模型…"); b1.clicked.connect(self.on_open)
        b2 = QPushButton("导出到…"); b2.clicked.connect(self.on_dst)
        b3 = QPushButton("转换"); b3.clicked.connect(self.on_convert)
        bar = QHBoxLayout(); bar.addWidget(self.path, 1); bar.addWidget(b1)
        bar2 = QHBoxLayout(); bar2.addWidget(self.exp, 1); bar2.addWidget(b2); bar2.addWidget(b3)
        self.viewer = Viewer3D()
        self.report_box = self._make_report()
        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.viewer, 3)
        # 视角操作行（对齐 Blender/3ds Max 惯例）
        view_row = QHBoxLayout()
        for label, key in (("等轴", "iso"), ("前", "front"), ("右", "right"), ("顶", "top")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, k=key: self.viewer.set_view(k))
            view_row.addWidget(b)
        self.btn_wire = QPushButton("线框")
        self.btn_wire.clicked.connect(self.on_wireframe)
        self.btn_turn = QPushButton("转台")
        self.btn_turn.clicked.connect(self.on_turntable)
        bfit = QPushButton("适配"); bfit.clicked.connect(self.viewer.fit)
        breset = QPushButton("重置"); breset.clicked.connect(self.viewer.reset_view)
        for b in (self.btn_wire, self.btn_turn, bfit, breset):
            view_row.addWidget(b)
        view_row.addStretch(1)
        lay.addLayout(view_row)
        lay.addLayout(bar2)
        lay.addWidget(QLabel("报告："))
        lay.addWidget(self.report_box, 1)

    def on_wireframe(self):
        self.btn_wire.setText("着色" if self.viewer.toggle_wireframe() else "线框")

    def on_turntable(self):
        self.btn_turn.setText("停止" if self.viewer.toggle_turntable() else "转台")

    def on_open(self):
        p = _browse(False, "3D 模型 (%s);;所有文件 (*.*)" % self.FILTER_3D)
        if not p:
            return
        def work():
            mesh = tools.read_model(p)
            self.viewer.set_mesh(mesh)
            self.path.setText(p)
            if not self.exp.text():
                ext = os.path.splitext(p)[1].lower()
                other = "stl" if ext == ".obj" else ("glb" if ext == ".stl" else "obj")
                self.exp.setText(os.path.splitext(p)[0] + "_out." + other)
            return mesh.info()
        self._guard(self.report_box, work)

    def on_dst(self):
        p = _browse(True, "3D 模型 (%s)" % self.FILTER_3D)
        if p:
            self.exp.setText(p)

    def on_convert(self):
        if not self.path.text() or not self.exp.text():
            QMessageBox.information(self, "提示", "请先打开模型并设置导出路径")
            return
        self._guard(self.report_box,
                    lambda: tools.model_convert(self.path.text(), self.exp.text()))


# ---------------------------------------------------------------- 主窗口

# ---------------------------------------------------------------- 9. 百宝箱

class KitBase(QWidget, ReportMixin):
    """百宝箱公共骨架：输入框 + 按钮区 + 输出框。"""

    def _make_io(self, input_hint: str = "", output_hint: str = ""):
        self.input_box = QPlainTextEdit()
        self.input_box.setPlaceholderText(input_hint)
        self.input_box.setFont(QFont("Consolas", 10))
        self.param = QLineEdit()
        self.param.setPlaceholderText("参数（部分功能用，见按钮提示）")
        self.output_box = QPlainTextEdit()
        self.output_box.setPlaceholderText(output_hint or "结果")
        self.output_box.setFont(QFont("Consolas", 10))
        self.output_box.setReadOnly(False)

    def _run(self, fn):
        """把 fn(self.input_box 文本) 的结果写进输出框；dict 转可读文本。"""
        try:
            res = fn(self.input_box.toPlainText())
            if isinstance(res, dict):
                self.output_box.setPlainText(
                    "\n".join("%s: %s" % (k, v) for k, v in res.items()))
            elif isinstance(res, (list, tuple)):
                self.output_box.setPlainText("\n".join(str(x) for x in res))
            else:
                self.output_box.setPlainText(str(res))
        except Exception as exc:
            QMessageBox.warning(self, "执行失败", "%s: %s" % (type(exc).__name__, exc))

    def _buttons(self, layout, specs):
        """specs: [(文字, fn, 提示), ...] 排成两列。"""
        row = None
        for i, (label, fn, tip) in enumerate(specs):
            if i % 2 == 0:
                row = QHBoxLayout(); row.setSpacing(8)
                layout.addLayout(row)
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: self._run(f))
            row.addWidget(b, 1)


class EncodeKit(KitBase):
    """编码 / 哈希 / 进制 / 时间戳 / UUID / 密码 / JSON。"""

    def __init__(self):
        super().__init__()
        self._make_io("输入文本（哈希/Base64/JSON/时间戳…）", "结果（可直接复制）")
        t = tools
        btns = [
            ("Base64 编码", lambda s: t.b64_text(s, True), "UTF-8 → Base64"),
            ("Base64 解码", lambda s: t.b64_text(s.strip(), False), "Base64 → UTF-8"),
            ("URL 编码", lambda s: t.url_text(s, True), "百分号编码"),
            ("URL 解码", lambda s: t.url_text(s.strip(), False), "还原"),
            ("MD5", lambda s: t.hash_text(s, "md5"), "MD5 摘要"),
            ("SHA1", lambda s: t.hash_text(s, "sha1"), "SHA1 摘要"),
            ("SHA256", lambda s: t.hash_text(s, "sha256"), "SHA256 摘要"),
            ("SHA512", lambda s: t.hash_text(s, "sha512"), "SHA512 摘要"),
            ("Unicode 转义", lambda s: t.unicode_text(s, True), "文本 → \\uXXXX"),
            ("Unicode 还原", lambda s: t.unicode_text(s.strip(), False), "\\uXXXX → 文本"),
            ("进制转换", lambda s: t.radix_convert(
                s, *(int(x) for x in self.param.text().split())), "参数：源进制 目标进制，如 16 10"),
            ("时间戳 → 日期", lambda s: t.timestamp_convert(s.strip()), "Unix 秒 → 本地时间"),
            ("日期 → 时间戳", lambda s: t.timestamp_convert(s.strip(), True),
             "参数留空；输入 YYYY-MM-DD[ HH:MM:SS]"),
            ("JSON 格式化", lambda s: t.json_format(s, indent=2), "美化缩进 2"),
            ("JSON 压缩", lambda s: t.json_format(s, compact=True), "去掉空白"),
            ("生成 UUID ×5", lambda s: t.uuid_gen(5), "无需输入"),
            ("生成密码 ×5", lambda s: t.password_gen(
                int(self.param.text() or 16), count=5), "参数=长度（默认 16）"),
        ]
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("输入："))
        lay.addWidget(self.input_box, 1)
        lay.addWidget(self.param)
        self._buttons(lay, btns)
        lay.addWidget(QLabel("结果："))
        lay.addWidget(self.output_box, 1)


class TextKit(KitBase):
    """文本工具：去重 / 排序 / 提取 / 统计 / 大小写 / 替换 / 反转。"""

    def __init__(self):
        super().__init__()
        self._make_io("输入文本（按行处理）", "结果")
        t = tools
        btns = [
            ("删除重复行", lambda s: t.text_dedupe(s), "保留首次出现顺序"),
            ("排序", lambda s: t.text_sort_lines(s), "字典序"),
            ("按数字排序", lambda s: t.text_sort_lines(s, numeric=True), "按行首数字"),
            ("删除空行", t.text_remove_blank_lines, "含纯空白行"),
            ("提取 URL", lambda s: t.text_extract(s, "url"), "每行一个"),
            ("提取邮箱", lambda s: t.text_extract(s, "email"), "每行一个"),
            ("提取数字", lambda s: t.text_extract(s, "number"), "每行一个"),
            ("字数统计", t.text_stats, "汉字/字母/数字/标点/行数…"),
            ("转大写", lambda s: t.text_case(s, "upper"), ""),
            ("转小写", lambda s: t.text_case(s, "lower"), ""),
            ("标题格式", lambda s: t.text_case(s, "title"), "每词首字母大写"),
            ("大小写反转", lambda s: t.text_case(s, "swapcase"), ""),
            ("查找替换", lambda s: t.text_replace(
                s, *self.param.text().split("=", 1)), "参数：旧=新"),
            ("正则替换", lambda s: t.text_replace(
                s, *self.param.text().split("=", 1), regex=True), "参数：正则=替换"),
            ("文本反转", t.text_reverse, "按字符"),
        ]
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("输入："))
        lay.addWidget(self.input_box, 1)
        lay.addWidget(self.param)
        self._buttons(lay, btns)
        lay.addWidget(QLabel("结果："))
        lay.addWidget(self.output_box, 1)


class ImageKit(KitBase):
    """图片百宝箱：缩放 / 旋转 / 裁切 / 水印 / ICO / Base64。"""

    OPS = ["缩放", "旋转/镜像", "裁切", "文字水印", "转 ICO", "转 Base64"]

    def __init__(self):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.op = QComboBox(); self.op.addItems(self.OPS)
        self.w = QSpinBox(); self.w.setRange(0, 20000); self.w.setPrefix("宽 ")
        self.h = QSpinBox(); self.h.setRange(0, 20000); self.h.setPrefix("高 ")
        self.deg = QSpinBox(); self.deg.setRange(-360, 360); self.deg.setValue(90)
        self.deg.setPrefix("角度 ")
        self.wm = QLineEdit(); self.wm.setPlaceholderText("水印文字（水印用）")
        self.wm_pos = QComboBox(); self.wm_pos.addItems(
            ["br", "bc", "bl", "mr", "mc", "ml", "tr", "tc", "tl"])
        self.output_box = QPlainTextEdit()
        self.output_box.setReadOnly(False)
        self.output_box.setPlaceholderText("Base64 结果 / 执行报告")

        form = QFormLayout()
        sr = QHBoxLayout(); sr.addWidget(self.src, 1)
        b1 = QPushButton("选图片…"); b1.clicked.connect(self.on_src); sr.addWidget(b1)
        dr = QHBoxLayout(); dr.addWidget(self.dst, 1)
        b2 = QPushButton("保存到…"); b2.clicked.connect(self.on_dst); dr.addWidget(b2)
        form.addRow("源图片：", sr)
        form.addRow("输出：", dr)
        form.addRow("操作：", self.op)
        hw = QHBoxLayout(); hw.addWidget(self.w); hw.addWidget(self.h)
        form.addRow("尺寸（缩放）：", hw)
        form.addRow("", self.deg)
        wr = QHBoxLayout(); wr.addWidget(self.wm, 1); wr.addWidget(self.wm_pos)
        form.addRow("水印（文字/位置）：", wr)
        run = QPushButton("执行"); run.clicked.connect(self.on_run)
        form.addRow("", run)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Base64 / 报告："))
        lay.addWidget(self.output_box, 1)

    def on_src(self):
        p = _browse(False, "图片 (*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tiff);;所有文件 (*.*)")
        if p:
            self.src.setText(p)

    def on_dst(self):
        p = _browse(True, "图片 (*.png *.jpg *.webp *.ico);;所有文件 (*.*)")
        if p:
            self.dst.setText(p)

    def on_run(self):
        t = tools
        src, dst = self.src.text(), self.dst.text()
        try:
            name = self.op.currentText()
            if name == "缩放":
                rep = t.image_resize(src, dst,
                                     self.w.value() or None, self.h.value() or None)
            elif name == "旋转/镜像":
                rep = t.image_rotate(src, dst, self.deg.value())
            elif name == "裁切":
                rep = t.image_crop(src, dst, self.w.value(), self.h.value(),
                                   self.deg.value() + 1000, 10000)
            elif name == "文字水印":
                rep = t.image_watermark(src, dst, self.wm.text() or "水印",
                                        position=self.wm_pos.currentText())
            elif name == "转 ICO":
                rep = t.image_to_ico(src, dst or os.path.splitext(src)[0] + ".ico")
            else:
                rep = t.image_to_base64(src)
            if isinstance(rep, dict):
                self.output_box.setPlainText(
                    "\n".join("%s: %s" % (k, v) for k, v in rep.items()))
            else:
                self.output_box.setPlainText(rep)
        except Exception as exc:
            QMessageBox.warning(self, "执行失败", "%s: %s" % (type(exc).__name__, exc))


class AnimStudio(QWidget, ReportMixin):
    """动画工坊：场景 JSON -> 带朗读声的自包含 HTML / GIF 预览（百科课堂式动画）。"""

    def __init__(self):
        super().__init__()
        self.scene_path = QLineEdit(); self.scene_path.setReadOnly(True)
        self.gif_path = QLineEdit()
        self.fps = QSpinBox(); self.fps.setRange(2, 30); self.fps.setValue(12)
        self.scale = QDoubleSpinBox(); self.scale.setRange(0.1, 2.0)
        self.scale.setValue(0.5); self.scale.setSingleStep(0.1)
        self.no_tts = QCheckBox("不用朗读（退化合成提示音）")
        self.report_box = self._make_report()
        self.preview = QLabel("GIF 预览会显示在这里")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(420, 240)
        self.preview.setStyleSheet("background:#1a202c; color:#cbd5e0; border-radius:8px;")
        self._movie = None

        form = QFormLayout()
        sr = QHBoxLayout(); sr.addWidget(self.scene_path, 1)
        b1 = QPushButton("选择场景 JSON…"); b1.clicked.connect(self.on_pick_scene)
        b0 = QPushButton("生成示例场景…"); b0.clicked.connect(self.on_sample)
        sr.addWidget(b0); sr.addWidget(b1)
        form.addRow("场景：", sr)
        gr = QHBoxLayout(); gr.addWidget(self.gif_path, 1)
        b2 = QPushButton("GIF 输出到…"); b2.clicked.connect(self.on_pick_gif)
        gr.addWidget(b2)
        form.addRow("GIF 预览：", gr)
        opt = QHBoxLayout()
        opt.addWidget(QLabel("GIF 帧率：")); opt.addWidget(self.fps)
        opt.addSpacing(12); opt.addWidget(QLabel("缩放：")); opt.addWidget(self.scale)
        opt.addSpacing(12); opt.addWidget(self.no_tts); opt.addStretch(1)
        form.addRow("", opt)
        acts = QHBoxLayout()
        b3 = QPushButton("场景信息"); b3.clicked.connect(self.on_info)
        b4 = QPushButton("导出 HTML（带朗读声）"); b4.clicked.connect(self.on_html)
        b5 = QPushButton("渲染 GIF 预览"); b5.clicked.connect(self.on_gif)
        acts.addWidget(b3); acts.addWidget(b4); acts.addWidget(b5); acts.addStretch(1)
        form.addRow("", acts)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        row = QHBoxLayout()
        row.addWidget(self.preview, 1)
        right = QVBoxLayout()
        right.addWidget(QLabel("报告："))
        right.addWidget(self.report_box, 1)
        row.addLayout(right, 1)
        lay.addLayout(row, 1)

    def on_pick_scene(self):
        p = _browse(False, "动画场景 (*.json);;所有文件 (*.*)")
        if p:
            self.scene_path.setText(p)

    def on_sample(self):
        p = _browse(True, "动画场景 (*.json)")
        if not p:
            return
        def work():
            from jsontool import anim
            scene = anim.sample_scene("math")
            anim.dumps(scene, p)
            return {"dst": os.path.abspath(p), "sprites": len(scene["sprites"]),
                    "actions": len(scene["timeline"]),
                    "说明": "1+2 加法演示（乐乐课堂式，含 TTS 旁白）"}
        rep = self._guard(self.report_box, work)
        if rep:
            self.scene_path.setText(p)

    def on_pick_gif(self):
        p = _browse(True, "GIF (*.gif)")
        if p:
            self.gif_path.setText(p)

    def _load_scene(self):
        from jsontool import anim
        p = self.scene_path.text()
        if not p:
            QMessageBox.information(self, "提示", "请先选择或生成场景 JSON")
            return None
        with open(p, "r", encoding="utf-8") as fh:
            scene = json.load(fh)
        anim.validate_scene(scene)
        return scene

    def on_info(self):
        scene = self._load_scene()
        if scene is None:
            return
        def work():
            from jsontool import anim
            return anim.scene_info(scene)
        self._guard(self.report_box, work)

    def on_html(self):
        scene = self._load_scene()
        if scene is None:
            return
        out = os.path.splitext(self.scene_path.text())[0] + ".html"
        def work():
            from jsontool import animrender
            return animrender.anim_to_html(scene, out, use_tts=not self.no_tts.isChecked())
        rep = self._guard(self.report_box, work)
        if rep:
            self._report(self.report_box,
                         "✓ 已生成 %s\n  浏览器打开即可播放（含 %d 段旁白声音）"
                         % (rep["dst"], rep["narrations"]))

    def on_gif(self):
        scene = self._load_scene()
        if scene is None:
            return
        out = self.gif_path.text() or \
            os.path.splitext(self.scene_path.text())[0] + "_preview.gif"
        def work():
            from jsontool import animrender
            return animrender.render_gif(scene, out, fps=self.fps.value(),
                                         scale=self.scale.value(),
                                         use_tts=not self.no_tts.isChecked())
        rep = self._guard(self.report_box, work)
        if rep:
            self._show_gif(rep["dst"])

    def _show_gif(self, path: str):
        try:
            from PySide6.QtGui import QMovie
            if self._movie is not None:
                self._movie.stop()
            self._movie = QMovie(path)
            if self._movie.isValid():
                self._movie.setCacheMode(QMovie.CacheAll)
                scaled = self._movie.currentPixmap().size() \
                    if self._movie.currentPixmap().isNull() else None
                self.preview.setMovie(self._movie)
                self._movie.start()
                self._report(self.report_box, "预览播放：%s" % path)
        except Exception as exc:
            self._report(self.report_box, "预览不可用（%s），GIF 已落盘 %s" % (exc, path))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("砚 · 文件工作台  (view / edit / transform)")
        self.resize(1180, 800)
        self.setStyleSheet(PORTAL_QSS)

        # 各功能 widget（保留属性名便于外部/测试访问）
        self.json_tab = JsonWorkbench()
        self.doc_tab = DocTools()
        self.image_tab = ImageTools()
        self.compress_tab = ImageCompressTools()
        self.json2office_tab = JsonToOfficeTools()
        self.html_tab = HtmlTools()
        self.md_tab = MdTools()
        self.model_tab = ModelTools()
        self.encode_kit_tab = EncodeKit()
        self.text_kit_tab = TextKit()
        self.image_kit_tab = ImageKit()
        self.anim_tab = AnimStudio()

        self.pages: Dict[str, ToolPage] = {
            "json": ToolPage("JSON 工作台", self.json_tab, self.show_home),
            "doc": ToolPage("文档摘要", self.doc_tab, self.show_home),
            "image_convert": ToolPage("图片转换", self.image_tab, self.show_home),
            "image_compress": ToolPage("图片压缩", self.compress_tab, self.show_home),
            "json_to_office": ToolPage("json转office", self.json2office_tab, self.show_home),
            "html": ToolPage("html工具", self.html_tab, self.show_home),
            "md": ToolPage("md工具", self.md_tab, self.show_home),
            "model": ToolPage("3D 查看", self.model_tab, self.show_home),
            "encode_kit": ToolPage("编码与加密", self.encode_kit_tab, self.show_home),
            "text_kit": ToolPage("文本工具", self.text_kit_tab, self.show_home),
            "image_kit": ToolPage("图片百宝箱", self.image_kit_tab, self.show_home),
            "anim": ToolPage("动画工坊", self.anim_tab, self.show_home),
        }

        self.stack = QStackedWidget()
        self.home = HomePage(self.show_page)
        self.stack.addWidget(self.home)
        for page in self.pages.values():
            self.stack.addWidget(page)
        self.setCentralWidget(self.stack)

        bar = QToolBar("主工具栏")
        self.addToolBar(bar)
        act = QAction("首页", self)
        act.triggered.connect(self.show_home)
        bar.addAction(act)
        about = QAction("关于", self)
        about.triggered.connect(lambda: QMessageBox.about(
            self, "关于", "砚 · 文件工作台\n基于 fileobj-bridge + ooxml-bridge + jsontool\n"
                          "PySide6 · 零第三方 GUI 依赖"))
        bar.addAction(about)

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is not None:
            self.stack.setCurrentWidget(page)

    def show_home(self) -> None:
        self.stack.setCurrentWidget(self.home)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
