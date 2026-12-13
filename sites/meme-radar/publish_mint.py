"""Publica la mint verificada en la web estática después del lanzamiento."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


SITE = Path(__file__).resolve().parent
TARGET = SITE / "dist" / "mint.json"


def valid_mint(value):
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    if not isinstance(value, str) or not 32 <= len(value) <= 44:
        return False
    if any(character not in alphabet for character in value):
        return False
    number = 0
    for character in value:
        number = number * 58 + alphabet.index(character)
    zeroes = len(value) - len(value.lstrip("1"))
    return zeroes + (number.bit_length() + 7) // 8 == 32


def main():
    parser = argparse.ArgumentParser(description="Publica la dirección mint de $RADAR en la web.")
    parser.add_argument("mint", help="Dirección mint pública confirmada en Solana.")
    parser.add_argument("--pumpfun", default="", help="URL pública de la moneda en Pump.fun.")
    arguments = parser.parse_args()
    if not valid_mint(arguments.mint):
        raise SystemExit("La dirección mint no es una clave pública base58 de 32 bytes.")
    pumpfun = arguments.pumpfun.strip()
    if pumpfun:
        parts = urlsplit(pumpfun)
        if parts.scheme != "https" or parts.hostname not in {"pump.fun", "www.pump.fun"}:
            raise SystemExit("La URL de Pump.fun debe usar HTTPS y el dominio pump.fun.")
    payload = {
        "mint": arguments.mint,
        "pumpfun": pumpfun,
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
    TARGET.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Mint publicada en {TARGET}: {payload['mint']}")


if __name__ == "__main__":
    main()
