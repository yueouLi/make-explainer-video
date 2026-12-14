# 运行与三维制作

在 Linux 执行环境中定位本技能目录，设置 S 和独立项目目录 P。默认 Python 3.12，检查 ffmpeg、ffprobe、支持简体中文的 Noto Sans CJK Regular/Bold 和 Noto Serif CJK Bold。字体不存在时安装可用字体或在项目副本中改字体路径。使用 Python 脚本时加 `-B` 或导出下面的环境变量，避免向技能目录写入缓存。

## 环境和模型

```bash
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$P"
python -m venv --system-site-packages "$P/.venv"
. "$P/.venv/bin/activate"
python -m pip install -r "$S/scripts/requirements.txt"
python -c 'import numpy, scipy, skia, PIL, av, sherpa_onnx, pypinyin'
command -v ffmpeg
command -v ffprobe
```

已有可用环境时直接复用。避免分两次用 pip 的 --target 向同一目录安装 sherpa-onnx 与 sherpa-onnx-core，它们共享模块目录。只做静态分镜时仅需 numpy、scipy、Pillow 与 skia-python。使用 PyAV 时检查 libx264 可用。缺少原生实例化环境时可在项目副本把编码替换为 FFmpeg 读取 BGRA rawvideo。

自动配音使用本地 Kokoro 多语言 v1.1，中文回听比对使用 Paraformer 小模型。两者合计约 443 MB 压缩数据，不随技能打包。先查找已解压模型，按需获取缺少的部分。脚本校验公开发行包的 SHA-256。只需合成时省去 asr。

```bash
M="$HOME/.cache/explainer-models"
python "$S/scripts/get_models.py" "$M" voice asr
```

网络受限时使用 `--archives 目录` 指向已下载的原始压缩包，或给 movie.py 加 `--models "$M"` 指向包含 `kokoro-multi-lang-v1_1`、`sherpa-onnx-paraformer-zh-small-2024-03-09` 的父目录。没有可用模型时可提供逐句 audio。不要将用户录音或文稿传给未经授权的第三方。合成音色使用预设编号。更换模型文件后使用新的项目缓存。

## 三维道具和自定义动画

通过 Blender 4.x 后台运行 studio.py 生成透明 PNG 图序列。脚本在独立 Blender 进程中初始化空场景，按程序创建几何体、灯光、材料和相机。不要在用户打开的工程内执行。每种道具、每次更改帧数或配色时使用新目录，以免旧帧混入。

```bash
blender -b -t 5 --python-exit-code 1 -P "$S/scripts/studio.py" -- "$P/raw" closed --frames 36 --samples 12 --size 900 --tag STOCK
```

- 可选 closed 封箱、carton 打开的包装箱、flask 带划痕的保温杯、file 文件夹、key 挂锁、lens 放大镜和 stamp 印章。使用 `--blue 1255da --orange ff6506` 设置部分材质，`--tag` 仅用于支持短拉丁标签的物体。
- 单帧可用 `--frames 1`。真实转台动作应按播放时长提高帧数，建议运动区间每秒至少 16–24 帧。用低分辨率和少量采样试拍，再根据噪点提高采样或降噪。道具和主题不相干时，优先围绕新题目在项目副本中建模。
- 使用已安装的 Intel Open Image Denoise 时运行 `python "$S/scripts/denoise.py" "$P/raw" "$P/clean" --exe /绝对路径/oidnDenoise`。在 hero 的 art 中填 `clean/closed_*.png`。未去噪时改为 `raw/closed_*.png`。不要对精确排版和数据图表进行图像生成或降噪。

## 成片检查

- 在项目目录中维护 story.json，命令和输出见 SKILL.md。依次审阅分镜、样片和正式版。计时文件里 at 是镜头绝对起点，start 与 stop 是镜头内相对时刻。稿件更新后重新运行。始终等到终端返回 Verified，防止把上次成功生成的旧文件当作本次输出。
- 核对关键片段，使用 `ffmpeg -v error -ss 2 -i "$P/final/movie.mp4" -frames:v 1 "$P/frame.png"` 抽帧，按真实时间替换秒数。用 `ffprobe -v error -show_chapters -show_streams "$P/final/movie.mp4"` 核对章节与音视频信息。
- 用 `ffmpeg -hide_banner -nostats -i "$P/final/movie.mp4" -af ebur128=peak=true:framelog=verbose -f null -` 检查音量。留出峰值余量，保证旁白清楚，关键音节没有被音乐盖住。需要打印提纲时，检查导出的 PDF 文件文字和页边界。
