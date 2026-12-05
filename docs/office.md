# Office（docx/xlsx/pptx）JSON 写法

三种形态，判定顺序：**语义包 → 完整包 → ooxml-package**。
写 AI 手写的 JSON 用语义包；机器导出（`to-json`）拿到的是完整包。

| 形态 | kind | 用途 | 保真 |
|---|---|---|---|
| 语义包 | `word`/`excel`/`ppt`（或 `docx`/`xlsx`/`pptx`） | AI 从零生成文档 | rebuilt（全新文件） |
| 完整包 | `ooxml-package` | 原样往返已有文件 | native 在 → byte-identical |
| 语义视图 | `word` 等由 `load` 产生 | 人读/预览 | 视图，不参与构建 |

## 1. 语义包 Word（`kind=word` 或 `docx`）

`blocks` 必填：

```jsonc
{
  "kind": "word",
  "title": "演示文档",
  "blocks": [
    {"type": "paragraph", "text": "一级标题", "style": "Heading1"},
    {"type": "paragraph", "text": "正文一段，支持中文。"},
    {"type": "table", "rows": [["列1", "列2"], ["a", "b"]]},
    {"type": "picture", "asset": "files/photo.png",
     "data": {"encoding": "base64", "data": "iVBORw0…", "size": 77}},
    {"type": "math", "expr": "E = mc^2"}
  ]
}
```

**块类型只认四种**，写别的（如 `heading`）直接抛 `JsonSchemaError: 不认识的块类型`：

| `type` | 字段 | 说明 |
|---|---|---|
| `paragraph`（或不写） | `text`, `style` | `style` 用 Word 样式名如 `Heading1`、`Title`；未知样式名 → 报错（python-docx 找不到该样式） |
| `table` | `rows` | 二维数组；行长度可以不齐（空缺单元格留空）；单元格可写 `{"text":"…"}` |
| `picture` / `image` | `data` 或 `asset` | 图片字节用 blob 或外接节点；两者都给时 `asset` 优先 |
| `math` / `formula` | `expr` 或 `text` | 生成 OMML 公式 |

`title` 写进 core properties，可省略。
`blocks` 缺失或不是数组 → 严格报错。

## 2. 语义包 Excel（`kind=sheet` / `xlsx` / `workbook`）

`sheets` 必填：

```jsonc
{
  "kind": "sheet",
  "title": "成绩表",
  "sheets": [
    {"name": "Sheet1", "rows": [
      ["姓名", "分数", "评价"],
      ["张三", 92, "=IF(B2>90,\"优\",\"良\")"],
      ["李四", 78, null]
    ]}
  ]
}
```

**单元格类型判定**（按 JSON 值本身）：

| JSON 值 | 写入结果 |
|---|---|
| int / float | 数值 |
| bool | 布尔 |
| str 以 `=` 开头 | **公式**（去掉 `=` 存 `<f>`，Excel 打开时计算） |
| str 其他 | 文本 |
| null / 省略 | 跳过（留空单元格） |
| `{"value":…}` 包装 | 按 value 类型同样判定 |

行也可以是 `{"cells":[{"value":"…"}]}`。行长度不齐允许——就是 ragged 表。`sheets[].name` 缺省自动 `Sheet1/2/3…`。

## 3. 语义包 PowerPoint（`kind=slide` / `pptx`）

语义生成走 `ooxml_bridge.docgen.build_slide`，字段以 `slides[]` / `shapes[]` 为主。pptx 的语义约束最严：写错布局类型会抛诚实错误，不会静默生成坏文件。**建议先跑 `python -m fileobj roundtrip b.pptx` 验证**。

## 4. 合成与切割（页级，GUI/CLI/Web 都有）

- **合成**：两个同类文件语义串接。docx 拼接 blocks、xlsx 纵向拼 sheets 行、pptx 追加 slides；`--package` 模式改走 OPC 包级合并（保留主题/样式，语义冲突时以第一个文件为准）。
- **切割**：按语义单元拆多文件——docx 按 block、xlsx 按 sheet、pptx 按 slide，每个单元一个独立文件。

AI 生成 JSON 不直接用这层；它是文件级工具（GUI：Office 合成/切割节点；Web：`/api/doc/<id>/merge|split`）。

## 5. 完整包（`kind=ooxml-package`，原样往返）

文件用 `python -m jsontool to-json a.docx -o a.json` 导出时得到：

```jsonc
{
  "kind": "ooxml-package",
  "format": "docx",
  "lossless": "content",
  "meta": {"part_count": 12, "size": 3284, "sha256": "…"},
  "content": {
    "entries": [
      {"path": "/word/document.xml", "content_type": "…",
       "data": {"encoding": "base64", "data": "…", "size": 1234}},
      {"path": "/word/media/image1.png", "data": {"path": "files/image1.png",
       "type": "file", "data": "media/image1.png"}}
    ],
    "native": {"encoding": "base64", "data": "整个 docx 的 base64", "size": 3284}
  }
}
```

- 只要 `native` 在，往返 **字节级**还原（尽管声明是 `content`）。
- 删掉 `native` 后按 `entries` 逐 part 重建，**内容级**：part 数据一致，zip 头/时间戳不保证。
- `entries[].path` 以 `/` 开头的 part 全路径；`content_type` 是 OPC 内容类型，重建时用它注册 part。
- 加 `--media` 导出后，二进制 part 变成外接 `file` 节点，JSON 主体瘦身；构建时用 `tran` 会按 JSON 所在目录解析回字节。

## 6. kind 与扩展名的对应

| JSON kind | 目标扩展名 |
|---|---|
| `word` / `docx` | .docx |
| `sheet` / `xlsx` / `workbook` / `excel` | .xlsx |
| `slide` / `pptx` / `ppt` | .pptx |

`tran` 按输出扩展名选 handler，所以 `kind: "word"` 输出 `-o a.xlsx` 会报错（诚实失败，不猜）。

## 7. 容错与常见坑

| 情况 | 结果 |
|---|---|
| `blocks` / `sheets` 缺失 | 严格报错 |
| 块 `type` 不认识 | 严格报错（不会当段落处理） |
| `kind: "word"` 但塞了 `sheets` | 忽略 `sheets`，只按 `blocks` 生成 |
| 图片 blob 损坏 | 构建失败（Pillow 打不开） |
| 公式字符串缺 `=` | 当普通文本写入 |
| 多余的 `_` 前缀字段 | 保留但被忽略，可当注释 |

**AI 生成建议**：优先用语义包，`kind` + `blocks`/`sheets` 就够；需要保留复杂格式（页眉页脚、批注、域）时改用完整包 + `native`。
