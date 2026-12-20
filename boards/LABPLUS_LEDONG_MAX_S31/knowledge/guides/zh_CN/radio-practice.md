# 蓝牙 BLE 与 ESP-NOW

先查当前固件的 `network.ble` 和 `network.espnow`。未启用的版本需要升级相应板型的固件。单独存在 espnow.py 不能证明底层模块可用。

## 手机发现一块板

用[BLE 广播](example:ble_advertise)发出短名称，手机使用 BLE 扫描工具观察。也可以在另一块板运行[BLE 扫描](example:ble_observe)。扫描示例匹配广播中的名称字节，不进行配对。收到的信号强度受方向和遮挡影响，不能直接换算距离。

## 两块板互发消息

- 先在板 A 运行[接收程序](example:espnow_receive)，记下本机 STA MAC 和信道。20 秒等待时间结束后可重新运行。
- 把板 A 的 12 位十六进制地址填到板 B 的 `TARGET`。确认两块板处于同一信道，然后运行[单播发送](example:espnow_send)。
- 板 B 查看链路确认，板 A 检查实际收到的字节。需要连续发送时，将初始化放在循环外，退出时注销本次会话。

ESP-NOW 使用 Wi-Fi 无线接口，可以不经过路由器。连接热点后信道通常由热点决定。不要为切换信道强行断开其他程序正在使用的 Wi-Fi。本组只传公开的演示数据。

使用 ESP-NOW 默认速率。ESP-IDF 6 按对端配置速率，本固件不支持全局设置 `config(rate=...)`。
