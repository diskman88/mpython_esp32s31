# Drawing and interaction

Run [Display test](example:v3_display). Check the white border, Chinese text and red, green and blue blocks. The JD9853 uses landscape coordinates from (0, 0) to (319, 171). Reuse one 107.5 KiB RGB565 frame. Open display.Display(), call lcd.write(img) and finish with lcd.deinit().

Release display before lvgl_port.init(). In [Button counter](example:v3_lvgl_buttons), press A to increment and B to exit. Heiti 20 px is built in. Call lvgl_port.deinit() when finished. Use physical buttons or the six capacitive keys. There is no touchscreen.

Before [Voice colors](example:v3_voice_colors), place srmodels.bin and esp_tts_voice_data_xiaole.dat in /flash/models/. Wait for playback to finish before loading recognition.
