#!/usr/bin/env python3
"""按句子时间槽把多段配音拼成一条与视频等长的音轨。

spec.json:
{
  "duration": 142.7,
  "out": "vo.wav",
  "sample_rate": 44100,
  "units": [
    {"file": "vA1a.wav", "start": 0.34, "end": 12.52, "atempo": 1.10},
    {"file": "u45.wav",   "start": 27.5, "end": 35.00}
  ]
}

规则：
- 每段先按 atempo 预拉伸（可省），再硬性裁/补到 [start, end] 时长
- 尾部不够长则补静音；超出槽长会被裁掉并告警
- 每段加 30ms 淡入淡出，避免接缝爆音
- 重叠的段落相加混音
输出：单声道复制为立体声的 PCM16 WAV，长度 = duration。
"""
import argparse
import json
import math
import subprocess
import sys
import wave

import numpy as np


def decode(path, sr):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def atempo(x, factor, sr):
    if abs(factor - 1.0) < 1e-3:
        return x
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
           "-filter:a", f"atempo={factor:.4f}", "-f", "f32le", "-"]
    raw = subprocess.run(cmd, input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    args = ap.parse_args()
    with open(args.spec) as f:
        spec = json.load(f)

    sr = int(spec.get("sample_rate", 44100))
    dur = float(spec["duration"])
    out = spec.get("out", "vo.wav")
    fade = int(0.030 * sr)
    canvas = np.zeros(int(math.ceil(dur * sr)) + sr, dtype=np.float32)

    for i, u in enumerate(spec["units"]):
        start, end = float(u["start"]), float(u["end"])
        slot = end - start
        if slot <= 0.05:
            print(f"[skip] unit{i} slot too short: {slot:.2f}s", file=sys.stderr)
            continue
        x = decode(u["file"], sr)
        if "atempo" in u:
            x = atempo(x, float(u["atempo"]), sr)
        if len(x) > int(slot * sr):
            print(f"[warn] unit{i} {len(x)/sr:.2f}s > slot {slot:.2f}s, trimmed", file=sys.stderr)
            x = x[: int(slot * sr)]
        else:
            x = np.concatenate([x, np.zeros(int(slot * sr) - len(x), dtype=np.float32)])
        # 淡入淡出
        n = min(fade, len(x) // 2)
        if n > 0:
            x[:n] *= np.linspace(0, 1, n, dtype=np.float32)
            x[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
        s = int(round(start * sr))
        canvas[s : s + len(x)] += x

    peak = float(np.max(np.abs(canvas))) or 1.0
    if peak > 0.99:
        canvas *= 0.95 / peak

    pcm = (np.clip(canvas[: int(round(dur * sr))], -1, 1) * 32767).astype(np.int16)
    inter = np.empty(len(pcm) * 2, dtype=np.int16)
    inter[0::2] = pcm
    inter[1::2] = pcm
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(inter.tobytes())
    print(f"wrote {out}  {len(pcm)/sr:.2f}s  {sr}Hz  units={len(spec['units'])}")


if __name__ == "__main__":
    main()
