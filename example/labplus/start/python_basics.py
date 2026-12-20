# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

def average(values):
    if not values:
        raise ValueError("No samples")
    return sum(values) / len(values)


for readings in ([10, 20, 30], []):
    try:
        print(average(readings))
    except ValueError as error:
        print(error)
