"""codevideo.examples —— 内置示例脚本。"""

EXAMPLES: list[tuple[str, str]] = []

_ORBIT = r'''# 每一帧都会执行一次：frame(t)，t 是当前时间（秒）
# 可用变量：W H M TAU PI sin cos noise lerp clamp
# 可用函数：clear gradient circle ring rect line poly text glow hsv rgb

def frame(t):
    gradient("#070a14", "#020309", "v")          # 深空背景

    # 两团星云
    glow(W * 0.72, H * 0.24, 300 * M, "#3b2a8a", 0.20)
    glow(W * 0.20, H * 0.78, 260 * M, "#0b5a7a", 0.16)

    # 星空
    for i in range(110):
        sx = noise(i * 3.13, 1.7) * W
        sy = noise(i * 7.31, 2.9) * H
        tw = 0.30 + 0.70 * abs(sin(t * 1.6 + i * 0.7))
        circle(sx, sy, (0.7 + 1.5 * noise(i * 1.9, 4.1)) * M,
               rgb(190, 214, 255, int(40 + 170 * tw)))

    cx, cy, R = W * 0.5, H * 0.52, 76 * M

    # 行星外圈轨道（只描边：不传 c）
    ellipse(cx, cy, R * 2.4, R * 0.64, outline=rgb(120, 170, 255, 60), width=1.5 * M)
    ellipse(cx, cy, R * 1.85, R * 0.50, outline=rgb(120, 170, 255, 40), width=1.2 * M)

    # 行星本体：发光 + 带光照的球体
    glow(cx, cy, R * 3.4, "#2f6cff", 0.45)
    sphere(cx, cy, R, "#a6d2ff", "#0a1c3f", light=(-0.45, -0.50))
    glow(cx - R * 0.42, cy - R * 0.48, R * 1.1, "#cfe8ff", 0.25)

    # 环绕星尘
    for i in range(240):
        k = i / 240
        ang = t * (0.5 + 0.7 * k) + k * TAU * 3.0
        rr = R * 1.5 + 300 * M * k
        px = cx + cos(ang) * rr
        py = cy + sin(ang * 1.02) * rr * 0.42
        depth = 0.45 + 0.55 * sin(t * 0.9 + k * 11.0)
        col = hsv(0.55 + 0.18 * k + 0.02 * sin(t + k * 9), 0.65, 1.0, 70 + 160 * depth)
        circle(px, py, (1.2 + 2.4 * (1 - k)) * M * depth, col)

    # 字幕
    text("CODE VIDEO", 44 * M, 38 * M, size=26 * M, c="#8ea3c4", bold=True)
    line(44 * M, 76 * M, 264 * M, 76 * M, "#243044", 2 * M)
    text("用几行代码，渲染一段视频", 44 * M, 90 * M, size=17 * M, c="#5c6f8c")
'''

_WAVE = r'''# 频谱 + 大标题：经典「科技感」开场

def frame(t):
    gradient("#101322", "#04050a", "v")

    for i in range(1, 10):                       # 背景网格
        x = W * i / 10
        line(x, 0, x, H, "#141a2c", 1)

    n = 36                                        # 频谱柱
    x0 = W * 0.14
    bw = W * 0.72 / n
    base = H * 0.70
    for i in range(n):
        k = i / (n - 1)
        env = 0.35 + 0.65 * sin(k * PI)
        amp = env * (0.28 + 0.72 * noise(i * 1.7 + t * 2.6))
        h = H * 0.30 * amp
        x = x0 + i * bw
        col = hsv(0.52 + 0.30 * k, 0.85, 1.0)
        rect(x, base - h, bw * 0.62, h, col, radius=min(4 * M, bw * 0.3))
        rect(x, base + 3 * M, bw * 0.62, h * 0.32,          # 倒影
             hsv(0.52 + 0.30 * k, 0.9, 0.62, 95), radius=min(4 * M, bw * 0.3))

    text("CODE → VIDEO", W / 2, H * 0.23, size=100 * M, c="#ffffff",
         anchor="mm", bold=True)
    text("写几行 Python，得到一段视频", W / 2, H * 0.345, size=26 * M,
         c="#8ea0bd", anchor="mm")

    # 进度条
    p = clamp(t / duration)
    rect(W * 0.14, H * 0.90, W * 0.72, 4 * M, "#1b2334", radius=2 * M)
    rect(W * 0.14, H * 0.90, W * 0.72 * p, 4 * M, "#4cc9f0", radius=2 * M)
'''

_KALEIDO = r'''# 万花筒：旋转的菱形阵列

def frame(t):
    gradient("#140a30", "#03040a", "radial")       # 中央紫色的径向背景
    cx, cy = W / 2, H / 2
    glow(cx, cy, 340 * M, "#7c3aed", 0.22)

    for j in range(16):                            # 放射光线
        a = t * 0.15 + j * TAU / 16
        line(cx + cos(a) * 80 * M, cy + sin(a) * 80 * M,
             cx + cos(a) * 560 * M, cy + sin(a) * 560 * M,
             rgb(150, 130, 255, 26), 1.5 * M)

    for band in range(7):
        rr = (62 + band * 46) * M
        spin = t * 0.55 + band * 0.32
        cnt = 6 + band
        for j in range(cnt):
            a = spin + j * TAU / cnt
            x = cx + cos(a) * rr
            y = cy + sin(a) * rr * 0.84
            s = (10 + 8 * sin(t * 1.8 + band * 1.3 + j * 0.5)) * M
            col = hsv((0.62 + band * 0.045 + t * 0.04) % 1.0, 0.72, 1.0, 240)
            poly([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], col)

    r = (128 + 10 * sin(t * 1.4)) * M
    ring(cx, cy, r, 1.6 * M, "#8b5cf6")
    ring(cx, cy, r * 1.18, 1.0 * M, "#4c1d95")
    glow(cx, cy, 46 * M, "#c4b5fd", 0.9)

    text("KALEIDOSCOPE", cx, cy, size=30 * M, c="#ffffff", anchor="mm", bold=True)
'''

_COUNTER = r'''# 进度环 + 百分比数字

def frame(t):
    gradient("#0e1117", "#05060a", "v")
    p = smoothstep(0, duration, t)
    cx, cy = W / 2, H * 0.52
    r = 200 * M

    ring(cx, cy, r, 12 * M, "#1c2432")
    arc(cx, cy, r, r, -90, -90 + 360 * max(p, 0.001), hsv(0.55 + 0.22 * p), 12 * M)

    for m in range(60):                           # 刻度
        a = m * TAU / 60 - PI / 2
        inner = r + 26 * M
        outer = inner + (9 if m % 5 == 0 else 4) * M
        c = "#3c4b63" if m / 60.0 <= p else "#171d29"
        line(cx + cos(a) * inner, cy + sin(a) * inner,
             cx + cos(a) * outer, cy + sin(a) * outer, c, 1.6 * M)

    text(f"{int(p * 100)}%", cx, cy, size=118 * M, c="#ffffff", anchor="mm", bold=True)
    text("正在渲染" if p < 1 else "渲染完成", cx, cy + 104 * M, size=28 * M,
         c="#8b98ad", anchor="mm")
'''

EXAMPLES += [
    ("粒子星系 · 深空", _ORBIT),
    ("频谱 · 标题动画", _WAVE),
    ("万花筒", _KALEIDO),
    ("进度环 · 百分比", _COUNTER),
]

DEFAULT_CODE = _ORBIT


def example_names() -> list[str]:
    return [n for n, _ in EXAMPLES]


def get(name: str) -> str | None:
    for n, c in EXAMPLES:
        if n == name:
            return c
    return None
