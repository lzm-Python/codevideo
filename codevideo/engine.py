"""codevideo.engine —— 把代码逐帧渲染出来，再经 ffmpeg 编码成视频。"""

from __future__ import annotations

import glob
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass, replace

from PIL import Image

from .api import Painter

SCRIPT_NAME = "<脚本>"
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


class Cancelled(Exception):
    """用户取消了渲染。"""


@dataclass
class RenderSpec:
    code: str = ""
    out_path: str = "out.mp4"
    width: int = 1280
    height: int = 720
    fps: float = 30.0
    duration: float = 6.0
    aa: int = 1
    bg: str = "#000000"
    crf: int = 18
    preset: str = "medium"
    workers: int = 0
    seed: int = 0

    @property
    def total_frames(self) -> int:
        return max(1, int(round(self.duration * self.fps)))

    def normalized(self) -> "RenderSpec":
        return replace(
            self,
            width=max(16, int(self.width) // 2 * 2),
            height=max(16, int(self.height) // 2 * 2),
            fps=max(1.0, min(240.0, float(self.fps))),
            duration=max(1.0 / 240.0, float(self.duration)),
            aa=2 if int(self.aa) >= 2 else 1,
        )


# --------------------------------------------------------------------------- #
# ffmpeg
# --------------------------------------------------------------------------- #
def find_ffmpeg() -> str | None:
    cands: list[str] = []
    for env in ("CODEVIDEO_FFMPEG", "IMAGEIO_FFMPEG_EXE"):
        v = os.environ.get(env)
        if v:
            cands.append(v)
    base = getattr(sys, "_MEIPASS", None)
    if base:
        cands += sorted(glob.glob(os.path.join(base, "_ffmpeg", "*.exe")))
        if not cands:
            cands += sorted(glob.glob(os.path.join(base, "**", "ffmpeg*.exe"), recursive=True))
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    cands += [os.path.join(here, "ffmpeg.exe"),
              os.path.join(here, "_ffmpeg", "ffmpeg.exe"),
              os.path.join(here, "ffmpeg", "ffmpeg.exe")]
    try:
        import imageio_ffmpeg
        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    cands.append(shutil.which("ffmpeg") or "")
    for c in cands:
        try:
            if c and os.path.isfile(c):
                return os.path.abspath(c)
        except OSError:
            continue
    return None


def ffmpeg_version(ff: str) -> str:
    try:
        r = subprocess.run([ff, "-hide_banner", "-version"], capture_output=True,
                           text=True, timeout=20, creationflags=_NO_WINDOW)
        return (r.stdout or "").splitlines()[0].strip()
    except Exception as exc:  # pragma: no cover
        return f"无法执行 ffmpeg: {exc}"


def _has_encoder(ff: str, name: str) -> bool:
    try:
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-h", f"encoder={name}"],
                           capture_output=True, text=True, timeout=20,
                           creationflags=_NO_WINDOW)
        return "Encoder" in (r.stdout or "") + (r.stderr or "")
    except Exception:
        return False


def _encoder_cmd(ff: str, spec: RenderSpec, path: str, codec: str) -> list[str]:
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{spec.width}x{spec.height}",
           "-r", f"{spec.fps:g}", "-i", "-", "-an"]
    if codec == "libx264":
        cmd += ["-c:v", "libx264", "-preset", spec.preset, "-crf", str(int(spec.crf)),
                "-profile:v", "high", "-pix_fmt", "yuv420p"]
    elif codec == "libx265":
        cmd += ["-c:v", "libx265", "-crf", str(int(spec.crf)), "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p"]
    cmd += ["-movflags", "+faststart", path]
    return cmd


# --------------------------------------------------------------------------- #
# 单帧构建
# --------------------------------------------------------------------------- #
_CODE_CACHE: dict = {}


def _compiled(code: str):
    if _CODE_CACHE.get("src") != code:
        _CODE_CACHE["src"] = code
        _CODE_CACHE["obj"] = compile(code, SCRIPT_NAME, "exec")
    return _CODE_CACHE["obj"]


def build_frame(spec: RenderSpec, index: int, code_obj=None) -> Image.Image:
    """构建第 index 帧（0 起）。纯函数，可在任意线程/进程调用。"""
    index = max(0, int(index))
    painter = Painter(spec.width, spec.height, spec.aa, spec.bg)
    t = index / spec.fps
    total = spec.total_frames
    ns = painter.namespace(
        t=t, frame=index, fps=spec.fps, duration=total / spec.fps,
        total=total, index=index,
        FPS=spec.fps, DURATION=total / spec.fps, TOTAL=total,
    )
    ns["random"].seed((int(spec.seed) * 1000003 + index * 7919) & 0x7FFFFFFF)
    try:
        exec(code_obj if code_obj is not None else _compiled(spec.code), ns)
        fn = ns.get("frame")
        if callable(fn):
            fn(t)
    except Exception:
        tb = traceback.format_exc()
        raise RuntimeError(
            f"第 {index + 1} 帧（t={t:.3f}s）执行出错：\n{tb.rstrip()}"
        ) from None
    return painter.result()


