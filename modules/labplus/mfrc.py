# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Legacy decimal card numbers backed by the shared native RFID reader."""


class Rfid:
    def __init__(self, i2c=None, i2c_addr=None):
        self._bus = i2c
        self._address = i2c_addr
        self._reader = None
        self.uid = None

    def get_serial_num(self):
        if self._reader is None:
            import rfid
            bus = self._bus() if callable(self._bus) else self._bus
            self._reader = rfid.Reader(bus, address=self._address)
        self.uid = self._reader.uid()
        return str(int.from_bytes(self.uid, "little")) if self.uid else None

    serial_number = get_serial_num

    def deinit(self):
        if self._reader is not None:
            self._reader.deinit()
            self._reader = None
        self.uid = None


class Scan_Rfid:
    def __init__(self, i2c=None, i2c_addr=None):
        self.rf = Rfid(i2c, i2c_addr)

    def scanning(self):
        return self.rf if self.rf.get_serial_num() is not None else None

    def deinit(self):
        self.rf.deinit()


Scan_Rfid_Edu = Scan_Rfid
