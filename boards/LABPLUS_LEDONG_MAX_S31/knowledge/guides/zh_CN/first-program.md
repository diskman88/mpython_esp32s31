# 第一个程序 · 观察光照变化

## 准备

使用 LABPLUS_LEDONG_MAX_S31 板载光照传感器，无需外接器件。用数据线连接 USB-OTG，在 ESP-VISION 上位机中选择运行固件的设备，确认板型。新建 light_demo.py，手动输入以下程序并运行，注意每一级缩进使用四个空格。

```python
import time
from mpython import light

light.init()
try:
    for i in range(10):
        print('lux', light.read())
        time.sleep_ms(1000)
finally:
    light.deinit()
```

## 看懂结果

程序每秒打印一次照度，共十次。前几秒让传感器朝向室内光源，中途用手遮住，再移开。遮住时读数通常会下降。finally 中的清理代码在退出循环后释放传感器。

## 排查问题

如果找不到设备，检查数据线、接口和是否有另一程序占用连接。如果提示找不到 mpython，请核对固件板型。若读数没有明显变化，检查遮挡位置，移到明暗差异更明显的环境再运行一次。
