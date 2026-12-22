---
name: video-voiceover-subtitle
display_name: "视频配音对轴"
description: 为已剪好的成片视频按画面写口播、配音并压制时间轴字幕，音色由 voice-profile.yaml 统一配置，支持任意音色（参考音频克隆或描述式合成）、保留原声不压低、一句台词对一段镜头。适用于用户给出一条已剪辑视频要求"帮我配音/加旁白/加解说/配字幕"、只换配音不动画面、指定某音色克隆、或需要对已生成配音做逐句质检与对轴混音的场景。音色参考来源为空时，必须先向用户索要再继续。不适用于需要重新剪辑画面、改速、去原声或纯字幕翻译的任务。
---

# 视频配音对轴

把一条**已剪好的视频**配上逐句口播 + 同步字幕，画面一个字都不动。

音色不写死在流程里，全部由音色档案 `voice-profile.yaml` 决定 —— 换音色只改这个文件，流程不动。

## 前置假设（先确认，不要默认）

| 事项 | 默认 | 需确认 |
|---|---|---|
| 画面 | 不剪辑、不改速、不裁 | 用户说要动画面时，退出本流程 |
| 原声 | 全部保留，一点不压低 | 用户要降原声/去原声时改 `--is-audio-reserve` |
| 台词 | 无现成文案，按画面现写 | 用户给了文案就跳过第 3 步 |
| 音色 | 读音色档案 | 档案为空/缺项 → 必须先问用户，见第 0 步；**禁止用默认音色凑** |
| 素材数量 | 多段时逐段出片，不先拼接 | 用户明说"合在一起"才合并 |

## 多段素材：先逐段，后合并（硬规则）

用户分几条发来同一件事的素材（"分成了几段，按顺序发给你"）时：

- **默认逐段独立成片**：每段各自配口播、各自压字幕，按发送顺序编号交付（第 1 段、第 2 段……）。**不要**先把几段拼成一条长片再配音。
- **合并只在用户明确要求后做**：用户说"合在一起 / 连起来 / 拼成一条"才合并；合并直接拼已经确认的逐段成片，音画早已对齐，不重排、不重录。
- **理由**：3 分钟长片里有一句错位就要整条重做；单段 10–40 秒，改一句只重做一段。
- 逐段交付时同步给「段号 | 时长 | 该段台词」清单，用户可点名某段重做，其余不动。
- 拼接前先把各段统一到同一分辨率/帧率（横屏段用黑底居中，不裁画面），这一步留到合并时再做，逐段阶段保持原素材比例。

## 流程

### 0. 确认音色档案（空则先问，不要往下走）

音色来源只有一个入口：`voice-profile.yaml`。**真档案放 `~/.config/video-voiceover-subtitle/voice-profile.yaml`**（skill 目录里那份是模板，更新 skill 会被覆盖，也可能被误提交，不要在那里填）。先跑自检：

```bash
python3 scripts/check_voice_profile.py                    # 自动找 ~/.config 真档案，找不到才回退到 skill 目录模板
python3 scripts/check_voice_profile.py --profile x.yaml   # 多音色时指定
```

首次使用没有档案时，先建一份空的再问：
```bash
mkdir -p ~/.config/video-voiceover-subtitle
cp voice-profile.yaml ~/.config/video-voiceover-subtitle/
```

- 输出 `OK` → 进第 1 步。`name` 记下来，交付说明里沿用这个叫法，不再重复问。
- 输出 `[缺失]` / `[错误]` → **先问用户缺的那几项，然后才继续**。问的时候一次问清，给三条路：
  1. **给参考音频**：一段 3–10 秒、有目标人声的本地文件或直链（整条视频也行，告诉我大概第几秒），我负责截；
  2. **自己念一遍发回来**：最准，也最省事；
  3. **只说风格**：年龄/口音/语速/质感，走描述式合成 —— 要跟用户讲明"这出来的不是某个具体人的声音"。
- 用户答完 → 把值写回音色档案 → 再跑一次自检，`OK` 才进第 1 步。
- **禁止**：档案为空时随手挑一个音色、拿"听起来差不多"的顶上、或跳过第 0 步直接生成。这三件事用户一听就能听出来。

字段含义和三种填法见 `voice-profile.yaml` 里的注释。

### 1. 探测素材
```bash
mediakit-cli video probe-video-metadata --video-url <本地路径或URL>
```
记下时长、分辨率、帧率、`audio_stream_meta`。竖屏则字幕走 `lower_third`。

再跑 ASR，判断原声里有没有人声：
```bash
mediakit-cli video asr-subtitles --video-url <视频> --language cmn-Hans-CN
```
`subtitles` 为空 → 原声只有环境声，口播可直接叠，不用 ducking。
有人声 → 先问用户是否要压低/分轨（`audio separate-voice`）。

