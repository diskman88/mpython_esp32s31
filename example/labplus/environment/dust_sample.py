# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from pm25 import PM25

dust = PM25(42, 43, divider=1, baseline=0.6)
try:
    print("single", dust.read())
    print("mean", dust.dustDensity_average(5))
finally:
    dust.deinit()
