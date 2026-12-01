# fileobj-bridge

任意文件 ⇄ JSON 对象的双向转换框架：`* -> json` 和 `json -> *`。

覆盖图像、音频、视频、文档、压缩包、3D、元胞自动机、Windows 系统文件等 **68 种扩展名**，
并给出诚实的保真分级 —— 对象声明什么级别，往返实测就是什么级别。

**一格式一文件**：`fileobj/formats/` 下每种格式一个独立 py（54 个格式模块 +
`_common.py` 通用工具 + `misc.py` 二进制透传基类），不再把一族格式混在一个文件里。
`__init__.py` 按显式顺序注册，语义 handler 优先、透传最后。

```
文件 ──probe(魔数+扩展名)──> handler.parse ──> JSON 对象
JSON 对象 ──handler.build──> 文件
```

## 保真分级（不吹全能）

| 级别 | 声明 | 实测含义 | 例子 |
|---|---|---|---|
| **字节级** | `lossless: true` | 重建文件与原文件 sha256 相同 | txt/md/tex/json/url/reg/xml/svg/html/rtf/mhtml、wav、mp3、midi、obj、stl、glb、rle、png(含native)、pdf、mp4、mc 及全部透传格式 |
| **内容级** | `lossless: "content"` | 逐条目/逐 part 数据一致，容器头不保证 | zip、tar、gz/tgz、docx/xlsx/pptx |
| **有损** | `lossless: false` | 明确告诉你有损 | （仅当删除 native 后从像素重编码 JPEG 等场景） |

两条通用模式贯穿全库：

1. **原字节为真相**（`native`）+ **对象视图**：docx/xlsx/pptx、图片、glb、xml 都是这样。
   往返用 native 保证无损；想走"对象重建"，把 `native` 删掉或置 null 即可。
2. **对象即真相**：txt/wav/mp3/reg/url/rle/stl/zip 这类，build 直接从对象重建。

## 三类对象化的深度

- **结构级**：`zip` 条目递归对象化 —— zip 里套个 docx，JSON 里就是完整的 OOXML
  对象树（`ctx.depth` 控制层数，默认 3）。`gz/tgz` 解压后同样递归。
- **采样/像素级**：`wav`（声道+采样率+位深+PCM 数组，标准库 wave）、
  `png/jpg/gif/bmp/webp/tiff`（Pillow 解码为像素数组）。
- **元数据+透传**：mp4 拆顶层 box、midi 拆 MThd/MTrk、pdf 提取版本/页数、
  mp3 拆 ID3v1/v1.1 标签，其余 7z/rar/psd/msi/mkv 等 base64 原文透传。

## jsontool —— 链式门面与图形界面

`jsontool` 是在 fileobj 之上的按格式族分命名空间的门面库，方法全部可链：

```python
import jsontool

# 文件 -> JSON 对象（按命名空间限定，扩展名不匹配直接报错）
obj = jsontool.word.json("a.docx")
obj = jsontool.image.json("a.png")

# JSON -> 文件（反转换；word/excel 还接受裸语义 JSON，从零生成）
jsontool.word.tran({"kind": "word", "blocks": [...]}, "b.docx")
jsontool.excel.tran({"kind": "sheet", "sheets": [...]}, "b.xlsx")

# 链式：打开 -> 编辑 -> 反转换 -> 验证
jsontool.word.open("a.docx") \
    .edit(lambda o: o["content"].update(native=None)) \
    .edit(lambda o: o["content"]["package"]["parts"].append(new_part)) \
    .tran("b.docx") \
    .verify()                       # 报告 verdict，不吹保真

# 点分路径设值、按扩展名自动选命名空间
jsontool.audio.open("a.mp3").set("content.id3v1.title", value="新歌名").tran("b.mp3")
jsontool.open_flow("任意文件").roundtrip()
```

命名空间：`word / excel / ppt / image / audio / video / archive / text / doc / mesh / cellular`。
规则只有三条：

1. `kind` 与命名空间不匹配、扩展名不属于该命名空间 → 直接抛错，不静默。
2. pptx 既接受完整包 JSON（native/package），也接受裸语义 JSON —— 后者由
   `ooxml_bridge.pptx_rich` 用内置最小骨架生成，支持文本/形状/图片/公式/表格。
3. Office 对象的 `content.native` 是无损真相；**编辑 package 后要删 native**，
   build 才会走对象重建（逐 part 字节级）。

