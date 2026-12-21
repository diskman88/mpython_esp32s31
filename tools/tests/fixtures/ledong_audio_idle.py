# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Run on a fresh Ledong MAX S31 VM with writable /flash and no active audio."""

import audio
import machine
import os
import struct
import time

assert "LABPLUS_LEDONG_MAX_S31" in os.uname().machine
bus = machine.I2C(0)
source = "/flash/idle_%d.wav" % time.ticks_ms()


def check_tx(tag, running):
    # ESP32-S31 I2S0 TX_CONF.TX_START and STATE.TX_IDLE, read-only probes.
    start = (machine.mem32[0x20387024] >> 2) & 1
    idle = machine.mem32[0x2038706C] & 1
    state = bus.readfrom_mem(0x10, 0xF1, 1)[0] & 31
    clocks = bus.readfrom_mem(0x10, 0xF4, 1)[0]
    print(tag, time.ticks_ms(), start, idle, state, clocks)
    assert start == running and idle != running
    assert bus.readfrom_mem(0x30, 0x39, 1) == b"\x10"


def play():
    audio.play(source)
    time.sleep_ms(250)
    assert audio.player_status() == 1
    check_tx("playing", True)


def exercise():
    audio.player_init()
    play()
    audio.stop()
    assert audio.player_status() == 3
    check_tx("stopped", True)
    time.sleep_ms(14000)
    check_tx("before timeout", True)
    play()
    time.sleep_ms(1000)
    check_tx("old timeout cancelled", True)
    for _ in range(60):
        if audio.player_status() == 4:
            break
        time.sleep_ms(50)
    assert audio.player_status() == 4
    check_tx("finished", True)
    time.sleep_ms(16000)
    check_tx("parked", False)
    play()
    audio.stop()
    audio.init("record")
    try:
        audio.player_deinit()
        time.sleep_ms(15500)
        assert audio.readinto(bytearray(512)) == 512
        print("capture OK")
    finally:
        audio.deinit()


# Two seconds of 16 kHz mono PCM. Never overwrite a pre-existing file.
out = open(source, "xb")
try:
    with out:
        out.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 64036, b"WAVE", b"fmt ",
                              16, 1, 1, 16000, 32000, 2, 16, b"data", 64000))
        silence = bytes(1000)
        for _ in range(64):
            out.write(silence)
    exercise()
finally:
    audio.stop()
    audio.player_deinit()
    os.remove(source)
print("idle test OK")
