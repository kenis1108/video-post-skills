# 参考音色克隆：流程与失败判据

目标：让配音听起来就是用户点名的那个人（配音员、某位博主、或用户自己）。换成谁都一样 —— 音色只从 `voice-profile.yaml` 来，流程不认具体是谁。

> 合规前置：`consent` 必须先填（`self` 自录 / `licensed` 已授权）。参考音频若来自他人视频，先确认授权；要公开发布的内容建议改用自录音色，不要在产物里指认具体账号。

## 0. 先过自检

```bash
python3 scripts/check_voice_profile.py
```

`[缺失]` 里只要出现 `reference_source`，就**停在这里**：先问用户要参考音频（3–10 秒纯人声、本地文件或直链），拿到再写回档案。不要自己从别处找素材凑一个。

## 1. 取参考音频

参考素材常是整条视频，但真正有目标音色的可能只有开头一句 —— 档案里写的 `reference_start` / `reference_end` 就是这一步要的。

```bash
# 先整段提取
mediakit-cli editing extract-audio --video-url "$reference_source" --format wav
# 再截出档案里指的那几秒
mediakit-cli editing trim-audio --audio-url ref.wav \
  --start-time "$reference_start" --end-time "$reference_end" --format wav
```

参考段 3–10 秒最佳；太长（>15s）反而让克隆漂移。截完用 `probe-audio-metadata` 确认时长，再喂克隆接口。

## 2. URL 必须用直链

平台短链（如 `https://aka.doubaocdn.com/s/<id>`）是 302 跳转，克隆接口会报：

```
failed to read reference audio Content-Type
```

解法：
```bash
curl -sIL "https://aka.doubaocdn.com/s/<id>" | grep -i -E "^(location|content-type)"
curl -sL -o ref.wav "<Location 指向的直链>"
```
直链的 content-type 应为 `audio/wav` / `video/mp4`。若目标接口只吃本地路径，直接传本地文件即可绕过。

## 3. 分段生成，一段 3–6 句

- 整篇一次生成，长文本容易中段跑偏/漏句。
- 每段生成后**立刻**转写回文本校对（`video asr-subtitles`），逐句比对原稿。
- 典型失败：整段变成乱码式怪音、漏掉首句、两句顺序颠倒、语速突然变快。

## 4. 客观判据

```bash
python3 scripts/clone_quality.py --ref ref.wav --test gen.wav
```

| 指标 | 合格 | 处理 |
|---|---|---|
| 基频中位数偏差 | ≤15Hz | 超出 → 丢弃重生成 |
| 有声帧占比 | ≥45% | 过低 → 有静音断层/念崩 |
| 首句 ASR 可读 | 与原稿一致 | 不一致 → 单独重跑首句 |

经验值：参考 136Hz 的老年男声，可用生成段落在 139–153Hz；跑到 170Hz 以上基本是换了个人（或变女声）。

## 5. 兜底策略（优先级从高到低）
1. 用户自录那几句（用户已有该音色时最省事，也最准）
2. 换更长/更干净的参考段重试克隆
3. 描述式合成（`text_to_audio_plus` 或任意 TTS，写年龄段+口音+语速+音色质感）

**禁止**：用"听起来差不多"的近似音色交付，用户能立刻听出不是那个声音。

## 6. 语速统一

多来源片段混用（生成 + 用户自录）语速常差 20% 以上。统一手法：
- 用 `editing adjust-audio-speed --speed 1.10`（或脚本内 ffmpeg atempo）把整批拉到同一倍速
- 整批倍率以档案里的 `atempo` 为准（默认 1.00），别每条片子现调一个值
- atempo 上限建议 1.15，超过就要改稿减字，否则齿音和颗粒感明显
- 对齐后仍要在交付说明里指出哪几句来自用户自录

## 7. 克隆不出来的情况

接口就是复现不了用户要的声音时，不要在公开产物里硬撑：
- 请用户自己念一遍发回（保留原声段落，只压缩不重录）
- 或换描述式合成，并明确告知"这不是原音色"
- 把失败参数（参考段起止、接口、错误信息）写回 `voice-profile.yaml` 的 `notes`，下次不用重试

## 8. 换音色 / 存多个音色

- 换一个人配：直接改 `voice-profile.yaml` 的 `name` + `mode` + `reference_*`，重跑第 0 步自检即可，SKILL.md 的流程一步不动。
- 想同时留着几个人：复制成 `voice-profile.<叫法>.yaml`，跑的时候 `--profile voice-profile.xxx.yaml` 指定；主文件名保持 `voice-profile.yaml`，默认读它。
- 改了参考段就重跑 `check_voice_profile.py`：参考段长度、授权状态、atempo 越界都会在那一步拦下来。
