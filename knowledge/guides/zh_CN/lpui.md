# LPUI 轻量级界面

## 从一个页面开始

运行[自适应仪表盘](example:lpui_dashboard)。先看分辨率和进度条，再改布局。它只需要屏幕，不依赖按键、触摸或相机。

1. 用 `import lpui as ui` 导入固件内置的包。先关闭占用 LCD 的 LVGL 或其他显示实例。用 `with ui.Screen() as screen` 打开屏幕，退出时自动释放。已有显示对象可传给 `ui.Screen(lcd)`，仍由调用者释放。
2. 创建 `page = ui.Page()`。用 `rect = screen.grid(1, 2, 0, 0, margin=8)` 取得上半屏的矩形，调用 `label = page.add(ui.Label(*rect, "Hello"))`。列和行从零开始，固定坐标不会自动缩放。
3. 调用 `screen.show(page)`，然后循环执行 `screen.update()` 和 `time.sleep_ms(12)`，使用前先导入 `time`。修改 `label.text` 会触发重绘。没有变化时，更新返回 False。

## 输入、图层与动画

有 A、B 两个实体键时，可把 `ui.Keys(button_a, button_b)` 传给 Screen 的 keys 参数。每页每键只绑定一个 Button。短按、长按和连发分别触发 on_click、on_hold 和 on_repeat，无参数回调应尽快返回。按键与触摸事件需要按实际硬件接入。

用 Slider.adjust 调整数值，用 Switch.toggle 切换开关，用 Menu.move 移动选中项，用 Sparkline.push 追加采样。调用 `layer = page.layer()` 新建上层，用 layer.add 放置提示，再用 layer.visible 整组隐藏或显示。每个组件只能属于一个页面。

用 `page.schedule(ui.Timer(1000, callback))` 定时调用无参数函数。Animation 把当前插值传给回调。任务随页面更新推进，避免在回调中等待或执行长循环。

## 绘图和局部刷新

Canvas 为窗口单独分配 RGB565 图像，每像素 2 字节。在 canvas.image 绘图后，用 `canvas.invalidate((x, y, w, h))` 标记窗口内的变化范围。ImageView 引用已有图片，contain 保留完整画面，cover 居中裁剪，stretch 拉伸。直接改颜色或样式后调用 `widget.invalidate()`。

Screen 合并变化区域。切页、驱动缺少局部更新、合并后超过 16 个矩形或覆盖至少 75% 画布时提交整帧。原生扩展支持 Card 和 box 的渐变、透明度与阴影。缺少扩展时优先使用普通色块。一次传输抛出 OSError 后，下次刷新会重绘整页。

## 表格和 CSV

运行[可编辑表格与专注计时](example:lpui_sheet)。短按 A 换列，长按 A 换行，短按 B 编辑，长按 B 确认。浏览时长按 B 打开菜单。导入会替换内存中的表格，先导出要保留的修改。示例从根目录读取 UTF-8 CSV，导出时新建 /sheet001.csv 至 /sheet999.csv 中首个可用文件。

`table.select(0, 0)` 选中 A1，读写 `table.value` 修改内容。向 load_csv 和 write_csv 传入已打开的文本流。表格保存文本，不计算公式。最多 256 行、26 列、4096 格，每格最多 256 字符，CSV 输入最多 65535 字符。

## 游戏窗口

运行[星港快递](example:lpui_game)。按 B 开始或暂停，按 A 换轨。GameView 先画 TileMap，再画 Sprite。用 move_to 按窗口坐标移动精灵，用 Collision.rect 或 Collision.circle 判断碰撞。修改 GOAL 可以改变收集目标。

## 相机与控件同屏

运行[相机触摸面板](example:lpui_camera)。该布局要求 480 × 854 触摸屏。应用初始化相机并负责关闭，把 sensor.snapshot 作为取帧函数传给 CameraView。interval=80 表示每 80 毫秒最多请求一帧。暂停或隐藏时停止取帧，保留窗口图像供叠加层重绘。

## 本地播放器

运行[本地 MP3 播放器](example:lpui_player)前，把 MP3 放在 /flash/music/ 目录下。只扫描这一级目录。启动音量 50，等待手动播放。短按 A 播放或暂停，短按 B 切歌，长按 A 或 B 降低或提高音量，同时按 A+B 切换歌单。进度时长根据文件头估算，动态彩条仅指示播放状态。
