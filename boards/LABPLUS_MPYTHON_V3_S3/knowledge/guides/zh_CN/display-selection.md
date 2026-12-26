# 彩屏绘图与交互

运行 [彩屏自检](example:v3_display)，观察四边白框、中文和红绿蓝色块。JD9853 横屏为 320 × 172，坐标从 (0, 0) 到 (319, 171)。一帧 RGB565 占 107.5 KiB，循环绘图时复用同一缓冲区。使用 display.Display() 打开屏幕，用 lcd.write(img) 提交，结束时调用 lcd.deinit()。

需要控件时先释放 display，再用 lvgl_port.init() 启动 LVGL。运行 [按键计数](example:v3_lvgl_buttons)，按 A 累加，按 B 退出。默认中文字体为黑体 20 px。退出时调用 lvgl_port.deinit()。屏幕无触摸，使用实体按键或六个独立电容键。

运行 [语音调色板](example:v3_voice_colors) 前，把 srmodels.bin 和 esp_tts_voice_data_xiaole.dat 放到 /flash/models/。等待语音播报完成再开始识别，避免模型同时占用内存。
