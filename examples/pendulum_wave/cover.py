"""python cover.py W H out.png  (3:4 / 4:3 keep all text out of top-left & bottom-left zones)"""
import os, sys
os.environ['VK_W'], os.environ['VK_H'] = sys.argv[1], sys.argv[2]
import cv2, numpy as np, cairo
import vk_core
import scenes as S
from vk_core import W, H, add_text, finish, text_in_zones, Canvas

out = sys.argv[3]
ar = W / H
if ar < 1:          # 3:4
    view = (-0.62, 0.05, 7.6, -0.6, 2.75, 0.0, 74)
elif ar < 1.6:      # 4:3
    view = (-0.62, 0.11, 11.6, -0.9, 2.1, 0.0, 56)
else:               # 16:9
    view = (-0.60, 0.13, 13.4, -0.8, 2.3, 0.0, 50)
cam = S.cam_of(view)
cv = Canvas()
cv.grain = 0
tau = 6.2
S.world(cv, cam, 3.0, S.rig(), tau, 1 / 30)


def shade(y0, y1, a):
    lg = cairo.LinearGradient(0, y0, 0, y1)
    lg.add_color_stop_rgba(0, 0, 0, 0.02, 0)
    lg.add_color_stop_rgba(0.5, 0, 0, 0.02, a)
    lg.add_color_stop_rgba(1, 0, 0, 0.02, 0)
    cv.c.set_source(lg)
    cv.c.rectangle(0, y0, W, y1 - y0)
    cv.c.fill()


G = S.GOLD
if ar < 1:
    shade(H * 0.20, H * 0.50, 0.55)
    add_text(cv, '15个单摆', W * 0.5, H * 0.295, 128, anim=None, weight=900, glow=0.3)
    add_text(cv, '为什么能跳出[h]蛇形舞[/]？', W * 0.5, H * 0.405, 84, anim=None, weight=900, glow=0.25)
    add_text(cv, '乱了又齐的秘密', W - 50, H * 0.935, 52, anim=None, anchor='r', weight=800, color=G)
elif ar < 1.6:
    shade(0, H * 0.48, 0.5)
    add_text(cv, '15个单摆', W - 70, H * 0.135, 120, anim=None, anchor='r', weight=900, glow=0.3)
    add_text(cv, '为什么能跳出[h]蛇形舞[/]？', W * 0.5, H * 0.335, 96, anim=None, weight=900, glow=0.25)
    add_text(cv, '乱了又齐的秘密', W - 60, H * 0.935, 52, anim=None, anchor='r', weight=800, color=G)
else:
    shade(0, H * 0.40, 0.5)
    add_text(cv, '15个单摆，为什么能跳出[h]蛇形舞[/]？', W * 0.5, H * 0.15, 92, anim=None, weight=900, glow=0.3)
    add_text(cv, '乱了又齐的秘密', W - 70, H * 0.93, 56, anim=None, anchor='r', weight=800, color=G)
res = finish(cv, 0)
vk_core._KEEP.clear()
cv2.imwrite(out, cv2.cvtColor(res, cv2.COLOR_RGB2BGR))
bad = text_in_zones(cv, [(0, 0, .5, .25), (0, .87, .5, 1)]) if ar < 1.6 else []
print('wrote', out, res.shape, 'zone violations:', len(bad), [b[0]['markup'] for b in bad] if bad else '')
for d, (x0, y0, x1, y1) in cv.text_boxes:
    print(f"  {d['markup'][:12]:14s} x {x0 / W:.2f}-{x1 / W:.2f}  y {y0 / H:.2f}-{y1 / H:.2f}")
