# CodeVideo · 用代码渲染视频

写几行 Python，点一下按钮，得到一个 MP4。自带 ffmpeg，不用装 Python、不用装任何环境。

![界面](samples/gui.png)

## 两个版本，任选一个

| 版本 | 位置 | 特点 |
| --- | --- | --- |
| **目录版（推荐）** | `dist\CodeVideo-portable\CodeVideo.exe` | 秒开；整个 `CodeVideo-portable` 文件夹一起拷走即可 |
| **单文件版** | `dist\CodeVideo.exe` | 只有一个文件（约 58MB），方便单发；启动时要解压运行时，第一次约 3~15 秒（取决于杀软的扫描速度） |

两个版本功能完全一样，脚本、设置、输出目录都通用。

## 快速开始

1. 双击 `CodeVideo.exe`。
2. 左边改代码，右边即时预览。
3. 选好分辨率 / 帧率 / 时长，点 **▶ 渲染视频**。
4. 完成后点 **打开** 直接播放，文件默认在 `C:\Users\<你>\Videos\CodeVideo\`。

脚本的核心只有一件事：**每渲染一帧，就会调用一次 `frame(t)`**，`t` 是当前时间（秒）。
用 `t` 推导动画，帧之间互不影响，所以可以多进程并行渲染。

```python
def frame(t):
    gradient("#070a14", "#020309", "v")          # 深空背景
    glow(W / 2, H / 2, 200 * M, "#3b82f6", 0.5)  # 光晕
    sphere(W / 2, H / 2, 90 * M, "#a6d2ff", "#0a1c3f")   # 带光照的球
    text("你好，CodeVideo", W / 2, H * 0.8, size=48 * M,
         c="#ffffff", anchor="mm", bold=True)
```

内置 4 个示例（示例菜单里直接切换）：粒子星系、频谱标题、万花筒、进度环。

## 可用接口

### 变量

| 名字 | 说明 |
| --- | --- |
| `W`, `H` | 画面宽高（逻辑像素） |
| `M` | 缩放系数 `min(W,H)/720`，做分辨率自适应 |
| `t` | 当前时间（秒） |
| `fps`, `duration`, `total` | 帧率 / 时长 / 总帧数 |
| `TAU`, `PI` | `math.tau` / `math.pi` |
| `math`, `random` | 标准库；`random` 每帧重新播种，结果可复现 |
| `sin cos tan atan2 sqrt hypot exp log pow floor ceil abs round` | 数学函数 |
| `noise(x[, y])` | 平滑噪声 0~1 |
| `clamp lerp smoothstep` | 数值工具 |

### 颜色

```python
"#4cc9f0"          # 十六进制
"#4cc9f080"        # 带透明度
"red" "white"      # 颜色名
rgb(76, 201, 240, 200)     # r, g, b, a(0~255)
hsv(0.55, 0.8, 1.0)        # h 可为 0~1 或 0~360
```

### 绘制

| 函数 | 说明 |
| --- | --- |
| `clear(c)` / `bg(c)` | 铺满整帧 |
| `gradient(c1, c2, "v"\|"h"\|"radial", x, y, w, h)` | 渐变，自动抖动消除色带 |
| `rect(x, y, w, h, c, radius=0, outline=None, width=1)` | 矩形 / 圆角矩形 |
| `circle(cx, cy, r, c, outline=None, width=1)` | 圆 |
| `ellipse(cx, cy, rx, ry, c, outline=None, width=1)` | 椭圆 |
| `ring(cx, cy, r, width, c)` | 圆环 |
| `arc(cx, cy, rx, ry, start, end, c, width)` | 圆弧，角度制 |
| `line(x1, y1, x2, y2, c, width=1)` | 直线（也接受点列表） |
| `polyline(points, c, width=1, closed=False)` | 折线 |
| `poly(points, c, outline=None, width=1)` | 多边形 |
| `glow(cx, cy, r, c, strength=1.0)` | 柔光光晕 |
| `sphere(cx, cy, r, c1, c2, light=(-0.4, -0.4))` | 带光照方向的球体 |
| `text(s, x, y, size, c, anchor="lt", bold=False, stroke_width=0)` | 文字（支持中文） |
| `measure(s, size)` | 量文字尺寸，返回 `(w, h)` |
| `image(path, x, y, w=None, h=None, anchor="lt")` | 贴图 |

不传颜色 `c` 就是「只描边」：

```python
ellipse(cx, cy, 300, 80, outline="#4cc9f0", width=2)
```

`text` 的 anchor 是两个字符：水平 `l/m/r` + 垂直 `t/m/b`，例如 `"mm"` 居中、`"lt"` 左上。

## 命令行

同一个 exe 也支持命令行（从 cmd / PowerShell 里运行）：

```bat
CodeVideo.exe render scene.py -o out.mp4 --width 1920 --height 1080 --fps 30 --duration 8
CodeVideo.exe scene.py -o out.mp4 --aa 2          :: 2x 超采样抗锯齿
CodeVideo.exe preview scene.py --time 2.5 -o cover.png
CodeVideo.exe selftest                            :: 自检，渲染一段测试视频
CodeVideo.exe examples                            :: 列出内置示例
CodeVideo.exe example "万花筒" -o kaleido.py       :: 导出示例代码
CodeVideo.exe info                                :: 查看 ffmpeg / 并行数
```

主要参数：

```
--width / --height    输出分辨率（自动取偶数）
--fps                 帧率，默认 30
--duration            时长（秒）
--aa                  1 或 2，2 为超采样抗锯齿（慢 2~3 倍）
--crf                 x264 画质，越小越清晰，默认 18
--preset              ultrafast / fast / medium / slow
--workers             并行进程数，0 = 自动
--seed                随机种子
--bg                  背景色
```

## 关于性能

- 每帧在独立进程里绘制，结果按顺序喂给 ffmpeg（`rawvideo` 管道 + libx264）。
- 6 核机器上 720p / 30fps 大约 30~60 帧/秒，1080p 大约 20~35 帧/秒。
- 抗锯齿 2x 会把每帧放大到 2 倍分辨率再缩回来，画面更干净但更慢。

## 从源码运行 / 重新打包

```bat
pip install pillow pyinstaller imageio-ffmpeg
python -m codevideo            :: 打开界面
python -m codevideo selftest   :: 命令行自检
python make_icon.py            :: 重新生成图标

