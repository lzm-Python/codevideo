"""codevideo.api —— 用户脚本可以调用的绘图 API。

每一帧都会被构造成一个 ``Painter``，`frame(t)` 里调用的绘图函数
（clear / rect / circle / text ...）都会画到当前帧上。
所有坐标、尺寸都以「逻辑像素」为单位，分辨率变化时请用 W、H、M 换算。
"""

from __future__ import annotations

import colorsys
import math
import os
import sys
from typing import Iterable, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

TAU = math.tau
PI = math.pi

__all__ = ["Painter", "color", "rgb", "hsv", "lerp", "clamp", "smoothstep", "noise"]


# --------------------------------------------------------------------------- #
# 颜色
# --------------------------------------------------------------------------- #
_NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "lime": (0, 255, 0), "blue": (0, 0, 255),
    "yellow": (255, 255, 0), "cyan": (0, 255, 255), "magenta": (255, 0, 255),
    "orange": (255, 165, 0), "purple": (128, 0, 128), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "pink": (255, 192, 203), "gold": (255, 215, 0),
    "navy": (0, 0, 128), "teal": (0, 128, 128), "transparent": (0, 0, 0, 0),
}


def _u8(v) -> int:
    v = int(round(float(v)))
    return 0 if v < 0 else 255 if v > 255 else v


def color(c, alpha: float | None = None) -> tuple[int, int, int, int]:
    """把各种颜色写法统一成 (r, g, b, a)。

    支持 ``"#4cc9f0"``、``"#4cc9f0cc"``、``"red"``、``(r, g, b)``、
    ``(r, g, b, a)``、``0~255`` 的灰度值。
    """
    a = 255
    if isinstance(c, str):
        s = c.strip()
        if s.startswith("#"):
            h = s[1:]
            if len(h) == 3:
                h = "".join(ch * 2 for ch in h)
            if len(h) == 4:
                h = "".join(ch * 2 for ch in h)
            if len(h) == 6:
                r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            elif len(h) == 8:
                r, g, b, a = (int(h[i:i + 2], 16) for i in (0, 2, 4, 6))
            else:
                raise ValueError(f"无法识别的颜色 {c!r}")
        elif s.lower() in _NAMED:
            r, g, b = _NAMED[s.lower()][:3]
            if len(_NAMED[s.lower()]) == 4:
                a = _NAMED[s.lower()][3]
        else:
            raise ValueError(f"无法识别的颜色 {c!r}")
    elif isinstance(c, (int, float)) and not isinstance(c, bool):
        r = g = b = c
    elif isinstance(c, (tuple, list)):
        if len(c) == 3:
            r, g, b = c
        elif len(c) == 4:
            r, g, b, a = c
        else:
            raise ValueError(f"颜色需要 3 或 4 个分量，收到 {c!r}")
    else:
        raise TypeError(f"无法识别的颜色类型 {type(c).__name__}")

    if alpha is not None:
        a = float(a) * float(alpha)
    return (_u8(r), _u8(g), _u8(b), _u8(a))


def rgb(r, g, b, a=255) -> tuple[int, int, int, int]:
    """由 0~255 的 R/G/B(/A) 组成颜色。"""
    return color((r, g, b, a))


def hsv(h, s=1.0, v=1.0, a=255) -> tuple[int, int, int, int]:
    """由 HSV 组成颜色，h 可以是 0~1 的小数或 0~360 的角度。"""
    h = float(h)
    if abs(h) > 1.0:
        h = h / 360.0
    h = h % 1.0
    r, g, b = colorsys.hsv_to_rgb(h, max(0.0, min(1.0, float(s))), max(0.0, min(1.0, float(v))))
    return (_u8(r * 255), _u8(g * 255), _u8(b * 255), _u8(a))


# --------------------------------------------------------------------------- #
# 数值工具
# --------------------------------------------------------------------------- #
def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, k):
    return a + (b - a) * k


def smoothstep(a, b, v):
    if b == a:
        return 0.0 if v < a else 1.0
    k = clamp((v - a) / (b - a))
    return k * k * (3 - 2 * k)


def _hash1(n: float) -> float:
    s = math.sin(n * 12.9898) * 43758.5453
    return s - math.floor(s)