### 副文件（sidecar）媒体协议 —— jsontool.sidefile

JSON 里的媒体可以用五种方式表达，转换时自动解析（本地相对路径按 JSON
所在目录、URL 下载带缓存与 100MB 上限、`--no-net` 可禁网）：

```jsonc
{"$media": "img.png",  "kind": "binary"}    // 同目录副文件
{"$media": "note.txt", "kind": "text"}      // UTF-8 文本副文件
{"$media": "D:/a.png", "kind": "local"}     // 本地路径（复制嵌入）
{"$media": "https://…", "kind": "url"}      // 网络路径（下载）
{"$media": "iVBORw0…",  "kind": "base64"}   // 内联 base64
```

字符串简写自动识别：`data:image/png;base64,…` → base64、`https://…` → url、
`C:/a.png` → local、长纯 base64 → base64。生成 docx/pptx 的 picture 块与
HTML→docx 的 `<img src>` 都吃这一套。

反向导出：`jsontool to-json a.docx -o a.json --media` 会把内联 base64/dataURI
挖成 `a.media/blob-N.<ext>` 副文件，JSON 主体瘦身；`tran a.json -o b.docx`
再把引用解析回来（`fileobj.blob.unblob` 同样认 `$media`）。

### Office → JSON 也走副文件（ooxml-bridge to-json --media）

`ooxml-bridge to-json --full` 默认把每个二进制 part 内联 base64；加 `--media`
后二进制 part 落到 `<json目录>/media/<part路径>`（如
`media/word/media/image1.png`），JSON 里以 `$media` 引用，`from-json` 按
JSON 所在目录解析回字节——逐 part 仍字节级还原。`--gzip` 产出 `.json.gz`，
`from-json` 直接吃 gz；`--no-net` 禁止下载 url 类副文件。GUI「json转office」
页新增反向区：选 Office 文件 → 导出 JSON（完整包 / 副文件 / gzip 可选）。

```bash
python -m ooxml_bridge to-json a.docx -o a.slim.json --full --media
python -m ooxml_bridge to-json a.docx -o a.json.gz --full --gzip
python -m ooxml_bridge from-json a.slim.json -o b.docx   # 副文件相对 JSON 目录
```

### 低内存转换 —— `--low-mem` / `--gzip`

写盘换内存（略慢）：`spill.py` 把中间 JSON 流式落盘（可 gzip 压缩）→ 释放 →
再读回 → 继续转换，阶段边界显式 gc；`roundtrip --low-mem` 是完整的
“写 json 再读 json”分阶段往返。`to-json --gzip` 直接产出 `.json.gz`
（实测 956KB JSON 压到 71KB）。两种模式都会报告 tracemalloc 峰值内存
（只统计 Python 层分配，开启本身有开销）。

```bash
python -m jsontool to-json big.docx -o big.json --low-mem --gzip
python -m jsontool tran big.json.gz -o big.docx --low-mem   # .gz 输入自动解压
python -m jsontool roundtrip big.docx --low-mem             # 分阶段往返 + 峰值报告
```

### 3D 深耕（格式分层 + 查看器）

工程级 3D 编辑器的保存格式分三层，本工程的立场是**只深耕网格交换层**：

- **原生专有**（.blend / .max / .ma / .c4d / .sldprt / .CATPart / .skp / .3dm）：
  复合私有结构，纯 Python 无法忠实解析，不假装支持；
- **中立 CAD**（STEP AP203/214/242、IGES、Parasolid X_T）：B-Rep 实体，需要
  OCC 内核做几何重建，超出三角网格工具的范围；CAD 走 STEP 交换是行业惯例；
- **网格交换**（本工程全部覆盖）：obj、stl、ply（ascii/binary、顶点色）、
  off/coff、3mf（zip+XML，3MF 联盟明确以颜色/单位/多对象取代 STL）、
  gltf/glb（Khronos 标准，Y-up 米制）、fbx/3d（透传）。

网格互转矩阵：7 种格式任意互转（`qtgui.tools.model_convert`），顶点色在
PLY ↔ OFF(COFF) ↔ GLB(COLOR_0) 间贯通；GLB 读取遍历场景图（节点 TRS/矩阵
变换 + 组件合并），不再只取第一个 primitive。fileobj 层 ply/off/3mf 各有
结构化 JSON 视图且 roundtrip 达标（ply/off 字节级，3mf content 级）。

