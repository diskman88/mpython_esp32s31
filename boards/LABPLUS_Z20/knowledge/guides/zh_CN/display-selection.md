# 彩屏与实体按键

显示静态图片或绘图时，创建 display.Display()，用 lcd.write(img) 更新，结束时 lcd.deinit()。320 × 240 的 RGB565 画布占 150 KiB，尽量复用。屏幕使用 SPI(1)，外接设备选用 SPI(2)。

控件和中文界面使用 lvgl_port.init()，退出时 lvgl_port.deinit()。两种显示方式独占同一屏幕，切换前先释放当前对象。无触摸，使用 button_a 和 button_b。黑体 20 已内置。主循环可用 lvgl_port.flush() 更新上位机预览，不要在回调中调用。

语音界面只修改变化的文字和背景。将 srmodels.bin 与 esp_tts_voice_data_xiaole.dat 放入 /flash/models/ 后运行 [语音变色](example:z20_voice_colors)。先合成提示音，等播放结束再初始化识别，避免两个大模型同时占用内存。说“红色”“绿色”或“蓝色”，按 B 退出。
