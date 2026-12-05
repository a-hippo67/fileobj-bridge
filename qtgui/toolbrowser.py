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
_IMG_EXTS = ["png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff", "ico"]

# 图片转换：支持的每种图片格式都独立成三级节点（出口格式预选）
_IMAGE_CONVERT = [
    ("image_convert", "任意格式互转", "全格式互转，可选最大宽/高缩放")
] + [
    ("image_to_%s" % e, "→ %s" % e.upper(), "转成 %s（输出格式已预选）" % e)
    for e in _IMG_EXTS
]

# 图片压缩：不同压缩策略各自独立
_IMAGE_COMPRESS = [
    ("image_compress", "按目标体积压缩", "指定 KB 上限，JPEG/WebP 二分降质、PNG 减色"),
    ("image_compress_quality", "按质量压缩", "固定质量 10–95，快速单遍压缩"),
    ("image_compress_webp", "WebP 高压缩", "WebP method=6，透明通道保留"),
    ("image_compress_png", "PNG 减色压缩", "量化到 256 色 + optimize，无损体积小"),
]

# 图片百宝箱：每个操作独立成三级节点
_IMAGE_KIT = [
    ("image_resize", "缩放尺寸", "按宽/高缩放，保比例"),
    ("kit_rotate", "旋转 / 镜像", "任意角度旋转与镜像"),
    ("kit_crop", "裁切", "指定 left/top/right/bottom 裁切"),
    ("kit_watermark", "文字水印", "水印文字 + 9 宫格位置 + 透明度"),
    ("kit_ico", "转 ICO", "多尺寸图标生成"),
    ("kit_base64", "转 Base64", "图片 → data URI"),
]

# Office 转换：三种 Office 独立成节点（正/反向各自独立）
_JSON_OFFICE = [
    ("json", "JSON 工作台", "图形化 ⇄ JSON ⇄ 文件，三态互编"),
    ("json_to_docx", "JSON → DOCX", "语义 JSON 生成 Word 文档"),
    ("json_to_xlsx", "JSON → XLSX", "语义 JSON 生成 Excel 工作簿"),
    ("json_to_pptx", "JSON → PPTX", "语义 JSON 生成 PowerPoint"),
    ("docx_to_json", "DOCX → JSON", "解 Word 的 OPC 包，导出语义/完整 JSON"),
    ("xlsx_to_json", "XLSX → JSON", "解 Excel 的 OPC 包，导出语义/完整 JSON"),
    ("pptx_to_json", "PPTX → JSON", "解 PowerPoint 的 OPC 包，导出语义/完整 JSON"),
]

# Office 合成 / 切割：三种各自独立
_OFFICE_COMBINE = [
    ("office_merge_docx", "DOCX 合成", "多份 Word 串接 blocks / 包级合并"),
    ("office_merge_xlsx", "XLSX 合成", "多份 Excel 合并 sheets（重名自动改名）"),
    ("office_merge_pptx", "PPTX 合成", "多份 PowerPoint 串接 slides"),
    ("office_split_docx", "DOCX 切割", "按 block 数切成多份 Word"),
    ("office_split_xlsx", "XLSX 切割", "每个 sheet 拆成独立 xlsx"),
    ("office_split_pptx", "PPTX 切割", "每页 slide 拆成独立 pptx"),
]

_PDF_TOOLS = [
    ("pdf_info", "PDF 元数据 / 结构", "版本 / 页数 / 每页尺寸 / 加密 / 书签 / 元数据"),
    ("pdf_merge", "PDF 合成", "多份 PDF 按顺序合并"),
    ("pdf_split", "PDF 切割", "按每页 / 页码范围 / 每 N 页切成多份"),
    ("pdf_render", "PDF → 图片", "指定 DPI 与格式，逐页渲染 PNG/JPG/PPM"),
    ("pdf_from_img", "图片 → PDF", "多张图片按 A4 或原尺寸合成 PDF"),
]

_NOTES = [
    ("note_info", "笔记探测 / 摘要", "识别 hinote/goodnotes/one/json，看页/元素/资源/图层"),
    ("note_convert", "笔记格式互转", "华为笔记 / GoodNotes / OneNote / JSON 互转，特性协商"),
]

_EXTENSIONS = [
    ("preview_run", "预览（运行）", "HTML 内置浏览器渲染，其他文件分析并显示"),
    ("editor", "编辑", "文本 / JSON 编辑，保存保留原编码"),
    ("cli_embed", "CLI 内嵌接口", "在 GUI 里直接跑 jsontool 子命令，捕获输出"),
    ("webmode", "Web 服务控制台", "进程内启动/停止 Web 工作台，可选仅本机或局域网监听"),
    ("filepreview", "通用文件预览器", "图像/文本/音频/视频/3D/归档/二进制 hex 深度分析"),
    ("external", "外接节点装配", "path/type/data 节点 → 目录或 zip"),
]

TOOL_TREE: List[Tuple[str, str, List[Tuple[str, List[Tuple[str, str, str]]]]]] = [
    ("图片工具", "#2b6cb0", [
        ("图片转换", _IMAGE_CONVERT),
        ("图片压缩", _IMAGE_COMPRESS),
        ("图片还原", [
            ("image_restore", "Base64 / 外接文件 → 图片", "把 JSON 里的 data URI 或外接节点还原成真图片"),
        ]),
        ("长图片工具", [
            ("long_image", "长图切分 / 拼接", "竖切成多段，或把多张图竖向拼回"),
        ]),
        ("图片百宝箱", _IMAGE_KIT),
    ]),
    ("文档工具", "#2f855a", [
        ("JSON 与 Office 转换", _JSON_OFFICE),
        ("Office 合成与切割", _OFFICE_COMBINE),
        ("PDF 工具", _PDF_TOOLS),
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
        ("动画工坊（2D）", [
            ("anim", "2D 场景 JSON → 动画", "精灵 / TTS 旁白 / HTML / GIF / MP4"),
        ]),
        ("3D 视频生成", [
            ("anim3d", "3D 场景 → 视频", "物体形状/移动 + 相机视角/位移动 → MP4/GIF/HTML"),
        ]),
        ("音频视频预览", [
            ("av_preview", "波形 / 首帧 / 元数据", "解析 WAV 采样画波形，视频抽首帧"),
        ]),
    ]),
    ("笔记", "#dd6b20", [("笔记转换", _NOTES)]),
    ("扩展工具", "#6b46c1", [("运行与编辑", _EXTENSIONS)]),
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
