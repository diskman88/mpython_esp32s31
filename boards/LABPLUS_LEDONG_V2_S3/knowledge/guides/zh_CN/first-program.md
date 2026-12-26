# 乐动掌控V2 · 第一次使用

确认设备标识是 LABPLUS_LEDONG_V2_S3。运行 [按键和触摸](example:v2_inputs)，A、B 按下为 1。轻触六个字母，观察 FT6146 返回的按键。它们独立于彩屏。

运行 [彩屏自检](example:v2_display)。如果黑屏，先核对扩展板连接与 I²C0 上的 0x11。检查 [内置摄像头](example:v2_camera) 时请对准物品。外接 AI摄像头4.0 使用单独的串口驱动。

断电接线，核对电源并架空车轮，运行 [电机](example:motor)。M1 和 M2 分别传 1 和 2，速度为 -100 到 100，0 停止。退出时调用 mpython.deinit()。用 [电池](example:battery) 读取毫伏值。
