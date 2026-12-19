# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""NMEA RMC fixes from a receiver attached to a user-owned UART."""


def _degrees(value, limit):
    raw = float(value)
    whole = int(raw // 100)
    minutes = raw - 100 * whole
    result = whole + minutes / 60
    if not 0 <= minutes < 60 or not 0 <= result <= limit:
        raise ValueError("invalid coordinates")
    return result


class GPS:
    def __init__(self, uart):
        self.uart = uart
        self.GNSS_Buffer = ""
        self.DataIsUseful = False

    def GNSS_Read(self):
        self.DataIsUseful = False
        line = self.uart.readline()
        self.GNSS_Buffer = line.decode().strip() if line else ""
        return self.GNSS_Buffer

    def GNSS_Parese(self):
        self.DataIsUseful = False
        line = self.GNSS_Buffer
        if not line[:7] in ("$GPRMC,", "$GNRMC,", "$BDRMC,", "$GBRMC,"):
            return False
        body, check = line[1:].split("*")
        crc = 0
        for byte in body.encode():
            crc ^= byte
        if len(check) != 2 or int(check, 16) != crc:
            raise ValueError("invalid RMC checksum")
        fields = body.split(",")
        if len(fields) < 10 or fields[2] != "A":
            return False
        if fields[4] not in ("N", "S") or fields[6] not in ("E", "W"):
            raise ValueError("invalid hemisphere")
        lat = _degrees(fields[3], 90)
        lon = _degrees(fields[5], 180)
        self.speed_to_groud = float(fields[7] or 0)
        self.speed_to_groud_kh = self.speed_to_groud * 1.852
        self.UTC_Time, self.date = fields[1], fields[9]
        self.N_S, self.E_W = fields[4], fields[6]
        self.latitude_dm, self.longitude_dm = lat, lon
        self.latitude = -lat if self.N_S == "S" else lat
        self.longitude = -lon if self.E_W == "W" else lon
        self.DataIsUseful = True
        return True


BDS = GPS
