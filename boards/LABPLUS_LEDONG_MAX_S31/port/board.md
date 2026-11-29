This firmware targets the LABPLUS Ledong Max S31 with 16 MiB external SPI flash and Octal PSRAM.

The GPIO33/34 USB Serial/JTAG port carries a plain MicroPython REPL, ESP-IDF console and panic output. The USB OTG port carries the ESP-VISION IDE connection. Both share one interpreter and do not arbitrate input: use only one interface at a time, including IDE background operations. The Serial/JTAG REPL bypasses EV-MUX session ownership and is not an EV-MUX endpoint. UART0 REPL is disabled because the default UART0 pins are camera data lines.

The 480×800 LCD uses an RGB565 framebuffer, hardware RGB888 output at 37.8 MHz through 16 connected data lines, and a separate three-wire SPI bus for ST7102 commands. GPIO20/21/22 carry SCL/SDI/CS and GPIO23 resets the panel. GPIO33/34 are used by the USB Serial/JTAG download port. This board has no SD card; SDMMC is disabled.

The GC0328 camera uses an external oscillator and the Board Manager I2C0 bus for SCCB. Its sensor format is 320×240 YUYV over 8-bit DVP. GPIO49 controls the LCD backlight through LEDC PWM.

The ST7123 touchscreen shares I2C0 with the camera at address `0x55` (SCL GPIO24, SDA GPIO25). Its active-low reset is on GPIO48. The in-cell touchscreen requires the LCD to be initialized and running: create `display.Display()` before `lcd_touch.Touch()`, keep the display alive while polling `read()`, and release the touch before the display.
