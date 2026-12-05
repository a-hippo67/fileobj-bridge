# 文本 / 标记 / 系统文件 / 归档 JSON 写法

本篇覆盖 `text`、`markup`、`registry`、`shortcut`、`cellular-rle`、归档（zip/tar/gz）、`binary` 与 `pdf`。

## 1. 纯文本（txt/md/tex/json/mp/url）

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

**字段语义**：

| 字段 | 类型 | 语义 | 默认 |
|---|---|---|---|
| `text` | str | **真相**，原文全文 | 必填（缺失构建失败） |
| `encoding` | str | 写文件时的编码 | `utf-8`（`utf-16` 会写 BOM） |
| `line_endings` | str | `lf` / `crlf`；build 把 text 里的 `\n` 统一还原成该风格 | `lf` |
| `lines` | int | 描述用，build 不读 | 可省 |

- `format: "json"` 时 `content.value` 是解析后的对象视图，`content.text` 仍是原文；**build 以 `text` 为准**，改 `value` 不会影响产物。
- `format: "url"` 的 text 是 `.url` 文件内容（INI 形态）：

```ini
[InternetShortcut]
URL=https://example.com
IconIndex=0
```

- `md/tex/mp` 与 txt 同构，仅预览器给 md 加渲染。

## 2. 标记语言（html/htm/xml/svg/rtf/mhtml，`kind=markup`）

```jsonc
{
  "kind": "markup", "format": "html", "lossless": true,
  "meta": {"title": "测试页", "links": ["…"], "script_count": 1},
  "content": {"text": "<!DOCTYPE html>…", "encoding": "utf-8"}
}
```

`content.text` 是原文，优先还原；`meta.elements` 是元素树视图，仅参考。改元素树不会改文件——要改就改 `text`，或用 HTML 工具（GUI）生成后再导出。mhtml/mht 是 multipart 归档，`content.parts[]` 列出各部分，原文仍保留在 `text`。

## 3. 归档（zip/sb3/tar/gz/tgz）

| 格式 | kind | entries 语义 |
|---|---|---|
| zip / sb3 | `zip-tree` | 每项 `path/size/compressed/crc32/date/method` + `data`（blob 或外接节点） |
| tar / tgz | `tar-tree` | 每项 `path/size/mode/mtime/uid/gid` + `data` |
| gz | `gzip` | `content.data` 是**解压后**的 payload，`meta` 记录原文件名 |

**条目级替换**：改 `entries[i].data`（等长最好；变长时 zip 重算 crc/size，tar 重算校验头）。`sb3`（Scratch 项目）就是 zip，只是预览时识别 project.json。

- 只想改条目不改其他 → 保留对象其余部分，改对应 `data`。
- `entries` 为空数组 → 构建空归档（合法）。

## 4. 注册表 reg（`kind=registry`）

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

| 字段 | 语义 | 缺失行为 |
|---|---|---|
| `header` | 首行声明 | 默认 `Windows Registry Editor Version 5.0` |
| `sections[].path` | 完整键路径（`[...]` 括起来写出） | 必填 |
| `values[].name` | `@` 表示默认值 | 默认 `@` |
| `values[].type` | `text`/`dword`/`hex`/`qword`… | 默认 `text` |
| `values[].value` | reg 语法字符串（dword 是 8 位十六进制） | 必填 |
| `meta.magic` | `utf16le` → 写 UTF-16 LE + BOM；否则 UTF-8 | UTF-8 |

类型值用 reg 语法字符串，别写成 JSON 数字——**reg 文件里的一切都是文本**。

## 5. Windows 快捷方式 lnk（`kind=shortcut`）

lnk 是二进制 Shell Link。解析到 `content.target_path / arguments / working_dir / icon_location`；未知字段原字节放 `content.data`。没有解析器时整文件 base64 透传，**不丢数据**。重建优先用 `content.data` 字节。

## 6. 元胞自动机 rle / mc（`kind=cellular-rle`）

| 格式 | 内容 |
|---|---|
| `.rle` | `content.pattern`（RLE 字符串）、`content.width/height` |
| `.mc` / `.mcproject` | 规则字符串 + 网格状态；解析不了走 `binary` |

RLE 语法：`x$` 表示 x 个活细胞（`x` 是重复数，可省略默认 1），`b` 死细胞，`$` 换行、`!` 结束。构建器按 `width/height` 裁切溢出行。

## 7. PDF（`kind=pdf`）

提取 `meta.version/pages/title`，原文件在 `content.data`（base64 blob 或外接节点）。**只做元数据+透传，不做 PDF 重排版**；改元数据不会写回原文件。要做真正的 PDF 操作（合并/切割/渲染/转图）用 PDF 工具层（GUI / `qtgui.tools.pdf_*` / Web `pdf` 相关端口），那是文件级工具不是 JSON 往返。

## 8. 透传类（`kind=binary`）

psd/dpx/msi/flac/aac/mkv/webm/avi/flv/fbx/3d/7z/rar/ldb/mp 等：`content.data` 是整文件 blob（或外接节点），`meta` 只有魔数/大小/sha256。**字节级、零解析**——任何情况都不会丢字节。

## 9. 容错总表

| 字段 | 缺失后果 |
|---|---|
| `content.text` | text/markup 类构建失败 |
| `line_endings` | 默认 lf |
| `content.sections` | reg 构建空文件（不报错） |
| `meta` | 全部可省，只影响摘要 |
| `native`（若存在） | 删掉则从对象重建，可能降级 |
| zip 条目既无 `data` 也无 `object` | **严格报错**（不会静默造空条目） |

**AI 生成建议**：纯文本/标记类只写 `kind/format/content.text` 三件即可，其余交给默认值。需要精确保留 CRLF 或 BOM 时再补 `line_endings` / `meta.magic`。归档想瘦 JSON 就用外接节点装条目数据。