查看器（`qtgui/viewer3d.py`）交互对齐 Blender/3ds Max 惯例：

| 操作 | 方式 |
|---|---|
| 轨道旋转 | 左键拖拽（turntable，俯仰限 ±89°） |
| 平移 | 右键/中键拖拽，或 Shift+左键 |
| 缩放 | 滚轮、+/-（限 0.15x–12x） |
| 前/右/顶/等轴视图 | 1 / 3 / 7 / 0 或 5（Blender 数字键惯例） |
| 适配视图 | F 或 Home |
| 线框切换 | W 或按钮 |
| 转台自动旋转 | 空格或按钮（~30fps） |

渲染：双光源明暗、背面剔除、深度排序、顶点色着色、地面网格 + XYZ 坐标轴、
HUD 状态条。视图状态是普通属性，全部无头可测。

### 动画工坊（anim —— 百科/课堂式动画）

图片/音频/视频的"复杂描述"统一在一层语义 JSON 里（`jsontool/anim.py`）：
SVG 式矢量图元（circle/rect/polygon/path/text/image）+ Scratch 式时间轴动作
（goto/move/rotate/scale/fade/show/hide/highlight/shake/bg/sound）+
旁白与音效轨。一份场景 JSON，两种成品：

```bash
python -m jsontool anim-sample math -o scene.json   # 示例：1+2 加法课堂（含旁白文案）
python -m jsontool anim scene.json -o demo.html     # 自包含 HTML：SVG 舞台 + JS 时间轴
                                                    #   + TTS 朗读（双击即放，含声音）
python -m jsontool anim scene.json --gif preview.gif --scale 0.5
python -m jsontool anim scene.json --mp4 demo.mp4 --fps 24   # H.264 MP4（含 AAC 旁白音轨）
python -m jsontool tts "你好" -o hello.wav           # 纯朗读存 WAV
```

- **声音**：pyttsx3 走 Windows SAPI5（微软 Huihui 中文音色，离线零网络），
  旁白时长按 WAV 实测回填时间轴；pyttsx3 缺失时退化合成提示音，动画不断声。
- **HTML**：单文件，旁白/图片资产内嵌 dataURI，带播放/暂停/拖进度条，
  say 动作出气泡+朗读，highlight 红框脉冲，shake 抖动。
- **GIF**：PIL 逐帧渲染同一时间轴（eval_at 状态机两端共用），中文用系统雅黑，
  无声预览。
- **GUI**：首页「查看与其他」组 →「🎬 动画工坊」：选场景/生成示例/查信息/
  导出 HTML/渲染 GIF（QMovie 内嵌预览）。
- 旁白 WAV 缓存在输出目录 `narration/`（文案哈希命名），同文案不重生成。

### GUI 百宝箱（仿 67tool / metool / kutool 工具站）

首页「小工具（百宝箱）」组，三张卡片（`qtgui/tools.py` 提供能力，
`qtgui/app.py` 提供页面）：

- **编码与加密**：Base64/URL 编解码、MD5/SHA1/SHA256/SHA512、Unicode 转义、
  2/8/10/16 进制互转、Unix 时间戳互转、UUID/密码生成、JSON 格式化/压缩；
- **文本工具**：去重/排序/数字排序/删空行、提取 URL/邮箱/数字、字数统计、
  大小写五种、查找替换（含正则）、文本反转；
- **图片百宝箱**：缩放（等比）、旋转/镜像、裁切、文字水印（九宫位/透明度）、
  转多尺寸 ICO、图片 ↔ Base64。


### OOXML 富能力（ooxml-bridge）

参考微软官方 OOXML 文档（DrawingML `p:pic`、OMML、MS-ODRAWXML 的 `a14:m`）
扩展了语义 JSON 的生成能力：

- **PPT（重点）**：`{"kind":"slide","slides":[...]}` 从零生成 pptx，shape 支持
  `textbox / shape / picture / math / table`。图片走 `p:pic`（media part + rel +
  `a:blip r:embed` + `a:xfrm`）；公式按规范包在 `mc:AlternateContent` 里，
  `mc:Choice Requires="a14"` 含 `a14:m` + OMML，`mc:Fallback` 放纯文本，
  老客户端也能显示；表格是 `p:graphicFrame + a:tbl`。python-pptx 可正常读回。
