# 音频 / 视频 / 2D 动画 JSON 写法

本篇覆盖：WAV（采样级）、mp3/flac/aac/ogg（流级）、MIDI、视频容器（box 级）、以及 `kind=anim` 的 2D 动画场景。3D 视频见 `anim3d.md`。

## 1. WAV（`kind=audio-pcm`，采样级）

```jsonc
{
  "kind": "audio-pcm", "format": "wav", "lossless": true,
  "content": {
    "channels": 2,
    "sample_rate": 22050,
    "bits": 16,
    "codec": "pcm_s16le",
    "compression": "NONE",
    "data": {"encoding": "base64", "data": "…", "size": 4000},
    "duration_seconds": 0.045
  }
}
```

**字段语义（全部参与构建）**：

| 字段 | 类型 | 语义 | 默认 |
|---|---|---|---|
| `channels` | int | 声道数 | 必填 |
| `sample_rate` | int | 每声道每秒采样数 | 必填 |
| `bits` | int | 位深，只认 **8/16**（8 无符号、16 有符号小端） | 16 |
| `codec` | str | 描述用 | `pcm_s16le` |
| `compression` | str | 描述用 | `NONE` |
| `data` | blob | **原始 PCM 字节（无 WAV 头）**；也可为外接节点 | 必填 |
| `duration_seconds` | float | 描述用；build 不读，按字节量重算 | 可省 |

**校验**：`data` 长度必须能被 `channels × bits/8` 整除，且 ≥ 1 帧；不一致 → 严格报错（不会自动补静音）。
**字节级保真路径**：若对象里有 `native`（WAV 整文件 base64），优先透传整个文件，上面字段只是视图。`load` 一律产生采样级视图 + `native` 双份。

## 2. MP3 / FLAC / AAC（`kind=audio-stream`）

| 格式 | kind | 内容 |
|---|---|---|
| mp3 | `audio-stream` | `content.data`（整文件 blob）+ `meta.id3v1`（title/artist/album/year/comment/genre） |
| flac/aac | `audio-stream` 或 `binary` | tag 解析后原字节透传 |

改 tag 的正确姿势：`meta.id3v1` 是**解析视图**，改它不回写；要改就改 `content.data` 的字节，或用 GUI 编码工具后重新导出。

## 3. Ogg 家族（`kind=ogg-pages`）

ogg/oga/opus/ogv 解析成页级对象：

```jsonc
"content": {
  "pages": [
    {"seq": 0, "granule": 0, "serial": 1234567,
     "header_type": 2, "segments": [27, 255, 12], "data": "…base64…"}
  ]
}
```

| 字段 | 语义 |
|---|---|
| `seq` | 页序号 |
| `granule` | 64 位 granule position（时间戳/样本位置） |
| `serial` | 逻辑流序列号（同一流各页相同） |
| `header_type` | 位标志：0x01 延续、0x02 BOS、0x04 EOS |
| `segments` | 段表：每段字节数（每段 1–255） |
| `data` | 页 payload（所有段拼接） |

build 会**重算每页 CRC**（poly 0x04c11db7 不反射），所以改 payload 后仍合法。注意：段表是解析时固化的，**等长**替换没问题，变长需要同时改 `segments`（每段 ≤255 字节，最后一段可以 <255）。

## 4. MIDI（`kind=midi`）

`content.tracks[]` 是 MThd/MTrk 块列表（每块含头与原始事件字节）；无事件级解析时 `content.data` 透传整文件。两条路径都字节级。

## 5. 视频（`kind=container-boxes`，容器 box 级）

```jsonc
{
  "kind": "container-boxes", "format": "mp4", "lossless": true,
  "meta": {"brand": "isom", "boxes": ["ftyp", "mdat", "moov"], "largest_box": "mdat"},
  "content": {
    "boxes": [{"type": "ftyp", "size": 24, "offset": 0, "payload": "…"}, …],
    "data": {"encoding": "base64", "data": "…", "size": 1172}
  }
}
```

