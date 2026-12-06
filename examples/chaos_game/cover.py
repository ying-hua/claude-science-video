"""Covers: python cover.py 1440 1080 out/cover_4x3.png | 1080 1440 out/cover_3x4.png | 1920 1080 out/cover_16x9.png
3:4 / 4:3 keep the top-left (x<50%, y<25%) and bottom-left (x<50%, y>87%) free of text."""
import os, sys
os.environ['VK_W'], os.environ['VK_H'] = sys.argv[1], sys.argv[2]
import cv2
import vk_core
from vk_core import *
import scenes as S

out = sys.argv[3]
portrait = H > W
wide = W / H > 1.6
cv = Canvas()
cv.grain = 0.3
S.background(cv)
TC = (720.0, 960.0 - 779.4 / 2)          # world centre of the triangle's bounding box
if wide:
    z, X, Y = 1.0, 720, 570
elif portrait:
    z, X, Y = 0.78, W / 2, 1075
else:
    z, X, Y = 0.93, 500, 662
cam = S.Cam(z, TC, (X, Y))
S.cloud(cv, S.REV_N, cam=cam, style_n=S.REV_N)
S.beacons(cv, 1.0, cam=cam)
Hh = [cam.scr(p) for p in S.HOLE]
S.tri_dash(cv, Hh, S.GOLD, a=0.85, lw=3, glow=0.35)
cx = sum(p[0] for p in Hh) / 3
cy = sum(p[1] for p in Hh) / 3
add_text(cv, '?', cx, cy + 10 * z, size=int(120 * z), anim=None, color=S.GOLD, glow=0.4)
if wide:
    add_text(cv, '随便乱点', S.TX, 300, size=84, anim=None, glow=0.1)
    add_text(cv, '为什么画出了', S.TX, 420, size=84, anim=None, glow=0.1)
    add_text(cv, '[h]完美的三角形[/]？', S.TX, 545, size=92, anim=None, glow=0.3)
    add_text(cv, '混沌游戏 × 谢尔宾斯基三角形', S.TX, 690, size=40, anim=None, color=DIMC, sans=True)
elif portrait:
    add_text(cv, '混沌游戏 · 谢尔宾斯基三角形', W * 0.95, H * 0.095, size=34, anim=None, color=DIMC, sans=True, anchor='r')
    add_text(cv, '随便乱点', W / 2, H * 0.285, size=92, anim=None, glow=0.1)
    add_text(cv, '为什么画出了', W / 2, H * 0.365, size=92, anim=None, glow=0.1)
    add_text(cv, '[h]完美的三角形[/]？', W / 2, H * 0.455, size=104, anim=None, glow=0.3)
else:
    add_text(cv, '混沌游戏 · 谢尔宾斯基三角形', W * 0.96, H * 0.105, size=32, anim=None, color=DIMC, sans=True, anchor='r')
    add_text(cv, '随便乱点', 1170, H * 0.36, size=86, anim=None, glow=0.1)
    add_text(cv, '为什么画出了', 1170, H * 0.47, size=78, anim=None, glow=0.1)
    add_text(cv, '[h]完美的[/]', 1170, H * 0.59, size=92, anim=None, glow=0.3)
    add_text(cv, '[h]三角形[/]？', 1170, H * 0.70, size=92, anim=None, glow=0.3)
    add_text(cv, '20 万个随机点', W * 0.96, H * 0.94, size=34, anim=None, color=DIMC, sans=True, anchor='r')
img = finish(cv, 0)
if not wide:
    bad = text_in_zones(cv, [(0, 0, .5, .25), (0, .87, .5, 1)])
    assert not bad, [b[0]['markup'] for b in bad] if bad and isinstance(bad[0], tuple) else bad
    print('zones clear')
for dd, b in cv.text_boxes:
    print(dd['markup'], 'frac x', round(b[0] / W, 2), round(b[2] / W, 2), 'y', round(b[1] / H, 2), round(b[3] / H, 2))
cv2.imwrite(out, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
print('wrote', out, img.shape)
