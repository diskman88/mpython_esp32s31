# Buttons and capacitive input

Check that the USB device reports LABPLUS_MPYTHON_V3_S3. Run [Inputs](example:v3_inputs). Pressing A or B changes its column to 1. Count only transitions from 0 to 1. The six readings follow the letters P, Y, T, H, O, N. Compare each idle reading with a finger on the pad before choosing individual thresholds.

Try [RGB LEDs](example:v3_rgb). Call mpython.rgb.write() to show changed colors. Run [Environment](example:v3_environment), shade the sensor and clap. Peak-to-peak sound readings show relative changes and cannot measure decibels.

P7, P10 and P12 connect to RGB, sound and buzzer. Stop buzzer PWM and drive GPIO21 low before using the [Servo](example:v3_servo_center). Translate edge labels with mpython.PIN_MAP.

Use USB-OTG CDC with automatic DTR/RTS download entry. Rediscover the port after mode changes. If firmware cannot respond, hold A (P5, GPIO0) during power-up, release it and rediscover the download port.
