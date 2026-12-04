"""三级工具浏览器：一级分类 → 二级工具组 → 三级具体工具。

纯数据 :data:`TOOL_TREE` 与 :func:`flatten_tools` 不依赖 Qt，可无头单测。
点三级节点由MainWindow开窗显示具体工具界面（每个窗口独立实例）。
"""
from __future__ import annotations

from typing import Callable, Dict, List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

__all__ = ["TOOL_TREE", "flatten_tools", "tool_by_key", "ToolBrowser", "ToolWindow"]

#: (分类, 强调色, [(工具组, [(key, 三级名, 说明), ...]), ...])
TOOL_TREE: List[Tuple[str, str, List[Tuple[str, List[Tuple[str, str, str]]]]]] = [
    ("图片工具", "#2b6cb0", [
        ("图片转换", [
            ("image_convert", "jpg ↔ png / 格式互转", "任意图像格式互转，可限制最大尺寸"),
            ("image_resize", "缩放尺寸", "按宽/高/百分比缩放，保比例"),
        ]),
        ("图片压缩", [
            ("image_compress", "按目标体积压缩", "给定 KB 上限，二分质量直到达标"),
        ]),
        ("图片还原", [
            ("image_restore", "Base64 / 外接文件 → 图片", "把 JSON 里的 data URI 或外接节点还原成真图片"),
        ]),
        ("长图片工具", [
            ("long_image", "长图切分 / 拼接", "竖切成多段，或把多张图竖向拼回"),
        ]),
        ("图片百宝箱", [
            ("image_kit", "旋转 / 裁切 / 水印 / ICO", "常用图像小操作集合"),
        ]),
    ]),
    ("文档工具", "#2f855a", [
        ("json和office", [
            ("json", "JSON 工作台", "图形化 ⇄ JSON ⇄ 文件，三态互编"),
            ("json_to_office", "JSON → docx/xlsx/pptx", "语义 JSON 生成 Office 文档"),
            ("doc", "Office → JSON / 摘要", "解 OPC 包，看文档结构与内容"),
        ]),
        ("html工具", [
            ("html", "HTML 预览 / 转换", "预览、转 docx / PDF / PNG"),
        ]),
        ("md工具", [
            ("md", "Markdown 工具", "Markdown ↔ docx / PDF / PNG"),
        ]),
        ("文本与编码", [
            ("encode_kit", "编码与加密", "Base64 / URL / 哈希 / 进制 / 时间戳 / UUID / 密码"),
            ("text_kit", "文本工具", "去重 / 排序 / 提取 / 统计 / 大小写 / 替换"),
        ]),
    ]),
    ("3D工具", "#805ad5", [
        ("3D查看", [
            ("model", "模型查看器", "轨道视角 / 平移 / 缩放 / 线框 / 顶点色"),
        ]),
        ("3D转换", [
            ("model_convert", "7 格式互转", "obj / stl / ply / off / 3mf / glb / gltf"),
        ]),
    ]),
    ("视频音频工具", "#c05621", [
        ("动画工坊", [
            ("anim", "场景 JSON → 动画", "TTS 旁白 / HTML / GIF / MP4"),
        ]),
        ("音频视频预览", [
            ("av_preview", "波形 / 首帧 / 元数据", "解析 WAV 采样画波形，视频抽首帧"),
        ]),
    ]),
    ("其他工具", "#6b46c1", [
        ("文件预览器", [
            ("filepreview", "通用预览 + 部分编辑", "图像/文本/音频/视频/3D/归档/二进制 hex，文本可编辑回写"),
        ]),
        ("外接文件", [
            ("external", "外接节点装配", "path/type/data 节点 → 目录或 zip"),
        ]),
        ("多模式嵌合", [
            ("webmode", "Web 工作台 / 共享区", "CLI/GUI/Web 共用服务与工作区，浏览器可访问"),
        ]),
    ]),
]


