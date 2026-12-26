# First steps with Ledong V2

Confirm LABPLUS_LEDONG_V2_S3. Try [Buttons and pads](example:v2_inputs). Pressed A and B return 1. The FT6146 reads the six letters independently of the screen.

Run [Display test](example:v2_display). Check the expansion board and STM8 at 0x11 if the screen stays dark. Point the [GC0328](example:v2_camera) at an object. External K230 cameras use a separate UART driver.

Disconnect power before wiring. Secure the chassis with the wheels off the ground before running [Motor](example:motor). Use 1 or 2, speed -100 to 100, zero to stop. Call mpython.deinit() on exit. Read [Battery](example:battery) in millivolts.
