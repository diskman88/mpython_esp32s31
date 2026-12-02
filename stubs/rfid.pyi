"""MFRC522 UID reader on LABPLUS_LEDONG_MAX_S31."""

def init() -> None:
    """Start the reader on the board's shared I2C bus."""
    ...

def uid() -> bytes | None:
    """Return the UID of the card currently detected, or None."""
    ...

def deinit() -> None:
    """Stop polling and release the reader and its I2C reference."""
    ...


def wallet_open(uid: bytes, block: int, key: bytes, initial_balance: int, key_b: bool = False, /) -> int:
    """Initialize a dedicated data block containing sixteen zero bytes."""
    ...

def wallet_balance(uid: bytes, block: int, key: bytes, key_b: bool = False, /) -> int: ...

def wallet_recharge(uid: bytes, block: int, key: bytes, amount: int, key_b: bool = False, /) -> int: ...

def wallet_debit(uid: bytes, block: int, key: bytes, amount: int, key_b: bool = False, /) -> int: ...
