# Labplus Ledong V2

Build with `idf.py --board LABPLUS_LEDONG_V2_S3 build` from the ESP-VISION root. This board uses 16 MiB flash and 8 MiB external quad PSRAM. GPIO35–37 drive the JD9853 display. CS is strapped low. The expansion STM8 pulses reset after command 0x04 to address 0x11. GPIO33 and GPIO34 carry camera sync. Do not enable octal PSRAM.

The factory application starts at 0x10000. The FAT volume starts at 0x6BB000. Legacy MicroPython images have a different partition table. Back up user data before migrating and check the installed layout before writing an application alone. The application has 6828 KiB. The remaining 9492 KiB are FAT. Both speech models load on demand from /flash/models/ without dedicated partitions.

Use USB-OTG CDC for EV-MUX. GPIO43/44 carry shared I²C0. Use `mpython.PIN_MAP` for expansion connector labels. The six capacitive pads are separate from the 320 × 172 LCD.
