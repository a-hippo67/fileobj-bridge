"""PySide6 文件工作台：左树右页（分类 → 工具组 → 具体工具），点末级节点右侧切页。
左栏可拖宽、可隐藏（Ctrl+L）；布局大小跨会话记忆。
工具栏『低内存模式』开关：能写盘就不留内存，牺牲速度换更低峰值（jsontool.spill）。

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
    QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QSplitter, QStackedWidget,
    QTabWidget, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import tools
from . import workbench as _wb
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
    def _preview_file(self, path: str) -> dict:
        """统一走 filepreview：图像/文本/音频波形/视频首帧/3D/归档/Office/hex。"""
        from .filepreview import preview_into
        kind = preview_into(path, self.preview_img, self.preview_text)
        return {"preview": kind, "path": path}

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
    def __init__(self, default_fmt: str = None):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox()
        self.fmt.addItems(["png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff", "ico"])
        if default_fmt and default_fmt in [self.fmt.itemText(i)
                                           for i in range(self.fmt.count())]:
            self.fmt.setCurrentText(default_fmt)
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
    def __init__(self, default_fmt: str = "jpg", hint: str = None):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox(); self.fmt.addItems(["jpg", "webp", "png"])
        if default_fmt in ["jpg", "webp", "png"]:
            self.fmt.setCurrentText(default_fmt)
        if hint:
            self.hint = hint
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
        note = QLabel(getattr(self, "hint", None) or
                      "JPEG/WebP 自动逐级降质到目标体积；PNG 用减色优化。")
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

    def __init__(self, default_fmt: str = None, direction: str = "both"):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.fmt = QComboBox(); self.fmt.addItems(["docx", "xlsx", "pptx"])
        if default_fmt in ("docx", "xlsx", "pptx"):
            self.fmt.setCurrentText(default_fmt)
        self.direction = direction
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

    def __init__(self, default_op: str = None):
        super().__init__()
        self.src = QLineEdit(); self.src.setReadOnly(True)
        self.dst = QLineEdit()
        self.op = QComboBox(); self.op.addItems(self.OPS)
        if default_op and default_op in self.OPS:
            self.op.setCurrentText(default_op)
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


class ImageRestoreTools(QWidget, ReportMixin):
    """图片还原：data URI / base64 / 外接文件节点 → 真图片文件。"""

    def __init__(self):
        super().__init__()
        self.box = QPlainTextEdit()
        self.box.setPlaceholderText(
            '粘贴 data:image/png;base64,… 或纯 base64，或外接节点 '
            '{"path":"files/a.png","type":"file","data":"D:/a.png"}')
        self.box.setFont(QFont("Consolas", 9))
        self.out = QLineEdit()
        self.out.setText("restored.png")
        b1 = QPushButton("选择输出路径")
        b1.clicked.connect(lambda: self.out.setText(_browse(True, "图片 (*.png *.jpg *.gif *.bmp)") or self.out.text()))
        b2 = QPushButton("还原图片")
        b2.clicked.connect(self.on_restore)
        self.report_box = self._make_report()
        form = QFormLayout()
        form.addRow("输出文件", self.out)
        form.addRow("", b1)
        form.addRow("", b2)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("输入（data URI / base64 / 外接 JSON 节点）："))
        lay.addWidget(self.box, 1)
        lay.addLayout(form)
        lay.addWidget(self.report_box, 1)

    def on_restore(self):
        def work():
            text = self.box.toPlainText().strip()
            if not text:
                raise ValueError("先粘贴内容")
            dst = self.out.text().strip() or "restored.png"
            if text.startswith("{"):
                import json
                from jsontool import external
                node = json.loads(text)
                if external.is_external(node):
                    data = external.resolve(node).data
                else:
                    raise ValueError("JSON 里没有外接节点（path/type/data）")
                with open(dst, "wb") as fh:
                    fh.write(data)
            else:
                from .tools import base64_to_image
                base64_to_image(text, dst)
            return {"output": dst, "size": os.path.getsize(dst)}
        self._guard(self.report_box, work)


class LongImageTools(QWidget, ReportMixin):
    """长图工具：竖切成多段，或多图竖向拼回。"""

    def __init__(self):
        super().__init__()
        self.mode = QComboBox()
        self.mode.addItems(["竖切分", "竖向拼接"])
        self.src = QLineEdit()
        self.src2 = QPlainTextEdit()   # 拼接模式：每行一个文件
        self.src2.setPlaceholderText("拼接模式：每行一个图片路径，从上到下")
        self.count = QSpinBox()
        self.count.setRange(2, 100)
        self.count.setValue(4)
        self.prefix = QLineEdit("slice")
        b1 = QPushButton("选图片")
        b1.clicked.connect(self._pick)
        b2 = QPushButton("执行")
        b2.clicked.connect(self.on_run)
        self.report_box = self._make_report()
        form = QFormLayout()
        form.addRow("模式", self.mode)
        form.addRow("图片", self.src)
        form.addRow("切分段数", self.count)
        form.addRow("输出前缀", self.prefix)
        form.addRow("", b1)
        form.addRow("", b2)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.src2, 1)
        lay.addWidget(self.report_box, 1)

    def _pick(self):
        if self.mode.currentIndex() == 0:
            p = _browse(False, "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
            if p:
                self.src.setText(p)
        else:
            paths, _ = QFileDialog.getOpenFileNames(
                self, "选多张图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
            if paths:
                self.src2.setPlainText("\n".join(paths))
                self.src.setText(paths[0])

    def on_run(self):
        def work():
            from PIL import Image
            if self.mode.currentIndex() == 0:
                src = self.src.text().strip()
                if not os.path.isfile(src):
                    raise ValueError("先选一张图片")
                im = Image.open(src).convert("RGB")
                n = self.count.value()
                h = im.height // n
                folder = os.path.dirname(os.path.abspath(src))
                prefix = self.prefix.text().strip() or "slice"
                made = []
                for i in range(n):
                    top = i * h
                    bottom = im.height if i == n - 1 else (i + 1) * h
                    out = os.path.join(folder, "%s-%02d.png" % (prefix, i + 1))
                    im.crop((0, top, im.width, bottom)).save(out)
                    made.append(out)
                return {"split": len(made), "files": made}
            paths = [x.strip() for x in self.src2.toPlainText().splitlines() if x.strip()]
            if len(paths) < 2:
                raise ValueError("拼接至少需要 2 张图")
            ims = [Image.open(p).convert("RGB") for p in paths]
            w = max(i.width for i in ims)
            total = sum(i.height for i in ims)
            canvas = Image.new("RGB", (w, total), (255, 255, 255))
            y = 0
            for im in ims:
                canvas.paste(im, (0, y))
                y += im.height
            base = self.src.text().strip() or paths[0]
            out = os.path.splitext(base)[0] + "-joined.png"
            canvas.save(out)
            return {"joined": len(ims), "output": out, "size": os.path.getsize(out)}
        self._guard(self.report_box, work)


class FilePreviewTool(QWidget, ReportMixin):
    """通用文件预览器 + 文本编辑回写。"""

    def __init__(self):
        super().__init__()
        from .filepreview import FilePreviewWidget
        self.preview = FilePreviewWidget()
        b1 = QPushButton("打开文件")
        b1.clicked.connect(self.on_open)
        b2 = QPushButton("在 3D 查看器打开")
        b2.clicked.connect(self.on_3d)
        self.path_label = QLabel("未打开文件")
        bar = QHBoxLayout()
        bar.addWidget(b1)
        bar.addWidget(b2)
        bar.addWidget(self.path_label, 1)
        self.report_box = self._make_report()
        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.preview, 1)
        lay.addWidget(self.report_box, 1)

    def on_open(self):
        path = _browse(False, "*.*")
        if not path:
            return
        info = self.preview.load(path)
        self.path_label.setText(path)
        self._report(self.report_box, "预览 %s（%s）" % (path, info["label"]))

    def on_3d(self):
        from .viewer3d import Viewer3D
        from .tools import read_model
        path = self.path_label.text()
        if not os.path.isfile(path):
            QMessageBox.information(self, "提示", "先打开一个 3D 文件")
            return
        w = Viewer3D()
        w.set_mesh(read_model(path))
        w.fit()
        w.setWindowTitle(os.path.basename(path))
        w.show()


class ExternalTool(QWidget, ReportMixin):
    """外接文件装配：JSON 里的 path/type/data 节点 -> 目录或 zip。"""

    def __init__(self):
        super().__init__()
        self.src = QLineEdit()
        self.dst = QLineEdit()
        self.nonnet = QCheckBox("禁止联网下载 (type=web)")
        b1 = QPushButton("选 JSON")
        b1.clicked.connect(lambda: self.src.setText(_browse(False, "JSON (*.json *.gz)") or self.src.text()))
        b2 = QPushButton("选输出")
        b2.clicked.connect(lambda: self.dst.setText(_browse(True, "目录 / zip (*.zip)") or self.dst.text()))
        b3 = QPushButton("装配")
        b3.clicked.connect(self.on_run)
        self.report_box = self._make_report()
        form = QFormLayout()
        form.addRow("输入 JSON", self.src)
        form.addRow("", b1)
        form.addRow("输出目录/zip", self.dst)
        form.addRow("", b2)
        form.addRow("", self.nonnet)
        form.addRow("", b3)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.report_box, 1)

    def on_run(self):
        def work():
            from jsontool import external
            src, dst = self.src.text().strip(), self.dst.text().strip()
            if not os.path.isfile(src) or not dst:
                raise ValueError("先选输入 JSON 和输出路径")
            obj = json.loads(_read_text(src))
            paths = external.export_external(
                obj, dst, base_dir=os.path.dirname(os.path.abspath(src)),
                allow_net=not self.nonnet.isChecked())
            return {"count": len(paths), "paths": paths}
        self._guard(self.report_box, work)


class WebModeTool(QWidget, ReportMixin):
    """Web / 多模式嵌合：直接调 web.service，与 CLI、浏览器共用同一工作区。"""

    def __init__(self):
        super().__init__()
        from web.service import Service, default_root
        self.svc = Service()
        self.root_edit = QLineEdit(default_root())
        self.doc_list = QListWidget()
        self.json_edit = QPlainTextEdit()
        self.json_edit.setFont(QFont("Consolas", 9))
        self.cur_id = None
        b_root = QPushButton("应用目录")
        b_root.clicked.connect(self.on_root)
        b_refresh = QPushButton("刷新共享对象")
        b_refresh.clicked.connect(self.refresh)
        b_new = QPushButton("新建")
        b_new.clicked.connect(self.on_new)
        b_save = QPushButton("保存对象")
        b_save.clicked.connect(self.on_save)
        b_del = QPushButton("删除")
        b_del.clicked.connect(self.on_delete)
        b_export = QPushButton("导出为文件")
        b_export.clicked.connect(self.on_export)
        b_preview = QPushButton("深度预览")
        b_preview.clicked.connect(self.on_preview)
        self.host_combo = QComboBox()
        self.host_combo.addItems(["仅本机 (127.0.0.1)", "局域网 (0.0.0.0)"])
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(8050)
        b_web = QPushButton("启动 Web 服务")
        b_web.clicked.connect(self.on_web)
        self.b_stop = QPushButton("停止服务")
        self.b_stop.clicked.connect(self.on_web_stop)
        self.b_stop.setEnabled(False)
        b_open = QPushButton("浏览器打开")
        b_open.clicked.connect(self.on_open_browser)
        self.doc_list.itemClicked.connect(self.on_pick)
        root_row = QHBoxLayout()
        root_row.addWidget(QLabel("共享目录"))
        root_row.addWidget(self.root_edit, 1)
        root_row.addWidget(b_root)
        btn_row = QHBoxLayout()
        for w in (b_refresh, b_new, b_save, b_del, b_export, b_preview):
            btn_row.addWidget(w)
        btn_row.addWidget(self.host_combo)
        btn_row.addWidget(QLabel("端口"))
        btn_row.addWidget(self.port_spin)
        btn_row.addWidget(b_web)
        btn_row.addWidget(self.b_stop)
        btn_row.addWidget(b_open)
        self.httpd = None
        self._web_thread = None
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.doc_list)
        split.addWidget(self.json_edit)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        self.report_box = self._make_report()
        lay = QVBoxLayout(self)
        lay.addLayout(root_row)
        lay.addLayout(btn_row)
        lay.addWidget(split, 1)
        lay.addWidget(self.report_box, 1)
        self.refresh()

    def on_root(self):
        from web.service import Service
        self.svc = Service(self.root_edit.text().strip())
        self.refresh()
        self._report(self.report_box, "共享目录: " + self.svc.root)

    def refresh(self):
        self.doc_list.clear()
        rep = self.svc.list()
        if rep["ok"]:
            for d in rep["data"]["docs"]:
                self.doc_list.addItem("%s  %s (%s)" % (
                    d["id"], d.get("name", ""), d.get("format") or d.get("kind") or ""))

    def on_pick(self, item):
        doc_id = item.text().split()[0]
        rep = self.svc.get(doc_id)
        if rep["ok"]:
            self.cur_id = doc_id
            self.json_edit.setPlainText(json.dumps(
                rep["data"]["object"], ensure_ascii=False, indent=2))
            self._report(self.report_box, "已载入共享对象 " + doc_id)

    def on_new(self):
        self.cur_id = None
        self.json_edit.setPlainText(json.dumps(
            {"kind": "word", "format": "docx", "content": {"blocks": []}},
            ensure_ascii=False, indent=2))

    def on_save(self):
        def work():
            obj = json.loads(self.json_edit.toPlainText())
            rep = self.svc.put(obj, doc_id=self.cur_id)
            if not rep["ok"]:
                raise ValueError(rep["error"])
            self.cur_id = rep["data"]["id"]
            self.refresh()
            return {"id": self.cur_id, "bytes": os.path.getsize(
                self.svc._doc_path(self.cur_id))}
        self._guard(self.report_box, work)

    def on_delete(self):
        if not self.cur_id:
            return
        rep = self.svc.delete(self.cur_id)
        self._report(self.report_box,
                     "删除 %s: %s" % (self.cur_id, "成功" if rep["ok"] else rep["error"]))
        self.cur_id = None
        self.refresh()

    def on_export(self):
        if not self.cur_id:
            QMessageBox.information(self, "提示", "先选中共享对象")
            return
        name, okd = QInputDialog.getText(self, "导出文件名", "文件名（含扩展名）:",
                                         text="out-" + self.cur_id + ".docx")
        if not okd or not name:
            return
        rep = self.svc.export(self.cur_id, name)
        self._report(self.report_box,
                     "导出: %s" % (rep["data"]["file"] if rep["ok"] else rep["error"]))

    def on_preview(self):
        if not self.cur_id:
            QMessageBox.information(self, "提示", "先选中共享对象")
            return
        rep = self.svc.preview_doc(self.cur_id)
        self._report(self.report_box,
                     rep["data"]["report"] if rep["ok"] else str(rep["error"]))

    def on_web(self):
        """进程内启动 Web 服务（同一线程模型，冻结 exe 下也能跑）。"""
        if self.httpd is not None:
            self._report(self.report_box, "服务已在运行，先停止再改监听地址。")
            return
        from web.server import create_server
        host = "127.0.0.1" if self.host_combo.currentIndex() == 0 else "0.0.0.0"
        port = self.port_spin.value()
        try:
            self.httpd = create_server(host, port, self.svc.root)
        except OSError as exc:
            self._report(self.report_box, "启动失败: %s（端口 %d 被占用？）" % (exc, port))
            return
        import threading
        self._web_thread = threading.Thread(
            target=self.httpd.serve_forever, daemon=True, name="jsonbridge-web")
        self._web_thread.start()
        self.b_stop.setEnabled(True)
        url_host = "127.0.0.1" if host == "127.0.0.1" else _lan_ip()
        self._report(self.report_box,
                     "Web 服务已启动: http://%s:%d/（监听 %s，共享 %s）"
                     % (url_host, port, host, self.svc.root))

    def on_web_stop(self):
        if self.httpd is None:
            return
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._web_thread is not None:
            self._web_thread.join(timeout=5)
        self.httpd = self._web_thread = None
        self.b_stop.setEnabled(False)
        self._report(self.report_box, "Web 服务已停止。")

    def on_open_browser(self):
        import webbrowser
        port = self.port_spin.value()
        host = "127.0.0.1" if self.host_combo.currentIndex() == 0 else _lan_ip()
        webbrowser.open("http://%s:%d/" % (host, port))


def _lan_ip() -> str:
    """探测本机局域网 IP（UDP connect 不发包，只查路由）。"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("223.5.5.5", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _read_text(path: str) -> str:
    if path.endswith(".gz"):
        import gzip
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return fh.read()
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


