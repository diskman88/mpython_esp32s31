# Labplus Z20

Build with `idf.py --board LABPLUS_Z20 build` from the ESP-VISION repository root. The ESP32-S3R8 has 8 MiB of octal PSRAM and 16 MiB of external quad SPI flash. The factory application occupies 6,732 KiB at `0x10000`. The FAT volume occupies the remaining 9,588 KiB at `0x6A3000`.

When migrating from the previous FAT offset (`0x810000`), back up `/flash` before flashing the partition table. Application-only flashing leaves the old layout in place. Initializing the new volume can erase the previous files.

The default build includes LVGL 9.5 and the 20-pixel Chinese font shared by LVGL and image drawing. Call `lvgl_port.init()` to use the SPI display and `lvgl_port.deinit()` before reopening it with `display.Display`. Use the physical buttons for input.

Use native USB CDC for EV-MUX and USB MSC for flash storage. UART0 shares GPIO43 and GPIO44 with the board I²C bus, so the UART console is disabled.

| Function | GPIOs |
| --- | --- |
| I²C0, 100 kHz | SCL 43 (P19), SDA 44 (P20) |
| SC7U22 and MMC5603 | I²C0 addresses `0x18` and `0x30`, IMU interrupt on 45 |
| ES8311 | I²C0 address `0x19`, MCLK 38, DOUT 39, DIN 40, BCLK 41, LRCK 42 |
| ST7789, 320 × 240 | MOSI 9, SCK 10, DC 11, CS 12, backlight 13, reset 14 |
| Active-low buttons A and B | 0 (P5) and 46 (P11) |
| Buzzer input | 21, internal only |

Use `machine.Pin.board` or `mpython.PIN_MAP` for edge connector labels. `machine.I2C(0)` reuses the board bus. Use `machine.SPI(2)` for external SPI devices. The LCD uses the controller corresponding to `machine.SPI(1)`. There is no camera, USB Video interface, touch controller or SD slot.
