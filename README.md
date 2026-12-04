# fileobj-bridge / hippo-jsonbridge

**任意文件 ⇄ JSON 对象**的双向转换框架。给它一个文件，它给你 JSON；给它 JSON，它给你真文件。覆盖 68 种扩展名（图像 / 音视频 / Office / 其他文档 / 3D / 压缩包 / 系统文件 / 元胞自动机），并诚实声明保真级别——不吹"全能无损"。

配套 `jsontool` 提供命令行、链式 API 和 PySide6 图形工作台；`docs/` 是给 AI 看的 JSON 写法手册。

---

## 1. 安装与运行

需要 Python ≥ 3.9。项目本身不需要编译，**安装即"编译"**：

```bash
# 最小安装（只用 CLI）
pip install -e .

# 完整安装（GUI + 图像/音频/视频预览与动画）
pip install -e '.[gui,image]'
pip install pyttsx3 imageio-ffmpeg     # 朗读旁白 / MP4 导出（可选）
```

没有 MySQL、没有 XAMPP、没有外部服务。全部本地运行。

验证安装：

```bash
python -m fileobj formats       # 列出 68 种扩展名
python -m jsontool groups       # 列出 11 个命名空间
python -m jsontool --version
```

---

## 2. CLI 怎么用

### 2.1 底层：`fileobj`（文件 ⇄ JSON）

```bash
python -m fileobj to-json photo.png -o photo.json      # 文件 -> JSON 对象
python -m fileobj from-json photo.json -o copy.png     # JSON -> 文件
python -m fileobj probe mystery.bin                    # 魔数识别格式
python -m fileobj tree a.docx --depth 3                # 打印对象树摘要
python -m fileobj roundtrip a.wav                      # 往返自证（报 verdict）
python -m fileobj formats                              # 支持清单
```

### 2.2 常用：`jsontool`（命名空间 + 链式 + 内建工具）

```bash
python -m jsontool to-json a.docx -o a.json            # 导出（--media 挖副文件，--gzip 压缩）
python -m jsontool tran a.json -o b.docx               # JSON -> 文件（-g word 可强制命名空间）
python -m jsontool roundtrip a.png                     # 看 verdict / byte_identical
python -m jsontool external scene.json -o bundle.zip   # 外接节点 -> 目录 / zip

python -m jsontool anim-sample math -o scene.json      # 导出示例动画场景
python -m jsontool anim scene.json -o demo.html --mp4 demo.mp4 --fps 24
python -m jsontool tts "你好，这是旁白" -o voice.wav

python -m jsontool groups                              # word/excel/ppt/image/audio/video/...
```

Python API 可以链式调用：

```python
import jsontool
obj = jsontool.word.open("a.docx").edit(
    lambda o: o["content"]["blocks"].append(
        {"type": "paragraph", "text": "新增一段"})).tran("b.docx").done()
```

### 2.3 低内存模式（能写盘就不留内存）

牺牲速度换更低峰值。多一次磁盘 IO + 压缩 + `gc.collect()`，但中间对象不常驻：

```bash
python -m jsontool -M tran a.json -o b.docx            # 全局开关（所有子命令）
python -m jsontool -M roundtrip a.docx                 # 报告峰值 peak_mb
python -m jsontool tran a.json -o b.docx --low-mem     # 单命令开关
```

代码里：`jsontool.spill.set_low_mem(True)`，或 `with spill.low_mem_context(True):`。
底层是 `spill(obj)` 写 gzip → `del` + gc → `unspill()` 读回 → build；比对走**流式** hash，不整块读文件。

### 2.4 WEB 与多模式嵌合（已实现）

零依赖本地 Web 工作台（Python 标准库 `http.server`，不用装任何额外东西）：

```bash
python -m jsontool web                    # 默认 http://127.0.0.1:8050/
python -m jsontool web --port 9000 --root D:/share
```

浏览器里可以：上传文件 → JSON（可调递归深度）、编辑 JSON 对象、导出任意格式、
装配外接包、渲染动画、文字朗读、深度预览（与 GUI 同一套 inspect 引擎）。

**多模式嵌合**：CLI / GUI / Web 调用的是**同一个服务门面**（`web/service.py`），
共享同一个工作区目录（`--root`，默认 `.web-workspace/`，内含 objects/ 与 out/）。
三种模式对同一对象的操作结果完全一致：

```bash
python -m jsontool doc put    --root D:/share a.json --name 报告   # CLI 写入
python -m jsontool doc list   --root D:/share                     # Web/GUI 同样可见
python -m jsontool doc get    --root D:/share d0001               # 读回（可看到 Web 改过的内容）
python -m jsontool doc export --root D:/share d0001 --output out.docx
```

GUI 的「其他工具 → 多模式嵌合 → Web 工作台」面板直接调同一 `Service`（不走 HTTP），
并可一键启动 Web 服务、打开浏览器。HTTP API 一览：`/api/health`、`/api/groups`、
`/api/formats`、`/api/docs`、`POST /api/import`、`GET|PUT|DELETE /api/doc/<id>`、
`POST /api/doc/<id>/export|external|anim|preview`、`POST /api/roundtrip|tts|notes`、
`GET /api/file/<名>`。

---

## 3. GUI 怎么用

```bash
python -m jsontool qt          # PySide6 工作台（推荐）
python -m jsontool gui         # 同上，缺 PySide6 时回退 Tkinter
python -m jsontool gui-tk      # 强制老 Tkinter 界面
```

首页是**三级工具树**：

