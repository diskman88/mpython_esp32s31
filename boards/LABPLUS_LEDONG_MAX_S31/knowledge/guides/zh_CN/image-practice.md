# 不接摄像头学习图像处理

图像是一张像素表。左上角坐标为 (0, 0)，向右是 x，向下是 y。RGB565 保存颜色，灰度图只保存亮度。先生成一幅内容已知的画布，就能把算法输出和预期答案对照。

## 三个可复现实验

- [区域统计](example:vision_stats)把一张图分为面积相等的两半，灰度为 40 和 200。先预测整图均值，再看程序是否给出 120。
- [二值化](example:vision_threshold)将满足条件的像素变白。先看 128 这个分界线，再调低下限。噪点多时试[中值滤波](example:vision_noise)和[形态学](example:vision_morph)。
- [图像差分](example:vision_delta)比较前后帧相同位置的像素。方块移动后旧位置和新位置都有变化，因此可能出现两个框。

## 从画布换成真实图像

先用[红色色块](example:vision_colors)理解 LAB 的三个分量。打开电脑预览观察 `img.flush()` 的结果。读照片时把创建画布的部分换成 `image.load(path)`，接摄像头时用 `sensor.snapshot()`。保持输入格式匹配，所有识别结束后再画框。

大部分图像操作会修改原图。需要保留原图时先 `copy()` 或按接口显式指定 `copy=True`。内存有限时先裁剪感兴趣区域。`draw_qrcode` 用于绘制，`find_qrcodes` 用于读取，可以用[生成与读回](example:vision_qr_roundtrip)同时验证。
