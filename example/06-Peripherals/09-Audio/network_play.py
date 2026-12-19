# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio
import time
import network

# Set these before running; the Wi-Fi connection remains active afterwards.
SSID = 'YOUR_WIFI_NAME'
PASSWORD = 'YOUR_WIFI_PASSWORD'
SOURCE = ('http://cdn.makeymonkey.com/test/'
          '20_%E9%92%A2%E7%90%B4%E9%BB%91%E6%9A%97%E6%97%8B%E5%BE%8B%E9%85%8D%E4%B9%90.mp3')
# HTTPS sources require a correct device clock and a valid server certificate.

if SSID == 'YOUR_WIFI_NAME':
    raise ValueError('Set SSID and PASSWORD before running')

sta = network.WLAN(network.STA_IF)
sta.active(True)
if not sta.isconnected():
    sta.connect(SSID, PASSWORD)
    start = time.ticks_ms()
    while not sta.isconnected():
        if time.ticks_diff(time.ticks_ms(), start) >= 10000:
            sta.disconnect()
            raise OSError("Wi-Fi connection timed out")
        time.sleep_ms(100)
print("Connected:", sta.ifconfig())

audio.player_init()
try:
    audio.set_volume(50)
    audio.play(SOURCE)
    while True:
        status = audio.player_status()
        if status == 4:  # Finished.
            print('Playback finished')
            break
        if status in (3, 5):  # Stopped or failed.
            raise OSError('Playback stopped or failed: %d' % status)
        time.sleep_ms(100)
finally:
    try:
        audio.stop()
    finally:
        audio.player_deinit()


# The connection stays active. Use sta.active(False) when finished with Wi-Fi.
