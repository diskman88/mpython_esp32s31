# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import asyncio
import time


async def report(name, period):
    for _ in range(4):
        print(name, time.ticks_ms())
        await asyncio.sleep_ms(period)


async def main():
    await asyncio.gather(report("fast", 100), report("slow", 250))


asyncio.run(main())
