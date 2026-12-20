# 实时视觉的程序结构

先接好兼容摄像头。用相机预览确认能连续取帧，再运行识别程序。出现 open_device 或 ESP_FAIL 时，先单独验证相机初始化，暂时用离线图像实验学习算法。

## 每一帧做什么

- 初始化一次。选择像素格式和尺寸，等待自动曝光稳定。
- 在循环中只取一次 `sensor.snapshot()`，将同一张图交给所需算法。
- 读完结果再画框，避免画出的线条影响下一项检测。用 `img.flush()` 送电脑预览。若需板载 LCD，单独选择一种显示路径。
- 用 Ctrl+C 停止。通过 `finally` 关闭本程序启动的相机。

## 选择目标

找[颜色](example:live_color)需要彩色图。读[二维码](example:live_qr)、[条形码](example:live_barcode)、[AprilTag](example:live_tag)和[几何形状](example:live_shapes)可以先用灰度图。这些算法无需神经网络模型。找不到目标时，先让它占画面更大比例，改善光照、对焦和对比度，再改变阈值。