def flatten_tools() -> List[Dict[str, str]]:
    """摊平成三级工具清单（纯数据，便于测试与 CLI 枚举）。"""
    return [
        {"category": cat, "group": group, "key": key, "label": label, "desc": desc}
        for cat, _accent, groups in TOOL_TREE
        for group, tools in groups
        for key, label, desc in tools
    ]


def tool_by_key(key: str) -> Dict[str, str]:
    for item in flatten_tools():
        if item["key"] == key:
            return item
    raise KeyError("未知工具 key：%s" % key)


class ToolBrowser(QWidget):
    """首页：左侧三级树，右侧选中工具的说明与打开按钮。"""

    def __init__(self, on_open: Callable[[str], None]):
        super().__init__()
        self.setObjectName("toolBrowser")
        self.on_open = on_open
        self.info: Dict[str, Dict[str, str]] = {}

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["工具（分类 → 工具组 → 具体工具）"])
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tree.itemClicked.connect(self._on_click)
        self.tree.itemDoubleClicked.connect(self._on_double)

        for cat, accent, groups in TOOL_TREE:
            top = QTreeWidgetItem([cat])
            top.setForeground(0, QColor(accent))
            top.setExpanded(True)
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            for group, tools in groups:
                gi = QTreeWidgetItem([group])
                gi.setExpanded(True)
                gi.setData(0, Qt.UserRole, {"kind": "group"})
                for key, label, desc in tools:
                    leaf = QTreeWidgetItem([label])
                    leaf.setData(0, Qt.UserRole, {"kind": "tool", "key": key})
                    leaf.setToolTip(0, desc)
                    gi.addChild(leaf)
                    self.info[key] = {"category": cat, "group": group,
                                      "label": label, "desc": desc}
                top.addChild(gi)
            self.tree.addTopLevelItem(top)
        self.tree.resizeColumnToContents(0)

        self.title = QLabel("选一个三级工具")
        self.title.setStyleSheet("font-size:18px;font-weight:bold;")
        self.path = QLabel("")
        self.desc = QLabel("点左侧最末级节点即可在新窗口打开对应工具界面。")
        self.desc.setWordWrap(True)
        self.open_btn = QPushButton("在新窗口打开")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self._open_selected)
        self._selected: str = None

        right = QFrame()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(20, 20, 20, 20)
        rv.setSpacing(10)
        rv.addWidget(self.title)
        rv.addWidget(self.path)
        rv.addWidget(self.desc)
        rv.addStretch(1)
        rv.addWidget(self.open_btn)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)
        lay.addWidget(self.tree, 2)
        lay.addWidget(right, 1)

    def _select(self, item: QTreeWidgetItem) -> None:
        data = item.data(0, Qt.UserRole)
        if not isinstance(data, dict) or data.get("kind") != "tool":
            return
        key = data["key"]
        self._selected = key
        meta = self.info[key]
        self.title.setText(meta["label"])
        self.path.setText("%s / %s" % (meta["category"], meta["group"]))
        self.desc.setText(meta["desc"])
        self.open_btn.setEnabled(True)

    def _on_click(self, item: QTreeWidgetItem, _col: int) -> None:
        self._select(item)

    def _on_double(self, item: QTreeWidgetItem, _col: int) -> None:
        self._select(item)
        self._open_selected()

    def _open_selected(self) -> None:
        if self._selected:
            self.on_open(self._selected)

    def open_key(self, key: str) -> None:
        """供测试/外部直接触发某个工具。"""
        self._selected = key
        self._open_selected()


class ToolWindow(QMainWindow):
    """独立工具窗口：承载一个具体工具实例，关闭即释放。"""

    def __init__(self, title: str, content: QWidget, parent=None):
        super().__init__(parent)
        self.setWindowTitle("砚 · " + title)
        self.resize(1120, 780)
        self.setCentralWidget(content)
        bar = QToolBar("工具", self)
        self.addToolBar(bar)
        bar.addAction("关闭窗口", self.close)
