# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio

# Playback runs in the background; paths and HTTP(S) URLs use the same API.
audio.player_init()
audio.play('/music.mp3')

# Connect Wi-Fi first, then pass an HTTP(S) audio URL to audio.play().
