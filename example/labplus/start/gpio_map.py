# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from mpython import PIN_MAP

for label in sorted(PIN_MAP):
    print(label, "GPIO", PIN_MAP[label])
