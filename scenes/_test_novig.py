# 科普图解 · 第二镜：主板特写 + 纽扣电池
# 说明：纯代码画的「矢量插画风」硬件特写，不是照片；能做质感、光扫、虚化感
# 用法：CodeVideo.exe render 主板特写.py -o 主板.mp4 --width 1920 --height 1080 --fps 30 --duration 12

FONT = r"C:\Windows\Fonts\consola.ttf"
FONTC = r"C:\Windows\Fonts\msyh.ttc"

CUT = 6.4          # 切镜时间
PCB = "#0c2018"     # 板基色
GOLD = "#c9a253"
SILK = "#d8e6dd"


def frame(t):
    if t < CUT:
        _board(t / CUT)
        _flash(t)
    else:
        _battery((t - CUT) / (duration - CUT))
        _flash(t)


def _flash(t):
    """切镜瞬间的白闪。"""
    d = abs(t - CUT)
    if d < 0.22:
        _fill("#ffffff", 1 - d / 0.22)


def _fill(c, a):
    a = max(0.0, min(1.0, a))
    hexa = "%02x" % int(a * 210)
    rect(-10, -10, W + 20, H + 20, c + hexa)


# ---------------------------------------------------------------- 主板
def _board(p):
    """p: 0~1 本镜进度。俯视主板，缓慢推近 + 光扫。"""
    gradient("#050a09", "#000202", "radial")
    k = (0.86 + 0.30 * p) * M
    cx, cy = W / 2, H / 2
    drift = -40 * p * M

    def P(x, y):
        return (cx + x * k + drift, cy + y * k)

    def L(a):
        return a * k

    # 板体
    bx0, by0 = P(-1250, -940)
    rect(bx0, by0, L(2500), L(1880), PCB, radius=L(26))
    rect(bx0, by0, L(2500), L(1880), outline="#1b3a2c", width=L(3))

    # 板面纹理（焊盘网格 + 覆铜）
    for i in range(-13, 14):
        for j in range(-11, 11):
            x, y = P(i * 96, j * 96)
            circle(x, y, L(3.2), "#14402e")
    for i in range(-6, 7):
        x, _ = P(i * 200, 0)
        line(x, 0, x, H, rgb(30, 70, 54, 40), 1 * M)

    # 走线（金色，带圆角折线）
    xx = 0
    while xx < 6:
        n = 3 + (xx % 3)
        y0 = (xx - 3) * 210
        pts = []
        for s in range(n):
            pts.append(P(-1150 + s * (2300 / n), y0))
        line(pts, rgb(201, 162, 83, 120), L(4.5))
        pts2 = [(px, py + L(18)) for px, py in pts]
        line(pts2, rgb(201, 162, 83, 45), L(2))
        xx += 1

    # 电容阵列
    for i in range(-5, 6):
        for j in range(-3, 4):
            if (i + j) % 2:
                continue
            x, y = P(i * 168, j * 250)
            circle(x, y, L(13), "#2a3438")
            circle(x, y - L(4), L(0.8), "#7b8a8e")

    # 芯片（四角 + 中央 8086）
    _chip(P, L, -760, -560, 210, "82C")
    _chip(P, L, 700, -520, 170, "BIOS")
    _chip(P, L, -680, 560, 150, "SIO")
    _chip(P, L, 760, 520, 190, "EC")
    _chip(P, L, 0, 60, 400, "8086", bold=True)

    # 丝印
    text("MAINBOARD  REV 2.1", *P(-1080, -790), size=L(22), c=rgb(216, 230, 221, 120), font=FONT)
    text("1978 · 5MHz · 29k 晶体管", *P(420, 860), size=L(20), c=rgb(216, 230, 221, 90), font=FONTC)

    # 光扫（一条斜向高光，从左扫到右）
    sp = clamp(p * 1.25 - 0.12)
    lx = -1300 + 2700 * sp
    quad = [P(lx, -1100), P(lx + 90, -1100), P(lx + 90 - 260, 1100), P(lx - 260, 1100)]
    poly(quad, rgb(190, 255, 230, 26))
    quad2 = [P(lx + 80, -1100), P(lx + 100, -1100), P(lx + 100 - 260, 1100), P(lx + 80 - 260, 1100)]
    poly(quad2, rgb(210, 255, 240, 55))

    # 镜头暗角 + 焦外
    _vignette(0.55)