### 2. 建立镜头时间轴
用 ffmpeg 抽帧拼图，一次看全片：
```bash
ffmpeg -y -i in.mp4 -vf "fps=1/8,scale=320:-1,tile=4x4" grid.jpg
```
转折点再用 `ffmpeg -ss <t> -i in.mp4 -frames:v 1 out.jpg` 定点抽帧确认。产出结构：
```
[动作节点: 起-止] 画面在干什么 → 台词该说什么
```

### 3. 写口播稿（最容易返工，务必先给用户过稿）
细则见 [references/narration-checklist.md](references/narration-checklist.md)。核心：
- **一句对一段画面**，句时长 ≈ 该段镜头时长；一句话不要横跨两个动作。
- **方位与部件必须从画面核实**：左/右、前/后、型号、工具是否出场、零件是拧还是拔。
- 只说画面里发生的事，不吐槽、不硬凑、不解释观众看不见的东西。
- 口语、短句、带人物语气；关键转折（干不动、换工具、装好、生效）各占一句。
- **先锁定句数再锁定时长**，句数一变整条时间轴要重排。
- 以表格交用户（`第N句 | 画面时段 | 台词`），改到用户点头再配音。

### 4. 生成配音

按档案里的 `mode` 走对应分支，不混用：

**A. `mode: clone` —— 参考音色克隆**
用档案里的 `reference_source` / `reference_start` / `reference_end` 截出**真正有该音色的那几秒**（不要整段），再喂克隆接口。截取手法、直链坑、失败判据见 [references/tts-cloning.md](references/tts-cloning.md)。

- 参考段 3–10 秒最佳，>15 秒反而让克隆漂移。
- `consent` 必须已填：`self` 自录、`licensed` 已授权。参考来自他人视频、又要公开发布时，提醒用户先确认授权，别在成片或仓库里指认具体账号。
- 用户点名具体音色（某个配音员、某位博主）而档案里没参考、或克隆不出该音色时，**请用户自己念一遍发回来**，不要用近似音色顶替。

**B. `mode: describe` —— 描述式合成**
把档案里的 `describe_*` 拼成一段音色描述（年龄段 + 性别 + 口音 + 语速 + 质感），交给手边 TTS（`text_to_audio_plus` 或任意等价接口），按 3–5 句一组生成，句间留换气。

每段生成后先质检再拼：
```bash
python3 scripts/clone_quality.py --ref ref.wav --test gen.wav
```
`describe` 模式没有参考音频，跳过基频对比，只查「有声帧占比 ≥45%」和「ASR 转写是否与原稿一致」。基频中位数偏离参考 >15Hz，或一段内人声断续、念成怪音 → 丢弃重生成。克隆"开头第一句最容易念乱"，可单独重跑首句。

### 5. 对轴 + 混音 + 压字幕
把「句 → 时间槽」写进 spec，跑对齐脚本（逐句 atempo 拉伸到镜头时长、静音填充、30ms 淡入淡出）：
```bash
python3 scripts/align_voiceover.py spec.json   # 输出 vo.wav，长度 = 视频时长
```
spec 格式见脚本头部注释。混音保留原声：
```bash
mediakit-cli editing mux-audio-video --video-url in.mp4 --audio-url vo.wav --is-audio-reserve true
```
字幕由口播时间戳直接生成，一句一条，长句拆两条。竖屏参数：
`--subtitle-font-size 38 --subtitle-pos-preset lower_third --subtitle-font-type sy_black`
单行 ≤15 汉字：`15 × 38 = 570 < 720 × 80% = 576`，字号再大就溢出安全区。
```bash
mediakit-cli editing add-subtitle-to-video --video-url <muxed> --subtitles @subtitles.json \
  --subtitle-font-size 38 --subtitle-pos-preset lower_third
```
命令细节与异步轮询见 [references/mediakit-commands.md](references/mediakit-commands.md)。

### 6. 验收
1. 混音完整性：逐句窗口互相关，任何一句没进成片都会掉到 0.1 以下。
```bash
python3 scripts/verify_audio_mix.py --video final.mp4 --voice vo.wav
```
2. 原声未被压低：取一段无口播的原声区间，与原文比 RMS，差异应在 ±1dB 内。
3. 字幕：抽 3–4 帧看位置、字号、红底/黑边上是否可读。
4. 交付成片 + 口播稿，便于用户逐句改。**成片按文件卡片（下载附件 / 文件片段）形式交付，不用内嵌预览播放器卡片**；封面成品、底帧原图也按文件给。

## 发布物料（封面 / 标题 / 描述 / 话题）

成片交付时，默认一次性给齐：成片、口播稿、合成封面、未编辑封面底帧原图、标题/描述/话题，不用等用户逐项要。

