# 图片 JSON 写法

## 1. 两种形态

### A. 字节级（推荐，默认）

AI 只需给出 `native`（原文件 base64），构建时 **100% 还原**：

```jsonc
{
  "schema": 1,
  "kind": "image",
  "format": "png",
  "lossless": true,
  "meta": {
    "width": 8, "height": 5, "mode": "RGB", "pil_format": "PNG",
    "animated": false, "frames": 1,
    "size": 77, "sha256": "…"
  },
  "content": {
    "native": {"encoding": "base64", "data": "iVBORw0KGgo…", "size": 77}
  }
}
```

`content.pixels` 是可选的**像素视图**（`width/height/mode/data`），不写也能构建；写了只是给人/工具看。删掉 `native` 才会走像素重建（JPEG 等有损格式会降级）。

### B. 外接文件（媒体不在 JSON 里）

```jsonc
{
  "kind": "image", "format": "png", "lossless": true,
  "content": {
    "native": {"path": "files/photo.png", "type": "web",
               "data": "https://example.com/photo.jpg", "add": "jpg-png"}
  }
}
```

细节见 `sidefile.md`。`add="jpg-png"` 会把下载的 jpg 转成 png；`path` 写**目标扩展名**。

## 2. 支持格式与 kind

| 格式 | kind | 备注 |
|---|---|---|
| png/jpeg/gif/bmp/webp/tiff/tif | `image` | Pillow 像素；gif 多帧看 `meta.frames` |
| ico/cur | `image`（帧表） | `content.frames[]` 每项含 `width/height/bitcount/data`，build 自动重算目录项偏移 |
| svg | `markup` | 元素树在 `meta`，原文在 `content.text` |
| psd/dpx | `binary` | 无解码器时 base64 透传（有 Pillow 插件则可解） |

`format` 用规范名：`jpg → jpeg`、`tif → tiff`、`htm → html`。

## 3. 字段容忍度

| 字段 | 缺失/写错 |
|---|---|
| `kind` | **必填**，缺失直接 BuildError |
| `content.native` | 缺失 → 走 `content.pixels` 重建；两者都无 → 报错 |
| `meta.width/height/mode` | 缺失不报错，只影响预览摘要 |
| `lossless` | 只影响报告口径，不参与构建 |
| 未知字段 | 保留在对象里，构建时忽略 |

## 4. 常见错误

- **把 `data` 写成对象但没 `encoding`** → 用标准 blob 三件套 `{encoding, data, size}`。
- **base64 里带 `data:` 前缀** → 解 blob 会失败；前缀属于外接协议 `type=b64`，别混用。
- **ico 多帧改了尺寸没同步 meta** → 以 `content.frames[].width/height` 为准，build 读它。

## 5. 构建

```bash
python -m jsontool tran photo.json -o photo.png
python -m fileobj roundtrip photo.png
```

GUI：图片工具 → 图片转换 / 压缩 / 还原 / 长图切分 / 百宝箱。