- **Word**：语义块新增 `picture / math`；`w:drawing` 严格包在 `w:r` 内
  （符合 schema，python-docx 的 `inline_shapes` 能识别）；公式是 `w:p` 内的 OMML。
- **Excel**：语义 JSON 生成 xlsx（openpyxl 交叉验证过）。

### 图形界面（view / edit / transform）

```bash
python -m jsontool gui
```

Tkinter 零依赖。左树右编辑器：

- **view**：打开任意 fileobj 认识的格式，树形展示对象路径，右侧 pretty JSON；
- **edit**：右侧改 JSON →「应用编辑」校验并刷新树（JSON 不合法会拦下）；
- **transform**：「tran 构建」把当前对象反转换成原格式文件；「往返验证」对源文件
  跑 load→build→比对，verdict 写进底部报告区。

CLI 同样可用：`python -m jsontool groups|to-json|tran|roundtrip|gui|qt`，
`tran -g word` 可强制命名空间（例如从裸语义 JSON 生成 docx）。

### PySide6 多标签工作台（qtgui）

```bash
python -m jsontool qt      # 或 python -m qtgui
```

五个标签页，QtWebEngine 真预览，零新增第三方依赖（复用已装的 python-docx /
openpyxl / python-pptx / Pillow / markdown）：

| 标签 | 能力 |
|---|---|
| **JSON 工作台** | 图形化 ⇄ JSON ⇄ 文件 三态：对象树 + JSON 编辑器 + 节点图（双击叶子改值）+ 应用编辑 + 构建 + 往返验证 + **压缩**(gzip 落盘)/**还原**(unspill)/**转换为任意注册格式**/**预览**(图像/文本内置，或一键调系统已知软件运行) |
| **文档工具** | docx/xlsx/pptx 摘要：段落/标题/表格/图片数、sheet 维度、幻灯片清单 |
| **图片工具** | Pillow 格式转换（png/jpg/webp/bmp/gif/tiff）+ 等比缩放 + 预览 |
| **3D 查看** | 7 格式互转（obj/stl/ply/off/3mf/glb/gltf，顶点色贯通）+ 软渲染查看（轨道/平移/预设视角/转台/线框/网格地面，无 OpenGL 依赖） |
| **动画工坊** | 场景 JSON -> 课堂式动画：自包含 HTML（SVG+JS 时间轴+SAPI5 朗读）/ GIF 预览，内置示例 |
| **HTML 转换** | WebEngine 预览 + HTML→docx（标题/段落/列表/表格/图片）+ WebEngine 打印 PDF / 抓图 PNG |

`qtgui/tools.py` 是纯能力层（无 Qt 依赖，可无头单测），`app.py` 只是薄交互层；
`viewer3d.py` 是独立的软渲染控件。HTML→PDF/PNG 走 QtWebEngine 自带能力，
不依赖 reportlab/weasyprint/fitz。

## 用法

```bash
fileobj to-json a.docx -o a.json            # 文件 -> 对象（完整含 native）
fileobj to-json a.png -o a.json --no-native # 纯像素对象（~700B/8x5 图）
fileobj from-json a.json -o b.docx          # 对象 -> 文件
fileobj tree a.zip                          # 对象树摘要（嵌套可视化）
fileobj roundtrip a.mp3                     # 往返自证
fileobj probe a.bin                         # 魔数识别
fileobj formats                             # 57 个处理器清单
```

```python
from fileobj import load, build, roundtrip

obj = load("a.xlsx")                     # -> dict
obj["content"]["package"]                # ooxml-bridge 的完整包 JSON，可逐 part 编辑
build(obj, "b.xlsx")                     # 对象 -> 文件

report = roundtrip("a.mp3")              # {"verdict": "byte-identical", ...}
```

## 编辑示例

**JSON 工作台三态（图形化 ⇄ JSON ⇄ 文件）** —— GUI 里是按钮，库里各能力独立可调：

```python
import jsontool
from jsontool.spill import spill, unspill

obj = jsontool.open_flow("note.txt").json()          # 文件 -> JSON
spill(obj, "note.json.gz")                           # 压缩落盘（gzip）
same = unspill("note.json.gz")                       # 还原

jsontool._find("md").tran(obj, "note.md")            # 转换为任意注册格式
jsontool.open_flow("note.md").verify()               # 产物往返自证

from qtgui.graphview import layout_graph, apply_edit  # 图形化纯函数（无 Qt 依赖）
graph = layout_graph(obj)                             # 节点/边/坐标
apply_edit(obj, "$.content.lines", 42)                # 图上双击改值 -> 回写对象
```