```
图片工具    → 图片转换 → jpg↔png / 缩放尺寸
            → 图片压缩 → 按目标体积压缩
            → 图片还原 → Base64 / 外接文件 → 图片
            → 长图片工具 → 竖切分 / 拼接
文档工具    → json和office → JSON 工作台 / JSON→Office / Office→JSON
            → html工具 / md工具 / 文本与编码
3D工具      → 3D查看 / 3D转换（7 格式互转）
视频音频工具 → 动画工坊 / 音频视频预览
其他工具    → 文件预览器 / 外接文件装配
            → 多模式嵌合 → Web 工作台 / 共享区
```

点**最末级节点**弹出独立窗口显示具体工具界面，每个窗口是独立实例，可同时开多个。工具栏的「低内存模式」开关与 CLI 的 `-M` 是同一个开关，对两套界面都生效。

**预览与编辑**：通用预览器覆盖图像（像素）、文本（可编辑回写）、音频（WAV 波形）、视频（首帧）、3D（顶点/面统计）、归档（条目表）、Office（结构摘要）、未知二进制（hex dump）。太难的不硬做——编辑只做文本类和图形化 JSON，复杂二进制请走转换。

JSON 工作台：图形化 ⇄ JSON ⇄ 文件三态；双击节点图叶子改值自动回写；压缩 / 还原 / 转换为格式 / 预览 / 用系统软件运行。

---

## 4. 让 AI 生成 JSON，再变成真文件

这是本项目的核心用法。**人不要手写 JSON，让 AI 按 `docs/` 里的语法写。**

1. 把 `docs/` 下对应类别的手册（如 `docs/images.md`）丢给 AI，说"按这个语法生成场景 JSON"。
2. AI 产出一个对象，顶层必须有 `kind` 字段（决定用哪个处理器构建），例如：
   ```json
   {"kind":"word","title":"演示","blocks":[
     {"type":"paragraph","text":"你好，世界"}]}
   ```
3. 存成 `a.json`，然后：
   ```bash
   python -m jsontool tran a.json -o a.docx
   ```
4. 不确定能不能无损还原？先 `python -m fileobj roundtrip a.docx` 看 `verdict`。

媒体不内联时，用**外接文件节点**（`{"path":"files/a.png","type":"web","data":"https://…"}`）；需要"下载后转格式"用 `add` 端口。完整语法见 `docs/sidefile.md`。

---

## 5. docs/ 是干什么的

`docs/` 面向**写 JSON 的人与 AI**（基本就是 AI），不面向终端用户。按类别讲每类 JSON 的写法、必填字段、可选字段、容忍度（哪些字段写错会退化为透传、哪些会直接报错）：

| 文件 | 内容 |
|---|---|
| `docs/README.md` | 总纲：通用字段、`kind` 解析规则、容错等级 |
| `docs/images.md` | 图片：像素 / native 双形态、base64 与外接引用 |
| `docs/audio-video.md` | 音频采样级、视频 box 级、动画场景 JSON |
| `docs/office.md` | docx/xlsx/pptx 语义包结构（block/sheet/slide） |
| `docs/other-docs.md` | txt/md/html/xml/tex/url/reg/lnk 等文本与系统文件 |
| `docs/3d.md` | mesh 统一模型与 7 格式互转 |
| `docs/sidefile.md` | 外接文件协议 v2：path/type/data + add 端口 |

终端用户只看本 README 即可。

---

## 6. 保真分级（不吹全能）

| 声明 | 含义 | 例子 |
|---|---|---|
| `lossless: true` | 字节级往返，sha256 相同 | txt/md/tex/json/url/reg/xml/html、wav/mp3/midi、obj/stl/glb、png、pdf、mp4、rle、透传类 |
| `lossless: "content"` | 内容级：逐条目/逐 part 一致，容器头不保证 | zip/tar/gz、docx/xlsx/pptx |
| `lossless: false` | 明确有损 | 删掉 native 后从像素重编码 JPEG 等 |

两条贯穿全局的规则：**原字节为真相**（native 保留时走字节级往返），**对象即真相**（删掉 native 后从对象重建）。嵌套容器用 `--depth` 控制递归层数（默认 3）。

---

## 7. 测试与结构

```bash
python tests/test_fileobj.py          # 31 项（单格式）
python tests/test_jsontool.py         # 33 项（链式门面）
python tests/test_external.py         # 15 项（外接协议）
python tests/test_anim.py             # 23 项（动画/MP4）
python tests/test_qtgui_tools.py      # 40 项（能力层，无需 Qt）
QT_QPA_PLATFORM=offscreen python tests/test_qtgui_app.py   # 25 项（无头 GUI）
python tests/test_lowmem_preview.py   # 6 项（低内存 + 预览）
python tests/test_inspect.py          # 10 项（深度检查引擎）
python tests/test_web.py              # 10 项（Web 工作台 + 三模式嵌合）
cd ../ooxml-bridge && python tests/test_bridge.py         # 33 项
```

合计 **206 项全绿**。56 个手工构造样本（含 UTF-16 BOM 的 reg、ID3v1.1、嵌套 docx 的 zip、多 chunk glb、手写 Ogg CRC…）逐个做 roundtrip 实测。

```
fileobj/formats/   一格式一文件（54 个处理器 + 通用工具）
jsontool/          链式门面 / 外接协议 / 低内存落盘 / TTS / 动画
qtgui/             三级工具树 / 工具窗口 / 通用预览 / 3D 查看器 / 图形化 JSON
ooxml_bridge/      OOXML 语义包（docx/xlsx/pptx）
docs/              AI 写 JSON 的分类手册
fixtures/ samples/ 测试样本
```

仓库地址：https://github.com/a-hippo67/hippo-jsonbridge
