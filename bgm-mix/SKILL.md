---
name: bgm-mix
display_name: "BGM 提取与铺底"
description: 给已有口播和原生环境声的成片垫背景音乐：从指定音频/视频里提取 BGM，按配置去人声留伴奏，挑节奏合适的段落全片循环铺底，低电平垫底且不遮挡原生环境音和口播。适用于用户给一段音乐要求"提取出来当 BGM / 配个背景音乐 / 垫个曲子 / 把这首加进片子"的场景。BGM 源为空时先向用户索要；不负责配口播（见 video-voiceover-subtitle）和多段拼接（见 video-concat-transition）。
---

# BGM 提取与铺底

在**保留成片原有口播和环境声**的前提下，把一段背景音乐低电平垫到全片。BGM 是氛围垫底，不是主角；口播、工具声等主体声音不能被压。

## 前置假设（先确认，不要默认）

| 事项 | 默认 | 需确认 |
|---|---|---|
| 原轨 | 口播 + 环境声满增益保留，一点不压低 | 用户要压环境声时另议 |
| 人声 | 源曲带歌词时默认去人声、只留伴奏 | 用户明确要保留原唱人声时才留 |
| 铺底 | 全片铺满，首尾淡入淡出 | 用户只要片段段垫乐时按区间来 |
| BGM 源 | 读 `bgm-profile.yaml` | 源为空/缺项 → 先问用户，**禁止随便挑一段音乐凑** |
| 音量 | 伴奏低电平垫底，低于原轨主体 | 用户反馈太轻/太重再调增益 |

## 流程

### 0. 确认 BGM 档案（空则先问）

BGM 参数由 `bgm-profile.yaml` 决定。**真档案放 `~/.config/bgm-mix/bgm-profile.yaml`**（skill 目录里那份是模板，更新 skill 会被覆盖，也可能被误提交，不要在仓库目录里填）。先跑自检：

```bash
python3 scripts/check_bgm_profile.py            # 自动找 ~/.config 真档案，找不到才回退模板
python3 scripts/check_bgm_profile.py --profile x.yaml
```

自检拦下缺项时，先问用户要 BGM 来源，拿到答案写回档案、自检通过后再往下走。成片验收用 `scripts/verify_bgm_mix.py`，口径见 [references/bgm-recipe.md](references/bgm-recipe.md)。

### 1. 探测源素材

记时长、声道、采样率、是否有人声：

```bash
ffprobe -v error -show_entries format=duration \
  -show_entries stream=channels,channel_layout,sample_rate -of default=noprint_wrappers=1 <源>
```

源可能是带画面的音乐视频（歌词字幕在画面上），也可能是纯音频。先判断音频里有没有人声：跑 ASR 看歌词是否成句；成句即视为带人声，默认走第 2 步去人声。

### 2. 先判声道，再决定怎么去人声

**不要一上来就用左右相减消人声**。先算左右声道相关性：

- `corr(L,R) ≈ 1.0`（且左右 RMS 相同）：源是单声道复制成双声道，中置相减会把伴奏一起消掉（整轨归零），**相减无效**。
- 真立体声：中置消人声才可能保留部分两侧伴奏。

抖音提取的曲子大多是单声道复制，直接走 AI 分轨最稳：

```bash
mediakit-cli audio separate-voice --audio-url <wav> --scene Music --output-format wav
```

返回 `background_audio_url`（伴奏）和 `voice_audio_url`（人声），取伴奏轨。下载短链用 `curl -L --retry 3`，下完 ffprobe 核对时长，避免截断。

> AI 分轨后伴奏常残留极少量哼唱/伴唱，ASR 只抓到零散片段属正常；低音量铺底听不出来，不必反复重分。

### 3. 挑节奏合适的段落

分段扫伴奏能量（每 10–30s 一段 RMS），挑饱满、节拍稳、避开开头人声残留区的一段（通常 20–40s）。段内节拍循环，首尾相接接缝最小。

### 4. 循环铺满全片（关键，别踩后半静音的坑）

**先把选段用 `aloop` 铺成独立全长轨，再混入成片**。不要用 `-stream_loop` 配合滤镜内 `atrim` —— 实测组合会导致伴奏只播第一段、后半段静音到底。

```bash
ffmpeg -i bgm.wav -af "atrim=<seg_start>:<seg_end>,asetpts=PTS-STARTPTS,\
aloop=loop=-1:size=10000000,atrim=0:<成片时长>,asetpts=PTS-STARTPTS" \
-ac 2 -ar 44100 bgm_loop.wav
```

`size` 是样本数，按成片时长给足（1000 万 ≈ 226s @44100）。

### 5. 低增益混入，保留原轨

混音必须 `amix normalize=0`（满增益相加），原轨不会被平分压低；BGM 单独走低增益，首尾淡入淡出：

```bash
ffmpeg -y -i <成片.mp4> -i bgm_loop.wav -filter_complex \
"[1:a]volume=<gain>,afade=t=in:st=0:d=<fade_in>,afade=t=out:st=<成片时长-fade_out>:d=<fade_out>[bg];\
 [0:a][bg]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]" \
-map 0:v -map "[aout]" -c:v copy -c:a aac -ar 44100 -ac 2 -b:a 128k out.mp4
```

- `gain` 取 0.15–0.25 线性增益；BGM 绝对电平应低于原轨主体。
- 视频流 `-c:v copy`，不二次转码，保画质。

### 6. 验收

- **铺满**：分段（每 20–30s）算原片、成片 RMS 差值，后半段差值不能为 0；为 0 说明循环又断了。
- **原轨未压**：取无口播的安静尾段，与原片同区间比 RMS，差异 ±1dB 内；`amix normalize=0` 保证原轨满增益。
- **无削波**：整体 `max_volume` > -1dB，不到 0dB 饱和。
- 跑验收脚本：

```bash
python3 scripts/verify_bgm_mix.py --original <原片.mp4> --mixed <成片.mp4> --bgm bgm_loop.wav
```

## 边界

- BGM 垫底不抢主体：口播密集段不靠 BGM 抬音量，环境瞬态（敲击、拧螺丝）不被盖。
- 去人声是分离伴奏，不是消音降噪；残留伴唱如实告知。
- 不替换原轨：成片原有口播、环境声都保留，BGM 只叠加。
- 版权合规由用户把关：他人音乐作为 BGM 公开发布前，确认平台曲库或授权范围。
