# Display ownership and buttons

For drawings, use display.Display(), lcd.write(img) and lcd.deinit(). Reuse a 150 KiB RGB565 frame at 320 × 240. SPI(1) drives the LCD. Use SPI(2) for expansion.

Use lvgl_port.init() and lvgl_port.deinit() for widgets. Release the previous display owner first. Use A and B for input. There is no touchscreen. The Heiti 20 font is built in. Call lvgl_port.flush() for host preview from the main loop.

Place srmodels.bin and esp_tts_voice_data_xiaole.dat under /flash/models/ before running [Voice colors](example:z20_voice_colors). Finish speech playback before starting recognition to avoid keeping both models resident. Press B to exit.
