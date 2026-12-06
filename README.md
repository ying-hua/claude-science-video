# claude-science-video

**简体中文** | [English](README_EN.md)

一个 Claude Code skill：给它一个主题，它用 Python 代码把整条科普动画视频做出来，包括画面、字幕、音效、配乐、封面、标题和简介。
全程在你自己的电脑上渲染，不调用任何 AI 视频生成模型。

<p>
<img src="docs/examples/pendulum_wave.gif" width="32%" alt="pendulum wave">
<img src="docs/examples/chaos_game.gif" width="32%" alt="chaos game">
<img src="docs/examples/german_tank.gif" width="32%" alt="german tank problem">
</p>

<sub>成片片段，这三期的完整源码在 [examples/](examples)。</sub>

![用这个 skill 做出来的视频封面](docs/gallery.jpg)

<sub>上图每一张都是用这个 skill 渲染的视频封面。</sub>

## 它能做什么

- **画面**：cairo + numpy 的 2D 画布和镜头（缩放、平移、旋转、震动），泛光、颗粒、暗角等后期；需要 3D 时有 moderngl 的 GPU 渲染框架。
- **字幕和文字**：中英混排、彩色标记、入场动画、公式排版。
- **声音**：约 35 种合成音效和十几种乐器；配乐可以用你自己的音乐文件，也可以让它按成片时长自动生成。
- **渲染**：并行分段渲染，中断后可以接着渲，只重渲出问题的那几秒。
- **质检**：不看图、不听声，用数字查闪帧、黑块、音量、刺耳的高音和拖长音。
- **成片**：响度标准化，压到你指定的文件大小；按 3:4、4:3、16:9 出封面，并检查文字没有被平台角标挡住。

所有画面和声音都由代码生成，仓库里不带任何素材。

## 安装

