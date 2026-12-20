# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import os
import storage

print(storage.status("flash"))
info = os.statvfs("/flash")
print("total", info[0] * info[2], "available", info[0] * info[4])
