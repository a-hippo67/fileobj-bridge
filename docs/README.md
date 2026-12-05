# JSON 写法总纲（给 AI 看）

这份文档的对象是**生成 JSON 的 AI**，不是终端用户。终端用户看根目录 `README.md`。
每一类格式的**完整字段语义**在对应的分类手册里；本篇讲跨格式通用的规则。

## 0. 四条铁律

1. **顶层必须有 `kind`**。`kind` 决定用哪个 handler 构建文件。写错 / 缺失 → 直接报错，不会猜。
2. **能保留 `native` 就保留**。`native` 是原文件的 base64 字节，存在时往返走字节级、100% 还原；删掉它才会从对象重建（可能降级为内容级）。
3. **`content` 里写字节和内容，`meta` 里写描述**。构建器只信 `content`；`meta` 是给人看的摘要，改 `meta` 永远不会改变产物。
4. **不确定就先跑往返**。生成后跑 `python -m fileobj roundtrip 目标文件`，看 `verdict`。`byte-identical` 最好，`content-level` 可接受，`rebuilt` 说明细节丢了。

## 1. 对象的统一骨架

所有 fileobj 对象共享同一个骨架，理解这五层就够了：

```jsonc
{
  "schema": 1,                 // 固定 1，可省略（构建时自动补）
  "kind": "text",              // 必填：决定 handler，见下表
  "format": "txt",             // 规范格式名（jpg 归一为 jpeg），可省略
  "lossless": true,            // 声明的保真级别：true / "content" / false
  "meta": {                    // 摘要层：构建时一般不读，可省略
    "size": 123, "sha256": "…", "magic": "…"
  },
  "content": { … }             // 内容层：真正的载荷，各 kind 不同
}
```

**两层语义**：

| 层 | 谁读它 | 改了会怎样 |
|---|---|---|
| `meta` | 人、预览器、检查工具 | 不影响构建产物 |
| `content` | 构建器 | **直接决定产物字节** |

## 2. kind 速查表

| kind | 格式 | 内容位置 | 手册 |
|---|---|---|---|
| `text` | txt/md/tex/url/reg/json/mp | `content.text` | other-docs.md |
| `markup` | html/htm/xml/svg/rtf/mhtml | `content.text` + `meta` 元素树 | other-docs.md |
| `binary` | 7z/rar/msi/psd/dpx/… 透传类 | `content.data`（base64 blob） | other-docs.md |
| `image` | png/jpeg/gif/bmp/webp/tiff/ico/cur | `meta` + `content.pixels` / `native` / `frames` | images.md |
| `audio-pcm` | wav | `content.channels/sample_rate/bits/data` | audio-video.md |
| `audio-stream` | mp3/flac/aac 系 | `content.data` + tags | audio-video.md |
| `ogg-pages` | ogg/oga/opus/ogv | `content.pages[]` | audio-video.md |
| `midi` | mid/midi | `content.tracks` | audio-video.md |
| `container-boxes` | mp4/mov/webm/… | `content.boxes` + `content.data` | audio-video.md |
| `pdf` | pdf | `meta` + `content.data` | other-docs.md |
| `zip-tree` / `tar-tree` / `gzip` | zip/sb3/tar/gz/tgz | `content.entries` | other-docs.md |
| `ooxml-package` | docx/xlsx/pptx（完整包） | `content.entries` + `native` | office.md |
| `word` / `excel` / `ppt` | 语义包（推荐手写） | `blocks` / `sheets` / `slides` | office.md |
| `mesh-lines` / `mesh-stl` / `mesh-ply` / `3mf-package` / `gltf-binary` | 3D | 见手册 | 3d.md |
| `cellular-rle` / `registry` / `shortcut` | rle/mc/reg/lnk | 见手册 | other-docs.md |
| `anim` / `anim3d` | 动画场景（jsontool，非 fileobj） | `sprites/objects` + `timeline` | audio-video.md / anim3d.md |

## 3. base64 blob 的标准形态

字节一律用**三件套**，全项目统一：

```jsonc
{"encoding": "base64", "data": "iVBORw0KGgo…", "size": 77}
```

- `size` 是**解码后**的字节数，用于校验；写错会被检查工具标出（构建不强制）。
- `data` 也可以换成**外接文件节点**（`{path,type,data}`），见 `sidefile.md`——二进制大件推荐外接，JSON 不膨胀。

### 什么时候用 blob、什么时候用外接

| 场景 | 用法 |
|---|---|
| 字节 < ~100KB | 直接 base64 blob |
| 图片/音频等大媒体 | 外接节点 `{"path":"files/x.png","type":"web","data":"https://…"}` |
| 想让 JSON 保持纯文本可读 | 外接节点 + `type=b64`（base64 移出去） |

## 4. 保真级别（lossless 的真实语义）

| 值 | 承诺 | roundtrip verdict |
|---|---|---|
| `true` | 字节级：JSON → 文件 → JSON 逐字节相同 | `byte-identical` |
| `"content"` | 内容级：语义内容相同，容器/时间戳/压缩头不保证 | `content-level` |
| `false` | 仅重建：对象视图 → 文件，允许有损 | `rebuilt` |

这是**声明**，构建器不强制校验，但 roundtrip 会给出真实 verdict。AI 报告里引用 verdict，不要只引用声明。

## 5. 字段求值规则（写错会怎样）

| 等级 | 行为 | 例子 |
|---|---|---|
| **严格** | 字段缺失/类型错 → 抛错，退出码非 0 | `kind` 缺失、wav `sample_rate` 非整数、word 块类型不认识 |
| **宽容** | 字段缺失用默认值补，能构建 | `schema` 自动补 1；`meta` 自动补；`line_endings` 默认 lf |
| **退化为透传** | 解析不了就保留原字节（`binary`），不丢数据 | 未知 3D 扩展名、无 handler 的容器 |
| **忽略** | 未知字段留在对象里，构建时不参与 | 多加的 `_comment`、`_gui_test_marker` |

**判断规则**：语义 handler 对"内容必需字段"严格（缺了就造不出文件）；对"描述字段"宽容；透传 handler 对一切都宽容（字节都在）。给 AI 的实操建议：

- 只写文档里列出的字段。
- 想加注释用 `_` 前缀（构建器忽略）。
- 不要改已有字段的类型（比如把 `blocks` 从数组写成字符串）。

## 6. 生成 → 构建的标准流程

```bash
# 1) 按 category 手册生成 scene.json
# 2) 结构校验（可选）
python -m fileobj tree scene.json
# 3) 按目标扩展名构建（自动选 handler）
python -m jsontool tran scene.json -o scene.docx
# 4) 自证
python -m fileobj roundtrip scene.docx
```

需要外接媒体时：

```bash
python -m jsontool external scene.json -o bundle.zip
```

低内存（大文件）加 `-M`。CLI/GUI/Web 三种入口共用同一套 handler，产物一致。

## 7. 分类手册

- `images.md` — 图片（像素/帧/ICO）
- `audio-video.md` — 音频 / 视频 / 2D 动画
- `anim3d.md` — 3D 视频场景
- `office.md` — Word / Excel / PowerPoint
- `other-docs.md` — 文本 / 标记 / 系统文件 / 归档 / PDF
- `3d.md` — 网格模型
- `sidefile.md` — 外接文件协议 v2（path/type/data + add 端口）
