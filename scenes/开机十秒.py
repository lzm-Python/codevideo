# 科普图解：开机后的十秒，究竟发生了什么
# 风格：深空底 + 等宽终端字 + 信号链逐节点点亮（B站硬核科普那味儿）
# 用法：CodeVideo.exe render 开机十秒.py -o 开机十秒.mp4 --width 1920 --height 1080 --fps 30 --duration 14

FONT = r"C:\Windows\Fonts\consola.ttf"    # 等宽：英文 / 数字 / 代号
FONTC = r"C:\Windows\Fonts\msyh.ttc"      # 中文

NODES = [
    ("纽扣电池", "RTC  CR2032",     "替你记着时间"),
    ("守门芯片", "EC / SIO",        "等你按那一下"),
    ("电源稳压", "VRM  12V→1.1V",   "把电压压稳"),
    ("晶振",     "XTAL  25MHz",     "开始心跳"),
    ("安全芯片", "TPM / ME",        "第一个睁眼"),
    ("CPU",      "8086  1978",      "以为还在 78"),
]

N = len(NODES)
X0, X1 = 0.115, 0.885        # 链条左右端点（比例）
Y = 0.615                   # 链条高度（比例）
T_IN = 1.9                  # 标题打完的时间
T_CHAIN = (1.9, 12.1)       # 链路推进的时间区间
T_END = 11.6                # 结论出现时间

TITLE = "开机后的十秒，究竟发生了什么"
CONCLUSION = "没有哪个零件知道全部，每一个只负责叫醒下一个"

DIM = "#1b2736"
CYAN = "#4cc9f0"
AMBER = "#ffb454"


def _pct(seg):
    """把时间映射到 0~1 段内进度。"""
    a, b = seg
    return clamp((t - a) / max(0.0001, b - a))


