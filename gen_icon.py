# -*- coding: utf-8 -*-
"""生成 app 图标 192/512"""
import os
from PIL import Image, ImageDraw

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')


def grad(size, c1, c2, horizontal=True):
    im = Image.new('RGB', (size, size))
    d = ImageDraw.Draw(im)
    for i in range(size):
        t = i / max(1, size - 1)
        r = int(c1[0] + (c2[0] - c1[0]) * t)
        g = int(c1[1] + (c2[1] - c1[1]) * t)
        b = int(c1[2] + (c2[2] - c1[2]) * t)
        if horizontal:
            d.line([(i, 0), (i, size)], fill=(r, g, b))
        else:
            d.line([(0, i), (size, i)], fill=(r, g, b))
    return im


def make(size, path):
    bg = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    # 圆角底
    base = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    bd.rounded_rectangle([0, 0, size, size], radius=int(size * 0.22), fill=(13, 16, 24, 255))
    # 渐变光斑
    g = grad(size, (124, 92, 255), (34, 211, 238)).convert('RGBA')
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [int(size * .12), int(size * .12), int(size * .88), int(size * .88)],
        radius=int(size * .2), outline=255, width=max(2, int(size * 0.035)))
    base.paste(g, (0, 0), mask)

    d = ImageDraw.Draw(base)
    # 三条横线 + 一个圆
    w = max(3, int(size * 0.055))
    x0, x1 = int(size * .26), int(size * .70)
    for i, y in enumerate([int(size * .36), int(size * .5), int(size * .64)]):
        xe = x1 if i < 2 else int(size * .55)
        d.line([(x0, y), (xe, y)], fill=(255, 255, 255, 235), width=w)
    r = int(size * 0.085)
    cx, cy = int(size * .685), int(size * .64)
    d.ellipse([cx - r, cy - r, cx - r + 2 * r, cy - r + 2 * r],
              outline=(255, 255, 255, 245), width=w)
    base.save(path)


if __name__ == '__main__':
    make(192, os.path.join(BASE, 'icon-192.png'))
    make(512, os.path.join(BASE, 'icon-512.png'))
    print('icons ok')