class MainWindow(QMainWindow):
    # key -> (工厂, 窗口标题)。工厂是类或零参 lambda，每次开窗都新建实例。
    FACTORIES: Dict[str, tuple] = {
        "image_convert": (ImageTools, "图片转换"),
        "image_resize": (lambda: ImageKit("缩放"), "缩放尺寸"),
        "image_compress": (ImageCompressTools, "图片压缩"),
        "image_compress_quality": (lambda: ImageCompressTools(
            "jpg", "固定质量 10–95，单次压缩；目标体积留 0。"), "按质量压缩"),
        "image_compress_webp": (lambda: ImageCompressTools(
            "webp", "WebP method=6 高压缩；可给目标体积或固定质量。"), "WebP 高压缩"),
        "image_compress_png": (lambda: ImageCompressTools(
            "png", "PNG 量化到 256 色 + optimize，无损减体积。"), "PNG 减色压缩"),
        "image_restore": (ImageRestoreTools, "图片还原"),
        "long_image": (LongImageTools, "长图工具"),
        "image_kit": (ImageKit, "图片百宝箱"),
        "json": (JsonWorkbench, "JSON 工作台"),
        "json_to_office": (JsonToOfficeTools, "JSON → Office"),
        "doc": (DocTools, "Office 摘要"),
        "html": (HtmlTools, "HTML 工具"),
        "md": (MdTools, "Markdown 工具"),
        "encode_kit": (EncodeKit, "编码与加密"),
        "text_kit": (TextKit, "文本工具"),
        "model": (ModelTools, "3D 查看与互转"),
        "model_convert": (ModelTools, "3D 格式互转"),
        "anim": (AnimStudio, "动画工坊"),
        "anim3d": (_wb.Anim3DStudio, "3D 视频生成"),
        "av_preview": (FilePreviewTool, "音频视频预览"),
        "filepreview": (FilePreviewTool, "通用文件预览器"),
        "external": (ExternalTool, "外接文件装配"),
        "webmode": (WebModeTool, "Web / 多模式嵌合"),
        "json_to_docx": (lambda: JsonToOfficeTools("docx", "forward"), "JSON → DOCX"),
        "json_to_xlsx": (lambda: JsonToOfficeTools("xlsx", "forward"), "JSON → XLSX"),
        "json_to_pptx": (lambda: JsonToOfficeTools("pptx", "forward"), "JSON → PPTX"),
        "docx_to_json": (lambda: JsonToOfficeTools("docx", "backward"), "DOCX → JSON"),
        "xlsx_to_json": (lambda: JsonToOfficeTools("xlsx", "backward"), "XLSX → JSON"),
        "pptx_to_json": (lambda: JsonToOfficeTools("pptx", "backward"), "PPTX → JSON"),
        "office_merge_docx": (lambda: _wb.OfficeCombiner("merge", "docx"), "DOCX 合成"),
        "office_merge_xlsx": (lambda: _wb.OfficeCombiner("merge", "xlsx"), "XLSX 合成"),
        "office_merge_pptx": (lambda: _wb.OfficeCombiner("merge", "pptx"), "PPTX 合成"),
        "office_split_docx": (lambda: _wb.OfficeCombiner("split", "docx"), "DOCX 切割"),
        "office_split_xlsx": (lambda: _wb.OfficeCombiner("split", "xlsx"), "XLSX 切割"),
        "office_split_pptx": (lambda: _wb.OfficeCombiner("split", "pptx"), "PPTX 切割"),
        "pdf_info": (lambda: _wb.PdfTool("info"), "PDF 元数据"),
        "pdf_merge": (lambda: _wb.PdfTool("merge"), "PDF 合成"),
        "pdf_split": (lambda: _wb.PdfTool("split"), "PDF 切割"),
        "pdf_render": (lambda: _wb.PdfTool("render"), "PDF → 图片"),
        "pdf_from_img": (lambda: _wb.PdfTool("fromimg"), "图片 → PDF"),
        "note_info": (lambda: _wb.NoteTool("info"), "笔记摘要"),
        "note_convert": (lambda: _wb.NoteTool("convert"), "笔记互转"),
        "preview_run": (_wb.RunPreview, "预览（运行）"),
        "editor": (_wb.EditorTool, "编辑"),
        "cli_embed": (_wb.CliEmbed, "CLI 内嵌接口"),
    }
    for _ext in ("png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff", "ico"):
        FACTORIES["image_to_%s" % _ext] = (
            (lambda e=_ext: ImageTools(e)), "→ %s" % _ext.upper())
    for _op in ("旋转/镜像", "裁切", "文字水印", "转 ICO", "转 Base64"):
        FACTORIES["kit_%s" % {"旋转/镜像": "rotate", "裁切": "crop",
                              "文字水印": "watermark", "转 ICO": "ico",
                              "转 Base64": "base64"}[_op]] = (
            (lambda o=_op: ImageKit(o)), _op)

    def __init__(self):
        super().__init__()
        from .toolbrowser import ToolBrowser
        self.setWindowTitle("砚 · 文件工作台  (三级工具树)")
        self.resize(1180, 800)
        self.setStyleSheet(PORTAL_QSS)
        self.tool_windows: list = []

        # 保留功能 widget 属性名（外部/测试直接访问与驱动）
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
        self.filepreview_tab = FilePreviewTool()
        self.imagerestore_tab = ImageRestoreTools()
        self.longimage_tab = LongImageTools()
        self.external_tab = ExternalTool()
        self.webmode_tab = WebModeTool()
        _legacy = {
            "json": self.json_tab, "doc": self.doc_tab,
            "image_convert": self.image_tab, "image_compress": self.compress_tab,
            "json_to_office": self.json2office_tab, "html": self.html_tab,
            "md": self.md_tab, "model": self.model_tab,
            "encode_kit": self.encode_kit_tab, "text_kit": self.text_kit_tab,
            "image_kit": self.image_kit_tab, "anim": self.anim_tab,
            "image_resize": self.image_kit_tab, "model_convert": self.model_tab,
            "filepreview": self.filepreview_tab, "av_preview": self.filepreview_tab,
            "image_restore": self.imagerestore_tab, "long_image": self.longimage_tab,
            "external": self.external_tab,
            "webmode": self.webmode_tab,
        }
        self.pages: Dict[str, ToolPage] = {}
        for key, (factory, title) in self.FACTORIES.items():
            content = _legacy.get(key)
            if content is None:
                content = factory()  # 新工具：共享实例
            self.pages[key] = ToolPage(title, content, self.show_home)

        # 左树 + 右工具栈的分栏布局；没有介绍页，启动即工具页。
        self.stack = QStackedWidget()
        for page in self.pages.values():
            self.stack.addWidget(page)
        self.current_page: Optional[ToolPage] = None

        self.browser = ToolBrowser(self.open_tool)
        self.home = self.browser  # 兼容旧属性名：首页即左栏树
        self.browser.setMinimumWidth(200)
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.addWidget(self.browser)
        self.splitter.addWidget(self.stack)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(1, False)
        self.splitter.setChildrenCollapsible(False)
        self.setCentralWidget(self.splitter)
        self.tree_visible = True
        self._restore_layout()

        bar = QToolBar("主工具栏")
        self.addToolBar(bar)
        act_home = QAction("JSON 工作台", self, triggered=self.show_home)
        act_home.setToolTip("回到默认工具页（JSON 工作台）")
        bar.addAction(act_home)
        self.toggle_tree_action = QAction("« 隐藏左栏", self)
        self.toggle_tree_action.setToolTip("隐藏 / 恢复左侧工具树（Ctrl+L）")
        self.toggle_tree_action.setShortcut("Ctrl+L")
        self.toggle_tree_action.triggered.connect(self.toggle_tree)
        bar.addAction(self.toggle_tree_action)
        self.low_mem_action = QAction("低内存模式", self)
        self.low_mem_action.setCheckable(True)
        from jsontool import spill as _spill
        self.low_mem_action.setChecked(_spill.low_mem_enabled())
        self.low_mem_action.setToolTip("能写盘就不留内存：牺牲速度换更低峰值（对 CLI/GUI 全部生效）")
        self.low_mem_action.toggled.connect(self._on_low_mem)
        bar.addAction(self.low_mem_action)
        about = QAction("关于", self)
        about.triggered.connect(lambda: QMessageBox.about(
            self, "关于", "砚 · 文件工作台\n左树右页：分类 → 工具组 → 具体工具（右侧显示）\n"
                          "Ctrl+L 隐藏/恢复左栏\n"
                          "基于 fileobj-bridge + ooxml-bridge + jsontool\nPySide6 · 零第三方 GUI 依赖"))
        bar.addAction(about)

    def _on_low_mem(self, on: bool) -> None:
        from jsontool import spill as _spill
        _spill.set_low_mem(on)
        self.statusBar().showMessage("低内存模式：%s" % ("开（能写盘就不留内存）" if on else "关"))

    # ---------------------------------------------------------- 布局记忆
    DEFAULT_PAGE = "json"

    def _restore_layout(self) -> None:
        """恢复上次窗口大小 / 左栏宽度 / 左栏隐藏状态。"""
        from PySide6.QtCore import QSettings
        st = QSettings("Yan", "jsonbridge")
        geo = st.value("win/geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        sizes = st.value("splitter/sizes")
        if sizes:
            try:
                self.splitter.setSizes([int(x) for x in sizes])
            except (TypeError, ValueError):
                pass
        if st.value("tree/hidden") in (True, "true", "1"):
            self.tree_visible = True  # toggle_tree 会翻转
            self.toggle_tree()

    def closeEvent(self, ev) -> None:  # noqa: N802
        from PySide6.QtCore import QSettings
        st = QSettings("Yan", "jsonbridge")
        st.setValue("win/geometry", self.saveGeometry())
        st.setValue("splitter/sizes", [int(x) for x in self.splitter.sizes()])
        st.setValue("tree/hidden", not self.tree_visible)
        super().closeEvent(ev)

    def open_tool(self, key: str):
        """点三级节点：右侧切换到该工具页面（不弹窗）。返回该页面。"""
        page = self.pages.get(key)
        if page is None:
            QMessageBox.information(self, "提示", "未知工具：%s" % key)
            return None
        self.stack.setCurrentWidget(page)
        self.current_page = page
        return page

    def toggle_tree(self) -> None:
        """隐藏 / 恢复左侧工具树。"""
        self.tree_visible = not self.tree_visible
        self.splitter.widget(0).setVisible(self.tree_visible)
        self.toggle_tree_action.setText("« 隐藏左栏" if self.tree_visible else "» 显示左栏")

    def show_page(self, key: str) -> None:
        """保留旧接口：右侧切到该工具页（测试/外部驱动用）。"""
        page = self.pages.get(key)
        if page is not None:
            self.stack.setCurrentWidget(page)
            self.current_page = page

    def show_home(self) -> None:
        page = self.pages.get(self.DEFAULT_PAGE)
        if page is not None:
            self.stack.setCurrentWidget(page)
            self.current_page = page


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