需要先装好 [Claude Code](https://claude.com/claude-code)、Python 3.9 以上和 ffmpeg。

**1. 把仓库克隆到 Claude 的 skills 目录**（目录名必须是 `science-video-kit`）

macOS / Linux：

```bash
git clone https://github.com/ying-hua/claude-science-video ~/.claude/skills/science-video-kit
```

Windows PowerShell：

```powershell
git clone https://github.com/ying-hua/claude-science-video "$env:USERPROFILE\.claude\skills\science-video-kit"
```

**2. 安装 Python 依赖**

```bash
pip install -r ~/.claude/skills/science-video-kit/requirements.txt
```

**3. 确认 ffmpeg 可用**

```bash
ffmpeg -version
```

没有的话：Windows 用 `winget install ffmpeg`，macOS 用 `brew install ffmpeg`，Linux 用系统的包管理器。

**4. 自测（可选）**

```bash
python ~/.claude/skills/science-video-kit/tests/test_kit.py
```

GPU 那一项在没有 OpenGL 4.3 显卡的机器上会自动跳过，不影响 2D 视频。

## 使用

新建一个空文件夹，在里面打开 Claude Code，然后说：

```
用 science-video-kit 做一个科普短视频，主题：为什么足球是 32 块拼成的
```

只给主题时，Claude 会按 [prompts/short-video.md](prompts/short-video.md) 里的默认要求来做。想自己把控细节，就把提示词整段复制出来，改完再发：

| 用途 | 中文 | English |
|---|---|---|
| 2–4 分钟的短视频 | [short-video.md](prompts/short-video.md) | [en/short-video.md](prompts/en/short-video.md) |
| 5 分钟左右的精品长片，可以附上你想好的开场、分幕和名场面 | [featured-video.md](prompts/featured-video.md) | [en/featured-video.md](prompts/en/featured-video.md) |

这两份提示词是从我每天做视频实际在用的提示词整理出来的，里面写了开头怎么抓人、字幕怎么写得像人话、音效的禁忌、封面避开平台角标的位置、标题字数限制等。

做完后你会得到：

```
<项目>/out/
├── <名字>.mp4        成片
├── cover_3x4.png     竖版封面
├── cover_4x3.png     横版封面
├── cover_16x9.png    宽屏封面
├── title.txt         标题和简介
└── script.md         完整文案
```

想做竖屏视频、换分辨率、指定文件大小，直接在提示词里说就行。

想先确认环境没问题，或者想看一条完整的视频是怎么写的，可以跑 [examples/](examples) 里的示例工程。

## 配乐：用自己的，或者让它生成

**用自己的音乐**：把文件放进工作目录，在提示词里写上文件名，例如「背景音乐用 bgm.mp3」。Claude 可以先分析这首歌的速度、重拍、安静段和调式，让画面的切换和音效对得上音乐。音乐的版权由你自己负责。

**让它生成**：不提供音乐文件时，Claude 会用 `vk_music.py` 合成一条和成片等长的配乐，结尾正好落在主和弦上淡出。它是用代码合成出来的，没有版权问题。

| 风格 | 听感 | 适合 |
|---|---|---|
| `wonder` | 好奇、明亮，电钢琴琶音加柔和铺底 | 通用默认 |
| `calm` | 安静、沉思，没有鼓 | 自然、宇宙、慢节奏 |
| `drive` | 推进、悬疑，小调加四拍底鼓 | 解谜、竞速、倒计时 |
| `epic` | 宏大，合唱铺底逐层堆高 | 长片、人类接力式的故事 |
| `playful` | 轻快、俏皮，木琴加轻鼓 | 生活现象、趣味数学 |
| `retro` | 8-bit 芯片音乐 | 游戏、计算机、像素风 |

也可以自己先试听：

```bash
python vk_music.py --total 180 --style epic --seed 3 --out out/bgm.wav
```

换 `--seed` 就换一版旋律。配乐还有一条「能量曲线」，Claude 会让它跟着画面走：高潮画面音乐最满，安静的地方收下来。

自动生成的配乐是合成器风格的铺底音乐，胜在省事和不侵权；想要更有辨识度的音乐，还是建议用自己挑的曲子。

## 运行环境

| 项目 | 要求 |
|---|---|
| Python | 3.9 以上，依赖见 [requirements.txt](requirements.txt) |
| ffmpeg / ffprobe | 在 PATH 里 |
| 内存 | 16 GB 可以开 5 个渲染进程，内存小就少开几个 |
| 显卡 | 只有用 GPU 渲染（`vk_gl.py`）时才需要，支持 OpenGL 4.3 即可 |
| 字体 | 默认用 Windows 自带的 Noto Serif/Sans SC 和 Georgia；Linux 和 macOS 上自动退回系统里的中文字体，也可以用 `vk_core.set_fonts` 指定 |

在 Windows 11 上日常使用；Linux 和 macOS 的字体回退有代码支持，但没有做过完整测试。

## 仓库结构

| 路径 | 内容 |
|---|---|
| [SKILL.md](SKILL.md) | skill 本体：完整流程和每个脚本的用法，Claude 读的就是它 |
| `scripts/vk_core.py` | 画布、镜头、文字、特效、后期 |
| `scripts/vk_gl.py` | moderngl 无头 GPU 渲染框架 |
| `scripts/vk_render.py` | 联系表、并行可续渲的分段渲染 |
| `scripts/vk_audio.py` | 音效、乐器、混音、母带 |
| `scripts/vk_music.py` | 按时长生成配乐 |
| `scripts/vk_bgm.py` | 分析你提供的音乐：速度、重拍、安静段、调式 |
| `scripts/vk_scan.py` | 数值质检：闪帧、黑块、电平、刺耳高音、拖长音 |
| `scripts/vk_spectral.py` | 光谱和色觉计算（彩虹、色盲模拟、动物视觉） |
| `scripts/vk_finalize.py` | 响度标准化和压制 |
| `assets/templates/` | 场景和音频的起步模板 |
| `prompts/` | 短视频和长视频的完整提示词 |
| [examples/](examples) | 三期完整短视频的源码，可以直接跑出成片 |
| `references/pitfalls.md` | 踩过的技术坑和解法 |
| `tests/test_kit.py` | 自测 |

## 常见问题

**需要会写代码吗？** 不需要。代码由 Claude 写和运行，你只管提需求、看成片、说哪里要改。

**哪里不满意怎么改？** 直接告诉 Claude 时间点和问题，比如「1 分 20 秒那段字幕太快」。它只会重渲那几秒，不用整片重来。

**能做英文视频吗？** 能。你用哪种语言提需求，字幕、标题和简介就用哪种语言；也可以直接说「做成英文的」。英文版提示词在 `prompts/en/`，封面和标题规则是按 YouTube、TikTok 写的。

**可以商用吗？** 代码是 MIT 许可，做出来的视频归你。视频里用到的真实照片和你自己提供的音乐，需要你自己确认许可。

## 许可

[MIT](LICENSE)
