# Labplus 公共 Python 模块

本目录按模块存放可跨板复用的 Python 代码。板级 `manifest.py` 以此目录为冻结根目录，脚本直接使用 `from sht20 import SHT20` 等原有导入语句。`labplus` 只用于组织源码。公共 C/C++ 绑定仍放在上一级 `modules/`，板级默认配置和硬件适配放在 `boards/<BOARD>/`。

为新主控接入扩展模块前，先定位设备协议，再确定由谁提供总线、引脚、时序和资源释放。板型支持以各板的 `manifest.py`、`knowledge/hardware.json` 和 `knowledge/modules.json` 为准。

| 代码层 | 当前位置 | 维护内容 |
| --- | --- | --- |
| 公共 I²C 驱动 | 本目录的 `sht20.py`、`ultrasonic.py`、`ambient_light.py`、`delvebit.py`、`forece.py`、`solar.py`、`apds9960.py`、`paj7620.py`、`max30102.py` 和 `mddrv8837.py` | 每个模块直接提供公开类。调用方传入总线，驱动处理命令、寄存器、量纲与设备错误。部分驱动需要内存地址读写方法。 |
| 通用 IO | `machine.Pin`、`machine.ADC`、`machine.PWM` | 简单信号按[知识库指南](../../knowledge/README.md)登记，直接调用原生 API。 |
| 公共模拟检测 | `gas.py`、`ir_obstacle.py`、`water_level.py`、`soil_humidity.py` 和内部 `_lp_analog.py` | 使用原生 GPIO，通过 `ADC.read_u16()` 缩放至 0–4095。各模块定义阈值和极性。 |
| 时序与转换 | `hcsr04.py`、`ir_remote.py`、`servo.py`、`pm25.py` | 处理回波、红外协议、舵机脉宽或粉尘标定。PM25 需指定模拟和 LED 两个 GPIO，并确认支持 `ADC.read_uv()`。 |
| 公共串口协议和算法 | `ATGM336H_5N.py`、`camera_uart.py`、`weather.py`、`xgo.py`、`helloFly.py`、`hrcalc.py` | 使用已有 UART 或字节、采样序列。UART 的初始化、波特率、收发脚和释放由调用方负责。 |
| 上游库 | 主控 `manifest.py` 的 `require()` | DHT11、DS18B20、WS2812 分别使用 dht、ds18x20、neopixel。常规示例直接调用这些库。仅在指定教学环境中使用 educore 适配器。 |
| 板级适配 | [乐动掌控Max 板级模块](../../boards/LABPLUS_LEDONG_MAX_S31/mpython.py) | 在 `PIN_MAP` 登记本板 P 标签。公共 GPIO 驱动调用板级 `_gpio` 校验原生编号和保留用途，不重复转换。 |
| 公共 RFID | [原生绑定](../py_rfid.c)、[MFRC522 驱动](../../platform/rfid.c)、本目录的 `mfrc.py` | 板载和外接共用 `rfid.Reader`。可选的 `mfrc` 兼容层提供十进制卡号。 |
| 传感器和控制器 | `sc7u22.SC7U22`、`qmi8658.QMI8658`、`ltr308.LTR308`、`mmc5603.MMC5603`、`spl06.SPL06`、`stm8.STM8` | 首个参数传入 I²C 实例。板载设备直接用 `mpython` 的实例，避免重复配置。 |
| 板载实例 | 板级 `mpython` | 管理默认总线选择、单位换算、校准和板载实例。使用 STM8 时在 `finally` 中调用 `deinit()` 停机。乐动掌控Max 还通过 `ESP_VISION_ENABLE_STM8_STOP` 启用软复位停机。 |

## AI摄像头4.0

公共驱动 [k230.py](k230.py) 只接收调用者配置的 UART。乐动 MAX、乐动掌控V2、Z20 和掌控板 V3 均冻结该驱动。[二维码示例](../../example/labplus/serial/k230_qrcode.py) 允许自选 TX/RX，P0/P1 为示例。板级 uartRouting 为 connector 时按物理插座限制接线，为 gpio 时按独立可用引脚选择。增加主控时核对 UART 能力并在板级 manifest.py 和 knowledge/modules.json 中启用，保留统一的 [模块定义](../../knowledge/modules/k230/module.json)。

