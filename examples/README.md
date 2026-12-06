# 示例工程 / Example projects

三期完整的短视频源码，全部由代码渲染，不含任何图片或音乐素材。可以直接跑出成片，用来确认环境装好了，也可以看一条真实的视频是怎么组织的。

Three complete short videos as source code. Everything is rendered from code, with no image or music assets. Run one to check your setup, or read it to see how a real video is put together. Captions are in Chinese.

| 目录 | 主题 | 时长 | 看点 |
|---|---|---|---|
| [pendulum_wave](pendulum_wave) | 15 个单摆为什么能跳出蛇形舞 / Why 15 pendulums dance like a snake | 2:57 | 最小的一期：一个 `scenes.py` 包含全部画面。3D 相机、物理摆动、每个摆球一个音高 |
| [chaos_game](chaos_game) | 随便乱点为什么画出完美的三角形 / How random dots draw a perfect triangle | 2:53 | 模拟和画面分开：`sim.py` 先算出点，`scenes.py` 再画；音效跟着每个点落下 |
| [german_tank](german_tank) | 凭坦克编号算出德国造了多少坦克 / Counting tanks from serial numbers | 3:06 | 场景搭建：`world.py` 画战场和坦克，`scenes.py` 讲故事 |

<p>
<img src="../docs/examples/pendulum_wave.gif" width="32%" alt="pendulum_wave">
<img src="../docs/examples/chaos_game.gif" width="32%" alt="chaos_game">
<img src="../docs/examples/german_tank.gif" width="32%" alt="german_tank">
</p>

<sub>成片片段 / Clips from the finished videos</sub>

## 每个工程里有什么 / What is in each project

| 文件 | 内容 |
|---|---|
| `scenes.py` | 全部画面：分段、字幕、镜头、音效时间点，提供 `TOTAL` 和 `render_frame(t, idx)` |
| `audio.py` | 音效和配乐的混音 |
| `cover.py` | 封面，一个脚本出三种比例 |
| `sim.py` / `world.py` | 这一期自己的模拟或场景模块 |

## 运行 / Run

先把工具脚本拷进示例目录（和 skill 自己建项目时的做法一样），再依次执行。以 `pendulum_wave` 为例：

Copy the kit scripts into the example folder first, the same way the skill sets up a project, then run the steps. For `pendulum_wave`:

macOS / Linux:

```bash
cd examples/pendulum_wave
cp ../../scripts/*.py .
```

Windows PowerShell:

```powershell
cd examples\pendulum_wave
Copy-Item ..\..\scripts\*.py .
```

然后 / then:

```bash
python vk_render.py sheet --times 1,20,60,100,150,170 --out out/look.png   # 先看几帧 / preview a few frames
python vk_render.py render --workers 4                                     # 渲染全片 / render the film
python audio.py                                                            # 音效和配乐 / sound effects and music
python vk_finalize.py --out out/pendulum_wave.mp4 --mb 40                  # 合成并压制 / mux and encode
python cover.py 1080 1440 out/cover_3x4.png                                # 封面 / covers
python cover.py 1440 1080 out/cover_4x3.png
python cover.py 1920 1080 out/cover_16x9.png
```

内存小就把 `--workers` 调低；渲染中断后重新执行同一条命令会接着渲。

Lower `--workers` if memory is short. Re-running the same render command resumes after an interruption.

## 配乐 / Music

三期默认都用 `vk_music` 生成配乐，风格和调性写在各自 `audio.py` 顶部的 `MUSIC` 里。想用自己的音乐，把 `BGM = None` 改成文件路径即可。

All three generate their music with `vk_music` by default; the style and key are set in `MUSIC` at the top of each `audio.py`. To use your own track, set `BGM` to its path.

这三期原本是配着一首现成的歌做的，画面节奏按那首歌排过。换成生成的配乐后画面不变，但音乐和画面的卡点不如原片精确。

These films were originally cut to an existing song. With generated music the picture is unchanged, but the music does not hit the cuts as precisely as in the original.

## 给 Claude 的说明 / Note for Claude

这些工程是用来参考结构和工具用法的：分段怎么写、字幕和音效时间点怎么排、封面怎么避开角标。做新视频时不要照搬它们的画面风格、配色和叙事，每个主题都应该有自己的样子。

Use these for structure and tool usage only: how sections are written, how captions and sound cues are timed, how covers avoid platform badges. Do not copy their look, palette or storytelling into a new video; each topic deserves its own.
