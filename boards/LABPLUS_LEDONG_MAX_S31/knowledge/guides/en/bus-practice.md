# Connecting accessories

Identify digital levels, analog voltage, I²C registers and UART packets before choosing a driver. Check power, logic levels and wiring while disconnected.

## I²C

[Scan](example:bus_scan) shared I²C0 on GPIO24/25 and pass `mpython.i2c()` to the driver. An address does not identify a chip. Use [I²C1](example:second_i2c) or [SoftI2C](example:soft_i2c) for conflicting addresses. Both examples default to GPIO42/43. Run them separately.

## UART

Cross TX and RX and verify voltage, baud rate and protocol. The examples parse RMC lines, request Modbus registers, read robot telemetry or receive camera packets. Check whether your peripheral sends unsolicited frames. Release the UART you created.
