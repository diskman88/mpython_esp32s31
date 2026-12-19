# Labplus 驱动复用指南

为新主控接入扩展模块前，先定位设备协议，再确定由谁提供总线、引脚、时序和资源释放。板型支持以各板的 `manifest.py`、`knowledge/hardware.json` 和 `knowledge/modules.json` 为准。

| 代码层 | 当前位置 | 维护内容 |
| --- | --- | --- |
| 公共 I²C 协议 | 本目录的 `_lp_sht20.py`、`_lp_ultrasonic.py`、`_lp_ambient_light.py`、`_lp_delvebit.py`、`_lp_forece.py`、`_lp_solar.py`、`_lp_apds9960.py`、`_lp_paj7620.py`、`_lp_max30102.py` 和 `mddrv8837.py` | 接收调用方提供的总线，处理命令、寄存器、量纲与设备错误。部分驱动需要内存地址读写方法。 |
| 通用 IO | [labplus_io.py](labplus_io.py) | 基于原生 GPIO 编号和 mpython 的可复用接口。简单模块按[知识库指南](../../knowledge/README.md)登记，无需专用驱动。 |
| 公共模拟检测 | `_lp_analog.py` 和 gas、ir_obstacle、water_level、soil_humidity 各自的协议文件 | 输入对象提供 `read_analog()`，返回 0–4095。阈值、极性由模块决定。 |
| 公共脉冲协议 | `_lp_hcsr04.py` | 注入触发输出、回波输入、测量函数和超时时间。与 I²C 超声波分开。 |
| 公共串口协议和算法 | `ATGM336H_5N.py`、`camera_uart.py`、`weather.py`、`xgo.py`、`helloFly.py`、`hrcalc.py` | 使用已有 UART 或字节、采样序列。UART 的初始化、波特率、收发脚和释放由调用方负责。 |
| 上游库 | 主控 `manifest.py` 的 `require()` | DHT11、DS18B20、WS2812 分别使用 dht、ds18x20、neopixel。常规示例直接调用这些库。仅在指定教学环境中使用 educore 适配器。 |
| 板级适配 | [Ledong MAX 扩展目录](../../boards/LABPLUS_LEDONG_MAX_S31/extensions/) 与 [hcsr04.py](../../boards/LABPLUS_LEDONG_MAX_S31/hcsr04.py) | 分配接口、选择默认总线、限制可用引脚。PM25、红外接收、舵机仍依赖板级 ADC、时序或 PWM，移植时单独核对。 |
| 产品专用 | 板级 mpython、mfrc、shield 和原生组件 | 管理板载 RFID、共享总线、电机控制器、电源及硬件生命周期。 |

## 接入另一块板

1. 从本目录选择协议文件，在目标板的 `manifest.py` 以 `freeze("$(ESP_VISION_ROOT)/drivers/labplus", ("_lp_i2c.py", "_lp_sht20.py"))` 等形式显式冻结所需文件及依赖。公共协议文件不导入 `mpython`、`machine` 或产品 C 模块。
2. 在目标板创建薄适配器并冻结，参考 [sht20.py](../../boards/LABPLUS_LEDONG_MAX_S31/extensions/sht20.py)。公共驱动借用资源，创建者负责释放。只有需要兼容旧程序的板型才提供 `bluebit` 导出。
3. 公共模块资料只登记一次。为该板定义能力、接口、总线和驱动绑定。先标记电气条件待核实。端口号相同的两块板可能有不同线序、电压与复用限制。
4. 运行主机测试和知识库构建，再编译目标板。在真机上验证引脚、方向、总线冲突、供电及故障释放，再更新兼容状态。

## 导入约定

用户程序可以用 `from sht20 import SHT20` 单独加载模块。旧代码的 `from bluebit import SHT20` 指向同一个适配类。内部 `_lp_` 模块不作为用户 API 发布。使用单独导入可以减少运行时加载的模块，固件体积取决于清单中的冻结选择。
