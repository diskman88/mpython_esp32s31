# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Classroom signal estimates from paired 25 Hz samples, not for medical use."""
SAMPLE_FREQ = 25


def get_mean(ls):
    return sum(ls) / len(ls)


def find_peaks(x, size, min_height, min_dist, max_num):
    if not 0 <= size <= len(x) or min_dist < 0 or max_num < 0:
        raise ValueError("invalid peak search")
    candidates = [i for i in range(1, size - 1)
                  if x[i] >= min_height and x[i - 1] < x[i] >= x[i + 1]]
    peaks = []
    for i in sorted(candidates, key=lambda j: -x[j]):
        if len(peaks) >= max_num:
            break
        if all(abs(i - j) > min_dist for j in peaks):
            peaks.append(i)
    return sorted(peaks), len(peaks)


def calc_hr_and_spo2(ir_data, red_data):
    if len(ir_data) != len(red_data) or not 25 <= len(ir_data) <= 1024:
        raise ValueError("expected 25-1024 paired samples")
    infrared = get_mean(ir_data)
    red = get_mean(red_data)
    valleys = [infrared - sum(ir_data[i:i + 4]) / 4 for i in range(len(ir_data) - 3)]
    peaks, n = find_peaks(valleys, len(valleys), max(valleys) / 3, 6, 150)
    if n < 2 or min(infrared, red) <= 0:
        return -999, False, -999, False
    rate = int(60 * SAMPLE_FREQ * (n - 1) / (peaks[-1] - peaks[0]))
    ratios = []
    for a, b in zip(peaks, peaks[1:]):
        r = red_data[a:b]
        ir = ir_data[a:b]
        swing = max(ir) - min(ir)
        if swing and max(r) > min(r):
            ratios.append((max(r) - min(r)) * infrared / (swing * red))
    if not ratios:
        return rate, True, -999, False
    ratio = sorted(ratios)[len(ratios) // 2]
    estimate = 94.845 + ratio * (30.054 - 45.06 * ratio)
    if not 0.02 < ratio < 1.84 or not 0 < estimate <= 100:
        return rate, True, -999, False
    return rate, True, estimate, True
