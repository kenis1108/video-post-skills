# video-post-skills

Post-production skills for video that is **already cut**. The picture stays untouched — this only adds voice, subtitles and publishing material on top.

[中文](README.md) | English

Say one sentence to your agent: it samples frames, writes the voiceover, reads the voice profile for the narration audio, aligns it line by line, burns in the subtitles, then verifies the result.

See it first: [before and after on the same clip](#example-before-and-after).

## What's inside

| Skill | What it does | Folder |
|---|---|---|
| Voiceover + subtitles | Writes narration per shot, voices any voice from the profile, aligns and mixes it, burns time-coded subtitles | [`voiceover-subtitle/`](voiceover-subtitle/) |
| Multi-clip concat + transitions | Unifies several clips into one cut, picks clean transitions that don't blur the subject, encodes once to preserve quality | [`video-concat-transition/`](video-concat-transition/) |
| BGM extraction + bed | Pulls music from a source, strips vocals to keep the instrumental, loops a chosen section across the whole cut, low-level bed without burying ambience or narration | [`bgm-mix/`](bgm-mix/) |

Planned: subtitle translation, batch cover generation.

## Example: before and after

Same 15 seconds of footage (0:03–0:18: wiring → screen lights up → boot logo). Not a single frame changed; only two lines of narration and matching subtitles were added.

**Before** — raw footage, no voice, no subtitles

https://github.com/user-attachments/assets/57381ba4-37d9-4aa1-bcb6-7bcd5ba3f80b

**After** — "一字搭上，屏就亮了" / "开机先甩个马自达标出来"

https://github.com/user-attachments/assets/fac6205b-8d39-4d94-8ec7-3e653ccb94e0

Both clips are 15 seconds, about 1.5 MB each. Footage is the author's own and only serves as a demo. To watch them locally: [`demo/before.mp4`](demo/before.mp4) · [`demo/after.mp4`](demo/after.mp4).

That is the whole ambition: no effects, no re-edit. Just say what is happening on screen, in one sentence, on time.

## The problem it solves

Plain TTS reads a block of text out loud. Narration needs **every sentence to land on its own shot**. Read the whole script first and drag it onto the timeline afterwards, and three classic accidents follow: a sentence spans two actions, the back half gets rushed, and the key line arrives after the shot is gone.

So the workflow runs backwards: cut the shot timeline first, write sentences to fit each shot, then stretch each sentence into its own slot with `atempo` — instead of changing one global speed.

## Install

```bash
# 1. clone
git clone https://github.com/kenis1108/video-post-skills.git

# 2. link the subfolder into your skills dir (folder name must match the name in SKILL.md)
ln -s "$PWD/video-post-skills/voiceover-subtitle" ~/.claude/skills/video-voiceover-subtitle
```

`cp -r` works too. SKILL.md is self-contained; `references/`, `scripts/` and `voice-profile.yaml` travel with the folder.

## Voice profile: the only file you fill in

`voiceover-subtitle/voice-profile.yaml` is the single place you edit. Fill it once; every clip after that is voiced from it. To change the voice, change this file — the workflow itself never moves, which is why it works for **any** voice.

**Where to keep it**: don't fill it inside the skill folder — copy it out first:

```bash
mkdir -p ~/.config/video-voiceover-subtitle
cp voiceover-subtitle/voice-profile.yaml ~/.config/video-voiceover-subtitle/
```

Keeping it outside the skill has two upsides: `git pull` or reinstalling the skill will not overwrite it, and it cannot be committed to the repo by accident. The script looks in `--profile` → `~/.config/…` → skill-folder template order, so no path wiring is needed.

Pick one of three ways:

| What you have | `mode` | Also fill |
|---|---|---|
| An audio/video clip containing the target voice (3–10 s ideal) | `clone` | `reference_source` (local path or **direct** URL), `reference_start`, `reference_end`, `consent` |
| A few lines you recorded yourself | `clone` | Same as above, `consent: self`, using your own take as the reference |
| Only a style description ("man in his sixties, slow") | `describe` | At least 3 `describe_*` fields; output is not any specific person |

Check it before voicing:

```bash
python3 voiceover-subtitle/scripts/check_voice_profile.py
```

**What happens when the reference source is empty**: the check reports `[缺失] reference_source` and the agent must stop and ask you for it. It writes your answer back into the profile, re-runs the check, and only continues once it passes. It will not silently pick a voice of its own — that is a hard rule in step 0 of SKILL.md.

Example (clone):

```yaml
name: "workshop narrator"
mode: "clone"
reference_source: "/data/ref/engine-bay.mp4"
reference_start: 0.6
reference_end: 5.3
consent: "self"
atempo: 1.00
```

To keep several voices: copy to `voice-profile.<label>.yaml` and pass `--profile` at run time.

## Dependencies

| Dependency | Needed | Notes |
|---|---|---|
| ffmpeg | yes | frame/audio extraction, subtitle burn-in |
| python3 | yes | four scripts (profile check / alignment / clone QC / mix verification); only the QC script needs numpy |
| ASR + TTS + mixing API | optional | examples use `mediakit-cli`; whisper / edge-tts / ElevenLabs work fine — edit `references/mediakit-commands.md` |

## Seven steps (step 0 is the voice)

0. **Confirm the voice profile** — run `check_voice_profile.py`; if the reference source is missing, ask the user for it first
1. **Probe the footage** — duration, resolution, frame rate; use ASR to see whether there is any speech
2. **Build the shot timeline** — contact sheet at `fps=1/8`, then targeted frames at the cuts
3. **Write the script** — one sentence per shot; get the user to approve the table before recording
4. **Generate narration** — clone or described synthesis, per the profile's `mode`; check every clip
5. **Align, mix, burn** — per-line `atempo` into each slot, keep the original audio
6. **Verify** — cross-correlate line by line for missing sentences, compare RMS to confirm the original audio was not ducked

Details in [voiceover-subtitle/SKILL.md](voiceover-subtitle/SKILL.md); how to write lines in [narration-checklist.md](voiceover-subtitle/references/narration-checklist.md).

## What the script table looks like

Approved before any audio is generated:

| # | Shot | Line |
|---|---|---|
| 1 | 00:00–00:04 | The left light is dead, let's pull it out first |
| 2 | 00:04–00:09 | Pry the clip here, don't yank it |
| 3 | 00:09–00:13 | Bulb's fine, water got into the socket |
| 4 | 00:13–00:18 | Dry it, plug it back, and it lights up |

Budget by shot length: Chinese narration runs about 3.5–4.5 characters per second, so an 8-second shot holds 28–36 characters. Over that, split the line.

## Alignment spec

One time slot per line; the script stretches the audio in, pads with silence when short, trims and warns when long:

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

## Further reading

Official docs, if you want to change the underlying commands yourself:

- ffmpeg filters (`ass` / `drawtext` / `amix` / `atempo`): https://ffmpeg.org/ffmpeg-filters.html
- ffmpeg audio examples: https://trac.ffmpeg.org/wiki/AudioChannelManipulation

## Layout

```
video-post-skills/
├── README.md
├── README.en.md
├── LICENSE
├── demo/
│   ├── before.mp4                     # raw clip
│   └── after.mp4                      # same timeline, with voice + subtitles
├── voiceover-subtitle/
│   ├── SKILL.md
│   ├── voice-profile.yaml              # template (copy to ~/.config before filling)
│   ├── references/
│   │   ├── narration-checklist.md      # how to write lines
│   │   ├── platform-limits.md          # per-platform publish limits (tags/title/cover)
│   │   ├── tts-cloning.md              # cloning flow and failure signals
│   │   └── mediakit-commands.md        # default command implementation (replaceable)
│   └── scripts/
│       ├── check_voice_profile.py      # profile check (stops when the reference is missing)
│       ├── align_voiceover.py          # per-line alignment
│       ├── clone_quality.py            # cloned-voice QC
│       └── verify_audio_mix.py         # mix verification
├── video-concat-transition/
│   ├── SKILL.md
│   └── references/
│       └── concat-recipe.md            # unify spec / xfade chain / quality-preserving encode
└── bgm-mix/
    ├── SKILL.md
    ├── bgm-profile.yaml                # BGM profile template (copy to ~/.config before filling)
    ├── references/
    │   └── bgm-recipe.md              # channel check / AI separation / loop bed / verification
    └── scripts/
        ├── check_bgm_profile.py        # BGM profile check (stops when the source is missing)
        └── verify_bgm_mix.py           # BGM bed coverage, original preserved, no clipping
```

## Also in this series

[article-post-skills](https://github.com/kenis1108/article-post-skills) — post-production for articles: finishing the body, stripping the AI voice, summary, title, cover.

## Limits

- **No picture editing**: no speed change, no trimming, no reordering. Re-cutting is out of scope.
- **Alignment has a physical limit**: keep per-line stretch within 0.85–1.15×. Beyond that the script length is wrong — rewriting reads better than stretching.
- **Voice rights are your call**: if the reference audio comes from someone else's video, clear permission first and set `consent: licensed` in the profile; for public releases prefer your own recording (`consent: self`).
- **The heuristics are tuned for Chinese**: chars per second, font size and safe areas assume Chinese vertical video. Scale accordingly for other languages.

## License

MIT