:: 单文件版
python -m PyInstaller codevideo.spec --noconfirm --clean --distpath dist --workpath build

:: 目录版（启动更快）
python -m PyInstaller codevideo\__main__.py --name CodeVideo --noconfirm --clean ^
  --distpath dist_portable --workpath build_portable ^
  --add-binary "<imageio_ffmpeg 里的 ffmpeg.exe>;_ffmpeg" ^
  --add-data "codevideo\app.ico;." --icon codevideo\app.ico ^
  --version-file version_info.txt --windowed --paths .
```

`dist\CodeVideo.exe` 约 58MB，其中 ffmpeg（约 100MB 未压缩）占大头。

## 实现说明

```
codevideo/
  api.py       画布 Painter + 绘图 API + 颜色/字体/抖动/球体贴图
  engine.py    逐帧构建、多进程并行、ffmpeg 管道编码、取消
  cli.py       命令行
  gui.py       tkinter 界面（编辑器、预览、进度、示例）
  examples.py  内置示例脚本
  app.ico      图标
```

几个细节：

- **局部 alpha 合成**：半透明图形只在自身包围盒内做 `alpha_composite`，避免整帧混合，
  所以带透明度的粒子也不会拖慢渲染。
- **渐变抖动**：渐变按尺寸缓存，并用一张 0/1 抖动图打散 8bit 色带，暗色背景不会出现条纹。
- **局部重绘**：预览只渲染单帧，拖动时间滑杆即时出图。
- **可复现**：`random` 每帧固定种子，同样的参数渲染两次结果一致。

## 示例效果

| 粒子星系 | 频谱标题 |
| --- | --- |
| ![粒子星系](samples/示例-粒子星系.png) | ![频谱](samples/示例-频谱.png) |
| **万花筒** | **进度环** |
| ![万花筒](samples/示例-万花筒.png) | ![进度环](samples/示例-进度环.png) |

`samples/` 里还有四段 1080p 演示视频（`演示-*.mp4`）和一段 2x 抗锯齿样片，可以直接双击播放。

## 许可

本项目代码采用 MIT 许可，全文见 [LICENSE](LICENSE)。可自由使用、修改、商用与闭源分发，只需保留版权与许可声明；作者不对使用后果承担责任。

打包进发行版的第三方组件不适用 MIT：ffmpeg（imageio-ffmpeg 提供的构建）通常为 LGPL 或 GPL，具体以其构建配置为准；Pillow 为 HPND；PyInstaller 为 GPL 加分发例外条款，可分发其打包出的闭源产物。商用分发前请自行确认 ffmpeg 所采用的许可。