mp4/mov/webm/avi/mkv/flv 都走这个形态。字段语义：

- `content.data`：**整文件字节**。存在 → 字节级还原（`boxes` 仅是视图）。
- `content.boxes`：box 遍历视图。`type` 四字符码、`size` 含 8 字节头、`offset` 文件内偏移、`payload` base64。大 box 的 payload 可能截断（`truncated: true`）。
- `meta.brand`：ftyp 的 major brand。

**删掉 `content.data` 后没有重建路径**——box 视图不足以重编码视频，build 会报错或降级为描述对象。这是有意的诚实行为：视频重编码交给动画管线（anim/anim3d + ffmpeg），不做伪重建。

## 6. 2D 动画场景（`kind=anim`，jsontool 管线，非 fileobj）

这是**另一套 schema**，直接给 `python -m jsontool anim scene.json -o demo.html` 用。顶层：

```jsonc
{
  "kind": "anim",
  "version": 1,
  "stage": {"width": 960, "height": 540, "bg": "#ffffff"},
  "sprites": [ … ],
  "timeline": [ … ],
  "assets": { … }
}
```

### 6.1 sprites（每个对象一项）

| type | 必填字段 | 可选字段 | 语义 |
|---|---|---|---|
| `text` | `text` | `x,y,size,fill,anchor(start/middle/end)` | 文字精灵 |
| `circle` | `x,y,r` | `fill,stroke,sw` | 圆 |
| `rect` | `x,y,w,h` | `rx,fill,stroke,sw` | 圆角矩形 |
| `path` | `d`（SVG path） | `stroke,sw,fill` | 路径 |
| `image` | `asset`（assets 键名） | `x,y,w,h` | 位图精灵 |

`id` 是 timeline 的 target；重复 id 后者覆盖前者（不报错）。

### 6.2 timeline（动作表）

每项：`{"at": 起始秒, "do": 动作, "target": 精灵 id, …}`。按 `at` 自动排序，乱序写没问题。

| do | 专用字段 | 语义 |
|---|---|---|
| `say` / `tts` | `text` | TTS 旁白（Windows SAPI5 离线合成），进音轨 |
| `goto` | `to:[x,y]`, `dur` | 瞬移（dur>0 则插值） |
| `move` | `to:[x,y]`, `dur`, `ease` | 平移 |
| `rotate` | `to:deg`, `dur` | 旋转 |
| `scale` | `to:factor`, `dur` | 缩放 |
| `fade` | `to:0..1`, `dur` | 透明度 |
| `show` / `hide` | — | 显隐 |
| `highlight` | `dur`, `amp` | 高亮脉冲（amp = 光圈像素） |
| `shake` | `dur`, `amp`, `freq` | 振动；amp 像素振幅，freq Hz（默认 7） |
| `bg` | `to:"#hex"` | 换背景 |
| `sound` | `asset` | 播放 assets 里的音频 |

`ease` 取 `linear / in / out / inout`。`at` 是场景时间轴秒。

**fx 元组规范顺序** `(do, t0, t1, amp, freq)`——这是 HTML 引擎内部约定；JSON 里写字段名即可，别按位置写数组。

### 6.3 assets

媒体用外接节点（`path/type/data`），老 `b64/data/url` 写法兼容但推荐新协议，见 `sidefile.md`。

### 6.4 导出

```bash
python -m jsontool anim scene.json -o demo.html
python -m jsontool anim scene.json --gif preview.gif --fps 12
python -m jsontool anim scene.json --mp4 demo.mp4 --fps 24   # 带 TTS 旁白音轨
```

## 7. 容错

- WAV 参数与数据长度不一致 → build 报错（不会自动补静音）。
- 动画 `sprites[].id` 重复 → 后一个覆盖前一个，不报错。
- 动画动作 target 指向不存在的 id → 该动作被忽略，不报错。
- `timeline` 内动作按 `at` 排序，乱序写会自动排序。
- 视频 `content.data` 缺失 → 不重建（见第 5 节）。
