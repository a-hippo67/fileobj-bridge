# JSON 写法总纲（给 AI 看）

这份文档的对象是**生成 JSON 的 AI**，不是终端用户。终端用户看根目录 `README.md`。

## 0. 三条铁律

1. **顶层必须有 `kind`**。`kind` 决定用哪个 handler 构建文件。写错 / 缺失 → 直接报错，不会猜。
2. **能保留 `native` 就保留**。`native` 是原文件的 base64 字节，存在时往返走字节级、100% 还原；删掉它才会从对象重建（可能降级为内容级）。
3. **不确定就先跑往返**。生成后跑 `python -m fileobj roundtrip 目标文件`，看 `verdict`。`byte-identical` 最好，`content-level` 可接受，`rebuilt` 说明细节丢了。

## 1. 通用字段

```jsonc
{
  "schema": 1,                 // 固定 1，可省略（构建时自动补）
  "kind": "text",              // 必填：决定 handler，见下表
  "format": "txt",             // 规范格式名（jpg 归一为 jpeg），可省略
  "lossless": true,            // 声明的保真级别：true / "content" / false
  "meta": {                    // 原文件元信息，构建时一般不读，可省略
    "size": 123, "sha256": "…", "magic": "…"
  },
  "content": { … }             // 真正的对象内容，各 kind 不同
}
```

`build` 只读 `kind` 和 `content`（以及语义 handler 的专用字段）；`meta`/`format`/`lossless` 是给人和检查工具看的。

## 2. kind 速查表

| kind | 格式 | 内容位置 |
|---|---|---|
| `text` | txt/md/tex/url/reg/json/mp | `content.text` |
| `markup` | html/htm/xml/svg/rtf/mhtml | `content.text` + `meta` 元素树 |
| `binary` | 7z/rar/msi/psd/dpx/… 透传类 | `content.data`（base64 blob） |
| `image` | png/jpeg/gif/bmp/webp/tiff/ico/cur | `meta` + `content.pixels` / `native` |
| `audio-pcm` | wav | `content.channels/sample_rate/bits/data` |
| `audio-stream` | mp3/flac/aac/ogg 系 | `content.data` + tags |
| `midi` | mid/midi | `content.tracks` |
| `container-boxes` | mp4/mov/webm/… | `content.boxes` + `content.data` |
| `pdf` | pdf | `meta` + `content.data` |
| `zip-tree` / `tar-tree` / `gzip` | zip/sb3/tar/gz/tgz | `content.entries` |
| `ooxml-package` | docx/xlsx/pptx（完整包） | `content.entries` + `native` |
| `word` / `excel` / `ppt` | 语义包（推荐手写） | 见 `office.md` |
| `mesh-lines` / `mesh-stl` / `mesh-ply` / `3mf-package` / `gltf-binary` | 3D | 见 `3d.md` |
| `cellular-rle` / `registry` / `shortcut` | rle/mc/reg/lnk | 见 `other-docs.md` |

## 3. base64 blob 的标准形态

```jsonc
{"encoding": "base64", "data": "iVBORw0KGgo…", "size": 77}
```

`fileobj.blob.unblob()` 认这个形态；`data` 也可以是外接文件节点（见 `sidefile.md`）。

## 4. 容错等级（写错会怎样）

| 等级 | 行为 | 例子 |
|---|---|---|
| **严格** | 字段缺失/类型错 → 抛错，退出码非 0 | `kind` 缺失、`wav` 的 `sample_rate` 非整数 |
| **宽容** | 字段缺失用默认值补，能构建 | `schema` 缺失自动补 1；`meta` 缺失自动补 |
| **退化为透传** | 解析不了就保留原字节（`binary`），不丢数据 | 未知 3D 扩展名、无 handler 的容器 |
| **忽略** | 未知字段留在对象里，构建时不参与 | 多加的 `_comment`、`_gui_test_marker` 等 |

**建议**：AI 生成时只写文档里列出的字段；想加注释用 `_` 前缀（构建器会忽略），不要改已有字段的类型。

## 5. 生成 → 构建的标准流程

```bash
# 1) 让 AI 按分类手册生成 scene.json
# 2) 先校验对象结构（可选）
python -m fileobj tree scene.json

# 3) 按目标扩展名构建（自动选命名空间）
python -m jsontool tran scene.json -o scene.docx

# 4) 自证
python -m fileobj roundtrip scene.docx
```

需要外接媒体时用：

```bash
python -m jsontool external scene.json -o bundle.zip
```

## 6. 各分类手册

- `images.md` — 图片
- `audio-video.md` — 音频 / 视频 / 动画
- `office.md` — Word / Excel / PowerPoint
- `other-docs.md` — 文本 / 标记 / 系统文件
- `3d.md` — 网格模型
- `sidefile.md` — 外接文件协议 v2（path/type/data + add 端口）
