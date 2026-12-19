# First program · Measure ambient light

## Prepare

Use the onboard light sensor on LABPLUS_LEDONG_MAX_S31. Connect a USB data cable to USB-OTG. Select the running device in the ESP-VISION host and check the board ID. Create light_demo.py, type the following program with four spaces per indentation level and run it.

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

## Read the output

Expect ten readings, one per second. Start in normal room light, cover the sensor with your hand and uncover it. Readings should fall under cover. The finally block releases the sensor when the loop ends.

## Troubleshoot

If discovery fails, check the cable, port and competing sessions. If mpython is missing, check the firmware board ID. If readings barely change, verify the sensor location and try a larger change in light.
