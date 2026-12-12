"""codevideo.gui —— 图形界面：左边写代码，右边看画面，一键出片。"""

from __future__ import annotations

import json
import os
import queue
import re
import threading
import time
import tkinter as tk
import traceback
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from . import engine, examples
from .engine import RenderSpec

APP_TITLE = "CodeVideo · 用代码渲染视频"
BG = "#0d1117"
PANEL = "#151c26"
PANEL2 = "#101720"
EDIT_BG = "#0b1017"
FG = "#e6edf3"
MUTED = "#8b98ad"
ACCENT = "#4cc9f0"
ACCENT_DARK = "#1f6f8b"
BORDER = "#232d3b"

PREVIEW_BG = "#05070c"

RESOLUTIONS = [
    ("1280x720  (720p)", 1280, 720),
    ("1920x1080  (1080p)", 1920, 1080),
    ("2560x1440  (2K)", 2560, 1440),
    ("3840x2160  (4K)", 3840, 2160),
    ("1080x1920  (竖屏)", 1080, 1920),
    ("1080x1080  (方形)", 1080, 1080),
    ("854x480  (小样)", 854, 480),
]
FPS_CHOICES = ["24", "25", "30", "50", "60"]

API_HELP = """\
CodeVideo 脚本接口速查
===============================

脚本每一帧执行一次 frame(t)，t 是当前时间（秒）。
也可以不写 frame()，直接写顶层语句（同样每帧执行一次）。

可用变量
  W, H          画面宽高（逻辑像素）
  M             缩放系数 = min(W,H)/720，用来做分辨率自适应
  t             当前时间（秒）
  fps, duration, total   帧率 / 总时长 / 总帧数
  TAU, PI       math.tau / math.pi
  math, random  标准库（random 每帧固定种子，可复现）
  sin cos tan atan2 sqrt hypot exp log pow floor ceil abs round
  noise(x[,y])  平滑噪声 0~1
  clamp(v,lo,hi)  lerp(a,b,k)  smoothstep(a,b,v)

颜色
  "#4cc9f0"      十六进制
  "#4cc9f080"    带透明度
  "red" "white"  颜色名
  rgb(r,g,b,a=255)
  hsv(h,s=1,v=1,a=255)     h 可以是 0~1 或 0~360

绘制
  clear(color)                      铺满整帧
  gradient(c1, c2, "v"|"h"|"radial", x,y,w,h)
  rect(x, y, w, h, c, radius=0, outline=None, width=1)
  circle(cx, cy, r, c, outline=None, width=1)
  ellipse(cx, cy, rx, ry, c, outline=None, width=1)
  ring(cx, cy, r, width, c)         圆环
  arc(cx, cy, rx, ry, start, end, c, width)    角度制
  line(x1, y1, x2, y2, c, width=1)  也支持 line([(x,y),...], ...)
  polyline(points, c, width=1, closed=False)
  poly(points, c, outline=None, width=1)
  glow(cx, cy, r, c, strength=1.0)  柔光光晕
  sphere(cx, cy, r, c1, c2, light=(-0.4,-0.4))   带光照的球体
  text(s, x, y, size, c, anchor="lt", bold=False, stroke_width=0)
        anchor 两字符：水平 l/m/r + 垂直 t/m/b，例如 "mm" 居中
  measure(s, size) -> (w, h)        量文字尺寸
  image(path, x, y, w=None, h=None, anchor="lt")

  小约定：不传 c 表示「只描边」，例如
      ellipse(cx, cy, 300, 80, outline="#4cc9f0", width=2)

并行渲染说明
  每一帧都是独立计算的，请用 t 推导动画状态；
  random 在每帧都会重新播种，所以结果可复现、可并行。
"""


def _dpi_aware() -> None:
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _settings_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "CodeVideo", "settings.json")


def _default_output_dir() -> str:
    home = os.path.expanduser("~")
    for name in ("Videos", "视频"):
        p = os.path.join(home, name)
        if os.path.isdir(p):
            return os.path.join(p, "CodeVideo")
    return os.path.join(home, "CodeVideo")


