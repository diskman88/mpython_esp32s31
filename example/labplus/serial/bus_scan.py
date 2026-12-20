# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from mpython import i2c

print([hex(addr) for addr in i2c().scan()])
