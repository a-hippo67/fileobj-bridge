# 音频 / 视频 / 动画 JSON 写法

## 1. WAV（采样级，字节级保真）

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

`data` 是**原始 PCM 字节**（无 WAV 头），build 会按 `channels/sample_rate/bits` 重新封头。`bits` 只支持 8/16；非 PCM 压缩格式走下面透传。

## 2. MP3 / FLAC / AAC / Ogg 系

| 格式 | kind | 内容 |
|---|---|---|
| mp3 | `audio-stream` | `content.data` + `meta.id3v1`（title/artist/album/year/comment/genre） |
| flac/aac | `audio-stream` 或 `binary` | tag 解析后原字节透传 |
| ogg/oga/opus/ogv | `ogg-pages` | `content.pages[]`：`seq/granule/serial/header_type/segments/data` |

Ogg 的 `build` 会**重算每页 CRC**（poly 0x04c11db7 不反射），所以改 payload 后仍合法。注意：段表是解析时固化的，**等长**替换没问题，变长需要同时改 `segments`。

## 3. MIDI

`kind: "midi"`，`content.tracks[]` 是 MThd/MTrk 事件列表；无事件解析器时用 `content.data` 透传。

## 4. 视频（容器 box 级）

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

mp4/mov/webm/avi/mkv/flv 都走这个形态。**保留 `content.data` 才能字节级还原**；删掉它只剩 box 描述，build 会失败或降级。

## 5. 动画场景（jsontool.anim，不是 fileobj 对象）

这是**另一套 schema**，直接给 `python -m jsontool anim scene.json -o demo.html` 用。顶层不是 `kind`，是：

```jsonc
{
  "kind": "anim",
  "version": 1,
  "stage": {"width": 960, "height": 540, "bg": "#ffffff"},
  "sprites": [
    {"id": "title", "type": "text", "text": "1+2=?", "x": 480, "y": 70,
     "size": 34, "fill": "#2d3748", "anchor": "middle"},
    {"id": "apple", "type": "circle", "x": 200, "y": 300, "r": 40, "fill": "#e74c3c"},
    {"id": "box", "type": "rect", "x": 300, "y": 260, "w": 80, "h": 80, "rx": 8},
    {"id": "arrow", "type": "path", "d": "M 10 80 L 180 80", "stroke": "#333", "sw": 3},
    {"id": "pic", "type": "image", "asset": "apple", "x": 400, "y": 200, "w": 64, "h": 64}
  ],
  "timeline": [
    {"at": 0.2, "do": "say", "target": "title", "text": "同学们好！"},
    {"at": 1.6, "do": "move", "target": "apple", "to": [300, 300], "dur": 0.9, "ease": "out"},
    {"at": 2.6, "do": "highlight", "target": "box", "dur": 1.2, "amp": 6},
    {"at": 4.0, "do": "shake", "target": "apple", "dur": 1.0, "amp": 10, "freq": 10}
  ],
  "assets": {
    "apple": {"path": "files/apple.png", "type": "web", "data": "https://…"}
  }
}
```

**动作表**：`say / tts / goto / move / rotate / scale / fade / show / hide / highlight / shake / bg / sound`。`at` 是起始秒，`dur` 是持续秒。

**fx 元组规范顺序** `(do, t0, t1, amp, freq)`——`shake` 的 `freq` 默认 7Hz，`amp` 是像素振幅。别把顺序写反，否则 HTML 引擎会解出 NaN 导致乱振（这个坑已经修过，但写 JSON 时仍按规范来）。

**assets 的媒体**用外接节点（`path/type/data`），可用 `b64/data/url` 老写法兼容，但推荐新协议。

导出：

```bash
python -m jsontool anim scene.json -o demo.html
python -m jsontool anim scene.json --gif preview.gif --fps 12
python -m jsontool anim scene.json --mp4 demo.mp4 --fps 24   # 带 TTS 旁白音轨
```

## 6. 容错

- WAV 参数与数据长度不一致 → build 报错（不会自动补静音）。
- 动画 `sprites[].id` 重复 → 后一个覆盖前一个，不报错。
- 动画动作 target 指向不存在的 id → 该动作被忽略，不报错。
- `timeline` 内动作按 `at` 排序，乱序写会自动排序。
