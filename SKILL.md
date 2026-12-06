---
name: science-video-kit
description: 程序化制作讲解 / 科普视频（中文或英文）的 Python 工具箱：cairo/numpy 2D 画布与相机、中英混排字幕、泛光/颗粒后期、moderngl GPU 渲染框架、可续渲的并行分段渲染与联系表、BGM 结构分析、按时长自动生成配乐、音效与乐器合成库、不看图的数值质检（闪帧/黑块/电平）、响度标准化的上传压制。只提供工具和用法，不含创意、风格或叙事建议。适用于需要用代码渲染视频画面和声音的项目。Python toolkit for making animated explainer / science videos from code, in Chinese or English - 2D and GPU canvas, captions, post effects, resumable parallel rendering, sound effects, generated or supplied music, numeric QA, loudness-normalized upload encode. Use it when asked to make a science or explainer video by rendering frames and audio with code.
compatibility: "Requires Python 3.9+ with numpy, scipy, pycairo, opencv-python (cv2) and Pillow; ffmpeg and ffprobe on PATH. GPU path additionally needs moderngl and an OpenGL 4.3 capable GPU. Fonts default to Windows paths (Noto Serif/Sans SC, Georgia) and fall back to fc-match / common CJK fonts on Linux and macOS; set fonts per project with vk_core.set_fonts."
---

# Science video kit

纯工具箱：画布、渲染、音频、质检、压制。画面内容、风格和叙事由使用者决定，本 skill 不做建议。

技术上的已知问题见 `references/pitfalls.md`。

**语言**：字幕、画面文字、标题和简介用用户提需求时的语言（用中文提就出中文，用英文提就出英文）；用户指定了语言就按指定的。

用户只给了一个主题、没有提别的要求时，按默认提示词做，用户自己提的要求优先：

| | 中文 | English |
|---|---|---|
| 2–4 分钟短视频 | `prompts/short-video.md` | `prompts/en/short-video.md` |
| 5 分钟左右的长片 | `prompts/featured-video.md` | `prompts/en/featured-video.md` |

两种语言的提示词不是互译：封面尺寸和避让区、标题长度、话题标签按各自常用的平台写（中文版按抖音、B 站，英文版按 YouTube、TikTok）。

## 使用前需提供什么

- 要做的视频内容（场景代码由 agent 按用户需求编写）。
- **可选：BGM 文件**的本地路径。没有也行：`vk_music.py` 会生成一条和成片等长的配乐。
- **可选**：分辨率（默认 1920×1080）、目标文件大小（默认约 130 MB）、视频工作区目录。
- 本 skill **不附带任何素材**。渲染结果和用户的 BGM 都留在用户本地，不要放进本仓库。

## 用法

**0. 建项目**
- 在视频工作区新建 `<项目>/`，把 `scripts/*.py` 和 `assets/templates/*.py` 复制进去。项目自包含，副本可以随便改。
- 用 `vk_core.set_fonts(...)` 设置字体。
- 竖屏：导入 `vk_core` 前设置环境变量 `VK_W=1080 VK_H=1920`。

**1. 场景代码**（`scenes.py`）
- 契约：`TOTAL`（秒）和 `render_frame(t, idx)`，返回 RGB uint8 帧。
- 模板提供 `Section` 分段、`cap` 字幕、`stamp` 缩放入场标题、cue 列表、`render_frame`。
- `Section.xin`：与上一段整帧交叉淡化的秒数（上一段会以 `t > dur` 继续绘制）；`Section.post(img, t)`：对成帧做整帧效果（扫描线、画面压扁关机、整帧模糊等）；`add_text(..., late=True)` 的字在 `post` 之后由 `draw_texts` 画上，不会被效果糊掉。
- 有 BGM 时可先运行 `python vk_bgm.py <bgm>`，得到速度、逐秒电平、HITS / QUIET / SILENCES 时间点，以及 KEY（调式 + 五声音阶 MIDI 音符，有音高的音效从中取音，避免和歌曲打架）。

