# Pick your first experiment

Connect USB and run [ambient light](example:light). Cover the sensor and watch the console, then stop with Ctrl+C. Leave startup files untouched.

## Choose by equipment

Start with keys, light and motion on the board. Without a camera, try generated images, QR decoding and photo inference. Use a camera for live codes, blobs, shapes or inference. For sound, start with a synthesized tone, then recording and playback. Try local HTTP before MQTT. Use a phone or second board for BLE and ESP-NOW where available.

## Write it yourself

Check dependencies and edit only the pin, file or network settings that apply. Initialize once, sample and compute in a loop, then release resources in `finally`. Change one setting at a time. Check [pin mapping](example:gpio_map) first. P0 means GPIO42 on this board. Choose one LCD owner. `img.flush()` sends a preview to the computer.

## Ask an AI assistant

Specify board, available hardware, desired behavior and expected output. Ask it to check the firmware with `check_capability`, find programs using `list_examples` and `get_example`, then verify `get_dependencies`. A firmware inventory cannot confirm wiring, files or services. Check imports against your build, paths for ENOENT and competing owners for EBUSY. Inspect storage before attempting any recovery.
