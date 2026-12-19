# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Read the onboard RC522 UID without acquiring a second RFID driver."""
import mpython


class Rfid:
    def __init__(self, i2c=mpython.i2c, i2c_addr=0x2f):
        if i2c_addr != 0x2f or (i2c is not mpython.i2c and i2c is not mpython.i2c()):
            raise ValueError("only the onboard RC522 is supported")
        self.uid = None

    def get_serial_num(self):
        self.uid = mpython.rfid.uid()
        return str(int.from_bytes(self.uid, "little")) if self.uid else None

    serial_number = get_serial_num

    def deinit(self):
        mpython.rfid.deinit()


class Scan_Rfid:
    def __init__(self, i2c=mpython.i2c):
        self.rf = Rfid(i2c)

    def scanning(self):
        return self.rf if self.rf.get_serial_num() is not None else None


Scan_Rfid_Edu = Scan_Rfid