**1. 封面**
- 固定前缀用系列名 + 本期内容，例：`系列名 / 本期主题`。系列名小一号放顶部（黄色 #FFD400），内容名大字居中，底部一到两行卖点或钩子。
- 竖版短视频常用 1080×1440（3:4），落在平台封面安全区内；导出 jpg，文件名用内容名，别用 id。
- **底图必须从原始素材抽帧，不要从压过字幕的成片抽**——成片帧底部已有字幕，封面文字会打架；同一场景优先挑暗场、深色背景、主体居中的那帧。
- **底帧原图单独交付**：做合成封面之前，先把从原片抽出的那帧按原始分辨率存一份（不裁剪、不加字、不调色、不做任何编辑），文件名标注“底帧原图/无文字”，和加完文字的封面成品分开命名、一起交付，方便用户自己重做封面。
- 合成用 ffmpeg `drawtext`，字体内置即可：标题 `NotoSansCJK-Black.ttc`，副标题 `NotoSansCJK-Bold.ttc`；文字一律加 `borderw=4~7:bordercolor=black`，上下各压一条 `drawbox color=black@0.5` 让字有底。别用图像模型生成中文标题，容易出错字。

```bash
# 1) 先存未编辑底帧原图：原始分辨率、不裁剪不加字，随成片一起交付
ffmpeg -y -ss <t> -i in.mp4 -frames:v 1 cover_base.jpg

# 2) 再做加文字的封面成品
F=/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc
F2=/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc
ffmpeg -y -i cover_base.jpg -vf "crop=640:853:60:280,scale=1080:1440,\
 drawbox=x=0:y=0:w=1080:h=290:color=black@0.55:t=fill,\
 drawbox=x=0:y=1100:w=1080:h=340:color=black@0.55:t=fill,\
 drawtext=fontfile=$F2:text='系列名':fontsize=54:fontcolor=0xFFD400:x=(w-text_w)/2:y=56:borderw=3:bordercolor=black,\
 drawtext=fontfile=$F:text='本期主题':fontsize=116:fontcolor=white:x=(w-text_w)/2:y=136:borderw=7:bordercolor=black" out.jpg
```
（crop 参数按画面主体位置微调）

**2. 标题**：短视频平台 20 字内，前 6 字带钩子（开箱/翻车/实测/花了多少），给 2–3 个备选，别堆关键词。

**3. 描述**：3–5 句讲完整条线（拿到什么 → 出了什么问题 → 结论/下一步），最后一句可以抛问题引评论。不写"大家好我是…"这类开场。

**4. 话题**：数量与组合顺序按目标平台限制，见 [references/platform-limits.md](references/platform-limits.md)；抖音最多 5 个 —— 系列名 + 主体 + 品类 + 具体部件 + 平台大词，系列名每条都带，方便合集。

**交付**：成片、合成封面、未编辑底帧原图都按文件卡片（下载附件 / 文件片段）分别给，不要用内嵌预览播放器卡片；标题/描述/话题用正文文字给全，不要把文案再烧到图里。

## 常见坑

- **跳过音色档案**：图省事用默认音色或"听着像"的音色顶上去，交付即翻车；第 0 步自检不过不许往下走。
- **在 skill 目录里填档案**：一更新 skill 就被模板覆盖，或在仓库里被误提交；真档案只放 `~/.config/video-voiceover-subtitle/`。
- **封面从成片抽帧**：成片底部已烧了字幕，抽出来当底图会被标题压住、看着像两层字；一律回到原始素材抽帧。
- **只交合成封面，漏了底帧原图**：用户常要自己换标题、重排版，未编辑的原始抽帧必须和封面成品一起交付；底帧在做任何裁剪/加字之前先存一份。
- **长片逐句对轴**：把几段素材先拼成 3 分钟长片再配口播，句子的落点跨段、跨动作，最容易出现"音画对不上"；而且改一句要重录重压整条。多段素材一律走「先逐段、后合并」。
- **叙事顺序**：开箱/拆包这类片头段，用户心里有一条明确的顺序（开箱必须打头）；顺序按用户说的来，别按文件上传顺序猜，有疑问先问一句，比返工便宜。
- **互相关算错**：分母是「片段自身范数 × 参考片段范数」，用整轨范数会得到 0.2 的假低值。
- **短链 content-type**：平台短链是 302，克隆接口会报 "failed to read reference audio Content-Type"；用 `curl -sIL` 取 `Location` 后的直链。
- **异步任务**：mediakit 全返回 task_id，必须轮询到 `completed`；mux 与字幕各 3–6 分钟，别在 30 秒就判失败。
- **音色断层**：多批生成混用会露出接缝，统一 atempo 拉齐语速后，交付时仍要点明哪几句是用户自录的，请用户重点听。
- **稿子与成片不一致**：用户自录的句子措辞常与稿子不同，交付时同步改稿，或明确说明差异，别留两套文本。
- **音频接口限流**：会返回 "Too many users are using the audio tools right now."，需退避重试，不要并行轰炸。
