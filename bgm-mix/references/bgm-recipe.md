# BGM 提取与铺底参考

> 配套 `bgm-mix/SKILL.md`。下面是实测可用的 ffmpeg / mediakit 口径和踩坑记录。

## 1. 探测与声道判定

探测时长、声道、采样率：

```bash
ffprobe -v error -select_streams a:0 \
  -show_entries stream=channels,channel_layout,sample_rate -of default=noprint_wrappers=1 <源>
```

算左右声道相关性，判断能不能中置消人声（numpy）：

```python
import wave, numpy as np
w = wave.open(path); n = w.getnframes()
d = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32).reshape(-1, 2)
l, r = d[:, 0], d[:, 1]
corr = np.corrcoef(l, r)[0, 1]
print("corr(L,R)=", round(corr, 3))
```

- `corr ≈ 1.0`：单声道复制成双声道，中置相减（`pan=stereo|c0=FL-FR|c1=FR-FL`）会把伴奏一起消掉，整轨接近静音（mean -90dB 以下），**不要用相减法**，直接 AI 分轨。
- 真立体声（corr 明显小于 1）：才考虑中置消人声保留两侧伴奏。

## 2. AI 分轨（去人声）

```bash
mediakit-cli audio separate-voice --audio-url <wav> --scene Music --output-format wav
```

- 命令在 `audio` 分组（不是 `editing`）。
- 返回 `background_audio_url`（伴奏）+ `voice_audio_url`（人声），取伴奏。
- 异步任务：`mediakit-cli shared query-task --task-id <id>`，轮询到 `completed`。
- 下载：`curl -L --retry 3 -o bgm.wav <url>`；下完 `ffprobe` 核对时长，短链可能截断。

残留检查：对伴奏跑 ASR，若只有零散哼唱/伴唱、没有成句歌词，低音量铺底可接受。

## 3. 分段挑段

```python
# 每 10s 一段 RMS，挑饱满段
seg = 10.0; L = int(sr * seg)
for i in range(len(d)//L):
    x = d[i*L:(i+1)*L]
    rms = 20*np.log10(np.sqrt((x**2).mean()) + 1e-9)
```

避开开头人声残留区；选节拍稳、首尾接缝小的 20–40s 段。

## 4. 循环铺满（避免后半静音）

### 踩过的坑（错误写法）

`-stream_loop -1` + 滤镜内 `atrim` 组合：伴奏只播完第一段就静音到底，后半段 RMS 差值全 0。不要用。

### 正确：先 aloop 成独立全长轨

```bash
ffmpeg -i bgm.wav -af "atrim=<seg_start>:<seg_end>,asetpts=PTS-STARTPTS,\
aloop=loop=-1:size=10000000,atrim=0=<成片时长>,asetpts=PTS-STARTPTS" \
-ac 2 -ar 44100 bgm_loop.wav
```

- `size` 单位是样本数：44100 × 时长秒数，留富余。
- 生成后分段复测伴奏 RMS，后半段不能是静音。

## 5. 混入成片（保留原轨）

```bash
ffmpeg -y -i <成片.mp4> -i bgm_loop.wav -filter_complex \
"[1:a]volume=0.18,afade=t=in:st=0:d=1.5,afade=t=out:st=<成片时长-3>:d=3[bg];\
 [0:a][bg]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]" \
-map 0:v -map "[aout]" -c:v copy -c:a aac -ar 44100 -ac 2 -b:a 128k out.mp4
```

- `amix normalize=0`：两路满增益相加，原轨不被平分压低（默认 normalize=1 会压约 -6dB）。
- BGM 增益 0.15–0.25；先按 0.18 试，听感偏轻再上调。
- 视频 `-c:v copy`，不二次转码。

## 6. 验收口径

配置先自检：

```bash
python3 scripts/check_bgm_profile.py
```

成片分段 RMS 对比：

| 项 | 判据 |
|---|---|
| 铺满 | 分段 RMS 差值后半段不为 0；全片每段都有 BGM 贡献 |
| 原轨未压 | 无口播安静尾段，原片 vs 成片 RMS 差 ±1dB 内 |
| 无削波 | 整体 `max_volume` > -1dB，不到 0dB |
| BGM 电平 | 伴奏绝对电平低于原轨主体；口播/工具瞬态不被盖 |

分段 RMS 对比脚本见 `scripts/verify_bgm_mix.py`，配置自检见 `scripts/check_bgm_profile.py`。

## 7. 常见问题

- **后半段没音乐**：循环没生效，回到第 4 步用 aloop 独立轨重做。
- **BGM 太轻听不见**：调高 `gain`，或换更饱满的选段。
- **歌词还能听见**：分轨残留，确认 `remove_vocal: true` 且取的是 `background_audio_url`；残留哼唱在低增益下可接受，仍明显就重分一次。
- **混音后整体发闷/削波**：检查是否误用 `normalize=1`；BGM 增益别叠加过高。
