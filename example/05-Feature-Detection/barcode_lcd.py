# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import display
import sensor
import time


lcd = None
try:
    lcd = display.Display(backlight=100)
    sensor.reset()
    sensor.set_pixformat(sensor.GRAYSCALE)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    last_payload = ""
    last_at = 0
    frame_no = 0
    while True:
        frame = sensor.snapshot()
        codes = frame.find_barcodes()
        for code in codes:
            frame.draw_rectangle(code.rect(), color=255, thickness=2)
            payload = code.payload()
            if payload != last_payload:
                print("BARCODE", payload, "type", code.type(), "rect", code.rect())
            last_payload = payload
            last_at = time.ticks_ms()
        frame_no += 1
        frame.draw_string(2, 2, "BARCODE #%d" % frame_no, color=255)
        if last_payload and time.ticks_diff(time.ticks_ms(), last_at) < 5000:
            frame.draw_string(2, 18, last_payload[:35], color=255)
        lcd.write(frame, fit=True)
        frame.flush()
finally:
    sensor.shutdown()
    if lcd is not None:
        lcd.deinit()
