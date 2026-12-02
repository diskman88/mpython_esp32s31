# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Interactive offline wallet example for the Ledong Max S31."""

import time
import rfid


def _wait_for_card(timeout_ms=15000):
    print("Hold your test card near the reader.")
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
        uid = rfid.uid()
        if uid is not None:
            print("UID", uid.hex())
            return uid
        time.sleep_ms(100)
    raise OSError("No card detected")


def run(key, block=4, key_b=False):
    """Run the wallet menu with the six-byte sector key for your test card."""
    if len(key) != 6:
        raise ValueError("The sector key must be six bytes")
    rfid.init()
    try:
        print("Wallet test, block", block)
        while True:
            command = input("[b]alance [o]pen [r]echarge [d]ebit [q]uit > ").strip().lower()
            if command == "q":
                break
            if command not in ("b", "o", "r", "d"):
                print("Choose b, o, r, d or q.")
                continue
            try:
                amount = 0
                if command != "b":
                    amount = int(input("Amount (integer units) > "))
                    if amount < 0 or (command != "o" and amount == 0):
                        raise ValueError("Enter a valid amount")
                uid = _wait_for_card()
                if command == "b":
                    balance = rfid.wallet_balance(uid, block, key, key_b)
                elif command == "o":
                    balance = rfid.wallet_open(uid, block, key, amount, key_b)
                elif command == "r":
                    balance = rfid.wallet_recharge(uid, block, key, amount, key_b)
                else:
                    balance = rfid.wallet_debit(uid, block, key, amount, key_b)
                print("Balance", balance)
            except (OSError, ValueError) as exc:
                print("Wallet error:", exc)
    finally:
        rfid.deinit()
