# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Install as /flash/main.py to launch the player at startup."""
import sys

if "/flash/player" not in sys.path:
    sys.path.insert(0, "/flash/player")

import player

player.run()