**2. 联系表检查**
- `python vk_render.py sheet --times 0,12.5,30 --out out/look.png`：把指定时刻的帧拼成一张图。
- 每张 8–12 格、每格 960 px 最省 token；不要逐帧看单张图，也不要直接读取渲染出的 mp4。

**3. 渲染（后台）**
- `python vk_render.py render --workers 5`：并行分段渲染，可续渲；`--from/--to` 只重渲某个时间段。
- 16 GB 内存最多 5 个进程（同机还有其他渲染任务时更少）；GPU 渲染用 `--workers 1`。
- 长时间渲染放后台，用 `tail` 轮询日志。

**4. 音频**
- 模板 `audio.py`：按场景 cue 渲染音效，叠加配乐，压低音乐（`duck`），需要时用 `level` 拉平长片的动态，母带处理。
- 配乐有三种来源，模板里按这个顺序取：
  1. **用户的 BGM 文件**：`BGM = '路径'`。
  2. **手写配乐**：`SCORE = True`，在 `score(bus)` 里用 `vk_audio` 的乐器自己写。
  3. **自动生成**（默认）：`MUSIC = dict(style='wonder', seed=1)`，由 `vk_music.compose` 生成，长度正好等于 `TOTAL`。`python vk_music.py --list` 列出风格（`wonder` / `calm` / `drive` / `epic` / `playful` / `retro`）；换 `seed` 换一版旋律；`ARC = [(秒, 0~1), ...]` 是能量曲线，能量升高时依次加入琶音、低音、鼓、主旋律，把 1.0 放在高潮画面下、把低谷放在安静的顿悟处。`scale_notes(style)` 给出这条配乐调内的五声音阶 MIDI 音符，有音高的音效从中取音。也可以先单独试听：`python vk_music.py --total 180 --style epic --seed 3 --out out/bgm.wav`。
- 用户 BGM 的安静段 / 重拍想对准某个画面：用 `vk_bgm.py` 的 QUIET / HITS 算出偏移，`load_bgm(path, total, offset=...)`；局部压低音乐用 `automate`（放在 `level` 之后）。`python audio.py` 生成 `out/soundtrack.wav`。

**5. 质检与压制**
- `python vk_scan.py spikes out/chunks/*.mp4`：报告闪帧、NaN 黑块等可疑帧。
- `python vk_scan.py whine <音效总线.wav>`：查持续的刺耳高音（单独导出音效/配乐总线来查，外部歌曲本身可能触发）。
- `python vk_scan.py ring <音效总线.wav>`：查 400 Hz 以上同一音高持续 0.8 秒以上的拖长音（钟声、马林巴的长尾和混响、合唱/铺底嗡鸣），只算比全片最响处低 40 dB 以内的，听不见的残余不报。查的是音效总线；配乐里旋律连着重复同一个音也会被报出来，那不算问题。
- `python vk_scan.py levels out/soundtrack.wav`：音频逐秒 RMS/峰值（dBFS），并列出比最响处低 30 dB 以上的秒；传视频文件则给出逐秒平均亮度。
- `python vk_finalize.py --out out/<name>.mp4`：loudnorm −14 LUFS + 两遍 x264，压到 `--mb` 指定大小。
- `python vk_scan.py sheet <成片> 5,40,90 [out.png]`：从成片指定时刻抽帧拼图。
- 交付后可删除分段和 `video_noaudio.mp4`。

**6. 封面**
- 封面是单独的脚本：先设 `VK_W/VK_H` 再导入场景模块，按比例摆放元素（每种比例一个进程）。
- 有平台角标、点赞数遮挡的角落：`finish(cv)` 后 `assert not text_in_zones(cv, [(0, 0, .5, .25), (0, .87, .5, 1)])`。

## 脚本一览（scripts/）

