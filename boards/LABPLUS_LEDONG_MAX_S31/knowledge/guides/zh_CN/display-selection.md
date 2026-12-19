# 乐动 Max S31 如何选择显示方式

同一时刻只能有一个模块控制板载屏。先检查现有程序的初始化和辅助函数，沿用已有显示方式。只做图像处理或电脑预览时，无需初始化 LCD。

已有项目可用 ``display.owner()`` 查询当前 LCD 占用者。``None`` 包含开机图，``"display"`` 和 ``"lvgl"`` 分别表示普通显示和 LVGL。旧固件先核对接口。查询不包含独立触摸对象。复用已有句柄，谁创建谁释放。新程序不必查询。

- 画图、中文、二维码、照片、纯相机预览或识别框，默认用 ``image.Image`` 和 ``display.Display()``，由 ``lcd.write(img)`` 刷新。需要原始触点时用 ``lcd_touch.Touch()``。图片用 ``image.load()``，示例有 ``drawing``、``image_load`` 和 ``camera``。
- 播放器、按钮、滑块、菜单或多个独立更新的控件，优先用 ``lvgl_port.init()`` 和 ``lvgl``。确认当前固件启用 ``display.lvgl`` 后读取 ``lvgl_controls`` 示例。UI 更新控件属性，由 LVGL 刷新。
- 相机与控件同屏，用 ``lv.canvas`` 绑定长生命周期的 RGB565 缓冲区，调用 ``sensor.snapshot(pixels)`` 后执行 ``preview.invalidate()``。文字和按钮可独立布局。先确认摄像头和 ``lvgl_camera`` 示例可用。
- LVGL 活动期间可以使用 ``image.Image`` 处理像素。禁止另建 ``display.Display()``、调用 ``lcd.write()`` 或单独打开 ``lcd_touch.Touch()``。检查被导入的辅助模块是否会隐式初始化这些设备。
- 确需切换时，在主循环的 ``finally`` 中先释放当前路径。普通显示先用 ``tp.deinit()`` 释放已打开的触摸设备，再调用 ``lcd.deinit()``。LVGL 调用 ``lvgl_port.deinit()``，不要在控件回调中释放。释放成功后再初始化下一条路径。

## 调试已运行的 LVGL 界面

先用 `get_firmware_api` 核对 `lvgl_port.flush`。支持该接口的乐动 Max S31 可以直接用 Device Core 的 `capture({source: 'screen', format: 'jpeg'})` 抓取最近刷新完成的整个界面，包含按钮、文字和画布。无需改动程序或另开屏幕。刚启动遇到 `DISPLAY_NOT_READY` 时，等首帧刷新后再试。切勿用相机抓帧代替抓屏。

对已独立运行的程序，用 CLI 的 `capture screen` 或在 Device Core 连接参数中设置 `probeRepl: false`。普通 REPL 探测可能中断程序。同一会话正在执行 Python 时并发抓屏会返回 `DEVICE_BUSY`。这时可接收当前会话的 `preview` 事件，前提是应用已经调用 `lvgl_port.flush()`。不要为了抓屏强行中断程序。

连续调试请参考 `lvgl_preview`。在主循环中让出刷新时间后每 500 ms 调用一次 `lvgl_port.flush()`，避免在控件回调中调用。首帧未就绪返回 `False`，返回 `True` 也可能因无订阅或背压而跳帧。`img.flush()` 只能发送该图像中的像素。

以上是静态选型规则。核对固件版本、能力状态和实际可用示例。若 LVGL 未启用或无法确认，简单界面可采用普通显示画布和手动触摸处理，明确需要 LVGL 时应先确认固件支持。
