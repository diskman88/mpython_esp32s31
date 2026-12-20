# 从联网到 MQTT 消息

## 第一步，确认连接

先运行[Wi-Fi 扫描](example:wifi_signal)，再运行[连接热点](example:wifi_station)。只在自己的程序副本填写密码。设备取得 IP 后，保留连接再运行下一个实验。复位后如果丢失连接，把连接步骤放进主程序的初始化部分。使用 `network.WLAN` 管理无线网络。

## 第二步，理解消息流

MQTT 的中间服务器叫 Broker。发送端把消息发布到一个主题，订阅同一主题的客户端收到消息。客户端编号要唯一，主题名要完全一致，大小写也要一致。`siot.MqttClient` 默认使用设备标识生成客户端编号。

- 使用自己控制的局域网测试服务，先在电脑确认允许连接和收发。将 `BROKER` 设为主机名或 IP，不要加协议前缀。示例使用明文端口 1883，只传公开测试数据。需要认证时按服务配置使用 `user` 和 `password`，不要把凭据提交到项目或聊天。
- 运行[MQTT 回环](example:mqtt_loopback)。先订阅再发布，程序靠 `mqtt_check_msg()` 处理入站数据。只有读到 hello 才算完成回环。
- 在电脑订阅 `lab/desk01/light`，运行[光照发布](example:mqtt_light)。比较序号和读数，理解 JSON 如何把多项数据装入一条消息。
- 运行[指令接收](example:mqtt_receive)。电脑向 `lab/desk01/command` 发布 ON 或 OFF。回调无参数，通过 `message(topic)` 取得最新文本，只处理允许的指令。

## 收不到消息时

先核对板子与 Broker 的网络连通性、端口、权限和重复客户端编号。再检查主题拼写、是否先完成订阅、主循环是否持续轮询。`MqttClient` 示例用精确主题。不要让长时间的网络等待堵住界面回调。

想用浏览器读取设备状态，可以试[HTTP 实验](example:http_status)。只想学习字节收发，先运行[UDP 回环](example:udp_echo)，数据不离开本机。
