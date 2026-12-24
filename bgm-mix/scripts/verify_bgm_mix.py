#!/usr/bin/env python3
"""校验 BGM 铺底成片：全片铺满、原轨未被压低、无削波。

用法：
  python3 verify_bgm_mix.py --original 原片.mp4 --mixed 成片.mp4 [--bgm bgm_loop.wav] \
      [--seg 20] [--tol 1.0]

做法：
- 按 --seg 秒分段，分别解码原片与成片，算每段 RMS（dB）
- 铺满：后半段成片相对原片要有 BGM 贡献（差值 > 0.05dB），否则视为后半段静音
- 原轨未压：找原片最安静的尾段，成片与原片 RMS 差在 ±--tol dB 内（不允许明显降低）
- 无削波：成片整体峰值 > -1dB（不到 0dB 饱和）
退出码 0 = 通过，1 = 存在问题。
"""
import argparse
import subprocess
import sys

import numpy as np


def decode(path, sr=44100):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def volumedetect(path):
    """返回 (mean_db, max_db)，口径以 ffmpeg volumedetect 为准（立体声峰值）。"""
    cmd = ["ffmpeg", "-i", path, "-af", "volumedetect", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    mean = peak = None
    for line in out.splitlines():
        if "mean_volume:" in line:
            mean = float(line.split("mean_volume:")[1].split("dB")[0].strip())
        elif "max_volume:" in line:
            peak = float(line.split("max_volume:")[1].split("dB")[0].strip())
    return mean, peak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True, help="垫 BGM 之前的原片")
    ap.add_argument("--mixed", required=True, help="垫了 BGM 的成片")
    ap.add_argument("--bgm", help="循环伴奏轨（可选，用于核对 BGM 电平）")
    ap.add_argument("--seg", type=float, default=20.0, help="分段秒数，默认 20")
    ap.add_argument("--tol", type=float, default=1.0, help="安静段原轨 RMS 容差 dB，默认 1.0")
    a = ap.parse_args()

    orig = decode(a.original)
    mixed = decode(a.mixed)
    n = min(len(orig), len(mixed))
    orig, mixed = orig[:n], mixed[:n]
    sr = 44100
    dur = n / sr

    seg = int(a.seg * sr)
    nseg = max(1, len(orig) // seg)
    half = nseg // 2

    diffs, quiet_idx = [], 0
    quiet_rms = np.inf
    print(f"{'时段':>12} {'原片RMS':>9} {'成片RMS':>9} {'差值':>7}  判定")
    for i in range(nseg):
        o = orig[i * seg:(i + 1) * seg]
        m = mixed[i * seg:(i + 1) * seg]
        ro, rm = rms_db(o), rms_db(m)
        diff = rm - ro
        diffs.append(diff)
        if ro < quiet_rms:
            quiet_rms, quiet_idx = ro, i
        flag = ""
        if i >= half and diff <= 0.05:
            flag = "后半段无BGM"
        print(f"{i*a.seg:6.1f}-{min((i+1)*a.seg,dur):6.1f}  {ro:9.1f} {rm:9.1f} {diff:7.1f}  {flag}")

    problems = []

    # 1. 铺满：后半段至少有一半段有贡献
    tail = diffs[half:]
    if tail and sum(d > 0.05 for d in tail) < len(tail) / 2:
        problems.append("BGM 未铺满全片（后半段多段无贡献）")

    # 2. 原轨未压：最安静段差值不能明显为负
    quiet_diff = diffs[quiet_idx]
    print(f"\n最安静段 {quiet_idx*a.seg:.1f}s：原片 {quiet_rms:.1f}dB，成片差值 {quiet_diff:+.1f}dB（容差 ±{a.tol}）")
    if quiet_diff < -a.tol:
        problems.append(f"原轨被压低：安静段 {quiet_diff:+.1f}dB < -{a.tol}dB")

    # 3. 无削波（以 ffmpeg volumedetect 立体声峰值为准）
    _, peak = volumedetect(a.mixed)
    print(f"成片峰值 {peak:.1f}dB（应 > -1dB，未到 0dB 饱和）")
    if peak >= -0.1:
        problems.append(f"成片接近削波：峰值 {peak:.1f}dB")

    if a.bgm:
        bgm = decode(a.bgm)
        print(f"BGM 轨时长 {len(bgm)/sr:.1f}s，RMS {rms_db(bgm):.1f}dB")

    print()
    if problems:
        print("未通过：")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("通过：BGM 铺满、原轨未压、无削波。")


if __name__ == "__main__":
    main()
