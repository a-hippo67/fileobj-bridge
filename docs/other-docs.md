# 文本 / 标记 / 系统文件 JSON 写法

## 1. 纯文本（txt/md/tex/json/mp）

```jsonc
{
  "kind": "text", "format": "txt", "lossless": true,
  "content": {
    "text": "第一行：中文与 ASCII 混排。\r\n第二行 trailing spaces  ",
    "encoding": "utf-8",
    "line_endings": "crlf",
    "lines": 2
  }
}
```

- `text` 是真相，`encoding` 默认 utf-8，`line_endings` 取 `lf`/`crlf`。build 会按 `line_endings` 还原换行。
- `format: "json"` 时 `content.value` 是解析后的对象视图，`content.text` 仍是原文；**build 以 `text` 为准**，改 `value` 不会影响产物。
- `md/tex/mp` 与 txt 同构。

## 2. 标记语言（html/htm/xml/svg/rtf/mhtml）

```jsonc
{
  "kind": "markup", "format": "html", "lossless": true,
  "meta": {"title": "测试页", "links": ["…"], "script_count": 1},
  "content": {"text": "<!DOCTYPE html>…", "encoding": "utf-8"}
}
```

`content.text` 是原文，优先还原；`meta` 里的 `elements` 是元素树视图，仅参考。改元素树不会改文件——要改就改 `text`，或用 HTML 工具（GUI）生成后再导出。

mhtml/mht 是 multipart 归档，`content.parts[]` 列出各部分，原文仍保留在 `text`。

## 3. 注册表 reg

```jsonc
{
  "kind": "registry", "format": "reg", "lossless": true,
  "meta": {"magic": "utf16le"},
  "content": {
    "header": "Windows Registry Editor Version 5.0",
    "sections": [
      {"path": "HKEY_CURRENT_USER\\Software\\Demo", "values": [
        {"name": "Count", "type": "dword", "value": "0000002a"},
        {"name": "Name", "type": "text", "value": "中文"}
      ]}
    ]
  }
}
```

`meta.magic` 为 `utf16le` 时 build 写 UTF-16 LE + BOM；否则 UTF-8。类型值用 reg 语法字符串（`dword`/`text`/`hex` 等），别写成 JSON 数字。

## 4. URL 快捷方式

`kind: "text", format: "url"`，`content.text` 是 `.url` 文件内容：

```ini
[InternetShortcut]
URL=https://example.com
IconIndex=0
```

## 5. Windows 快捷方式 lnk

`kind: "shortcut"`。lnk 是二进制 Shell Link，解析到 `content.target_path / arguments / working_dir / icon_location`；未知字段原字节放 `content.data`。没有解析器时整文件 base64 透传，**不丢数据**。

## 6. 元胞自动机 rle / mc

| 格式 | kind | 内容 |
|---|---|---|
| `.rle` | `cellular-rle` | `content.pattern`（RLE 字符串）、`content.width/height` |
| `.mc` / `.mcproject` | `cellular-rle` 或透传 | 规则字符串 + 网格状态；解析不了走 `binary` |

RLE 语法：`x$` 表示 x 个活细胞，`$` 换行、`!` 结束。构建器按 `width/height` 裁切。

## 7. PDF

`kind: "pdf"`：提取 `meta.version/pages/title`，原文件在 `content.data`（base64）。**只做元数据+透传，不做 PDF 重排版**；改元数据不会写回原文件。

## 8. 容错总表

| 字段 | 缺失后果 |
|---|---|
| `content.text` | text/markup 类构建失败 |
| `line_endings` | 默认 lf |
| `content.sections` | reg 构建空文件（不报错） |
| `meta` | 全部可省，只影响摘要 |
| `native`（若存在） | 删掉则从对象重建，可能降级 |

**AI 生成建议**：纯文本/标记类只写 `kind/format/content.text` 三件即可，其余交给默认值。需要精确保留 CRLF 或 BOM 时再补 `line_endings` / `meta.magic`。
