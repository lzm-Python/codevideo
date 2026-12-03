"""codevideo.cli —— 命令行模式。"""

from __future__ import annotations

import argparse
import locale
import os
import sys
import tempfile
import time

from . import engine, examples
from .engine import Cancelled, RenderSpec

_SUBS = ("render", "preview", "selftest", "examples", "example", "info")


# --------------------------------------------------------------------------- #
class _Tee:
    """把输出同时写到控制台和日志文件。"""

    def __init__(self, *streams):
        self._streams = [s for s in streams if s is not None]

    def write(self, text):
        for s in self._streams:
            try:
                s.write(text)
                s.flush()
            except Exception:
                pass

    def flush(self):
        for s in self._streams:
            try:
                s.flush()
            except Exception:
                pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        return getattr(self._streams[0], name)


def _stdout_ok() -> bool:
    try:
        if sys.stdout is None:
            return False
        sys.stdout.write("")
        sys.stdout.flush()
        return True
    except Exception:
        return False


def _setup_console() -> None:
    """窗口化 exe 从命令行启动时，把 stdout/stderr 接到控制台。"""
    if _stdout_ok():
        return
    if os.name != "nt":
        sys.stdout = sys.stdout or open(os.devnull, "w", encoding="utf-8")
        sys.stderr = sys.stderr or open(os.devnull, "w", encoding="utf-8")
        return
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        if not k32.AttachConsole(-1):
            k32.AllocConsole()
        enc = locale.getpreferredencoding(False) or "utf-8"
        sys.stdout = open("CONOUT$", "w", encoding=enc, errors="replace", buffering=1)
        sys.stderr = open("CONOUT$", "w", encoding=enc, errors="replace", buffering=1)
        try:
            sys.stdin = open("CONIN$", "r", encoding=enc, errors="replace")
        except Exception:
            pass
    except Exception:
        sys.stdout = sys.stdout or open(os.devnull, "w", encoding="utf-8")
        sys.stderr = sys.stderr or open(os.devnull, "w", encoding="utf-8")


def _safe_streams() -> None:
    for name in ("stdout", "stderr"):
        s = getattr(sys, name, None)
        if s is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
        else:
            try:
                s.reconfigure(errors="replace")
            except Exception:
                pass


def _read_code(path: str) -> str:
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()


def _spec_from_args(args, code: str) -> RenderSpec:
    return RenderSpec(
        code=code,
        out_path=getattr(args, "out", "") or "",
        width=args.width, height=args.height,
        fps=args.fps, duration=args.duration,
        aa=args.aa, bg=args.bg, crf=args.crf,
        preset=args.preset, workers=args.workers, seed=args.seed,
    )


