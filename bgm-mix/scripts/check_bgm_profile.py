#!/usr/bin/env python3
"""检查 BGM 档案（bgm-profile.yaml）是否配好。

用法：
    python3 scripts/check_bgm_profile.py            # 自动找 ~/.config 真档案，找不到才用 skill 模板
    python3 scripts/check_bgm_profile.py --profile my-bgm.yaml

输出分三种：
    OK      —— 可以直接往下垫 BGM
    缺失/错误 —— 列出具体缺什么，agent 必须先问用户，不许自己挑音乐凑
    （warning 不影响退出码，只提示风险）

退出码：0 = 可用，1 = 未配好。
"""
import argparse
import os
import sys

KEYS = ("name", "source", "remove_vocal", "scene", "segment_start", "segment_end",
        "gain", "loop", "fade_in", "fade_out", "keep_original", "notes")
SCENES = ("Music", "Audio", "Drama", "Narrate")


def load(path):
    """极简 key: value 解析，够用且不依赖 PyYAML。"""
    data = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            stripped = raw.rstrip("\n").strip()
            if not stripped or stripped.startswith("#") or ":" not in stripped:
                continue
            key, _, val = raw.partition(":")
            key = key.strip()
            if key not in KEYS:
                continue
            out, in_quote = [], False
            for ch in val:
                if ch == '"':
                    in_quote = not in_quote
                if ch == "#" and not in_quote:
                    break
                out.append(ch)
            data[key] = "".join(out).strip().strip('"').strip("'").strip()
    return data


def as_float(data, key, default=0.0):
    try:
        return float(data.get(key) or default)
    except ValueError:
        return default


def as_bool(val):
    return str(val).strip().lower() in ("true", "1", "yes", "on")


def resolve(explicit):
    """档案查找顺序：--profile > ~/.config/… > skill 目录里的模板。"""
    skill = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bgm-profile.yaml")
    if explicit:
        return os.path.abspath(explicit), False
    user = os.path.join(os.path.expanduser("~"), ".config",
                        "bgm-mix", "bgm-profile.yaml")
    if os.path.exists(user):
        return os.path.abspath(user), os.path.exists(skill)
    return os.path.abspath(skill), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None,
                    help="默认自动找 ~/.config 下的真档案，找不到才用 skill 目录模板")
    args = ap.parse_args()

    path, shadowed = resolve(args.profile)
    print(f"BGM 档案: {path}")
    if shadowed:
        print("（skill 目录里的 bgm-profile.yaml 是模板，不参与校验；换曲子请改上面这个文件）")
    if not os.path.exists(path):
        print("[错误] 文件不存在")
        print("→ 先问用户要 BGM 来源（本地音频/视频或直链）")
        print("→ 建档案：mkdir -p ~/.config/bgm-mix && cp bgm-profile.yaml ~/.config/bgm-mix/")
        return 1

    data = load(path)
    missing, bad, warn = [], [], []

    if not data.get("name"):
        missing.append("name —— BGM 名字")

    if not data.get("source"):
        missing.append("source —— BGM 来源的本地路径或直链 URL")

    rv = str(data.get("remove_vocal", "true")).strip().lower()
    if rv and rv not in ("true", "false", "1", "0", "yes", "no"):
        bad.append(f"remove_vocal='{rv}' 只能是 true 或 false")

    scene = data.get("scene", "")
    if scene and scene not in SCENES:
        bad.append(f"scene='{scene}' 不在 {SCENES} 内")

    start, end = as_float(data, "segment_start"), as_float(data, "segment_end")
    if start or end:
        if end <= start:
            bad.append(f"选段区间无效：{start:g}–{end:g}（要 end > start，或都留 0 用整段）")
        elif end - start > 120:
            warn.append(f"选段 {end-start:.0f}s 偏长，建议 20–40s 节拍稳定段循环")

    gain = as_float(data, "gain", 0.18)
    if not 0.05 <= gain <= 0.5:
        warn.append(f"gain={gain:g} 超出 0.05–0.5，垫底可能太轻或盖过口播")

    fi, fo = as_float(data, "fade_in", 1.5), as_float(data, "fade_out", 3.0)
    if fi < 0 or fo < 0:
        bad.append("fade_in / fade_out 不能为负")

    for w in warn:
        print(f"[提示] {w}")

    if missing or bad:
        for m in missing:
            print(f"[缺失] {m}")
        for b in bad:
            print(f"[错误] {b}")
        print(f"→ 未配好（缺 {len(missing)} 项 / 错 {len(bad)} 项）：先按上面这几项问用户，拿到答案写回档案，再跑一次")
        return 1

    print("OK")
    print(f"  name: {data.get('name')}")
    print(f"  source: {data.get('source')}")
    print(f"  去人声: {as_bool(rv)}  scene: {scene or 'Music'}  gain: {gain:g}  循环: {as_bool(data.get('loop', 'true'))}")
    if start or end:
        print(f"  选段: {start:g}–{end:g}s")
    if data.get("notes"):
        print(f"  notes: {data.get('notes')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
