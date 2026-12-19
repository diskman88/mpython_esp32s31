Labplus boards and accessories
==============================

:link_to_translation:`zh_CN:[中文]`

Match the physical board
------------------------

Boards using the same chip can have different peripherals. A firmware export named ``sensor`` provides the camera API. Check for an installed camera before starting a capture experiment. Without a camera, firmware with ``image`` can still process saved images. Check the board identity, firmware profile and connections each time you switch boards.

First steps with Ledong MAX
---------------------------

On ``LABPLUS_LEDONG_MAX_S31``, use USB-OTG for Python and USB Serial/JTAG for flashing. Run this experiment without an external module. Cover the ambient light sensor, uncover it and compare readings in lux (lx).

.. code-block:: python

   import time
   from mpython import light

   try:
       for _ in range(10):
           print(light.read(), "lx")
           time.sleep_ms(500)
   finally:
       light.deinit()

Check the product manual for connector positions, supply and logic levels. Use native GPIO numbers in code. Devices sharing I²C0 need distinct addresses. Start with ``machine`` and ``mpython`` for general projects. Use ``educore`` only in courses that require it.

The default connection timeout for ``mpython.wifi.connectWiFi()`` is 10000 ms. Once connected, call ``sta.status("rssi")`` on the station interface for the signal level in dBm. Values closer to zero indicate a stronger signal.
