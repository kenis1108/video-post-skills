# mediakit-cli 常用命令（本流程实测参数）

> 这一套命令是作者环境里的默认实现。换成自己的工具链时（whisper / edge-tts / ffmpeg amix 等），把这里的命令换成等价物即可，SKILL.md 里的流程不变。

所有命令返回 `task_id`，需轮询：
```bash
mediakit-cli shared query-task --task-id <task_id>
```
状态 `completed` 后取 `video_url` / `audio_url`；`running` 继续等（mux/字幕 3–6 分钟正常）。

## 探测
```bash
mediakit-cli video probe-video-metadata --video-url <video>
mediakit-cli audio probe-audio-metadata --audio-url <audio>
```

## ASR（判断原声有无口播 + 生成字幕时间戳）
```bash
mediakit-cli video asr-subtitles --video-url <video> --language cmn-Hans-CN
mediakit-cli video asr-subtitles --audio-url <audio.wav> --language cmn-Hans-CN
```
必须先确认视频有 `audio_stream_meta` 才可传 `--video-url`。

## 音频
```bash
mediakit-cli editing extract-audio --video-url <video> --format wav
mediakit-cli editing trim-audio --audio-url <audio> --start-time 0.2 --end-time 6.9 --format wav
mediakit-cli editing adjust-audio-speed --audio-url <audio> --speed 1.10 --format wav
mediakit-cli editing concat-audio --audio-urls '[a.wav,b.wav]' --format wav
mediakit-cli editing mix-audio ...   # 多轨同时混（人声+音乐），非首尾拼接
```

## 混音（保留原声，不 ducking）
```bash
mediakit-cli editing mux-audio-video \
  --video-url <video> --audio-url <vo.wav> --is-audio-reserve true
```
- `--is-audio-reserve true`（默认）：新音频与原音轨**混音**，原声不降
- `--is-audio-reserve false`：替换原音轨
- `--is-video-audio-sync true --sync-mode video --sync-method trim`：以视频时长为准裁音频（脚本已保证等长，一般不用）

ffmpeg 等价写法，不想装 mediakit 时可用：
```bash
ffmpeg -y -i in.mp4 -i vo.wav -filter_complex "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=0" -c:v copy out.mp4
```

## 字幕
```bash
mediakit-cli editing add-subtitle-to-video \
  --video-url <muxed_video> \
  --subtitles @subtitles.json \
  --subtitle-font-size 38 \
  --subtitle-pos-preset lower_third \
  --subtitle-font-type sy_black \
  --subtitle-font-color "#FFFFFFFF"
```
`subtitles.json`：
```json
[{"subtitle_text":"左边盏灯不亮","start_time":0.30,"end_time":3.40}]
```
- 竖屏用 `lower_third`（pos_y 70%），横屏用 `bottom_center`（pos_y 85%）
- 字号上限：区域高度 = 视频高 × 10%；单行宽度 = 视频宽 × 80%
- 也可用 `--subtitle-url @a.srt` 直接吃 SRT

ffmpeg 等价写法（ ASS 字幕）：
```bash
ffmpeg -y -i in.mp4 -vf "ass=subs.ass" -c:a copy out.mp4
```

## 其他可用命令（按需）
`crop-video` `rotate-video` `flip-video` `concat-video` `stitch-video` `apply-video-filter` `apply-camera-motion` `adjust-video-volume` `fade-audio` `fade-video-audio` `extract-animated-image` `separate-voice`（人声/音乐/音效分轨）

## 交付
产物 URL 直接给用户；本地副本用 `curl -sL -o out.mp4 <url>` 落地后再交付。