def _progress(total: int):
    tty = False
    try:
        tty = sys.stderr.isatty()
    except Exception:
        pass
    state = {"t": 0.0}

    def cb(done: int, total_: int) -> None:
        now = time.time()
        if tty:
            if done == total_ or now - state["t"] > 0.08:
                state["t"] = now
                pct = done * 100.0 / max(1, total_)
                width = 36
                filled = int(width * done / max(1, total_))
                bar = "█" * filled + "·" * (width - filled)
                sys.stderr.write(f"\r  {pct:5.1f}%  {bar}  {done}/{total_}")
                sys.stderr.flush()
                if done == total_:
                    sys.stderr.write("\n")
        elif done == total_ or done % max(1, total_ // 10) == 0:
            print(f"  {done}/{total_} 帧 ({done * 100 // max(1, total_)}%)", flush=True)

    return cb


# --------------------------------------------------------------------------- #
def cmd_render(args) -> int:
    code = _read_code(args.script)
    if not args.out:
        args.out = os.path.splitext(args.script)[0] + ".mp4"
    spec = _spec_from_args(args, code).normalized()
    print(f"脚本    : {os.path.abspath(args.script)}")
    print(f"输出    : {os.path.abspath(args.out)}")
    print(f"规格    : {spec.width}x{spec.height} @ {spec.fps:g}fps, "
          f"{spec.duration:g}s = {spec.total_frames} 帧, 抗锯齿 {spec.aa}x")
    info = engine.render(spec, progress=_progress(spec.total_frames), log=print)
    print(f"完成    : {info['path']}")
    print(f"           {info['size'] / 1048576:.2f} MB, "
          f"耗时 {info['seconds']:.1f}s ({info['frames'] / max(info['seconds'], 1e-6):.1f} 帧/秒)")
    if args.open:
        folder = os.path.dirname(os.path.abspath(info["path"]))
        if os.name == "nt":
            os.startfile(folder)  # noqa: S606
    return 0


def cmd_preview(args) -> int:
    code = _read_code(args.script)
    if not args.out:
        args.out = os.path.splitext(args.script)[0] + "-preview.png"
    spec = _spec_from_args(args, code)
    img = engine.render_preview(spec, args.time, os.path.abspath(args.out))
    print(f"已导出封面：{os.path.abspath(args.out)}  ({img.width}x{img.height})")
    return 0


def cmd_selftest(args) -> int:
    print("== CodeVideo 自检 ==")
    ff = engine.find_ffmpeg()
    print(f"ffmpeg  : {ff}")
    if not ff:
        print("失败：找不到 ffmpeg")
        return 1
    print(f"版本    : {engine.ffmpeg_version(ff)}")
    print(f"libx264 : {'有' if engine._has_encoder(ff, 'libx264') else '无（将用 mpeg4）'}")

    out = os.path.join(tempfile.gettempdir(), "codevideo_selftest.mp4")
    spec = RenderSpec(code=examples.EXAMPLES[0][1], out_path=out,
                      width=480, height=270, fps=24, duration=1.0, aa=1)
    t0 = time.time()
    info = engine.render(spec, progress=_progress(spec.total_frames), log=print)
    ok = os.path.getsize(out) > 1000
    print(f"渲染    : {'通过' if ok else '失败'}  {info['size']} 字节, "
          f"{time.time() - t0:.1f}s, 编码 {info['codec']}")
    print("== 自检通过 ==" if ok else "== 自检失败 ==")
    return 0 if ok else 1


def cmd_examples(args) -> int:
    for i, name in enumerate(examples.example_names(), 1):
        print(f"{i}. {name}")
    return 0


def cmd_example(args) -> int:
    code = examples.get(args.name)
    if code is None:
        print("可用的示例：" + "、".join(examples.example_names()), file=sys.stderr)
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(code)
        print(f"已写入 {args.out}")
    else:
        sys.stdout.write(code)
    return 0


def cmd_info(args) -> int:
    ff = engine.find_ffmpeg()
    print(f"ffmpeg : {ff}")
    if ff:
        print(f"版本   : {engine.ffmpeg_version(ff)}")
        print(f"libx264: {'有' if engine._has_encoder(ff, 'libx264') else '无'}")
    print(f"进程数 : {engine.default_workers()}")
    print(f"示例   : {len(examples.EXAMPLES)} 个")
    return 0


# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="CodeVideo",
        description="用 Python 代码渲染视频。不带参数运行会打开图形界面。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  CodeVideo.exe render myscene.py -o out.mp4 --duration 8 --fps 30
  CodeVideo.exe myscene.py -o out.mp4 --width 1920 --height 1080 --aa 2
  CodeVideo.exe preview myscene.py --time 2.5 -o cover.png
  CodeVideo.exe selftest
""")
    p.add_argument("-v", "--version", action="version", version="CodeVideo 1.0")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_spec(sp):
        sp.add_argument("--width", type=int, default=1280, help="宽，默认 1280")
        sp.add_argument("--height", type=int, default=720, help="高，默认 720")
        sp.add_argument("--fps", type=float, default=30.0, help="帧率，默认 30")
        sp.add_argument("--duration", type=float, default=6.0, help="时长（秒），默认 6")
        sp.add_argument("--aa", type=int, default=1, choices=[1, 2], help="超采样抗锯齿，1 或 2")
        sp.add_argument("--bg", default="#000000", help="背景色")
        sp.add_argument("--crf", type=int, default=18, help="画质（越小越好），默认 18")
        sp.add_argument("--preset", default="medium",
                        help="x264 预设：ultrafast/fast/medium/slow …")
        sp.add_argument("--workers", type=int, default=0, help="并行进程数，0 为自动")
        sp.add_argument("--seed", type=int, default=0, help="随机种子")

    sp = sub.add_parser("render", help="渲染脚本为视频")
    sp.add_argument("script", help="脚本文件（.py）")
    sp.add_argument("-o", "--out", default="", help="输出文件（.mp4）")
    sp.add_argument("--open", action="store_true", help="完成后打开输出目录")
    add_spec(sp)
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("preview", help="只渲染某一帧为 PNG")
    sp.add_argument("script")
    sp.add_argument("-o", "--out", default="", help="输出 PNG")
    sp.add_argument("--time", type=float, default=0.0, help="时间点（秒）")
    add_spec(sp)
    sp.set_defaults(func=cmd_preview)

    sp = sub.add_parser("selftest", help="自检：渲染一段测试视频")
    sp.set_defaults(func=cmd_selftest)

    sp = sub.add_parser("examples", help="列出内置示例")
    sp.set_defaults(func=cmd_examples)

    sp = sub.add_parser("example", help="导出某个内置示例的代码")
    sp.add_argument("name")
    sp.add_argument("-o", "--out", default="")
    sp.set_defaults(func=cmd_example)

    sp = sub.add_parser("info", help="显示运行环境信息")
    sp.set_defaults(func=cmd_info)
    return p


def run_cli(argv: list[str]) -> int:
    argv = list(argv)
    if not argv or argv[0] not in _SUBS and not argv[0].startswith("-"):
        argv = ["render"] + argv
    _setup_console()
    _safe_streams()
    log_path = os.environ.get("CODEVIDEO_LOG")
    if log_path:
        try:
            f = open(log_path, "w", encoding="utf-8", buffering=1)
            sys.stdout = _Tee(sys.stdout, f)
            sys.stderr = _Tee(sys.stderr, f)
        except Exception:
            pass
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        return int(args.func(args) or 0)
    except Cancelled:
        print("已取消。", file=sys.stderr)
        return 130
    except (ValueError, RuntimeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"找不到文件：{exc.filename}", file=sys.stderr)
        return 1
