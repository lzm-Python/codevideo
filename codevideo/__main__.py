"""程序入口：有参数走命令行，没参数打开图形界面。"""

from __future__ import annotations

import multiprocessing
import os
import sys
import time
import traceback

_CLI_FLAGS = {"-h", "--help", "-v", "--version", "render", "preview", "selftest",
              "examples", "example", "info"}
_CLI_OPTS = {"-o", "--out", "--time", "--selftest", "--preview", "--png",
             "--width", "--height", "--fps", "--duration", "--aa", "--crf",
             "--preset", "--workers", "--seed", "--open", "-v", "--version"}


def crash_log_path() -> str:
    return os.path.join(os.environ.get("TEMP") or os.path.expanduser("~"),
                        "codevideo_crash.log")


def log_crash(exc_text: str) -> None:
    try:
        with open(crash_log_path(), "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n"))
            f.write(exc_text.rstrip() + "\n\n")
    except Exception:
        pass


def _install_crash_handler() -> None:
    def hook(tp, val, tb):
        log_crash("".join(traceback.format_exception(tp, val, tb)))
        try:
            import tkinter.messagebox as mb
            mb.showerror("CodeVideo 出错了",
                         f"{val}\n\n详细信息：{crash_log_path()}")
        except Exception:
            pass

    sys.excepthook = hook


def wants_cli(argv: list[str]) -> bool:
    if "--gui" in argv:
        return False
    if not argv:
        return False
    if argv[0] in _CLI_FLAGS:
        return True
    if any(a in ("--selftest", "--preview", "-o", "--out") for a in argv):
        return True
    if any(a in _CLI_OPTS for a in argv):
        return True
    # 第一个不是选项的参数按脚本路径处理
    return bool(argv) and not argv[0].startswith("-")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _install_crash_handler()
    try:
        if wants_cli(argv):
            from codevideo.cli import run_cli
            return run_cli(argv)
        from codevideo.gui import run_gui
        return run_gui()
    except SystemExit:
        raise
    except Exception:
        log_crash(traceback.format_exc())
        raise


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
