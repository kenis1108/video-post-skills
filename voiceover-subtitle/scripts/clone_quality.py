#!/usr/bin/env python3
"""克隆音色客观质检：基频中位数 + 有声帧占比。

用法：
  python3 clone_quality.py --ref ref.wav --test gen.wav [--tol 15]

判读（老年男声参考经验值）：
- 中位基频偏差 ≤15Hz 视为同一音色；>30Hz 基本是换人/变性别
- 有声帧占比 <45% 说明生成里有大段静音或念崩
退出码 1 = 未通过。
"""
import argparse
import subprocess
import sys

import numpy as np


def decode(path, sr=16000):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def f0_stats(x, sr=16000, fmin=70, fmax=350):
    win, hop = int(0.040 * sr), int(0.010 * sr)
    lo, hi = int(sr / fmax), int(sr / fmin)
    f0s = []
    voiced = total = 0
    for s in range(0, len(x) - win, hop):
        fr = x[s : s + win]
        total += 1
        if np.sqrt(np.mean(fr ** 2)) < 1e-3:
            continue
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, "full")[win - 1 :]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        if len(seg) == 0:
            continue
        k = int(np.argmax(seg)) + lo
        if ac[k] / ac[0] < 0.45:
            continue
        f0s.append(sr / k)
        voiced += 1
    if not f0s:
        return None, 0.0
    return float(np.median(f0s)), voiced / max(total, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--tol", type=float, default=15.0)
    a = ap.parse_args()

    r_f0, r_v = f0_stats(decode(a.ref))
    t_f0, t_v = f0_stats(decode(a.test))
    if r_f0 is None or t_f0 is None:
        print(f"ref f0={r_f0} voiced={r_v:.0%} / test f0={t_f0} voiced={t_v:.0%}")
        print("FAIL: 无法估出基频，参考或生成音频无声/噪声")
        sys.exit(1)

    d = abs(t_f0 - r_f0)
    ok_f0 = d <= a.tol
    ok_v = t_v >= 0.45
    print(f"ref   f0={r_f0:6.1f}Hz  voiced={r_v:.0%}")
    print(f"test  f0={t_f0:6.1f}Hz  voiced={t_v:.0%}")
    print(f"delta={d:5.1f}Hz (tol {a.tol})  f0={'ok' if ok_f0 else 'FAIL'}  voiced={'ok' if ok_v else 'FAIL'}")
    if not (ok_f0 and ok_v):
        print("结论：丢弃重生成；若连续失败，请用户自录该段。")
        sys.exit(1)
    print("结论：可用")


if __name__ == "__main__":
    main()
