# 外接文件协议 v2（path / type / data + add 端口）

旧的 `$media` 节点**只读兼容**，不再作为新产出。新协议统一形态：

```jsonc
{"path": "包内路径", "type": "类型", "data": "载荷", "add": "可选二次转换"}
```

`path` 是**产物包内的路径**，写目标扩展名；工具按它原样装配，**不会自动改名**。反斜杠 `\` 会归一为 `/`，`../` 与盘符会被剥掉（防逃逸）。

## 1. type 一览

| type | data | 行为 |
|---|---|---|
| `dex` | `"0110001011…"` | 位串→字节，尾部不足 8 位补 0 |
| `txt` / `text` | 文本 | UTF-8 编码 |
| `file` | 本地路径 | 读文件；相对路径按 JSON 所在目录解析 |
| `web` | URL | 下载，100MB 上限，30s 超时；`--no-net` 可禁 |
| `b64` / `base64` | base64 字符串 | 解码为字节（兼容用） |
| `json-<ext>` | **JSON 对象或 JSON 字符串** | 仅 JSON→其他，见下 |

## 2. `add` 是通用二次端口

**先按 `type` 取字节，再过 `add` 转换**。不限于 JSON。

### 2.1 下载后转码（你给的例子）

```jsonc
{
  "path": "files/example1.png",        // 写目标扩展名 png
  "type": "web",
  "add": "jpg-png",
  "data": "https://globalimg.sucai999.com/preimg/DBC456/700/DBC456/197/dee9e892c38a36a39927dbc4e79db80.jpg"
}
```

实测：直连下载得到 700×1053 的 jpg → Pillow 转 png → 装配进 zip 的 `files/example1.png`。

### 2.2 JSON 字符串 → docx（data 是字符串）

```jsonc
{
  "path": "files/example1.docx",
  "type": "txt",
  "add": "json-docx",
  "data": "{\"kind\":\"word\",\"title\":\"t\",\"blocks\":[{\"type\":\"paragraph\",\"text\":\"hello\"}]}"
}
```

`type=txt` 先把字符串变 UTF-8 字节，`add=json-docx` 再把字节当 JSON 转成 docx。

### 2.3 直接端口（data 是对象，仅 JSON→其他）

```jsonc
{
  "path": "files/example1.docx",
  "type": "json-docx",
  "data": {"kind": "word", "title": "t",
           "blocks": [{"type": "paragraph", "text": "hello"}]}
}
```

`json-docx/json-xlsx/json-pptx` 走 ooxml-bridge 语义包；其他 `json-<ext>` 走 jsontool 命名空间 `tran`（按 `kind` 反建原格式）。

### 2.4 端口命名规则

| 端口 | 通道 |
|---|---|
| `json-<ext>` | JSON → 目标格式；docx/xlsx/pptx 用语义包，其余用 jsontool 命名空间 |
| `<src>-<dst>`（如 `jpg-png`、`txt-md`） | 栅格图先试 Pillow，其余走 fileobj load/build 临时文件链 |

## 3. 装配

```bash
python -m jsontool external scene.json -o bundle.zip     # zip
python -m jsontool external scene.json -o ./bundle/       # 目录
python -m jsontool external scene.json -o bundle.zip --no-net
python -m jsontool -M external scene.json -o bundle.zip   # 低内存模式
```

Python API：

```python
from jsontool import external
ef = external.resolve(node)                    # 单个节点 -> ExternalFile(path, data, source, mime)
files = external.export_external(obj, out_zip) # 整棵 JSON 树里所有外接节点 -> 包
raw = external.load_external_bytes(node)       # 只要字节
```

## 4. 消费端

这些地方都认新节点：`jsontool.sidefile.load_media`、`fileobj.blob.unblob`、`ooxml_bridge.jsonio` 的 part data、`jsontool.anim` 的 assets。所以外接节点可以出现在几乎任何 `data` 字段里。

## 5. 容错与安全

| 情况 | 行为 |
|---|---|
| `path` 含 `../` / 盘符 | 自动剥掉，只保留相对路径（防目录穿越） |
| `type=file` 文件不存在 | `ExternalError`，不会静默跳过 |
| `type=web` 且 `--no-net` | `ExternalError` |
| 下载超 100MB / 超 30s | 中断报错 |
| `add` 端口不认识 | `ExternalError`，列出支持的端口 |
| 旧 `{"$media": "…"}` | 仍可读，按 kind 猜类型；不再产出 |

**AI 生成建议**：媒体一律用外接节点，`path` 写你想要的最终文件名（含目标扩展名）。要转码就加 `add`，不要自己下载后塞 base64——那会让 JSON 体积爆炸。
