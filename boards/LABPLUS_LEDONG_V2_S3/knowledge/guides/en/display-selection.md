# Drawing and interaction

The Ledong 2.0 logo appears on power-up or hardware reset. A soft reset does not replay it. Connect the expansion board first because its STM8 resets the panel. Applications can take over with display.Display().

Run [Display test](example:v2_display). Check the white border, Chinese text and red, green and blue blocks. The JD9853 uses landscape coordinates from (0, 0) to (319, 171). Reuse one 107.5 KiB RGB565 frame. Open display.Display(), call lcd.write(img) and finish with lcd.deinit().

Release display before lvgl_port.init(). In [Button counter](example:v2_lvgl_buttons), press A to increment and B to exit. Heiti 20 px is built in. Call lvgl_port.deinit() when finished. Use physical buttons or the six capacitive keys. There is no touchscreen.

Before [Voice colors](example:v2_voice_colors), place srmodels.bin and esp_tts_voice_data_xiaole.dat in /flash/models/. Wait for playback to finish before loading recognition.

Copy `models/espdet/pico/face/espdet_pico_224_224_face.espdl` from the repository under `/flash/`, preserving the directory structure. Run [Continuous face detection](example:v2_face_detect). Green boxes mark faces. The panel shows the count, highest confidence and frame rate. Detection continues even with no faces. Hold B to stop. Images stay in memory on the board.

[Smooth face preview](example:v2_face_smooth) uses the same model. The main thread enlarges the 160×120 preview and passes a frame to the detector only when idle. LCD shows preview FPS and AI shows detections per second. Boxes can lag motion and expire after one second. Use firmware that releases the interpreter lock during inference (tested on 0.1.0-boards.dev3). Hold B to exit.

With an external AI Camera 4.0 (K230D), run [Gesture display](example:v2_k230_gesture_lcd). On P0/P1 use host TX P1 and RX P0 at 1152000 baud. Face the external lens and hold an open palm, fist, thumbs up or V for two seconds. RX counts result frames. Hold B to exit.