# --------------------------------------------------------------------------- #
class App:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        self.root.geometry("1320x820")
        self.root.minsize(1040, 660)
        self._set_icon()

        self._queue: queue.Queue = queue.Queue()
        self._render_thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._preview_thread: threading.Thread | None = None
        self._preview_gen = 0
        self._last_image: Image.Image | None = None
        self._last_photo: ImageTk.PhotoImage | None = None
        self._last_video: str = ""
        self._preview_after = None
        self._preview_pending = False
        self._hl_after = None
        self._busy = False

        self.var_res = tk.StringVar(value=RESOLUTIONS[0][0])
        self.var_fps = tk.StringVar(value="30")
        self.var_dur = tk.StringVar(value="6")
        self.var_aa = tk.StringVar(value="1x  (快)")
        self.var_out = tk.StringVar(value=os.path.join(
            _default_output_dir(), time.strftime("video_%Y%m%d_%H%M%S.mp4")))
        self.var_loop = tk.BooleanVar(value=False)

        self._build_style()
        self._build_menu()
        self._build_layout()
        self._bind_keys()
        self._load_settings()
        self._highlight_all()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(80, self._poll)
        self.root.after(300, lambda: self.preview_now(delay=0))

    # -- 外观 -------------------------------------------------------------
    def _set_icon(self) -> None:
        try:
            base = getattr(__import__("sys"), "_MEIPASS", None)
            for c in ([os.path.join(base, "app.ico")] if base else []) + [
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")]:
                if c and os.path.exists(c):
                    self.root.iconbitmap(c)
                    return
        except Exception:
            pass

    def _build_style(self) -> None:
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL,
                     bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                     focuscolor=ACCENT)
        st.configure("TFrame", background=BG)
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("TLabel", background=BG, foreground=FG)
        st.configure("Muted.TLabel", background=BG, foreground=MUTED)
        st.configure("Panel.TLabel", background=PANEL, foreground=MUTED)
        st.configure("TButton", background=PANEL, foreground=FG, borderwidth=0,
                     padding=(12, 6), focusthickness=0, relief="flat")
        st.map("TButton",
               background=[("active", "#1d2734"), ("pressed", "#22303f"),
                           ("disabled", "#131a23")],
               foreground=[("disabled", "#5b6675")])
        st.configure("Accent.TButton", background=ACCENT_DARK, foreground="#ffffff",
                     padding=(18, 7))
        st.map("Accent.TButton",
               background=[("active", "#2a8fb0"), ("pressed", "#1f6f8b"),
                           ("disabled", "#1a2a33")],
               foreground=[("disabled", "#6d7c8c")])
        st.configure("TCombobox", fieldbackground=PANEL2, background=PANEL,
                     arrowcolor=FG, foreground=FG, padding=4, selectbackground=PANEL)
        st.map("TCombobox", fieldbackground=[("readonly", PANEL2)],
               foreground=[("readonly", FG)])
        st.configure("TSpinbox", fieldbackground=PANEL2, background=PANEL,
                     foreground=FG, arrowcolor=FG, padding=3)
        st.configure("Horizontal.TProgressbar", background=ACCENT,
                     troughcolor="#111823", bordercolor=BORDER,
                     lightcolor=ACCENT, darkcolor=ACCENT, thickness=6)
        st.configure("TPanedwindow", background=BG)
        st.configure("TEntry", fieldbackground=PANEL2, foreground=FG, padding=5,
                     insertcolor=FG)
        st.configure("TCheckbutton", background=BG, foreground=MUTED)
        st.map("TCheckbutton", background=[("active", BG)],
               foreground=[("active", FG)])
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TSeparator", background=BORDER)

    def _build_menu(self) -> None:
        m = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=FG,
                    activebackground=ACCENT_DARK, activeforeground="#ffffff",
                    borderwidth=0)
        f = tk.Menu(m, tearoff=0, bg=PANEL, fg=FG, activebackground=ACCENT_DARK,
                    activeforeground="#ffffff")
        f.add_command(label="打开脚本…", accelerator="Ctrl+O", command=self.open_script)
        f.add_command(label="保存脚本…", accelerator="Ctrl+S", command=self.save_script)
        f.add_separator()
        f.add_command(label="导出当前帧 PNG…", command=self.export_frame)
        f.add_command(label="打开输出目录", command=self.open_output_dir)
        f.add_separator()
        f.add_command(label="退出", command=self._on_close)
        m.add_cascade(label="文件", menu=f)

        ex = tk.Menu(m, tearoff=0, bg=PANEL, fg=FG, activebackground=ACCENT_DARK,
                     activeforeground="#ffffff")
        for i, (name, code) in enumerate(examples.EXAMPLES, 1):
            ex.add_command(label=f"{i}. {name}", command=lambda c=code: self.load_example(c))
        m.add_cascade(label="示例", menu=ex)

        h = tk.Menu(m, tearoff=0, bg=PANEL, fg=FG, activebackground=ACCENT_DARK,
                    activeforeground="#ffffff")
        h.add_command(label="接口速查", command=self.show_help)
        h.add_command(label="关于", command=self.show_about)
        m.add_cascade(label="帮助", menu=h)
        self.root.config(menu=m)

    def _build_layout(self) -> None:
        root = self.root
        root.grid_rowconfigure(2, weight=1)
        root.grid_columnconfigure(0, weight=1)

        # 顶栏
        head = ttk.Frame(root, style="TFrame", padding=(14, 10, 14, 6))
        head.grid(row=0, column=0, sticky="ew")
        head.grid_columnconfigure(1, weight=1)
        ttk.Label(head, text="CodeVideo", background=BG,
                  foreground=ACCENT, font=("Segoe UI Semibold", 15)).grid(row=0, column=0)
        ttk.Label(head, text="  写几行 Python，渲染成视频", style="Muted.TLabel",
                  font=("Microsoft YaHei UI", 9)).grid(row=0, column=1, sticky="w")

        # 工具条
        tb = ttk.Frame(root, style="Panel.TFrame", padding=(12, 8))
        tb.grid(row=1, column=0, sticky="ew", padx=14)
        tb.grid_columnconfigure(9, weight=1)

        self.btn_render = ttk.Button(tb, text="▶  渲染视频", style="Accent.TButton",
                                     command=self.start_render)
        self.btn_render.grid(row=0, column=0, padx=(0, 6))
        self.btn_preview = ttk.Button(tb, text="预览当前帧", command=self.preview_now)
        self.btn_preview.grid(row=0, column=1, padx=(0, 6))
        self.btn_cancel = ttk.Button(tb, text="取消", command=self.cancel_render,
                                     state="disabled")
        self.btn_cancel.grid(row=0, column=2, padx=(0, 14))

        ttk.Label(tb, text="分辨率", style="Panel.TLabel").grid(row=0, column=3, padx=(0, 4))
        cb = ttk.Combobox(tb, textvariable=self.var_res, values=[r[0] for r in RESOLUTIONS],
                          width=17, state="readonly")
        cb.grid(row=0, column=4, padx=(0, 12))
        ttk.Label(tb, text="帧率", style="Panel.TLabel").grid(row=0, column=5, padx=(0, 4))
        ttk.Combobox(tb, textvariable=self.var_fps, values=FPS_CHOICES, width=5,
                     state="readonly").grid(row=0, column=6, padx=(0, 12))
        ttk.Label(tb, text="时长", style="Panel.TLabel").grid(row=0, column=7, padx=(0, 4))
        ttk.Spinbox(tb, textvariable=self.var_dur, from_=0.5, to=600, increment=0.5,
                    width=6).grid(row=0, column=8, padx=(0, 4))
        ttk.Label(tb, text="秒", style="Panel.TLabel").grid(row=0, column=9, sticky="w")

        ttk.Label(tb, text="抗锯齿", style="Panel.TLabel").grid(row=0, column=10, padx=(0, 4))
        ttk.Combobox(tb, textvariable=self.var_aa, values=["1x  (快)", "2x  (细腻)"],
                     width=10, state="readonly").grid(row=0, column=11, padx=(0, 12))
        ttk.Button(tb, text="接口帮助", command=self.show_help).grid(row=0, column=12)

        # 主体
        body = ttk.Panedwindow(root, orient="horizontal")
        body.grid(row=2, column=0, sticky="nsew", padx=14, pady=10)

        # 左：编辑器
        left = ttk.Frame(body, style="Panel.TFrame")
        body.add(left, weight=3)
        bar = tk.Frame(left, bg=PANEL2, height=30)
        bar.pack(fill="x", side="top")
        tk.Label(bar, text="  脚本  scene.py", bg=PANEL2, fg=MUTED,
                 font=("Microsoft YaHei UI", 9)).pack(side="left", pady=5)
        tk.Label(bar, text="Ctrl+Enter 渲染   F5 预览  Tab 缩进   ",
                 bg=PANEL2, fg="#5b6675", font=("Microsoft YaHei UI", 8)).pack(side="right")

        wrap = tk.Frame(left, bg=EDIT_BG)
        wrap.pack(fill="both", expand=True)
        self.editor = tk.Text(wrap, bg=EDIT_BG, fg=FG, insertbackground=ACCENT,
                              selectbackground="#264f78", selectforeground="#ffffff",
                              font=("Consolas", 11), relief="flat", borderwidth=0,
                              padx=12, pady=10, undo=True, wrap="none",
                              tabs=("4c",), inactiveselectbackground="#264f78")
        ys = ttk.Scrollbar(wrap, orient="vertical", command=self.editor.yview)
        xs = ttk.Scrollbar(wrap, orient="horizontal", command=self.editor.xview)
        self.editor.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.editor.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        self.editor.insert("1.0", examples.DEFAULT_CODE)
        self._editor_modified = False
        self.editor.edit_modified(False)
        self.editor.bind("<<Modified>>", self._on_modified)

        # 右：预览 + 输出
        right = ttk.Frame(body, style="Panel.TFrame")
        body.add(right, weight=4)

        pv = tk.Frame(right, bg=PREVIEW_BG)
        pv.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        self.canvas = tk.Canvas(pv, bg=PREVIEW_BG, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        tl = tk.Frame(right, bg=PANEL)
        tl.pack(fill="x", padx=8)
        tk.Label(tl, text="时间", bg=PANEL, fg=MUTED,
                 font=("Microsoft YaHei UI", 8)).pack(side="left")
        self.var_time = tk.DoubleVar(value=0.0)
        self.slider = ttk.Scale(tl, from_=0, to=6, variable=self.var_time,
                                command=self._on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.lbl_time = tk.Label(tl, text="0.00s", bg=PANEL, fg=ACCENT,
                                 font=("Consolas", 9), width=7)
        self.lbl_time.pack(side="left")

        out = tk.Frame(right, bg=PANEL)
        out.pack(fill="x", padx=8, pady=(4, 6))
        tk.Label(out, text="输出", bg=PANEL, fg=MUTED,
                 font=("Microsoft YaHei UI", 8)).pack(side="left")
        ttk.Entry(out, textvariable=self.var_out).pack(side="left", fill="x",
                                                      expand=True, padx=6)
        ttk.Button(out, text="…", width=3, command=self.browse_output).pack(side="left")
        ttk.Button(out, text="打开", width=6,
                   command=self.open_video).pack(side="left", padx=(4, 0))

        self.log = tk.Text(right, height=7, bg=PANEL2, fg="#9fb0c7", relief="flat",
                           borderwidth=0, font=("Consolas", 9), padx=10, pady=6,
                           wrap="word", state="disabled")
        self.log.pack(fill="x", padx=8, pady=(0, 8))

        # 状态栏
        sb = ttk.Frame(root, style="TFrame", padding=(14, 0, 14, 8))
        sb.grid(row=3, column=0, sticky="ew")
        sb.grid_columnconfigure(1, weight=1)
        self.progress = ttk.Progressbar(sb, mode="determinate", maximum=100)
        self.progress.grid(row=0, column=0, sticky="w", ipadx=120)
        self.lbl_status = ttk.Label(sb, text="就绪", style="Muted.TLabel")
        self.lbl_status.grid(row=0, column=1, sticky="w", padx=12)

        self._log("欢迎使用 CodeVideo。左边写代码，点「渲染视频」即可出片。")
        self._log("提示：每一帧都会调用 frame(t)，用 t 推导动画即可。")
        self.var_dur.trace_add("write", lambda *a: self._update_slider_range())

    # -- 快捷键/编辑器 -----------------------------------------------------
    def _bind_keys(self) -> None:
        self.root.bind("<F5>", lambda e: (self.preview_now(), "break")[1])
        self.root.bind("<Control-Return>", lambda e: (self.start_render(), "break")[1])
        self.root.bind("<Control-o>", lambda e: (self.open_script(), "break")[1])
        self.root.bind("<Control-s>", lambda e: (self.save_script(), "break")[1])
        self.editor.bind("<Tab>", self._on_tab)
        self.editor.bind("<Return>", self._on_return)

    def _on_tab(self, event):
        if event.state & 0x4:  # Ctrl+Tab
            return None
        self.editor.insert("insert", "    ")
        return "break"

    def _on_return(self, event):
        line = self.editor.get("insert linestart", "insert")
        indent = re.match(r"[ \t]*", line).group(0)
        extra = "    " if line.rstrip().endswith(":") else ""
        self.editor.insert("insert", "\n" + indent + extra)
        self.editor.see("insert")
        return "break"

    def _on_modified(self, event=None) -> None:
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            if self._preview_after:
                self.root.after_cancel(self._preview_after)
            self._preview_after = self.root.after(800, lambda: self.preview_now(delay=0))
            if getattr(self, "_hl_after", None):
                self.root.after_cancel(self._hl_after)
            self._hl_after = self.root.after(300, self._highlight_all)

    def _highlight_all(self) -> None:
        e = self.editor
        for tag in ("kw", "num", "str", "cmt", "api", "fn"):
            e.tag_remove(tag, "1.0", "end")
        text = e.get("1.0", "end")
        patterns = [
            ("cmt", r"#[^\n]*"),
            ("str", r"\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''|\"[^\"\n]*\"|'[^'\n]*'"),
            ("kw", r"\b(def|return|for|in|while|if|elif|else|import|from|as|pass|"
                   r"break|continue|and|or|not|None|True|False|lambda|global|"
                   r"with|try|except|finally|raise|class|yield)\b"),
            ("num", r"\b\d+\.?\d*\b"),
            ("api", r"\b(clear|bg|gradient|rect|circle|ellipse|ring|arc|line|"
                    r"polyline|poly|glow|text|measure|image|rgb|hsv|color|noise|"
                    r"clamp|lerp|smoothstep|sin|cos|tan|sqrt|hypot|atan2|abs|"
                    r"floor|ceil|round|exp|log|pow)\b"),
        ]
        for tag, pat in patterns:
            for m in re.finditer(pat, text):
                e.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        e.tag_configure("kw", foreground="#ff7b72")
        e.tag_configure("num", foreground="#79c0ff")
        e.tag_configure("str", foreground="#a5d6ff")
        e.tag_configure("cmt", foreground="#6a7d90", font=("Consolas", 11, "italic"))
        e.tag_configure("api", foreground="#7ee787")
        # 标签优先级：注释最后加，覆盖其它
        e.tag_raise("cmt")

    # -- 参数 -------------------------------------------------------------
    def _resolution(self) -> tuple[int, int]:
        for label, w, h in RESOLUTIONS:
            if label == self.var_res.get():
                return w, h
        m = re.match(r"\s*(\d+)\s*[xX×]\s*(\d+)", self.var_res.get())
        if m:
            return int(m.group(1)), int(m.group(2))
        return 1280, 720

    def _spec(self) -> RenderSpec:
        w, h = self._resolution()
        try:
            fps = float(self.var_fps.get())
        except ValueError:
            fps = 30.0
        try:
            dur = float(self.var_dur.get())
        except ValueError:
            dur = 6.0
        aa = 2 if self.var_aa.get().startswith("2") else 1
        out = self.var_out.get().strip() or os.path.join(
            _default_output_dir(), "video.mp4")
        if not out.lower().endswith(".mp4"):
            out += ".mp4"
        return RenderSpec(code=self.editor.get("1.0", "end-1c"), out_path=out,
                          width=w, height=h, fps=fps, duration=max(0.1, dur),
                          aa=aa).normalized()

    # -- 日志/状态 ---------------------------------------------------------
    def _log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _status(self, text: str) -> None:
        self.lbl_status.configure(text=text)

    # -- 预览 -------------------------------------------------------------
    def _on_slider(self, _=None) -> None:
        self.lbl_time.configure(text=f"{self.var_time.get():.2f}s")
        if self._preview_after:
            self.root.after_cancel(self._preview_after)
        self._preview_after = self.root.after(120, lambda: self.preview_now(delay=0))

    def _update_slider_range(self) -> None:
        try:
            dur = max(0.1, float(self.var_dur.get()))
        except ValueError:
            dur = 6.0
        self.slider.configure(to=dur)
        if self.var_time.get() > dur:
            self.var_time.set(dur)

    def _on_canvas_resize(self, _=None) -> None:
        if self._last_image is not None:
            self._draw_image(self._last_image)

    def preview_now(self, delay: int = 0) -> None:
        if self._busy:
            return
        if self._preview_thread and self._preview_thread.is_alive():
            self._preview_pending = True
            return
        self._preview_gen += 1
        gen = self._preview_gen
        spec = self._spec()
        t = min(float(self.var_time.get()), spec.total_frames / spec.fps)

        def work():
            try:
                img = engine.render_preview(spec, t)
                self._queue.put(("preview", gen, img))
            except Exception as exc:
                self._queue.put(("preview_error", gen, str(exc)))

        self._status("正在生成预览…")
        self._preview_thread = threading.Thread(target=work, daemon=True)
        self._preview_thread.start()

    def _draw_image(self, img: Image.Image) -> None:
        self._last_image = img
        cw = max(60, self.canvas.winfo_width())
        ch = max(60, self.canvas.winfo_height())
        iw, ih = img.size
        scale = min(cw / iw, ch / ih)
        w, h = max(1, int(iw * scale)), max(1, int(ih * scale))
        view = img.resize((w, h), Image.LANCZOS)
        self._last_photo = ImageTk.PhotoImage(view)
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self._last_photo)
        if self._busy:
            return
        self._status(f"预览 {iw}×{ih} @ {float(self.var_time.get()):.2f}s")

    def export_frame(self) -> None:
        path = filedialog.asksaveasfilename(
            title="导出当前帧", defaultextension=".png",
            filetypes=[("PNG 图片", "*.png")],
            initialfile=time.strftime("frame_%Y%m%d_%H%M%S.png"))
        if not path:
            return
        try:
            engine.render_preview(self._spec(), float(self.var_time.get()), path)
            self._log(f"已导出图片：{path}")
        except Exception as exc:
            messagebox.showerror("导出失败", str(exc))

    # -- 渲染 -------------------------------------------------------------
    def start_render(self) -> None:
        if self._busy:
            return
        spec = self._spec()
        if not spec.code.strip():
            messagebox.showwarning("没有代码", "脚本是空的，先写几行再渲染吧。")
            return
        self._busy = True
        self._cancel.clear()
        self.btn_render.configure(state="disabled")
        self.btn_preview.configure(state="disabled")
        self.btn_cancel.configure(state="normal")
        self.progress.configure(value=0, maximum=100)
        self._log(f"开始渲染 {spec.width}×{spec.height} @ {spec.fps:g}fps, "
                  f"{spec.duration:g}s → {spec.out_path}")

        start = time.time()

        def on_progress(done: int, total: int) -> None:
            self._queue.put(("progress", done, total, time.time() - start))

        def work():
            try:
                info = engine.render(spec, progress=on_progress,
                                     cancel=self._cancel,
                                     log=lambda m: self._queue.put(("log", m)))
                self._queue.put(("done", info))
            except engine.Cancelled:
                self._queue.put(("cancelled",))
            except Exception as exc:
                self._queue.put(("error", str(exc)))

        self._render_thread = threading.Thread(target=work, daemon=True)
        self._render_thread.start()

    def cancel_render(self) -> None:
        if self._busy:
            self._cancel.set()
            self._status("正在取消…")

    def _finish_render(self) -> None:
        self._busy = False
        self.btn_render.configure(state="normal")
        self.btn_preview.configure(state="normal")
        self.btn_cancel.configure(state="disabled")

    # -- 事件循环 ---------------------------------------------------------
    def _poll(self) -> None:
        try:
            while True:
                item = self._queue.get_nowait()
                kind = item[0]
                if kind == "progress":
                    _, done, total, elapsed = item
                    pct = done * 100.0 / max(1, total)
                    self.progress.configure(value=pct)
                    speed = done / max(elapsed, 1e-6)
                    left = (total - done) / max(speed, 1e-6)
                    self._status(f"渲染中  {pct:5.1f}%   {done}/{total} 帧   "
                                 f"{speed:.1f} 帧/秒   剩余 {int(left)}s")
                elif kind == "log":
                    self._log(item[1])
                elif kind == "done":
                    info = item[1]
                    self.progress.configure(value=100)
                    self._last_video = info["path"]
                    self._log(f"✔ 渲染完成：{info['path']}  "
                              f"({info['size'] / 1048576:.2f} MB, "
                              f"{info['seconds']:.1f}s, {info['codec']})")
                    self._status(f"完成：{os.path.basename(info['path'])}")
                    self._finish_render()
                elif kind == "error":
                    self._log("✘ 渲染失败：\n" + item[1])
                    self._status("渲染失败，详见日志")
                    self._finish_render()
                    messagebox.showerror("渲染失败", item[1][:1200])
                elif kind == "cancelled":
                    self._log("已取消渲染。")
                    self._status("已取消")
                    self.progress.configure(value=0)
                    self._finish_render()
                elif kind == "preview":
                    _, gen, img = item
                    if gen == self._preview_gen:
                        self._draw_image(img)
                    if self._preview_pending:
                        self._preview_pending = False
                        self.root.after(30, self.preview_now)
                elif kind == "preview_error":
                    _, gen, msg = item
                    if gen == self._preview_gen:
                        self._status("预览失败：" + msg.splitlines()[0][:120])
                    if self._preview_pending:
                        self._preview_pending = False
                        self.root.after(30, self.preview_now)
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    # -- 菜单动作 ---------------------------------------------------------
    def load_example(self, code: str) -> None:
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", code)
        self._highlight_all()
        self.preview_now()

    def open_script(self) -> None:
        path = filedialog.askopenfilename(
            title="打开脚本", filetypes=[("Python 脚本", "*.py"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                self.editor.delete("1.0", "end")
                self.editor.insert("1.0", f.read())
            self._highlight_all()
            self._log(f"已打开：{path}")
            self.preview_now()
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc))

    def save_script(self) -> None:
        path = filedialog.asksaveasfilename(
            title="保存脚本", defaultextension=".py",
            filetypes=[("Python 脚本", "*.py")],
            initialfile="scene.py")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.editor.get("1.0", "end-1c"))
            self._log(f"已保存：{path}")
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))

    def browse_output(self) -> None:
        cur = self.var_out.get()
        path = filedialog.asksaveasfilename(
            title="输出视频", defaultextension=".mp4",
            filetypes=[("MP4 视频", "*.mp4")],
            initialdir=os.path.dirname(cur) or _default_output_dir(),
            initialfile=os.path.basename(cur) or "video.mp4")
        if path:
            self.var_out.set(path)

    def open_video(self) -> None:
        path = self._last_video or self.var_out.get()
        if path and os.path.exists(path):
            try:
                os.startfile(path)  # noqa: S606
            except Exception as exc:
                messagebox.showerror("无法打开", str(exc))
        else:
            self._status("还没有可打开的视频")

    def open_output_dir(self) -> None:
        path = self._last_video or self.var_out.get()
        d = os.path.dirname(os.path.abspath(path)) if path else _default_output_dir()
        os.makedirs(d, exist_ok=True)
        try:
            os.startfile(d)  # noqa: S606
        except Exception as exc:
            messagebox.showerror("无法打开", str(exc))

    def show_help(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("接口速查")
        win.configure(bg=BG)
        win.geometry("760x640")
        txt = tk.Text(win, bg=EDIT_BG, fg=FG, font=("Consolas", 10), relief="flat",
                      padx=16, pady=12, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", API_HELP + "\n\n" + _EXTRA_HELP)
        txt.configure(state="disabled")

    def show_about(self) -> None:
        ff = engine.find_ffmpeg() or "未找到"
        messagebox.showinfo(
            "关于 CodeVideo",
            "CodeVideo 1.0\n用 Python 代码渲染视频的桌面工具。\n\n"
            "每帧由脚本绘制 → ffmpeg 编码 → MP4。\n"
            "多进程并行渲染，支持 720p ~ 4K。\n\n"
            f"ffmpeg: {ff}\n"
            f"进程数: {engine.default_workers()}\n\n"
            "© 2026 Quiddre (LZM). All Rights Reserved.\n"
            "本软件为 Quiddre 生态系统的一部分，遵循开源协议，30年不闭源。")

    # -- 设置 -------------------------------------------------------------
    def _load_settings(self) -> None:
        try:
            with open(_settings_path(), "r", encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            return
        try:
            code = st.get("code")
            if code and code.strip():
                self.editor.delete("1.0", "end")
                self.editor.insert("1.0", code)
            if st.get("res") in [r[0] for r in RESOLUTIONS]:
                self.var_res.set(st["res"])
            if str(st.get("fps")) in FPS_CHOICES:
                self.var_fps.set(str(st["fps"]))
            if st.get("dur"):
                self.var_dur.set(str(st["dur"]))
            if st.get("aa") in ("1x  (快)", "2x  (细腻)"):
                self.var_aa.set(st["aa"])
            if st.get("out"):
                self.var_out.set(st["out"])
        except Exception:
            pass

    def _save_settings(self) -> None:
        try:
            d = {"code": self.editor.get("1.0", "end-1c"), "res": self.var_res.get(),
                 "fps": self.var_fps.get(), "dur": self.var_dur.get(),
                 "aa": self.var_aa.get(), "out": self.var_out.get()}
            os.makedirs(os.path.dirname(_settings_path()), exist_ok=True)
            with open(_settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_close(self) -> None:
        if self._busy:
            if not messagebox.askyesno("正在渲染", "渲染还没结束，确定退出吗？"):
                return
            self._cancel.set()
        self._save_settings()
        self.root.destroy()

    def run(self) -> int:
        self.root.mainloop()
        return 0


_EXTRA_HELP = """\
小技巧
  · 想固定随机效果：调 --seed 或改 random.seed()
  · 分辨率自适应：所有尺寸乘 M（M = min(W,H)/720）
  · 边缘有锯齿时把「抗锯齿」切到 2x（渲染慢约 2~3 倍）
  · 命令行同样可用：
      CodeVideo.exe render scene.py -o out.mp4 --width 1920 --height 1080
      CodeVideo.exe preview scene.py --time 2.5 -o cover.png
      CodeVideo.exe selftest
"""


def run_gui() -> int:
    _dpi_aware()
    app = App()
    return app.run()
