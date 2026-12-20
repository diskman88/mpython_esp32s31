# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import re

pattern = re.compile("^T=(-?[0-9]+)$")
for row in ("T=235", "bad", "T=-20"):
    match = pattern.match(row)
    if match:
        print(int(match.group(1)) / 10)
