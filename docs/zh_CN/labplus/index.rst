Labplus 主控与扩展
==================

:link_to_translation:`en:[English]`

选择与实物匹配的主控
--------------------

同一芯片可以用在多块主控上。例如，固件包含 ``sensor`` 仅说明提供了摄像头接口。请先确认主控装有摄像头，再运行拍照实验。没有摄像头时，仍可在支持 ``image`` 的固件上处理已保存的图像。更换主控时，重新核对板型、固件配置和附件接线。

第一次使用 Ledong MAX
---------------------

``LABPLUS_LEDONG_MAX_S31`` 的 USB-OTG 接口用于运行 Python 程序，USB Serial/JTAG 接口用于下载固件。先运行下面的实验，无需接外部模块。用手遮住感光区域，然后移开，比较前后照度。单位为勒克斯（lx）。

.. code-block:: python

   import time
   from mpython import light

   try:
       for _ in range(10):
           print(light.read(), "lx")
           time.sleep_ms(500)
   finally:
       light.deinit()

外接模块请查看产品手册中的接口位置、供电与电平要求。程序使用原生 GPIO 编号。共用 I²C0 的器件需要不同地址。普通项目可从 ``machine`` 和 ``mpython`` 入手。

使用 ``sta = network.WLAN(network.STA_IF)`` 获取无线接口，调用 ``sta.active(True)`` 和 ``sta.connect(ssid, password)``。等到 ``sta.isconnected()`` 为真后，可通过 ``sta.status("rssi")`` 读取信号强度，单位为 dBm。
