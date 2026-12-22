# First program with two buttons

Connect by USB and verify LABPLUS_Z20 and the exact firmware version. Run [Buttons](example:z20_buttons) and press A and B within five seconds. A press gives status() equal to 1 and value() equal to 0. Count transitions to avoid repeated increments.

Run [Motion](example:z20_motion). At rest, acceleration magnitude is close to 9.8 m/s². Rotate the board to change angular velocity. The magnetic vector is sensitive to metal and does not directly measure heading. Call mpython.deinit() to release the sensors while retaining I²C0.

Rediscover the USB port after reset using device identity and location. Use Device Core for normal updates. Hold A during reset for recovery only. Back up files before migrating FAT from 0x810000 to 0x6A3000. Application updates cannot migrate partitions.
