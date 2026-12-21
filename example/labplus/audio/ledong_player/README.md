# Ledong MAX 触屏 MP3 播放器

适用于带有 audio、lvgl、lvgl_port 与 network 的 LABPLUS_LEDONG_MAX_S31 固件，使用 480 × 854 竖屏。

将 player.py、icons.rgb、orbit.rgb 放入 /flash/player/。本例不附带音频文件。将有权使用的本地 MP3 放在 /flash/music/，启动时只扫描这一层目录。播放器为 Carefree96.mp3 和 Monkeys96.mp3 预设了曲名和时长。其他文件使用文件名作为标题，时长未知时显示 --:--。

联网播放使用已连接的 Wi-Fi，或在设备上创建 /flash/player/wifi.json，内容形如 `{"ssid":"你的网络","password":"你的密码"}`。播放器启动时自动在后台连接，等待 12 秒后仍未连接可点击网络歌曲重试。本地歌曲无需联网。两首在线歌曲使用 HTTP 明文流，播放需要能访问对应的服务器。

如需开机启动，先备份原有的 /flash/main.py，再把本例的 main.py 复制到 /flash/main.py，保留 /flash/player/ 下的程序和资源。重启后自动打开播放器并连接 Wi-Fi，点击歌曲才会播放。恢复原有 main.py 后重启即可取消播放器自启。

如需临时运行，可跳过安装 main.py，直接在 MicroPython 控制台执行以下命令。

```python
import sys
sys.path.insert(0, "/flash/player")
import player
player.run()
```

点击曲目开始播放。点击文件夹在全部、本地、网络和收藏之间切换。左右箭头或在列表滑动可翻页。心形按钮切换收藏，停止播放后保存。随机和单曲循环互斥。点击扬声器静音或恢复音量。用 Ctrl+C 退出。

固件后台解码音频，界面按秒刷新进度。进度根据播放状态计时，不能拖动定位。出现音频初始化失败时，先检查供电和板载 I²C 总线。

在 Ledong Max S31 的 0.1.0-rc.1 固件中，触摸或显示读写错误可能让 LVGL 停止调度。播放器检测到刷新中断超过 1.2 秒后会检查调度状态，仅在确认调度停止时由主循环接管刷新。如果切换时正在播放，会停止当前曲目。此处理依赖该固件的 lvgl_port 错误提示，无法修复持续的 I²C 故障。
