# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""从红光和红外采样序列计算实验读数。"""

from typing import Any
#: 从红光和红外采样序列计算实验读数。
def get_mean(ls: Any) -> float: ...
#: 从红光和红外采样序列计算实验读数。
def find_peaks(x: int, size: Any, min_height: Any, min_dist: Any, max_num: Any) -> tuple: ...
#: 从红光和红外采样序列计算实验读数。
def calc_hr_and_spo2(ir_data: Any, red_data: Any) -> tuple: ...