def frame(t):
    # ---------- 底 ----------
    gradient("#060a11", "#010204", "v")
    for i in range(1, 12):                       # 极细网格
        line(W * i / 12, 0, W * i / 12, H, rgb(26, 44, 66, 26), 1 * M)
    for j in range(1, 8):
        line(0, H * j / 8, W, H * j / 8, rgb(26, 44, 66, 26), 1 * M)

    # ---------- 顶部终端栏 ----------
    text("BOOT_SEQUENCE", 58 * M, 40 * M, size=15 * M, c=CYAN, font=FONT)
    text("// t=%05.2fs   frame=%04d / %04d" % (t, t * fps, total),
         198 * M, 40 * M, size=15 * M, c="#3d5b70", font=FONT)
    line(58 * M, 68 * M, W - 58 * M, 68 * M, rgb(60, 120, 150, 90), 1.2 * M)

    # ---------- 标题（打字机） ----------
    n_chars = int(min(len(TITLE), max(0, (t - 0.15) / 0.075)))
    shown = TITLE[:n_chars]
    ty = H * 0.245
    if shown:
        text(shown, W / 2, ty, size=62 * M, c="#eaf2ff", anchor="mm",
             bold=True, font=FONTC)
    if n_chars < len(TITLE):                     # 光标
        tw, _ = measure(shown, 62 * M, True, FONTC)
        cx = W / 2 + tw / 2 + 8 * M
        if int(t * 4) % 2 == 0:
            rect(cx, ty - 30 * M, 14 * M, 52 * M, CYAN)

    # 副标题
    if t > T_IN:
        a = clamp((t - T_IN) / 0.8)
        text("从 0 到 1，从来不是一步。", W / 2, H * 0.335, size=24 * M,
             c="#6a86a4%s" % _hex(a), anchor="mm", font=FONTC)

    # ---------- 信号链 ----------
    gap = (X1 - X0) * W / (N - 1)
    xs = [X0 * W + i * gap for i in range(N)]
    p = _pct(T_CHAIN) * (N - 1)                  # 0 ~ N-1 连续进度

    # 底色连线
    line(xs[0], Y * H, xs[-1], Y * H, rgb(26, 44, 66, 255), 2 * M)
    # 已点亮部分
    px = X0 * W + p * gap
    if p > 0.001:
        line(xs[0], Y * H, px, Y * H, rgb(76, 201, 240, 140), 2 * M)

    # 光点
    if 0 < p < (N - 1) + 0.001:
        glow(px, Y * H, 46 * M, CYAN, 0.9)
        circle(px, Y * H, 5.5 * M, "#eafaff")
        circle(px, Y * H, 2.6 * M, "#ffffff")

    for i, (name, code, note) in enumerate(NODES):
        lit = p >= i - 0.02
        age = clamp((p - i) * gap / max(1.0, 120 * M))   # 点亮后的时间（0~1）

        # 点亮瞬间的扩散环
        if 0 < age < 1:
            ring(xs[i], Y * H, (52 + 120 * age) * M, (2.5 - 2.0 * age) * M,
                 "#4cc9f0%s" % _hex(1 - age))

        s = 86 * M
        body = "#0f2a3d" if lit else "#070d14"
        edge = CYAN if lit else "#22303f"

        # 引脚
        for k in range(4):
            off = (k - 1.5) * 20 * M
            line(xs[i] + off, Y * H - s / 2, xs[i] + off, Y * H - s / 2 - 13 * M,
                 edge, 1.4 * M)
            line(xs[i] + off, Y * H + s / 2, xs[i] + off, Y * H + s / 2 + 13 * M,
                 edge, 1.4 * M)

        if lit:
            glow(xs[i], Y * H, 66 * M, "#2f8fbf", 0.35)

        rect(xs[i] - s / 2, Y * H - s / 2, s, s, body, radius=7 * M,
             outline=edge, width=1.3 * M)
        rect(xs[i] - s / 2 + 9 * M, Y * H - s / 2 + 9 * M, s - 18 * M, s - 18 * M,
             outline=rgb(76, 201, 240, 90 if lit else 30), width=1 * M)
        circle(xs[i] - s / 2 + 9 * M, Y * H - s / 2 + 9 * M, 2.2 * M,
               CYAN if lit else "#2a3a49")

        # 名称 / 代号 / 说明
        text(name, xs[i], Y * H - s / 2 - 46 * M, size=24 * M,
             c="#eaf2ff" if lit else "#4a5f74", anchor="mm", bold=True, font=FONTC)
        text(code, xs[i], Y * H + s / 2 + 30 * M, size=13 * M,
             c=CYAN if lit else "#33475a", anchor="mm", font=FONT)
        text(note, xs[i], Y * H + s / 2 + 52 * M, size=13 * M,
             c=("#7f93a8" if lit else "#2c3b49"), anchor="mm", font=FONTC)

    # ---------- 底部状态 ----------
    idx = int(min(N - 1, p))
    text("当前：%s" % NODES[idx][0], 58 * M, H - 108 * M, size=16 * M,
         c="#5c8ba3", font=FONTC)
    text("已唤醒 %d / %d" % (idx + 1, N), W - 58 * M, H - 108 * M, size=16 * M,
         c="#3d5b70", anchor="rt", font=FONTC)

    # 细进度条
    rect(58 * M, H - 82 * M, W - 116 * M, 3 * M, "#12202c", radius=1.5 * M)
    rect(58 * M, H - 82 * M, (W - 116 * M) * clamp(t / duration), 3 * M,
         rgb(76, 201, 240, 200), radius=1.5 * M)

    # ---------- 结论 ----------
    if t > T_END:
        a = clamp((t - T_END) / 1.1)
        text(CONCLUSION, W / 2, H * 0.855, size=27 * M,
             c="#dbe8f7%s" % _hex(a), anchor="mm", bold=True, font=FONTC)


def _hex(a):
    """透明度 0~1 转两位十六进制。"""
    return "%02x" % int(max(0, min(1, a)) * 255)
