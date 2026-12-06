"""python cover.py 1440 1080 out/cover_4x3.png ; 1080 1440 out/cover_3x4.png ; 1920 1080 out/cover_16x9.png"""
import os, sys
os.environ['VK_W'], os.environ['VK_H'] = sys.argv[1], sys.argv[2]
import math
from PIL import Image
from scenes import *

cv = Canvas()
portrait = H > W
hz = 0.70 if portrait else (0.72 if W / H < 1.5 else 0.58)
paint_img(cv.c, field_bg(hz, 0.66, 1))
smoke(cv, 3.0, W * 0.15, H * hz, 1.3, seed=1, alpha=0.25)
fire(cv, 3.0, W * 0.15, H * hz, 1.2)
pts, real = army_pts()
for (X, z, u), r in zip(pts, real):
    x, y, s = proj(X, z, hz, 1.0 if not portrait else 0.8)
    if x < -s or x > W + s:
        continue
    if r or X > 0.0:          # right side: only real (gold); left side: red ghost army
        if r:
            draw_tank(cv.c, x, y, s, (0.30, 0.20, 0.10), 1.0, simple=s < 40)
            draw_tank(cv.g, x, y, s, (0.55, 0.36, 0.12), 0.35, simple=True)
            tank_rim(cv.g, x, y, s, GOLD, 0.75 * min(1, s / 40), lw=max(1.0, s * 0.02))
            tank_rim(cv.c, x, y, s, GOLD, 0.6, lw=max(0.8, s * 0.012))
        continue
    draw_tank(cv.c, x, y, s, (0.50, 0.09, 0.07), 0.9)
    if s > 12:
        tank_rim(cv.c, x, y, s, (1.0, 0.42, 0.32), 0.7, lw=max(1.0, s * 0.012))
letterbox(cv, 0.7, 0.5)
u = min(W, H * 1.1)


def band(y0, y1, a=0.55):
    g = cairo.LinearGradient(0, H * y0, 0, H * y1)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(0.3, 0, 0, 0, a)
    g.add_color_stop_rgba(0.7, 0, 0, 0, a)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    cv.c.set_source(g)
    cv.c.paint()


if W != 1920:
    band(0.42, 0.66) if portrait else band(0.48, 0.70)
if portrait:
    add_text(cv, '凭几个坦克编号', W / 2, H * 0.30, u / 9.5, glow=0.12)
    add_text(cv, '算出德国造了多少坦克', W / 2, H * 0.38, u / 13, color=GOLD, glow=0.2)
    add_text(cv, '情报 [r]1400[/] 辆', W / 2, H * 0.49, u / 11, glow=0.1)
    add_text(cv, '统计 [k]246[/] 辆', W / 2, H * 0.585, u / 8.5, glow=0.2)
    add_text(cv, '真实：245 辆', W * 0.95, H * 0.935, u / 16, anchor='r', color=CREAM)
elif W / H < 1.5:     # 4:3
    add_text(cv, '凭几个坦克编号', W / 2, H * 0.335, u / 10.5, glow=0.12)
    add_text(cv, '算出德国造了多少坦克', W / 2, H * 0.45, u / 13, color=GOLD, glow=0.2)
    add_text(cv, '情报 [r]1400[/]  vs  统计 [k]246[/]', W / 2, H * 0.60, u / 10, glow=0.12)
    add_text(cv, '真实：245 辆', W * 0.95, H * 0.935, u / 18, anchor='r', color=CREAM)
else:                 # 16:9
    add_text(cv, '凭几个坦克编号，算出德国造了多少坦克', W / 2, H * 0.20, W / 22, glow=0.12)
    add_text(cv, '情报 [r]1400[/]  vs  统计 [k]246[/]', W / 2, H * 0.36, W / 13, glow=0.15)
    add_text(cv, '德国坦克问题 · 真实答案 245', W / 2, H * 0.90, W / 34, color=CREAM)
img = finish(cv, 0)
if W != 1920:
    bad = text_in_zones(cv, [(0, 0, .5, .25), (0, .87, .5, 1)])
    assert not bad, bad
Image.fromarray(img).save(sys.argv[3])
print('saved', sys.argv[3], img.shape)