## 为每块板选择模块

板级 `manifest.py` 显式列出需要冻结的文件。下例只启用智能家居规则和 MQTT 通信。

```python
freeze("$(ESP_VISION_ROOT)/modules/labplus", (
    "siot.py", "smart_home_rules.py", "smart_home_mqtt.py",
))
require("umqtt.simple")
```

`tinywebio.py` 和 `mpython_i18n.py` 可单独选用。`bluebit.py` 重新导出多个类，需要同时选中其导入的驱动。仅需单个驱动时可以直接使用对应的类。`educore.py` 使用目标板的 `mpython` 适配接口和 `i2c.sda`、`i2c.scl` 等板级信息。知识库构建会检查公共模块的导入依赖，固件清单用于复核最终提供的 API。

## 在其他板型启用 MFRC522

在板级 `idf_component.yml` 声明 `abobija/rc522` 4.0.1（`require: public`），启用 `MICROPY_HW_ESP_NEW_I2C_DRIVER`，在 `board.cmake` 设置 `set(ESP_VISION_ENABLE_RFID ON)`。外接读卡器使用 `rfid.Reader(bus, address=0x2f)`，传入由调用方配置的 `machine.I2C`。原生扫描任务需要硬件总线。需要兼容旧程序时在板级清单中冻结 `mfrc.py`。

只有装有板载读卡器的板型才在 `boardconfig.h` 定义 `ESP_VISION_RFID_ONBOARD_I2C` 和 `ESP_VISION_RFID_ONBOARD_ADDRESS`，配置该控制器的默认引脚，并按需在板级提供延迟创建的实例。此时 `rfid.Reader()` 和原有模块函数可用。对同一总线和地址的多次打开共用扫描任务。各实例用完后调用 `deinit()`，直到最后一个引用释放后才可重配总线。

## 接入另一块板

1. 在目标板的 `manifest.py` 选择所需驱动。例如只接入 SHT20 时，使用 `freeze("$(ESP_VISION_ROOT)/modules/labplus", ("sht20.py",))`。公共 I²C 驱动不导入 `mpython`、`machine` 或产品 C 模块。
2. 由主控提供 I²C 实例，调用方直接传给[公共驱动](sht20.py)。驱动只借用总线，不改引脚或频率，也不释放总线。无需在各板的 `extensions/` 下再建立同名模块。
3. 公共模块资料只登记一次。为该板定义能力、接口、总线和驱动绑定。先标记电气条件待核实。端口号相同的两块板可能有不同线序、电压与复用限制。
4. 运行主机测试和知识库构建，再编译目标板。在真机上验证引脚、方向、总线冲突、供电及故障释放，再更新兼容状态。

## 引脚约定

只把明确的 P 标签交给当前板的 `mpython.PIN_MAP`。数字、IO 和 GPIO 前缀表示原生编号。调用驱动时只传 GPIO 整数。板级 `_gpio` 校验器仅返回原编号或抛出异常。移植时随板提供该校验器和映射表，禁止把本板引脚号写进公共驱动。简单 IO 无需专用库。对 NTC 等需要物理量转换的模块实现标定运算，对串口模块实现协议并由调用方传入 UART 实例。

## 导入约定

在乐动掌控Max 上，`mpython.i2c()` 按需返回主控管理的 I²C0 实例。多个外设可以复用同一个实例。

```python
import mpython
from sht20 import SHT20
from ultrasonic import Ultrasonic

bus = mpython.i2c()
climate = SHT20(bus)
distance = Ultrasonic(bus)
```

旧代码的 `from bluebit import SHT20` 仍指向同一个类。两种导入方式都必须传入总线。DelveBit 保留地址在前的参数顺序，例如 `DelveBit(0x6f, bus)`。其他板可提供兼容的 I²C 实例，无需实现 `mpython` 模块。内部 `_lp_` 模块不作为用户 API 发布。
