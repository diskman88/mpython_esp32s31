# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio
from audio import tts

audio.set_volume(80)
tts.model_init()
tts.generate('你好，欢迎使用乐动')
