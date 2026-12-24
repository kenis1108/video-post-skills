# 拼接与转场滤镜链参考

> 配套 `video-concat-transition/SKILL.md`。下面是实测可用的 ffmpeg 滤镜链和参数，换成其他工具链时等价替换即可。

## 1. 统一规格（每段一路）

竖屏目标 1080×1920、30fps；低分辨率放大后接自适应锐化：

```
[0:v]scale=1080:1920:flags=lanczos,cas=0.35,fps=30[v0];
[1:v]scale=1080:1920:flags=lanczos,cas=0.35,fps=30[v1]
```

- `cas=0.35`：自适应对比度锐化，补偿 lanczos 上采样带来的柔化；过高会出白边和噪点。
- 横屏段进竖屏画布：黑底居中不裁剪，用 `pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black`，不要 `scale` 硬拉。

## 2. 硬切拼接（无转场）

`concat` 要求各路编码参数一致；先统一规格再串：

```bash
ffmpeg -i a.mp4 -i b.mp4 -i c.mp4 -filter_complex \
"[0:v][1:v][2:v]concat=n=3:v=1:a=1[v][a]" \
-map "[v]" -map "[a]" -c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p out.mp4
```

## 3. 带 xfade 转场

相邻两路用 `xfade` 串接，音频用 `acrossfade`。

两段示例（转场 0.5s，`offset` = 第一段时长 − 0.5）：

```bash
ffmpeg -i a.mp4 -i b.mp4 -filter_complex \
"[0:v]scale=1080:1920:flags=lanczos,cas=0.35,fps=30[v0];\
 [1:v]scale=1080:1920:flags=lanczos,cas=0.35,fps=30[v1];\
 [v0][v1]xfade=transition=distance:duration=0.5:offset=<Ta-0.5>[v];\
 [0:a][1:a]acrossfade=d=0.5[a]" \
-map "[v]" -map "[a]" -c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p out.mp4
```

### 多段 offset 计算

设各段时长 `T0, T1, T2 …`，转场时长 `d`（0.5）：

- 第 1 个转场（v0→v1）：`offset = T0 - d`
- 第 2 个转场（结果→v2）：`offset = T0 + T1 - 2d`
- 第 n 个：`offset = sum(T0..Tn) - n·d`

总时长 `= sum(Ti) - (段数-1)·d`。

### 链式写法（三段）

```
[v0][v1]xfade=transition=distance:duration=0.5:offset=<T0-d>[x1];
[x1][v2]xfade=transition=circleopen:duration=0.5:offset=<T0+T1-2d>[v]
```

## 4. 转场类型速查

| transition | 观感 | 备注 |
|---|---|---|
| `distance` | 纵深穿越叠化 | 通用默认，最不糊主体 |
| `circleopen` | 光圈圆开 | 圆形/灯光主题 |
| `circleclose` | 光圈收拢 | 收尾段 |
| `diagbr` / `diagtl` | 斜向擦除 | 利落切点 |
| `hblur` | 模糊穿越 | 画面差异大时过渡 |
| `fadewhite` | 闪白 | 段落提亮 |
| `slide` / `slideup` / `slidedown` | 滑动 | 同向镜头 |
| `fade` | 标准淡入淡出 | 最保守 |

**排除**：`hlslice`、`rgbashift`、`noise` 组合的故障撕裂/色散风格，默认不选。

## 5. 编码保画质

```
-c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p
```

- 一次成型：直接从原始素材合成，避免中间片二次转码。
- 码率按内容 6Mbps 以上；`crf 17` 高画质，`preset slow` 压缩效率优先。
- 音频：`-c:a aac -ar 44100 -ac 2 -b:a 128k`。
- 不要对已经放大锐化过的成片再叠一次放大/锐化。

## 6. 验收抽帧

```bash
ffmpeg -ss <切点前后> -i out.mp4 -frames:v 1 -q:v 3 frame.jpg
```

对比源片与成片：边缘锐度、有无白边/噪点、主体是否被裁、切点是否自然。
