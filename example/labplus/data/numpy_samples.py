# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from ulab import numpy as np

values = np.array([20.0, 21.0, 20.0, 22.0, 21.0, 34.0])
mean = np.mean(values)
print("mean", mean, "std", np.std(values))
print("delta", values - mean)