def noise(x: float, y: float = 0.0) -> float:
    """平滑的值噪声，返回 0~1，适合做有机抖动。"""
    if y:
        v = _hash1(x * 127.1 + y * 311.7)
        u = _hash1(x * 269.5 + y * 183.3)
        return v * 0.6 + u * 0.4
    i = math.floor(x)
    f = x - i
    u = f * f * (3 - 2 * f)
    return _hash1(i) * (1 - u) + _hash1(i + 1) * u


# --------------------------------------------------------------------------- #
# 字体
# --------------------------------------------------------------------------- #
_FONT_DIRS = []
if os.name == "nt":
    _FONT_DIRS.append(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
_FONT_DIRS.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts"))

_REGULAR = ["msyh.ttc", "msyh.ttf", "segoeui.ttf", "simhei.ttf", "arial.ttf",
            "DejaVuSans.ttf", "NotoSansSC-Regular.otf"]
_BOLD = ["msyhbd.ttc", "msyhbd.ttf", "segoeuib.ttf", "simhei.ttf", "arialbd.ttf",
         "DejaVuSans-Bold.ttf", "NotoSansSC-Bold.otf"]

_font_file_cache: dict[bool, str | None] = {}


def _find_font(bold: bool) -> str | None:
    if bold in _font_file_cache:
        return _font_file_cache[bold]
    found = None
    for name in (_BOLD if bold else _REGULAR):
        for d in _FONT_DIRS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                found = p
                break
        if found:
            break
    _font_file_cache[bold] = found
    return found


def load_font(size: int, bold: bool = False, path: str | None = None) -> ImageFont.FreeTypeFont:
    size = max(1, int(round(size)))
    p = path or _find_font(bold)
    if p:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


# --------------------------------------------------------------------------- #
# 抖动（消除渐变色带）
# --------------------------------------------------------------------------- #
_DITHER: Image.Image | None = None
_GRADIENT_CACHE: dict = {}


def _dither_tile() -> Image.Image:
    """256x256 的 0/1 抖动图，用来消除暗色渐变上的色带。"""
    global _DITHER
    if _DITHER is None:
        n = 256
        raw = os.urandom(n * n)
        _DITHER = Image.frombytes("L", (n, n), bytes(1 if b < 128 else 0 for b in raw))
    return _DITHER


# --------------------------------------------------------------------------- #
# 绘制
# --------------------------------------------------------------------------- #
class Painter:
    """一帧的绘制画布。"""

    def __init__(self, width: int = 1280, height: int = 720, aa: int = 1, bg="#000000"):
        self.W = max(2, int(width))
        self.H = max(2, int(height))
        self.S = max(1, int(aa))
        self.pw = self.W * self.S
        self.ph = self.H * self.S
        self.img = Image.new("RGB", (self.pw, self.ph), color(bg)[:3])
        self._d = ImageDraw.Draw(self.img)
        self._fonts: dict = {}
        self._glow: dict = {}
        self._spheres: dict = {}
        self._images: dict = {}

    # -- 内部工具 ---------------------------------------------------------
    def _clip(self, box):
        x0, y0, x1, y1 = box
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        x0 = max(0, int(math.floor(x0)))
        y0 = max(0, int(math.floor(y0)))
        x1 = min(self.pw, int(math.ceil(x1)))
        y1 = min(self.ph, int(math.ceil(y1)))
        return x0, y0, x1, y1

    def _box(self, x0, y0, x1, y1, pad: float = 0.0):
        s = self.S
        return ((x0 - pad) * s, (y0 - pad) * s, (x1 + pad) * s, (y1 + pad) * s)

    def _shape(self, box, painter, alpha: int):
        """在 box（逻辑坐标）范围内绘制；带透明度时做局部 alpha 混合。"""
        if alpha >= 255:
            painter(self._d, 0.0, 0.0, False)
            return
        x0, y0, x1, y1 = self._clip(box)
        if x1 - x0 < 1 or y1 - y0 < 1:
            return
        tile = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        painter(ImageDraw.Draw(tile), -float(x0), -float(y0), True)
        region = self.img.crop((x0, y0, x1, y1)).convert("RGBA")
        self.img.paste(Image.alpha_composite(region, tile).convert("RGB"), (x0, y0))

    # -- 清屏 / 背景 -------------------------------------------------------
    def clear(self, c="#000000"):
        """用纯色铺满整帧。"""
        self._d.rectangle([0, 0, self.pw - 1, self.ph - 1], fill=color(c)[:3])

    bg = clear

    def gradient(self, c1="#000000", c2="#ffffff", direction="v",
                 x=0, y=0, w=None, h=None, dither=True):
        """线性/径向渐变。direction: "v" 竖, "h" 横, "radial" 径向。"""
        w = self.W - x if w is None else w
        h = self.H - y if h is None else h
        pw, ph = int(round(w * self.S)), int(round(h * self.S))
        if pw < 1 or ph < 1:
            return
        d = str(direction).lower()
        key = (pw, ph, color(c1), color(c2), d, bool(dither))
        g = _GRADIENT_CACHE.get(key)
        if g is None:
            if d in ("radial", "r", "圆"):
                mask = Image.radial_gradient("L").resize((pw, ph), Image.BILINEAR)
            else:
                mask = Image.linear_gradient("L")
                if d in ("h", "horizontal", "横"):
                    mask = mask.transpose(Image.Transpose.ROTATE_90)
                mask = mask.resize((pw, ph), Image.BILINEAR)
            g = ImageOps.colorize(mask, color(c1)[:3], color(c2)[:3]).convert("RGB")
            if dither:
                try:
                    dth = _dither_tile().resize((pw, ph), Image.NEAREST).convert("RGB")
                    g = ImageChops.add(g, dth)
                except Exception:
                    pass
            if len(_GRADIENT_CACHE) > 8:
                _GRADIENT_CACHE.clear()
            _GRADIENT_CACHE[key] = g
        self.img.paste(g, (int(round(x * self.S)), int(round(y * self.S))))

    # -- 基本图形 ---------------------------------------------------------
    # -- 颜色/填充语义 -----------------------------------------------------
    def _inks(self, c, outline):
        """c=None 表示不填充；只给 outline 时就只描边。"""
        col = color(c) if c is not None else None
        oc = color(outline) if outline is not None else None
        if col is None and oc is None:
            col = color("#ffffff")
        alpha = min(col[3] if col is not None else 255, oc[3] if oc is not None else 255)
        return col, oc, alpha

    @staticmethod
    def _kw(col, oc, rgba, width_px=None):
        kw = {}
        if col is not None and col[3] > 0:
            kw["fill"] = col if rgba else col[:3]
        if oc is not None:
            kw["outline"] = oc if rgba else oc[:3]
            if width_px is not None:
                kw["width"] = width_px
        return kw

    # -- 基本图形 ---------------------------------------------------------
    def rect(self, x, y, w, h, c=None, radius=0, outline=None, width=1):
        """矩形；radius 为圆角半径。只描边时省略 c。"""
        x0, y0 = x, y
        x1, y1 = x + w, y + h
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        col, oc, alpha = self._inks(c, outline)
        s = self.S
        r = max(0.0, float(radius)) * s
        wpx = max(1, int(round(width * s)))

        def paint(d, ox, oy, rgba):
            box = [x0 * s + ox, y0 * s + oy, x1 * s + ox, y1 * s + oy]
            kw = self._kw(col, oc, rgba, wpx)
            if r > 0.5:
                d.rounded_rectangle(box, radius=r, **kw)
            else:
                d.rectangle(box, **kw)

        self._shape(self._box(x0, y0, x1, y1, max(2, width + 2)), paint, alpha)

    def circle(self, cx, cy, radius, c=None, outline=None, width=1):
        """圆。只描边时省略 c。"""
        r = abs(float(radius))
        col, oc, alpha = self._inks(c, outline)
        s = self.S
        wpx = max(1, int(round(width * s)))
        pad = max(2.0, width + 2)

        def paint(d, ox, oy, rgba):
            kw = self._kw(col, oc, rgba, wpx)
            d.ellipse([(cx - r) * s + ox, (cy - r) * s + oy,
                       (cx + r) * s + ox, (cy + r) * s + oy], **kw)

        self._shape(self._box(cx - r, cy - r, cx + r, cy + r, pad), paint, alpha)

    def ellipse(self, cx, cy, rx, ry, c=None, outline=None, width=1):
        """椭圆。只描边时省略 c。"""
        rx, ry = abs(float(rx)), abs(float(ry))
        col, oc, alpha = self._inks(c, outline)
        s = self.S
        wpx = max(1, int(round(width * s)))
        pad = max(2.0, width + 2)

        def paint(d, ox, oy, rgba):
            kw = self._kw(col, oc, rgba, wpx)
            d.ellipse([(cx - rx) * s + ox, (cy - ry) * s + oy,
                       (cx + rx) * s + ox, (cy + ry) * s + oy], **kw)

        self._shape(self._box(cx - rx, cy - ry, cx + rx, cy + ry, pad), paint, alpha)

    def ring(self, cx, cy, radius, width=2, c="#ffffff"):
        """圆环（只描边）。"""
        return self.circle(cx, cy, radius, c=None, outline=c, width=width)

    def arc(self, cx, cy, rx, ry, start, end, c="#ffffff", width=2):
        """圆弧；start/end 为角度（度），从 3 点钟方向顺时针。"""
        rx, ry = abs(float(rx)), abs(float(ry))
        col = color(c)
        s = self.S
        wpx = max(1, int(round(width * s)))
        pad = wpx / s + 2

        def paint(d, ox, oy, rgba):
            d.arc([(cx - rx) * s + ox, (cy - ry) * s + oy,
                   (cx + rx) * s + ox, (cy + ry) * s + oy],
                  float(start), float(end), fill=col if rgba else col[:3], width=wpx)

        self._shape(self._box(cx - rx, cy - ry, cx + rx, cy + ry, pad), paint, col[3])

    def line(self, x1, y1, x2, y2=None, c="#ffffff", width=1):
        """直线。也可以传入点列表：line([(x1,y1),(x2,y2),...], c=..., width=...)"""
        if isinstance(x1, (list, tuple)) and x1 and isinstance(x1[0], (list, tuple, complex)):
            return self.polyline(list(x1), c=c, width=width)
        if x2 is None or y2 is None:
            raise TypeError("line 需要 4 个坐标 (x1, y1, x2, y2)")
        col = color(c)
        s = self.S
        wpx = max(1, int(round(width * s)))
        pad = wpx / s + 2

        def paint(d, ox, oy, rgba):
            d.line([(x1 * s + ox, y1 * s + oy), (x2 * s + ox, y2 * s + oy)],
                   fill=col if rgba else col[:3], width=wpx)

        self._shape(self._box(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), pad),
                    paint, col[3])

    def polyline(self, points, c="#ffffff", width=1, closed=False, joint="curve"):
        """折线；closed=True 时首尾相连。"""
        pts = [(float(p[0]), float(p[1])) for p in points]
        if len(pts) < 2:
            return
        if closed:
            pts.append(pts[0])
        col = color(c)
        s = self.S
        wpx = max(1, int(round(width * s)))
        pad = wpx / s + 2
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]

        def paint(d, ox, oy, rgba):
            d.line([(px * s + ox, py * s + oy) for px, py in pts],
                   fill=col if rgba else col[:3], width=wpx, joint=joint)

        self._shape(self._box(min(xs), min(ys), max(xs), max(ys), pad), paint, col[3])

    def poly(self, points, c=None, outline=None, width=1):
        """多边形（实心或描边）。"""
        pts = [(float(p[0]), float(p[1])) for p in points]
        if len(pts) < 3:
            return
        col, oc, alpha = self._inks(c, outline)
        s = self.S
        wpx = max(1, int(round(width * s)))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        pad = max(2.0, width + 2)

        def paint(d, ox, oy, rgba):
            xy = [(px * s + ox, py * s + oy) for px, py in pts]
            d.polygon(xy, **self._kw(col, oc, rgba, wpx))

        self._shape(self._box(min(xs), min(ys), max(xs), max(ys), pad), paint, alpha)

    # -- 球体（带光照方向） ------------------------------------------------
    def sphere(self, cx, cy, radius, c1="#bfe0ff", c2="#0d2a5c",
               light=(-0.35, -0.35), soften=0.006):
        """带光照的球体：c1 高光色，c2 暗部色，light 为光源方向（-1~1）。"""
        r = abs(float(radius))
        if r < 1:
            return
        n = 256
        lx = max(-0.9, min(0.9, float(light[0])))
        ly = max(-0.9, min(0.9, float(light[1])))
        key = (color(c1)[:3], color(c2)[:3], round(lx, 2), round(ly, 2))
        spr = self._spheres.get(key)
        if spr is None:
            half = n / 2.0
            g = Image.radial_gradient("L")
            dx = int(round(-lx * half * 0.55))
            dy = int(round(-ly * half * 0.55))
            g = g.crop((max(0, dx), max(0, dy),
                        min(n, n + dx), min(n, n + dy))).resize((n, n), Image.BILINEAR)
            g = g.point(lambda v: min(255, int(v * 1.30)))
            rgb = ImageOps.colorize(g, color(c1)[:3], color(c2)[:3]).convert("RGBA")
            mask = Image.new("L", (n, n), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, n - 1, n - 1], fill=255)
            try:
                from PIL import ImageFilter
                mask = mask.filter(ImageFilter.GaussianBlur(max(0.5, n * float(soften))))
            except Exception:
                pass
            rgb.putalpha(mask)
            spr = rgb
            if len(self._spheres) > 24:
                self._spheres.clear()
            self._spheres[key] = spr
        size = max(2, int(round(r * 2 * self.S)))
        if size != spr.width:
            spr = spr.resize((size, size), Image.LANCZOS)
        pos = (int(round(cx * self.S - size / 2)), int(round(cy * self.S - size / 2)))
        self.img.paste(spr, pos, spr)

    def glow(self, cx, cy, radius, c="#4cc9f0", strength=1.0, steps=24):
        """柔光光晕，适合做霓虹/粒子发光。"""
        r = abs(float(radius))
        if r < 1:
            return
        col = color(c)
        strength = max(0.0, min(1.0, float(strength)))
        key = (col[:3], round(strength, 2))
        sprite = self._glow.get(key)
        if sprite is None:
            n = 128
            sprite = Image.new("RGBA", (n * 2, n * 2), (0, 0, 0, 0))
            d = ImageDraw.Draw(sprite)
            for i in range(n, 0, -1):
                f = i / n
                a = int(255 * strength * (1.0 - f) ** 2.0)
                if a <= 0:
                    continue
                d.ellipse([n - i, n - i, n + i, n + i], fill=(col[0], col[1], col[2], a))
            self._glow[key] = sprite
            if len(self._glow) > 96:
                self._glow.clear()
        size = max(2, int(round(r * 2 * self.S)))
        if size != sprite.width:
            sprite = sprite.resize((size, size), Image.BILINEAR)
        pos = (int(round(cx * self.S - size / 2)), int(round(cy * self.S - size / 2)))
        self.img.paste(sprite, pos, sprite)

    def text(self, s, x, y, size=32, c="#ffffff", anchor="lt", bold=False,
             font=None, stroke_width=0, stroke_fill=None, spacing=4, align="left"):
        """文字。anchor 两字符：水平 l/m/r + 垂直 t/m/b（"lt" 左上, "mm" 正中）。"""
        s = str(s)
        col = color(c)
        sf = color(stroke_fill) if stroke_fill is not None else None
        f = self._font(size, bold, font)
        sc = self.S
        sw = max(0, int(round(stroke_width * sc)))
        sp = max(1, int(round(spacing * sc)))
        multiline = "\n" in s or "\r" in s

        try:
            bb = self._d.multiline_textbbox((0, 0), s, font=f, spacing=sp, align=align)
            tw, th = (bb[2] - bb[0]) / sc, (bb[3] - bb[1]) / sc
        except Exception:
            bb = (0, 0, 0, 0)
            tw, th = len(s) * float(size) * 0.6, float(size) * 1.3

        ax = {"l": 0.0, "m": -tw / 2, "r": -tw}.get(anchor[0], 0.0)
        ay = {"t": 0.0, "m": -th / 2, "b": -th, "a": -th * 0.0, "s": -th / 2}.get(anchor[1], 0.0)
        left, top = x + ax, y + ay
        pad = max(4.0, float(size) * 0.5, stroke_width + 2)

        def paint(d, ox, oy, rgba):
            fill = col if rgba else col[:3]
            kw = dict(font=f, fill=fill, spacing=sp, align=align)
            if sw:
                kw["stroke_width"] = sw
                kw["stroke_fill"] = (sf if rgba else sf[:3]) if sf else fill
            if multiline:
                d.multiline_text((left * sc + ox - bb[0], top * sc + oy - bb[1]),
                                 s, **kw)
            else:
                d.text((left * sc + ox, top * sc + oy), s, anchor="la", **kw)

        self._shape((left - pad, top - pad, left + tw + pad, top + th + pad), paint, col[3])

    def _font(self, size, bold=False, font=None):
        s = max(1, int(round(float(size) * self.S)))
        key = (s, bool(bold), font)
        f = self._fonts.get(key)
        if f is None:
            f = load_font(s, bold, font)
            self._fonts[key] = f
        return f

    def measure(self, s, size=32, bold=False, font=None):
        """测量文字尺寸，返回 (宽, 高)（逻辑像素）。"""
        f = self._font(size, bold, font)
        try:
            bbox = self._d.multiline_textbbox((0, 0), str(s), font=f)
        except Exception:
            return (len(str(s)) * size * 0.6, size * 1.2)
        return ((bbox[2] - bbox[0]) / self.S, (bbox[3] - bbox[1]) / self.S)

    def image(self, path, x=0, y=0, w=None, h=None, anchor="lt"):
        """贴一张图片（PNG/JPG），保持宽高比时可只给 w 或 h。"""
        key = str(path)
        src = self._images.get(key)
        if src is None:
            src = Image.open(path)
            src.load()
            if src.mode != "RGBA":
                src = src.convert("RGBA")
            self._images[key] = src
        iw, ih = src.size
        if w is None and h is None:
            w, h = iw, ih
        elif w is None:
            w = ih and (h * iw / ih)
        elif h is None:
            h = (w * ih / iw)
        tw, th = max(1, int(round(w * self.S))), max(1, int(round(h * self.S)))
        if (tw, th) != src.size:
            src = src.resize((tw, th), Image.LANCZOS)
        sx, sy = x * self.S, y * self.S
        if anchor[0] in "mc":
            sx -= tw / 2
        elif anchor[0] in "rb":
            sx -= tw
        if anchor[1] in "mc":
            sy -= th / 2
        elif anchor[1] in "rb":
            sy -= th
        self.img.paste(src, (int(round(sx)), int(round(sy))), src)

    def result(self) -> Image.Image:
        """得到最终的一帧 RGB 图像。"""
        if self.S > 1:
            return self.img.resize((self.W, self.H), Image.LANCZOS)
        return self.img

    # -- 给用户脚本的命名空间 ---------------------------------------------
    def namespace(self, **extra) -> dict:
        ns = {
            # 画布信息
            "W": self.W, "H": self.H, "AA": self.S,
            "M": min(self.W, self.H) / 720.0,
            "TAU": TAU, "PI": PI,
            "math": math, "random": __import__("random").Random(),
            # 数学
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "atan2": math.atan2, "sqrt": math.sqrt, "hypot": math.hypot,
            "exp": math.exp, "log": math.log, "pow": math.pow, "fmod": math.fmod,
            "floor": math.floor, "ceil": math.ceil, "abs": abs, "round": round,
            "radians": math.radians, "degrees": math.degrees,
            # 数值/颜色
            "clamp": clamp, "lerp": lerp, "smoothstep": smoothstep, "noise": noise,
            "rgb": rgb, "rgba": rgb, "hsv": hsv, "color": color,
            # 绘图
            "clear": self.clear, "bg": self.clear, "gradient": self.gradient,
            "rect": self.rect, "circle": self.circle, "ellipse": self.ellipse,
            "ring": self.ring, "arc": self.arc, "line": self.line,
            "polyline": self.polyline, "poly": self.poly, "glow": self.glow,
            "sphere": self.sphere,
            "text": self.text, "measure": self.measure, "image": self.image,
            # 元信息（会被引擎覆盖）
            "t": 0.0, "frame": None, "fps": 30.0, "duration": 1.0, "total": 30,
        }
        ns.update(extra)
        return ns
