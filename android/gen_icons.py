import os
from PIL import Image, ImageDraw

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "res")
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def make(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 背景：圆角紫青渐变底
    r = int(size * 0.22)
    for i in range(size):
        t = i / max(1, size - 1)
        c = (int(0x7C + (0x25 - 0x7C) * t), int(0x5C + (0xC8 - 0x5C) * t), int(0xFF + (0xD8 - 0xFF) * t), 255)
        d.line([(0, i), (size, i)], fill=c)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=255)
    img.putalpha(mask)

    d = ImageDraw.Draw(img)
    # 三条提示词横杠
    w = size * 0.52
    x0 = (size - w) / 2
    for idx, (yy, frac) in enumerate([(0.34, 1.0), (0.50, 0.74), (0.66, 0.46)]):
        th = max(2, int(size * 0.062))
        d.rounded_rectangle(
            [x0, size * yy - th / 2, x0 + w * frac, size * yy + th / 2],
            radius=th / 2, fill=(255, 255, 255, 245))
    # 星点
    s = size * 0.075
    cx, cy = size * 0.76, size * 0.29
    d.ellipse([cx - s, cy - s, cx + s, cy + s], fill=(255, 255, 255, 235))
    return img


for dpi, px in SIZES.items():
    out = os.path.join(BASE, "mipmap-" + dpi)
    os.makedirs(out, exist_ok=True)
    make(px).save(os.path.join(out, "ic_launcher.png"))
    print("ok", dpi, px)
