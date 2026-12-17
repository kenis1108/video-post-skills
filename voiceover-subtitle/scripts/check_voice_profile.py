#!/usr/bin/env python3
"""检查音色档案（voice-profile.yaml）是否配好。

用法：
    python3 scripts/check_voice_profile.py            # 自动找 ~/.config 真档案，找不到才用 skill 模板
    python3 scripts/check_voice_profile.py --profile my-voice.yaml

输出分三种：
    OK      —— 可以直接往下配音
    缺失/错误 —— 列出具体缺什么，agent 必须先把这些问用户，不许自己猜一个音色顶上
    （warning 不影响退出码，只提示风险）

退出码：0 = 可用，1 = 未配好。
"""
import argparse
import os
import sys

CLONE_KEYS = ("reference_source", "reference_start", "reference_end", "consent")
DESCRIBE_KEYS = ("describe_age", "describe_gender", "describe_accent",
                 "describe_pace", "describe_texture")
ALL_KEYS = ("name", "mode", "atempo", "notes") + CLONE_KEYS + DESCRIBE_KEYS


def load(path):
    """极简 key: value 解析，够用且不依赖 PyYAML。"""
    data = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or ":" not in stripped:
                continue
            key, _, val = line.partition(":")
            key = key.strip()
            if key not in ALL_KEYS:
                continue
            # 去掉引号外的行内注释
            out, in_quote = [], False
            for ch in val:
                if ch == '"':
                    in_quote = not in_quote
                if ch == "#" and not in_quote:
                    break
                out.append(ch)
            val = "".join(out).strip().strip('"').strip("'").strip()
            data[key] = val
    return data


def as_float(data, key, default=0.0):
    try:
        return float(data.get(key) or default)
    except ValueError:
        return default


def resolve(explicit):
    """档案查找顺序：--profile > ~/.config/… > skill 目录里的模板。"""
    skill = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "voice-profile.yaml")
    if explicit:
        return os.path.abspath(explicit), False
    user = os.path.join(os.path.expanduser("~"), ".config",
                        "video-voiceover-subtitle", "voice-profile.yaml")
    if os.path.exists(user):
        return os.path.abspath(user), os.path.exists(skill)
    return os.path.abspath(skill), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None,
                    help="默认自动找 ~/.config 下的真档案，找不到才用 skill 目录模板")
    args = ap.parse_args()

    path, shadowed = resolve(args.profile)
    print(f"音色档案: {path}")
    if shadowed:
        print("（skill 目录里的 voice-profile.yaml 是模板，不参与校验；改音色请改上面这个文件）")
    if not os.path.exists(path):
        print("[错误] 文件不存在")
        print("→ 先问用户要参考音色（参考音频 / 自录 / 只说风格）")
        print("→ 建档案：mkdir -p ~/.config/video-voiceover-subtitle && "
              "cp voice-profile.yaml ~/.config/video-voiceover-subtitle/")
        return 1

    data = load(path)
    missing, bad, warn = [], [], []

    if not data.get("name"):
        missing.append("name —— 音色名")

    mode = data.get("mode", "")
    if not mode:
        missing.append("mode —— clone（参考克隆）或 describe（描述式合成）")
    elif mode not in ("clone", "describe"):
        bad.append(f"mode='{mode}' 不认识，只能是 clone 或 describe")

    if mode == "clone" or (not mode and data.get("reference_source")):
        if not data.get("reference_source"):
            missing.append("reference_source —— 参考音频的本地路径或直链 URL")
        start, end = as_float(data, "reference_start"), as_float(data, "reference_end")
        dur = end - start
        if not data.get("reference_start") and not data.get("reference_end"):
            missing.append("reference_start / reference_end —— 截取的起止秒数")
        elif dur <= 0:
            if start == 0 and end == 0:
                missing.append("reference_start / reference_end —— 截取的起止秒数")
            else:
                bad.append(f"截取区间无效：{start}–{end}")
        elif dur < 1.5:
            bad.append(f"参考段只有 {dur:.1f}s，太短，克隆会不稳（建议 3–10s）")
        elif dur > 15:
            warn.append(f"参考段 {dur:.1f}s 偏长，>15s 克隆会漂，建议砍到 3–10s")
        c = data.get("consent", "")
        if not c:
            missing.append("consent —— self（自录）或 licensed（已授权）")
        elif c not in ("self", "licensed"):
            bad.append(f"consent='{c}' 只能是 self 或 licensed")

    if mode == "describe":
        filled = [k for k in DESCRIBE_KEYS if data.get(k)]
        if len(filled) < 3:
            miss = [k for k in DESCRIBE_KEYS if not data.get(k)]
            missing.append(f"描述字段至少填 3 项，还缺：{'、'.join(miss)}")

    try:
        at = float(data.get("atempo") or 1.0)
        if not 0.85 <= at <= 1.15:
            warn.append(f"atempo={at} 超出 0.85–1.15，建议改稿而不是硬拉")
    except ValueError:
        warn.append(f"atempo='{data.get('atempo')}' 不是数字，按 1.00 处理")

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
    print(f"  mode: {mode}")
    if mode == "clone":
        start, end = as_float(data, "reference_start"), as_float(data, "reference_end")
        print(f"  参考: {data.get('reference_source')}  {start:.1f}–{end:.1f}s ({end - start:.1f}s)  consent={data.get('consent')}")
    else:
        desc = "、".join(data[k] for k in DESCRIBE_KEYS if data.get(k))
        print(f"  描述: {desc}")
    print(f"  atempo: {data.get('atempo') or '1.00'}")
    if data.get("notes"):
        print(f"  notes: {data.get('notes')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
