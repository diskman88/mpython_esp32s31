# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import gc
import esp32


def report():
    gc.collect()
    print("Python free", gc.mem_free())
    print("IDF largest per heap", [h[2] for h in esp32.idf_heap_info(esp32.HEAP_DATA)])


report()
buffer = bytearray(8192)
report()
del buffer
report()
