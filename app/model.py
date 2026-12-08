from datetime import datetime, timezone


BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BASE58_VALUES = {character: index for index, character in enumerate(BASE58)}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_mint(value):
    error = "Introduce una dirección pública de Solana válida (base58 de 32 bytes)."
    if not isinstance(value, str):
        raise ValueError(error)
    address = value.strip()
    if not 32 <= len(address) <= 44:
        raise ValueError(error)
    number = 0
    for character in address:
        if character not in BASE58_VALUES:
            raise ValueError(error)
        number = number * 58 + BASE58_VALUES[character]
    leading_zeroes = len(address) - len(address.lstrip("1"))
    if leading_zeroes + (number.bit_length() + 7) // 8 != 32:
        raise ValueError(error)
    return address


def decimal_text(value):
    plain = format(value, "f")
    return plain.rstrip("0").rstrip(".") if "." in plain else plain


def metric(value, unit, provider, observed_at=None, status="verificado"):
    return {
        "value": value,
        "unit": unit,
        "provider": provider,
        "observed_at": observed_at or utc_now(),
        "status": status,
    }
