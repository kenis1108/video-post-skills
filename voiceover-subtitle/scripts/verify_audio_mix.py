#!/usr/bin/env python3
"""校验成片音轨里每一句口播都在位（逐句窗口归一化互相关）。

用法：
  python3 verify_audio_mix.py --video final.mp4 --voice vo.wav [--sr 16000] [--min-corr 0.6]

做法：
- 从 vo.wav 自动检测有声窗口（RMS 高于峰值 12%，窗口间隔 <0.3s 合并）
- 成片解码为单声道后，对每个窗口做归一化互相关，取峰值
- 低于 --min-corr 视为该句没进成片（或被人声干扰/音量过低）
退出码 0 = 全部通过，1 = 存在缺失句。
"""
import argparse
import subprocess
import sys

import numpy as np


def decode(path, sr):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def voiced_windows(x, sr, thresh_ratio=0.12, gap=0.30, min_len=0.25):
    hop = int(0.02 * sr)
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    peak = float(np.max(rms)) or 1.0
    mask = rms > peak * thresh_ratio
    windows, start = [], None
    gap_frames = int(gap / 0.02)
    silent = 0
    for i, m in enumerate(mask):
        if m:
            if start is None:
                start = i
            silent = 0
        else:
            if start is not None:
                silent += 1
                if silent > gap_frames:
                    end = i - silent + 1
                    windows.append((start * 0.02, end * 0.02))
                    start, silent = None, 0
    if start is not None:
        windows.append((start * 0.02, len(mask) * 0.02))
    return [(a, b) for a, b in windows if b - a >= min_len]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--sr", type=int, default=16000)
    ap.add_argument("--min-corr", type=float, default=0.6)
    a = ap.parse_args()

    v = decode(a.video, a.sr)
    g = decode(a.voice, a.sr)
    n = min(len(v), len(g))
    v, g = v[:n], g[:n]

    bad = []
    for s, e in voiced_windows(g, a.sr):
        i, j = int(s * a.sr), int(e * a.sr)
        x, y = v[i:j], g[i:j]
        if len(y) < a.sr // 10:
            continue
        c = float(np.correlate(x, y, "valid").max() / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
        flag = "ok" if c >= a.min_corr else "MISSING"
        print(f"{s:7.2f}-{e:7.2f}  {e-s:5.1f}s  corr={c:.3f}  {flag}")
        if c < a.min_corr:
            bad.append((s, e, c))

    print(f"\nwindows={len(voiced_windows(g, a.sr))}  failed={len(bad)}  min_corr={a.min_corr}")
    if bad:
        print("缺失或异常句：", ", ".join(f"{s:.1f}-{e:.1f}({c:.2f})" for s, e, c in bad))
        sys.exit(1)


if __name__ == "__main__":
    main()