| 文件 | 内容 |
|---|---|
| `vk_core.py` | **画布**：`Canvas`（cairo 底层 + 半分辨率加色发光层 `cv.g`，用于泛光），`set_cam` 缩放/平移/旋转/震动，`fit_view` 算出把世界坐标里一块区域放进字幕带以上并居中的镜头参数。<br>**辅助**：缓动 `ss/ease_out/ease_io/back_out`，`win()` 显隐窗口，`hrand` 确定性哈希，`fbm` 噪声，`pnoise`（x 方向首尾相接的噪声，用于贴到球面上的经纬纹理），`tile_noise`（上下左右都首尾相接的频域噪声，`beta` 调粗细：海底、岩壁、焦散等按取模 / BORDER_WRAP 采样的平铺纹理），`worley`（可无缝平铺的细胞噪声：日面米粒、植物细胞、泡沫，`labels=True` 另给每格编号以画细胞壁），`splat_points` 一次画上万颗亚像素点光源（星空、粒子；`col` 可以是逐点的 (N, 3) 颜色），`to_surface`/`paint_img` 贴 numpy 纹理（float 0–1 或 uint8 都行；缓存纹理用 `persist=True`），`equal_earth` 世界地图投影（等积、好看），`sample_points` 不受 32767 限制地按任意多个点采样纹理，`fit_rotation` / `rot_power` / `rotate_lonlat` 从几对经纬点拟合球面旋转并按比例插值（大陆漂移、地图拼图），`lattice_dots` 钉在世界坐标上、随缩放分级淡入的半色调点阵（点阵地图、LED 屏）。<br>**3D**：`Cam(pos, target, fov)` 看向目标的针孔相机（`proj` 把 3D 点投到屏幕，`rays` 给逐像素视线，可在半分辨率上做球内壁等光线求交）；`ortho_project` / `ortho_lonlat` / `sample_equirect` 用一张经纬（等距圆柱）贴图画正射投影的地球或行星，并把经纬点标到球面上。<br>**特效**：`tracer` 弹道、`muzzle` 枪口闪光、`impact` 尘土冲击、`dust_motes` 尘埃、`reticle` 准星、`dashed_line`、`arrow_head`、`polyline`（折线路径，`frac<1` 只画前一段长度，做“一笔笔画出来”的描边）、`rrect`、`panel`、`px_to_user`（屏幕像素换算成当前坐标里的长度，嵌套缩放和旋转下都对，用于线宽）。<br>**文字**：`add_text(cv, '[k]彩色[/] 标记', x, y, size, t=, anim='rise'/'type'/None, scale=, glow=, font=)`，中英混排；`font=` 为单条文字指定一种字体（手写体、楷体、等宽等；该字体缺的字按“指定字体 → 拉丁/中文默认 → 符号字体”依次退回，`has_glyph` / `missing_glyphs` 可查），`add_math` 用 matplotlib mathtext 排公式（真正的上下标、分数、根号；结果按公式缓存，可每帧调用），`set_fonts`（`lat_sans`/`lat2_sans` 给 `sans=True` 的文字配无衬线拉丁字体），`set_tags`；`late=True` + `draw_texts(img, cv.late_texts)` 把字画在整帧后期效果之上；`finish` 后 `cv.text_boxes` 记录每条文字的字墨外框，`text_in_zones(cv, zones)` 检查封面避让区（含 `add_math` 公式）。，`world_text(ctx, ...)` 用 cairo 直接画拉丁字母（跟随镜头变换和透视层，适合表盘、字母表、密文等成百上千个小标签）。<br>**2.5D**：`tilt_homography` + `warp_layer(cv, draw, lw, lh, Hm)` 把一个平面场景（机器、棋盘、桌面）画好后透视贴到倾斜的桌面上，底层和发光层一起变形，灯光照样泛光；`warp_point(Hm, x, y, scale)` 给出层上某点的屏幕坐标（贴标签）。<br>**合成**：`group(cv, fn, a)` 把一段子场景（两层 + 文字）当整体淡入淡出。<br>**后期**：`finish(cv, idx)`（泛光、文字、闪白、高光压缩（`cv.shoulder`，调低才能出纯白）、色差、暗角、颗粒、淡出） |
| `vk_gl.py` | 无头 moderngl 框架：抖动多采样累积 + 快门运动模糊，带 NaN/Inf 保护的 resolve，mip 泛光，ACES，调色，分条渲染防 TDR，`look_at`，`project`（3D 坐标转屏幕坐标，用于贴标签）。着色器约定见文件头注释 |
| `vk_render.py` | `sheet` 联系表 · `render` 并行可续渲分段（`--from/--to` 只重渲某个时间段）· `concat` |
| `vk_audio.py` | 约 35 种音效；乐器 `fm_bell`、`pluck`（Karplus-Strong，音高有几音分误差）、`pluck_exact` / `organ` / `additive`（加法合成，音高精确，适合音程、拍音演示）、`square`/`tri`（无混叠的芯片音乐方波、三角波）、`choir`（共振峰元音合唱垫）、`supersaw`、`pad`、`kick/snare/hat`、`marimba`、`epiano`、`sub`；`reverb`、`echo`、`pingpong`、`Bus`、`render_cues`、`click_rain`（一个事件一声）、`sparkle(lo=, hi=)`（闪光点缀，可压到 2.6 kHz 以下更柔和）、`fade_io`（持续性音效两端的正弦淡入淡出）、`load_bgm`（`offset=` 跳过开头若干秒，把 BGM 的段落挪到想要的画面下）、`automate`（按时间段写音量自动化，如某句台词处把音乐压低 13 dB 再拉回）、`duck`、`level`（慢速电平拉平，缩小安静段与高潮的差距）、`movavg`、`master` |
| `vk_music.py` | 配乐生成：`compose(total, style, seed, bpm=, root=, prog=, arc=)` 返回和 `load_bgm` 同形状的立体声数组，长度正好是 `total` 秒，结尾落在主和弦并淡出；6 种风格，`arc` 能量曲线控制各层进出，同样的参数每次结果相同；`scale_notes` 给调内五声音阶；命令行可直接导出 wav |
| `vk_bgm.py` | BGM 结构分析：速度、逐秒电平、HITS / QUIET / SILENCES、`key_of` 调式估计（Krumhansl 音级轮廓，给出五声音阶 MIDI 音符） |
| `vk_scan.py` | `spikes`（闪帧、NaN 黑块）、`levels`（音频 dBFS / 视频亮度）、`whine`（持续数秒、频率不变的 2.5 kHz 以上窄带尖音）、`ring`（400 Hz 以上同一音高拖 0.8 秒以上的长尾 / 嗡鸣）、成片抽帧 `sheet` |
| `vk_spectral.py` | 光与色觉数学（300–730 nm，含紫外）：`wavelength_rgb` 画彩虹/光谱用的波长→sRGB，CIE 1931 配色函数解析拟合 `cmf`、日光 `daylight`、反射光谱→XYZ→sRGB（`spectrum_xyz`/`xyz_to_linear`/`linear_to_srgb`），Govardovskii 视蛋白模板 `opsin(λmax)` 和 `catches`（任意动物感光细胞的量子捕获，白点归一），`simulate_dichromat`（红/绿色盲模拟），`g`/`sig` 搭反射光谱 |
| `vk_finalize.py` | loudnorm 响度标准化 + 两遍 x264，压到 `--mb` 指定的大小 |

模板 `assets/templates/`：`scenes.py`（分段、字幕、标题、cue、`render_frame`）、`audio.py`（用户 BGM、手写配乐或自动生成配乐，压低音乐、母带处理）。

示例 `examples/`：三期完整短视频的源码（`pendulum_wave`、`chaos_game`、`german_tank`），拿不准分段、字幕和音效时间点、封面脚本怎么写时可以读其中一期的 `scenes.py` / `audio.py` / `cover.py`。只参考结构和工具用法，不要照搬它们的画面风格、配色和叙事。

提示词 `prompts/`：`short-video.md`（2–4 分钟短视频）、`featured-video.md`（5 分钟左右的长片），英文版在 `prompts/en/`，是给 agent 的完整制作要求，用户可以直接复制后改。

## 省 token 的纪律

- 看图只用联系表，每张约 1.5k token。
- 能用数字就不用图：`vk_scan` 的 spikes/levels、音频电平输出、代码里的断言。
- 长时间渲染放后台，用 `tail` 轮询，不要整段读取日志或视频。
- 用户报告某个时间点有问题时，只对那一段做联系表（比如 2 秒内取 6 格），再用 `--from/--to` 只重渲那几段。

## 自测

```bash
python tests/test_kit.py
```
