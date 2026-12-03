# 科普图解 · 第二镜：主板特写 + 纽扣电池
# 纯代码画的「矢量插画风」硬件特写：有质感、光扫、镜头暗角，但不是照片
# 用法：CodeVideo.exe render 主板电池.py -o 主板.mp4 --width 1920 --height 1080 --fps 30 --duration 12

FONT = r"C:\Windows\Fonts\consola.ttf"
FONTC = r"C:\Windows\Fonts\msyh.ttc"

CUT = 6.4             # 切镜时间
PCB = "#0c2018"       # 板基色
GOLD = (201, 162, 83)


def frame(t):
    if t < CUT:
        _board(t / CUT)
    else:
        _battery((t - CUT) / (duration - CUT))
    _flash(t)


def _flash(t):
    d = abs(t - CUT)
    if d < 0.2:
        hexa = "%02x" % int((1 - d / 0.2) * 200)
        rect(-10, -10, W + 20, H + 20, "#ffffff" + hexa)


# ---------------------------------------------------------------- 主板
def _board(p):
    gradient("#04100b", "#000201", "v")
    k = 0.66 + 0.20 * p
    cx, cy = W / 2, H / 2
    dx = -30 * p * M

    def P(x, y):
        return (cx + x * k + dx, cy + y * k)

    def L(a):
        return a * k

    # 板体
    bx0, by0 = P(-1250, -940)
    rect(bx0, by0, L(2500), L(1880), PCB, radius=L(24))
    rect(bx0, by0, L(2500), L(1880), outline="#1a3929", width=L(2.5))

    # 焊盘阵列（板面细点）
    for i in range(-13, 14):
        for j in range(-11, 12):
            if (i * 7 + j * 5) % 3 == 0:
                x, y = P(i * 96, j * 96)
                circle(x, y, L(2.6), "#12402d")

    # 走线：短段 + 直角折线，不做贯穿长线
    for n in range(30):
        y0 = (n - 15) * 118
        x0 = -1080 + ((n * 173) % 1900)
        steps = 3
        h = (n % 2) * 2 - 1
        pts = [P(x0, y0), P(x0 + h * 180, y0), P(x0 + h * 180, y0 + 140 * h),
               P(x0 + h * 380, y0 + 140 * h)]
        line(pts, rgb(150, 122, 62, 85), L(4))
        line([(px, py - L(2)) for px, py in pts], rgb(190, 160, 90, 40), L(1.6))

    # 过孔
    for n in range(26):
        x, y = P(-1050 + ((n * 397) % 2050), -780 + ((n * 233) % 1500))
        circle(x, y, L(8), "#0a1c14")
        circle(x, y, L(8), outline=rgb(GOLD[0], GOLD[1], GOLD[2], 160), width=L(1.6))

    # 贴片电阻 / 电容
    for n in range(16):
        x, y = P(-900 + ((n * 311) % 1800), -700 + ((n * 421) % 1350))
        rect(x, y, L(26), L(13), "#2e3a40", radius=L(2))
        rect(x + L(26), y, L(8), L(13), "#8d8571")
        rect(x - L(8), y, L(8), L(13), "#8d8571")

    # 电解电容
    for n in range(7):
        x, y = P(-980 + n * 330, 760)
        circle(x, y, L(26), "#242f33")
        circle(x, y, L(22), "#2f3c41")
        line(x - L(20), y, x + L(20), y, rgb(160, 170, 175, 90), L(2))

    # 芯片
    _chip(P, L, -790, -600, 230, "82C")
    _chip(P, L, 780, -620, 180, "BIOS")
    _chip(P, L, -810, 610, 160, "SIO")
    _chip(P, L, 830, 600, 200, "EC")
    _chip(P, L, 0, 30, 430, "8086", True)

    # 丝印
    text("U1", *P(-790, -760), size=L(18), c=rgb(216, 230, 221, 110), anchor="mm", font=FONT)
    text("MAINBOARD   REV 2.1", *P(-1060, -850), size=L(22), c=rgb(216, 230, 221, 110), font=FONT)
    text("1978 · 5MHz · 29k 晶体管", *P(-1000, 860), size=L(19),
         c=rgb(216, 230, 221, 85), font=FONTC)

    # 光扫
    sp = clamp(p * 1.3 - 0.1)
    lx = -1250 + 2500 * sp
    quad = [P(lx, -1000), P(lx + 100, -1000), P(lx + 100 - 240, 1000), P(lx - 240, 1000)]
    poly(quad, rgb(180, 255, 225, 22))
    quad2 = [P(lx + 86, -1000), P(lx + 104, -1000), P(lx + 104 - 240, 1000), P(lx + 86 - 240, 1000)]
    poly(quad2, rgb(210, 255, 240, 48))

    _vignette(0.55)


