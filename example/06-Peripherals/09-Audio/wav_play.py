# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio

audio.player_init()
audio.set_volume(50)
audio.play('/recording.wav')
