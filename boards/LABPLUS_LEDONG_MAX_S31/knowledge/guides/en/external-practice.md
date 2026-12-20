# From readings to decisions

Confirm the actual accessory, wiring, voltage and address first. Compare two physical states using the [water level example](example:water_level_threshold). Start with a threshold halfway between their typical readings. If the ranges overlap, check wiring and sampling conditions.

Water and gas trigger at or above the threshold. Soil and obstacle drivers trigger at or below it. These drivers report 0–4095. Direct `ADC.read_u16()` reports 0–65535. Choose the correct I²C or pulse distance sensor. Use probe addresses with DS18B20. Raw signals require calibration before interpreting units.