def _chip(P, L, x, y, s, label, bold=False):
    """芯片：本体 + 引脚 + 丝印 + 第一脚圆点。"""
    x0, y0 = P(x - s / 2, y - s / 2)
    rect(x0, y0, L(s), L(s), "#101a16", radius=L(6))
    rect(x0, y0, L(s), L(s), outline="#2b4a3a", width=L(2))
    rect(x0 + L(10), y0 + L(10), L(s - 20), L(s - 20), outline=rgb(70, 120, 96, 70), width=L(1.2))
    for i in range(7):
        off = L(-s / 2 + 18 + i * (s - 36) / 6)
        px = x0 + L(18) + i * L((s - 36) / 6)
        line(px, y0, px, y0 - L(9), rgb(201, 162, 83, 150), L(3))
        line(px, y0 + L(s), px, y0 + L(s + 9), rgb(201, 162, 83, 150), L(3))
    circle(x0 + L(22), y0 + L(22), L(4), rgb(201, 162, 83, 210))
    text(label, *P(x, y + s / 2 * 0.02), size=L(s * 0.20), c=rgb(214, 228, 219, 210),
         anchor="mm", bold=bold, font=FONT)


def _vignette(strength):\r\n    return
    steps = 14
    for i in range(steps):
        a = 255 * strength * (1 - i / steps) * 0.06
        m = i * 0.055
        rect(-10, -10, W + 20, H * m + 10, rgb(0, 0, 0, int(a)))
        rect(-10, H - H * m, W + 20, H * m + 20, rgb(0, 0, 0, int(a)))
        rect(-10, -10, W * m + 10, H + 20, rgb(0, 0, 0, int(a)))
        rect(W - W * m, -10, W * m + 20, H + 20, rgb(0, 0, 0, int(a)))


# ---------------------------------------------------------------- 纽扣电池
def _battery(p):
    """银色纽扣电池特写：金属渐变 + 环形高光旋转 + 刻字。"""
    gradient("#080a0c", "#010203", "radial")
    k = (0.92 + 0.18 * p) * M
    cx, cy = W / 2, H * 0.52
    R = 330 * k

    glow(cx, cy, R * 2.1, "#5f7488", 0.22)

    # 底座阴影
    ellipse(cx, cy + R * 0.42, R * 1.12, R * 0.30, rgb(0, 0, 0, 150))

    # 金属盘：同心圆做径向渐变
    steps = 46
    for i in range(steps):
        f = i / (steps - 1)
        r = R * (1 - f)
        c = _lerp_col("#3a4249", "#c9d4de", f ** 0.85)
        circle(cx, cy, r, c)

    # 高光带（偏左上的弧）
    a0 = -170 + 8 * sin(p * TAU)
    arc(cx, cy, R * 0.93, R * 0.93, a0, a0 + 70, rgb(255, 255, 255, 90), R * 0.075)
    arc(cx - R * 0.16, cy - R * 0.14, R * 0.62, R * 0.62, a0 + 10, a0 + 52,
        rgb(255, 255, 255, 60), R * 0.05)

    # 边缘台阶 + 外缘
    ring(cx, cy, R * 0.985, R * 0.022, rgb(150, 165, 178, 200))
    ring(cx, cy, R * 0.86, R * 0.014, rgb(90, 102, 112, 220))
    ring(cx, cy, R * 0.80, R * 0.010, rgb(120, 134, 146, 150))

    # 齿状边（电池壳咬边）
    for i in range(36):
        a = i * TAU / 36
        x1 = cx + cos(a) * R * 0.995
        y1 = cy + sin(a) * R * 0.995
        x2 = cx + cos(a) * R * 1.02
        y2 = cy + sin(a) * R * 1.02
        line(x1, y1, x2, y2, rgb(70, 82, 92, 120), R * 0.012)

    # 刻字
    text("CR2032", cx, cy - R * 0.10, size=R * 0.30, c=rgb(58, 68, 76, 235),
         anchor="mm", bold=True, font=FONT)
    text("3V  LITHIUM", cx, cy + R * 0.17, size=R * 0.095, c=rgb(92, 104, 114, 225),
         anchor="mm", font=FONT)
    text("+", cx, cy - R * 0.45, size=R * 0.16, c=rgb(70, 80, 90, 210), anchor="mm", font=FONT)

    # 下方标注
    a = clamp((p - 0.25) / 0.4)
    text("纽扣电池 · 替你记着时间", W / 2, H * 0.90, size=26 * M,
         c="#c9d8e6%s" % ("%02x" % int(a * 255)), anchor="mm", bold=True, font=FONTC)

    _vignette(0.7)


def _lerp_col(c1, c2, f):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))

