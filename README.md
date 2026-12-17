# video-post-skills

给「**已经剪好的视频**」做后期加工的 Agent Skill 合集。画面一个字不动，只给它配声音、字幕和发布物料。

中文 | [English](README.en.md)

写一句话交给 agent，它自己抽帧看画面 → 写口播稿 → 生成配音 → 逐句对轴 → 压字幕 → 验收。

先看效果：[同一段前后的对比](#示例同一片段的前后对比)。

## 包含的 Skill

| Skill | 作用 | 目录 |
|---|---|---|
| 视频配音对轴 | 按画面逐句写口播、克隆指定音色、对轴混音、压制时间轴字幕 | [`voiceover-subtitle/`](voiceover-subtitle/) |

后续计划放进来：字幕翻译、封面批量生成、多段成片合并。

## 示例：同一片段的前后对比

同一段 15 秒素材（原片 0:03–0:18：接线 → 屏幕点亮 → 开机出 MAZDA 标），画面一个字没改，只多了两句口播和逐句字幕。

**改之前** —— 原片，无口播无字幕

https://github.com/user-attachments/assets/57381ba4-37d9-4aa1-bcb6-7bcd5ba3f80b

**改之后** —— 「线一搭，屏就亮了」「开机先甩个马自达标出来」

https://github.com/user-attachments/assets/fac6205b-8d39-4d94-8ec7-3e653ccb94e0

两段各 15 秒、约 1.5 MB。素材是作者自己拍的，仅作效果演示。想下载到本地看：[`demo/before.mp4`](demo/before.mp4) · [`demo/after.mp4`](demo/after.mp4)。

这就是这个 skill 的全部野心：不加特效、不重剪，只把「画面里正在发生的事」用一句话说准，并且准时出现。

## 它解决什么问题

普通 TTS 是「把一段文字念完」，口播要的是「**每句话落在对应的镜头上**」。直接念完再拖时间轴，会出现三种经典事故：句子跨了两个动作、后半段越来越赶、说到重点时画面已经过去了。

这个 skill 的做法是把流程倒过来：先拆镜头时间轴，再按镜头时长写句子，最后用 `atempo` 把每句拉进它自己的时间槽，而不是全局调一个倍速。

## 安装

```bash
# 1. 克隆
git clone https://github.com/kenis1108/video-post-skills.git

# 2. 把子目录挂到你的 skill 目录（目录名必须等于 SKILL.md 里的 name）
ln -s "$PWD/video-post-skills/voiceover-subtitle" ~/.claude/skills/video-voiceover-subtitle

#   豆包 / 其他支持 .user_skills 的运行时：
ln -s "$PWD/video-post-skills/voiceover-subtitle" \
  ~/.doubao/agent_mode/workspace/.user_skills/video-voiceover-subtitle
```

不想用软链就直接 `cp -r` 过去。SKILL.md 是自包含的，`references/` 和 `scripts/` 跟着目录走就行。

## 依赖

| 依赖 | 必需 | 说明 |
|---|---|---|
| ffmpeg | ✅ | 抽帧、抽音、拉时间轴、烧字幕 |
| python3 + numpy | ✅ | 三个脚本（对轴 / 克隆质检 / 混音验收） |
| ASR + TTS + 混音接口 | 可选 | 默认示例用 `mediakit-cli`，换成 whisper / edge-tts / ElevenLabs 都可以，改 `references/mediakit-commands.md` 就行 |

## 六步流程

1. **探测素材** — 时长、分辨率、帧率，ASR 看原声里有没有人声
2. **建立镜头时间轴** — `fps=1/8` 抽帧拼图一次看全片，转折点定点补帧
3. **写口播稿** — 一句对一段画面，先给用户过稿再配音
4. **生成配音** — 参考音频克隆或描述式合成，每段过基频质检
5. **对轴 + 混音 + 压字幕** — 逐句 atempo 拉伸进时间槽，保留原声混音
6. **验收** — 逐句互相关查有没有漏句，比 RMS 查原声有没有被压低

细则是 [voiceover-subtitle/SKILL.md](voiceover-subtitle/SKILL.md)，口播怎么写看 [narration-checklist.md](voiceover-subtitle/references/narration-checklist.md)。

## 口播稿长什么样

先出这张表给用户过，确认了再配音：

| 第N句 | 画面时段 | 台词 |
|---|---|---|
| 1 | 00:00–00:04 | 左边这盏灯不亮了，先拆下来看看 |
| 2 | 00:04–00:09 | 卡子从这个位置掰开，别硬拔 |
| 3 | 00:09–00:13 | 灯泡没黑，插座里进了水 |
| 4 | 00:13–00:18 | 吹干、插回去，亮了 |

字数按镜头时长卡：中文口播大致每秒 3.5–4.5 字，8 秒镜头 28–36 字，超了就拆两句。

## 对轴 spec

每句一个时间槽，脚本把音频拉进去、不够补静音、超出裁掉并告警：

```json
{
  "duration": 142.7,
  "out": "vo.wav",
  "sample_rate": 44100,
  "units": [
    {"file": "s01.wav", "start": 0.34, "end": 4.20, "atempo": 1.08},
    {"file": "s02.wav", "start": 4.20, "end": 9.00}
  ]
}
```

```bash
python3 voiceover-subtitle/scripts/align_voiceover.py spec.json
python3 voiceover-subtitle/scripts/verify_audio_mix.py --video final.mp4 --voice vo.wav
```

## 其他参考

手动在剪辑软件里做同样的事（第三方教程，与仓库无关联，只看「成片 + 逐句旁白 + 同步字幕」是什么感觉）：

- 片子剪完之后再加 AI 旁白：https://www.iesdouyin.com/share/video/7649289135538718715
- 小白版配音 + 字幕制作：https://www.iesdouyin.com/share/video/7552462356871204136

底层命令自己改的话看官方文档：

- ffmpeg filters（`ass` / `drawtext` / `amix` / `atempo`）：https://ffmpeg.org/ffmpeg-filters.html
- ffmpeg 音频处理示例：https://trac.ffmpeg.org/wiki/AudioChannelManipulation

## 目录结构

```
video-post-skills/
├── README.md
├── README.en.md
├── LICENSE
├── demo/
│   ├── before.mp4                     # 原片片段（无口播、无字幕）
│   └── after.mp4                      # 同段时间轴上的配音 + 字幕版
└── voiceover-subtitle/
    ├── SKILL.md
    ├── references/
    │   ├── narration-checklist.md      # 口播稿怎么写
    │   ├── platform-limits.md          # 各平台发布格式限制（话题数/标题/封面）
    │   ├── tts-cloning.md              # 音色克隆流程与失败判据
    │   └── mediakit-commands.md        # 默认命令实现（可换）
    └── scripts/
        ├── align_voiceover.py          # 逐句对轴
        ├── clone_quality.py            # 克隆音色质检
        └── verify_audio_mix.py         # 混音完整性验收
```

## 同系列

[article-post-skills](https://github.com/kenis1108/article-post-skills) —— 公众号文章的后期：正文补完、去 AI 味、摘要、标题、封面。

## 边界

- **不剪辑画面**：不改速、不裁切、不重排。要重新剪就不属于这个 skill。
- **对轴有物理上限**：单句拉伸建议 0.85–1.15 倍，超出就是稿子字数不对，改稿比硬拉好听。
- **音色合规自己把关**：参考音频如果来自他人视频，先确认授权再用；公开发布建议用自录音色。
- **口播经验值偏中文**：字/秒、字号、字幕安全区都是按中文竖屏调的，其他语言自己折算。

## License

MIT
