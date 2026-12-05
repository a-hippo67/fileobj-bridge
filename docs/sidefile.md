# 外接文件协议 v2（path / type / data + add 端口）

**一句话**：JSON 里不装重媒体，装"取件凭证"；装配时按凭证取字节、可选转码、放到指定路径。
旧的 `$media` 节点**只读兼容**，不再作为新产出。新协议统一形态：

```jsonc
{"path": "包内路径", "type": "类型", "data": "载荷", "add": "可选二次转换"}
```

## 1. 节点字段语义（逐字段）

| 字段 | 类型 | 语义 | 规则 |
|---|---|---|---|
| `path` | str | **产物包内的最终路径**，含目标扩展名 | 反斜杠归一为 `/`；`../` 与盘符剥掉（防逃逸）；**不会自动改名** |
| `type` | str | 取字节方式，见第 2 节 | 必填 |
| `data` | str / 对象 | 载荷：URL、路径、位串、base64、JSON 对象等 | 类型决定形态 |
| `add` | str | **二次转换端口**（`<src>-<dst>` 或 `json-<ext>`） | 先按 type 取字节，再过 add；见第 3 节 |

**求值顺序**：`type` → 字节 → （有 `add` 才）`add` → 写入 `path`。

## 2. type 全表

| type | data 形态 | 行为 | 失败行为 |
|---|---|---|---|
| `dex` | `"0110001011…"` 位串 | 每 8 位一字节，尾部不足补 0 | 非二进制字符报错 |
| `txt` / `text` | 字符串 | UTF-8 编码成字节 | — |
| `file` | 本地路径 | 读文件；相对路径按 **JSON 所在目录**解析（不是 cwd） | 文件不存在 → `ExternalError`，不静默跳过 |
| `web` | URL | 下载；100MB 上限、30s 超时；`--no-net` 可禁 | 超限/超时 → `ExternalError` |
| `b64` / `base64` | base64 字符串 | 解码为字节（兼容用；不认 `data:` 前缀） | 解码失败报错 |
| `json-<ext>` | **JSON 对象或 JSON 字符串** | 直接构建目标格式（就是 `add="json-<ext>"` 的简写） | 见第 3.3 节 |

## 3. add 是通用二次端口（不只 JSON）

**先按 `type` 取字节，再过 `add` 转换**。两类端口：

### 3.1 字节→字节端口 `<src>-<dst>`

| 端口形态 | 通道 |
|---|---|
| 双方都是栅格图（png/jpg/jpeg/gif/bmp/webp/tiff/tif/ico） | Pillow 直接内存转码（RGBA→JPEG 自动铺白底） |
| 其他任何 `<src>-<dst>` | 按源扩展名落临时文件 → `fileobj.load` → `build` 成目标扩展名 |

例：`"add": "jpg-png"`（下载的 jpg → png）、`"add": "txt-md"`、`"add": "obj-stl"` 都合法。

### 3.2 下载后转码（典型场景）

```jsonc
{
  "path": "files/example1.png",        // 写目标扩展名 png
  "type": "web",
  "add": "jpg-png",
  "data": "https://globalimg.sucai999.com/preimg/DBC456/700/DBC456/197/dee9e892c38a36a39927dbc4e79db80.jpg"
}
```

实测：直连下载得到 700×1053 的 jpg → Pillow 转 png → 装配进 zip 的 `files/example1.png`。

### 3.3 JSON→格式端口 `json-<ext>`

`data` 可以是 **JSON 对象**（推荐）或 **JSON 字符串**（会先 parse）。目标格式两条通道：

| ext | 通道 |
|---|---|
| `docx` / `xlsx` / `pptx` | ooxml-bridge 语义包（`kind: word/sheet/slide`） |
| 其余全部扩展名 | jsontool 命名空间：按 JSON 的 `kind` 反建原格式（图片/音频/文本/3D…） |

字符串形态（`type=txt` 先变字节，`add` 再把字节当 JSON）：

```jsonc
{
  "path": "files/example1.docx",
  "type": "txt",
  "add": "json-docx",
  "data": "{\"kind\":\"word\",\"title\":\"t\",\"blocks\":[{\"type\":\"paragraph\",\"text\":\"hello\"}]}"
}
```

对象形态（等价简写）：

```jsonc
{
  "path": "files/example1.docx",
  "type": "json-docx",
  "data": {"kind": "word", "title": "t",
           "blocks": [{"type": "paragraph", "text": "hello"}]}
}
```

## 4. 外接节点能出现在哪里（消费端）

同一节点形态被这些地方统一认领，所以外接节点可以出现在几乎任何 `data` 字段里：

| 消费端 | 位置 |
|---|---|
| `jsontool.sidefile.load_media` | 兼容层入口 |
| `fileobj.blob.unblob` | 任何 blob 位置（`native`、wav `data`、zip 条目…） |
| `ooxml_bridge.jsonio` | ooxml part 的 data |
| `jsontool.anim` / `anim3d` | `assets` 与 picture 块 |

## 5. 装配

```bash
python -m jsontool external scene.json -o bundle.zip     # zip
python -m jsontool external scene.json -o ./bundle/      # 目录
python -m jsontool external scene.json -o bundle.zip --no-net
python -m jsontool -M external scene.json -o bundle.zip  # 低内存模式
```

Python API：

```python
from jsontool import external
ef = external.resolve(node)                    # 单个节点 -> ExternalFile(path, data, source, mime)
files = external.export_external(obj, out_zip) # 整棵 JSON 树里所有外接节点 -> 包
raw = external.load_external_bytes(node)       # 只要字节
```

装配输出按 `path` 落位；同路径冲突后者覆盖；zip 与目录两种产物形态结构一致。

## 6. 容错与安全

| 情况 | 行为 |
|---|---|
| `path` 含 `../` / 盘符 | 自动剥掉，只保留相对路径（防目录穿越） |
| `type=file` 文件不存在 | `ExternalError`，不会静默跳过 |
| `type=web` 且 `--no-net` | `ExternalError` |
| 下载超 100MB / 超 30s | 中断报错 |
| `add` 端口不认识 | `ExternalError`，列出支持的端口 |
| `json-<ext>` 的 data 不是对象/合法 JSON 字符串 | `ExternalError`，带原始异常信息 |
| 旧 `{"$media": "…"}` | 仍可读，按 kind 猜类型；不再产出 |

**AI 生成建议**：媒体一律用外接节点，`path` 写你想要的最终文件名（含目标扩展名）。要转码就加 `add`，不要自己下载后塞 base64——那会让 JSON 体积爆炸。