def _frame_bytes(index: int) -> bytes:
    spec = _WORKER["spec"]
    return build_frame(spec, index).tobytes()


_WORKER: dict = {}


def _worker_init(spec: RenderSpec):
    _WORKER["spec"] = spec
    _CODE_CACHE.clear()


# --------------------------------------------------------------------------- #
# 渲染
# --------------------------------------------------------------------------- #
def render(spec: RenderSpec,
           progress=None,
           cancel: threading.Event | None = None,
           log=None) -> dict:
    """渲染整段视频，返回统计信息字典。

    progress(done, total) 每渲染完一帧调用一次；
    log(str) 用于输出提示信息。
    """
    spec = spec.normalized()
    total = spec.total_frames
    say = log or (lambda m: None)

    if not spec.code.strip():
        raise ValueError("脚本是空的，先写几行再渲染吧。")
    try:
        compile(spec.code, SCRIPT_NAME, "exec")
    except SyntaxError as exc:
        raise ValueError(f"脚本有语法错误（第 {exc.lineno} 行）：{exc.msg}") from None

    ff = find_ffmpeg()
    if not ff:
        raise RuntimeError("找不到 ffmpeg。请把 ffmpeg.exe 放到程序同目录，"
                           "或设置环境变量 CODEVIDEO_FFMPEG 指向它。")

    out = os.path.abspath(spec.out_path)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    part = out + ".part.mp4"
    if os.path.exists(part):
        try:
            os.remove(part)
        except OSError:
            pass

    codec = "libx264" if _has_encoder(ff, "libx264") else "mpeg4"
    if codec == "mpeg4":
        say("提示：当前 ffmpeg 不带 libx264，改用 mpeg4 编码。")

    workers = int(spec.workers) if spec.workers else default_workers()
    workers = max(1, min(workers, total, 8))

    say(f"渲染中：{spec.width}x{spec.height} @ {spec.fps:g}fps，"
        f"{total} 帧（{total / spec.fps:.2f}s），{workers} 个进程")

    proc = subprocess.Popen(_encoder_cmd(ff, spec, part, codec),
                            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
    pool = None
    started = time.time()
    done = 0
    try:
        if workers > 1:
            pool = mp.Pool(workers, initializer=_worker_init, initargs=(spec,))
            frames = pool.imap(_frame_bytes, range(total), chunksize=1)
        else:
            _worker_init(spec)
            frames = map(_frame_bytes, range(total))

        for done, data in enumerate(frames, 1):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            try:
                proc.stdin.write(data)
            except (BrokenPipeError, OSError):
                err = ""
                try:
                    err = (proc.stderr.read() or b"").decode("utf-8", "replace")
                except Exception:
                    pass
                raise RuntimeError("ffmpeg 编码中断：\n" + err.strip()) from None
            if progress is not None:
                progress(done, total)
    except Cancelled:
        _shutdown(pool, proc, part)
        raise
    except Exception:
        _shutdown(pool, proc, part)
        raise
    finally:
        if pool is not None:
            try:
                pool.close()
                pool.join()
            except Exception:
                pool.terminate()

    try:
        proc.stdin.close()
    except Exception:
        pass
    err = (proc.stderr.read() or b"").decode("utf-8", "replace")
    rc = proc.wait()
    if rc != 0:
        try:
            os.remove(part)
        except OSError:
            pass
        raise RuntimeError(f"ffmpeg 退出码 {rc}：\n{err.strip()[-2000:]}")

    if os.path.exists(out):
        try:
            os.remove(out)
        except OSError:
            pass
    os.replace(part, out)
    elapsed = time.time() - started
    size = os.path.getsize(out)
    say(f"完成：{out}（{size / 1048576:.2f} MB，用时 {elapsed:.1f}s）")
    return {
        "path": out, "frames": total, "fps": spec.fps,
        "width": spec.width, "height": spec.height,
        "seconds": elapsed, "size": size, "codec": codec,
    }


def _shutdown(pool, proc, part):
    if pool is not None:
        try:
            pool.terminate()
            pool.join()
        except Exception:
            pass
    try:
        proc.stdin.close()
    except Exception:
        pass
    try:
        proc.kill()
        proc.wait(timeout=10)
    except Exception:
        pass
    try:
        os.remove(part)
    except OSError:
        pass


def default_workers() -> int:
    try:
        cpu = os.cpu_count() or 2
    except Exception:
        cpu = 2
    return max(1, min(6, cpu - 1))


def render_preview(spec: RenderSpec, t: float, png_path: str | None = None) -> Image.Image:
    """渲染某个时刻的单帧（用于预览 / 导出封面）。"""
    spec = spec.normalized()
    compile(spec.code, SCRIPT_NAME, "exec")
    index = int(round(float(t) * spec.fps))
    index = max(0, min(spec.total_frames - 1, index))
    img = build_frame(spec, index)
    if png_path:
        os.makedirs(os.path.dirname(os.path.abspath(png_path)) or ".", exist_ok=True)
        img.save(png_path)
    return img