def _chip(P, L, x, y, s, label, big=False):
    x0, y0 = P(x - s / 2, y - s / 2)
    rect(x0, y0, L(s), L(s), "#0e1813", radius=L(5))
    rect(x0, y0, L(s), L(s), outline="#2a4938", width=L(1.8))
    if big:
        rect(x0 + L(26), y0 + L(26), L(s - 52), L(s - 52), outline=rgb(90, 140, 112, 60), width=L(1.2))
    for i in range(7):
        px = x0 + L(16) + i * L((s - 32) / 6)
        line(px, y0, px, y0 - L(10), rgb(GOLD[0], GOLD[1], GOLD[2], 150), L(2.6))
        line(px, y0 + L(s), px, y0 + L(s + 10), rgb(GOLD[0], GOLD[1], GOLD[2], 150), L(2.6))
    for i in range(7):
        py = y0 + L(16) + i * L((s - 32) / 6)
        line(x0, py, x0 - L(10), py, rgb(GOLD[0], GOLD[1], GOLD[2], 150), L(2.6))
        line(x0 + L(s), py, x0 + L(s + 10), py, rgb(GOLD[0], GOLD[1], GOLD[2], 150), L(2.6))
    circle(x0 + L(20), y0 + L(20), L(3.5), rgb(GOLD[0], GOLD[1], GOLD[2], 220))
    text(label, *P(x, y + s * 0.04), size=L(s * 0.19), c=rgb(212, 227, 218, 205),
         anchor="mm", bold=big, font=FONT)


def _vignette(strength):
    steps = 16
    for i in range(steps):
        a = int(255 * strength * (1 - i / steps) * 0.05)
        m = i * 0.05
        rect(-10, -10, W + 20, H * m + 10, rgb(0, 0, 0, a))
        rect(-10, H - H * m, W + 20, H * m + 20, rgb(0, 0, 0, a))
        rect(-10, -10, W * m + 10, H + 20, rgb(0, 0, 0, a))
        rect(W - W * m, -10, W * m + 20, H + 20, rgb(0, 0, 0, a))


# ---------------------------------------------------------------- 纽扣电池
def _battery(p):
    gradient("#080b0e", "#010203", "v")
    cx, cy = W / 2, H * 0.50
    R = 300 * M * (0.94 + 0.16 * p)

    glow(cx, cy, R * 1.9, "#61748a", 0.18)
    ellipse(cx, cy + R * 0.46, R * 1.05, R * 0.26, rgb(0, 0, 0, 140))

    # 金属盘：同心圆模拟径向渐变
    steps = 56
    for i in range(steps):
        f = i / (steps - 1)
        circle(cx, cy, R * (1 - f), _lerp_col("#3d464e", "#cfdae4", f ** 0.75))

    # 顶部高光（偏心，柔，半透明堆叠）
    for i in range(34):
        f = i / 33.0
        a = int(4 + 9 * (1 - f)) 
        circle(cx - R * 0.22, cy - R * 0.24, R * 0.44 * (1 - f * 0.92),
               "#ffffff%02x" % a)

    # 旋转的环形高光
    a0 = -160 + 10 * sin(p * TAU)
    arc(cx, cy, R * 0.90, R * 0.90, a0, a0 + 78, rgb(255, 255, 255, 55), R * 0.045)
    arc(cx, cy, R * 0.78, R * 0.78, a0 + 26, a0 + 66, rgb(255, 255, 255, 40), R * 0.03)

    # 台阶与外缘
    ring(cx, cy, R * 0.98, R * 0.018, rgb(150, 165, 178, 230))
    ring(cx, cy, R * 0.88, R * 0.012, rgb(80, 92, 102, 235))
    ring(cx, cy, R * 0.83, R * 0.008, rgb(130, 144, 156, 170))

    # 咬边齿
    for i in range(48):
        a = i * TAU / 48
        line(cx + cos(a) * R * 0.995, cy + sin(a) * R * 0.995,
             cx + cos(a) * R * 1.015, cy + sin(a) * R * 1.015,
             rgb(60, 72, 82, 110), R * 0.010)

    # 刻字
    text("CR2032", cx, cy - R * 0.08, size=R * 0.28, c=rgb(52, 62, 70, 240),
         anchor="mm", bold=True, font=FONT)
    text("3V  LITHIUM", cx, cy + R * 0.16, size=R * 0.085, c=rgb(88, 100, 110, 225),
         anchor="mm", font=FONT)
    text("+", cx, cy - R * 0.42, size=R * 0.14, c=rgb(66, 76, 86, 215), anchor="mm", font=FONT)

    # 标注
    a = clamp((p - 0.2) / 0.4) * 255
    text("纽扣电池 · 替你记着时间", W / 2, H * 0.905, size=25 * M,
         c="#c9d8e6%02x" % int(a), anchor="mm", bold=True, font=FONTC)

    _vignette(0.7)


def _lerp_col(c1, c2, f):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
