"""生成程序图标 app.ico（开发期一次性使用）。"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# 背景：深色圆角方块 + 竖向渐变
radius = int(S * 0.22)
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill="#0d1522")
grad = Image.new("RGB", (1, S))
for y in range(S):
    k = y / (S - 1)
    r = int(16 + (9 - 16) * k)
    g = int(26 + (14 - 26) * k)
    b = int(44 + (26 - 44) * k)
    grad.putpixel((0, y), (r, g, b))
grad = grad.resize((S, S))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill=255)
img.paste(grad, (0, 0), mask)
d = ImageDraw.Draw(img)

# 外发光
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([S * 0.18, S * 0.18, S * 0.82, S * 0.82], fill=(64, 160, 255, 90))
glow = glow.filter(ImageFilter.GaussianBlur(S * 0.10))
img = Image.alpha_composite(img, glow)
d = ImageDraw.Draw(img)

# 胶片边孔
for i in range(5):
    y = S * 0.20 + i * S * 0.15
    for x in (S * 0.08, S * 0.80):
        d.rounded_rectangle([x, y, x + S * 0.12, y + S * 0.075], radius=S * 0.015,
                            fill=(76, 201, 240, 110))

# 播放三角
cx, cy = S * 0.46, S * 0.5
r = S * 0.26
tri = [(cx - r * 0.55, cy - r), (cx - r * 0.55, cy + r), (cx + r * 0.95, cy)]
d.polygon(tri, fill=(240, 250, 255, 255))
d.line(tri + [tri[0]], fill=(76, 201, 240, 255), width=int(S * 0.012), joint="curve")

# 底部进度线
d.rounded_rectangle([S * 0.20, S * 0.84, S * 0.80, S * 0.84 + S * 0.022],
                    radius=S * 0.012, fill=(76, 201, 240, 210))

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "codevideo", "app.ico")
img.save(out, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("saved", out)