```python
obj = load("bundle.zip")
entry = next(e for e in obj["content"]["entries"] if e["name"] == "readme.txt")
entry["object"]["content"]["text"] = "新内容"     # 文本条目已是 text 对象
build(obj, "bundle-new.zip")
```

```python
obj = load("settings.reg")               # UTF-16LE 注册表脚本
item = obj["content"]["sections"][0]["values"][1]
item["value"] = 100                       # dword
build(obj, "new.reg")                    # 重建为 UTF-16LE + BOM + CRLF
```

```python
obj = load("tone.wav")                   # 采样级
obj["content"]["sample_rate"] *= 2       # 变速（数据不变）
build(obj, "fast.wav")
```

## 支持清单（57 个处理器 / 68 种扩展名）

| 家族 | 格式 | 深度 |
|---|---|---|
| 文本 | txt md tex(json 亦含 gltf) url(快捷方式) | 文本/结构 |
| 标记 | xml svg(带元素树) html/htm rtf mhtml/mht(部件清单) | 原文+视图 |
| 系统文件 | reg(注册表) lnk | 键值结构/透传 |
| 归档 | zip sb3(Scratch 工程) tar gz tgz | 条目递归对象化 |
| Office | docx xlsx pptx | native + 完整包对象 |
| 图像 | png jpeg gif bmp webp tiff ico/cur(ICONDIR+帧, 偏移重算) | native + 像素数组 |
| 音频 | wav(采样级) mp3(ID3v1/v1.1) midi(MThd/MTrk) flac aac ogg/oga/opus/ogv(页级+CRC重算) | 采样/标签/透传 |
| 视频 | mp4 mov(顶层 box) webm mkv avi flv | box 结构/透传 |
| 文档 | pdf(版本/页数/字体) msi ldb dpx | 元数据/透传 |
| 3D | obj(行) stl(三角数组) ply(头+原字节体) off(行) 3mf(zip 条目+模型摘要) gltf(json) glb(JSON+BIN chunk) fbx 3d | 结构/透传 |
| 元胞自动机 | rle(规则+图案+cells) mc | 结构/文本 |
| 其它 | psd mp(透传) | 透传 |

## 依赖

- 必需：`lxml`（xml/svg 树视图）
- 可选：`Pillow`（图片像素级；缺失时图片自动降级为透传）
- 可选：兄弟工程 `ooxml-bridge`（docx/xlsx/pptx；缺失时降级透传并注明）

## 测试

```bash
python tests/test_fileobj.py        # 31 项（fileobj 单格式，含 ogg CRC / ico 双帧）
python tests/test_jsontool.py       # 33 项（链式门面 + 语义 PPT/Word）
python tests/test_qtgui_tools.py    # 40 项（能力层：Office/图片/3D/HTML，无需 Qt）
python tests/test_qtgui_app.py      # 23 项（PySide6 无头 GUI，含图形化/压缩/还原/转换/预览）
cd ../ooxml-bridge && python tests/test_bridge.py   # 33 项（OPC/语义/富能力）
```

合计 **183 项全绿**（另有动画工坊 23 项）。55 个手工构造的样本（含 UTF-16 BOM 的
reg、ID3v1.1、嵌套 docx 的 zip、多 chunk glb、二进制 STL、真 CRC 的双页 ogg、
双帧 ico、Scratch 工程 sb3…），每个格式都过 roundtrip 实测；
编辑用例一律"改对象 -> build -> 重新解析或第三方库读回"。GUI 测试自动设
`QT_QPA_PLATFORM=offscreen`，不弹窗；WebEngine 用 `QTWEBENGINE_DISABLE_SANDBOX=1`。

## 已知边界（诚实清单）

- **ID3v1 无编码声明**：中文歌名按简中环境惯例以 GBK 字节写回（测试有验证）。
- **zip/tar 重建**：条目数据逐字节一致，压缩参数与时间戳不保证 —— 所以标内容级。
- **JPEG 从像素重编码**必然有损（DCT 再量化），对象里已声明；保留 native 则无损。
- **PSD/Mind+/7z 等私有容器**不做内部结构对象化，原字节透传。
- **加密文档、DRM 内容**不支持。
