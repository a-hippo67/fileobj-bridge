# Office（docx/xlsx/pptx）JSON 写法

两种形态：**语义包（推荐 AI 手写）** 和 **完整包（原样往返）**。

## 1. 语义包 Word

`kind` 取 `word` 或 `docx`，`blocks` 必填：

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
| `paragraph`（或不写） | `text`, `style` | `style` 用 Word 样式名如 `Heading1`、`Title` |
| `table` | `rows` | 二维数组；单元格可写 `{"text":"…"}` |
| `picture` / `image` | `data` 或 `asset` | 图片字节用 blob 或外接节点 |
| `math` / `formula` | `expr` 或 `text` | 生成 OMML 公式 |

`title` 写进 core properties，可省略。

## 2. 语义包 Excel

`kind` 取 `sheet` / `xlsx` / `workbook`，`sheets` 必填：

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

- 单元格支持 `int/float/bool/str/null`；`str` 以 `=` 开头会写成**公式**（去掉 `=` 存进 `<f>`）。
- 行也可以是 `{"cells":[{"value":"…"}]}`。
- `null` 单元格直接跳过（留空）。

## 3. 语义包 PowerPoint

`kind` 取 `slide` / `pptx`。语义生成走 `ooxml_bridge.docgen.build_slide`，字段以 `slides[]` / `shapes[]` 为主。pptx 的语义约束最严：写错布局类型会抛诚实错误，不会静默生成坏文件。**建议先跑 `python -m fileobj roundtrip b.pptx` 验证**。

## 4. 完整包（原样往返）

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
- 加 `--media` 导出后，二进制 part 变成外接 `file` 节点，JSON 主体瘦身；构建时用 `tran` 会按 JSON 所在目录解析回字节。

## 5. 容错与常见坑

| 情况 | 结果 |
|---|---|
| `blocks` / `sheets` 缺失 | 严格报错 |
| 块 `type` 不认识 | 严格报错（不会当段落处理） |
| `kind: "word"` 但塞了 `sheets` | 忽略 `sheets`，只按 `blocks` 生成 |
| 图片 blob 损坏 | 构建失败（Pillow 打不开） |
| 多余的 `_` 前缀字段 | 保留但被忽略，可当注释 |

**AI 生成建议**：优先用语义包，`kind` + `blocks`/`sheets` 就够；需要保留复杂格式（页眉页脚、批注、域）时改用完整包 + `native`。
