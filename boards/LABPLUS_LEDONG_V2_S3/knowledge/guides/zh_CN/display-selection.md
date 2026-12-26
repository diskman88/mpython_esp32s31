# 彩屏绘图与交互

上电或硬件复位后，默认显示“乐动掌控 2.0”开机图。软复位不会重新显示。屏幕复位由扩展板 STM8 执行，请先连接扩展板。应用可直接用 display.Display() 接管屏幕。

运行 [彩屏自检](example:v2_display)，观察四边白框、中文和红绿蓝色块。JD9853 横屏为 320 × 172，坐标从 (0, 0) 到 (319, 171)。一帧 RGB565 占 107.5 KiB，循环绘图时复用同一缓冲区。使用 display.Display() 打开屏幕，用 lcd.write(img) 提交，结束时调用 lcd.deinit()。

需要控件时先释放 display，再用 lvgl_port.init() 启动 LVGL。运行 [按键计数](example:v2_lvgl_buttons)，按 A 累加，按 B 退出。默认中文字体为黑体 20 px。退出时调用 lvgl_port.deinit()。屏幕无触摸，使用实体按键或六个独立电容键。

运行 [语音调色板](example:v2_voice_colors) 前，把 srmodels.bin 和 esp_tts_voice_data_xiaole.dat 放到 /flash/models/。等待语音播报完成再开始识别，避免模型同时占用内存。

将仓库中的 `models/espdet/pico/face/espdet_pico_224_224_face.espdl` 按相同目录结构复制到 `/flash/` 下，再运行 [循环人脸检测](example:v2_face_detect)。屏幕左侧的绿色框标出人脸，右侧显示人数、最高置信度和帧率。无人时仍继续检测。按住 B 直到退出。程序在本地运行，不保存照片。

[流畅人脸预览](example:v2_face_smooth) 使用同一个模型。主线程采集 160×120 画面并放大显示，后台线程空闲时才接收新图。LCD 是预览帧率，AI 是每秒检测次数。人脸移动较快时框会滞后，结果超过一秒会隐藏。需要推理期间可释放解释器锁的固件（本板开发版 0.1.0-boards.dev3 已验证）。按住 B 退出。

接入外接 AI 摄像头 4.0（K230D）后，可运行 [手势显示](example:v2_k230_gesture_lcd)。在 P0/P1 插座上，主控 P1 发送、P0 接收，设置 1152000 波特。手掌朝向外接镜头，五指张开、握拳、点赞或比 V，每个动作保持两秒。RX 是收到的结果帧数。按住 B 退出。
