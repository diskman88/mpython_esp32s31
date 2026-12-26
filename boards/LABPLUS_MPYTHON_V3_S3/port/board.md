# Labplus mPython V3

Build with `idf.py --board LABPLUS_MPYTHON_V3_S3 build` from the ESP-VISION root. This board uses 16 MiB flash and 8 MiB external quad PSRAM. GPIO33–37 drive the JD9853 display. Do not enable octal PSRAM.

The factory application starts at 0x10000. The FAT volume starts at 0x6A3000. Legacy MicroPython images have a different partition table. Back up user data before migrating and check the installed layout before writing an application alone.

Use USB-OTG CDC for EV-MUX. GPIO43/44 carry shared I²C0. Use `mpython.PIN_MAP` for edge connector labels. The six capacitive pads are separate from the 320 × 172 LCD.
