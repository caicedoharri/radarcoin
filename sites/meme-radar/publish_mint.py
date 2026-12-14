"""Verify the signed Solana issuance and prepare the official site record."""

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit


SITE = Path(__file__).resolve().parent
sys.path.insert(0, str(SITE.parents[1]))

from solders.signature import Signature  # noqa: E402

from app.config import DEFAULT_RPC, ConfigError, validate_rpc  # noqa: E402
from app.model import parse_mint, utc_now  # noqa: E402
from app.services.http import JsonHttp  # noqa: E402
from app.services.solana import Solana, SolanaError, TOKEN_PROGRAMS  # noqa: E402


TARGET = SITE / "dist" / "mint.json"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"


def pump_url(mint, url):
    if not url:
        return "https://pump.fun/coin/" + mint
    origin = urlsplit(url)
    if (
        origin.scheme != "https" or origin.hostname not in {"pump.fun", "www.pump.fun", "solana.pump.fun"}
        or origin.port not in {None, 443} or origin.username is not None
        or origin.path.rstrip("/") != "/coin/" + mint or origin.query or origin.fragment
    ):
        raise ValueError("El enlace de Pump.fun debe apuntar exactamente a la dirección mint confirmada.")
    return "https://pump.fun/coin/" + mint


def issued_mint(transaction, mint, signature):
    if not transaction:
        return False
    try:
        signed = transaction["transaction"]
        details = transaction["meta"]
        if details["err"] is not None or signed["signatures"][0] != signature:
            return False
        instructions = list(signed["message"]["instructions"])
        for group in details.get("innerInstructions") or []:
            instructions.extend(group["instructions"])
        if not any(
            item.get("programId") == PUMP_PROGRAM and mint in (item.get("accounts") or [])
            for item in instructions
        ):
            return False
        for instruction in instructions:
            parsed = instruction.get("parsed") or {}
            if (
                instruction.get("programId") in TOKEN_PROGRAMS
                and parsed.get("type") in {"initializeMint", "initializeMint2"}
                and (parsed.get("info") or {}).get("mint") == mint
            ):
                return True
    except (AttributeError, IndexError, KeyError, TypeError):
        return False
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mint", help="Dirección mint indicada en la ficha oficial de Pump.fun.")
    parser.add_argument("--signature", required=True, help="Firma pública de la transacción de creación.")
    parser.add_argument("--pumpfun", default="", help="Enlace de la moneda que abriste en Pump.fun.")
    args = parser.parse_args()
    try:
        mint = parse_mint(args.mint)
        signature = str(Signature.from_string(args.signature))
        url = pump_url(mint, args.pumpfun)
        rpc = Solana(validate_rpc(os.getenv("SOLANA_RPC_URL", DEFAULT_RPC)), JsonHttp(4))
        transaction = rpc.transaction(signature)
        if not issued_mint(transaction, mint, signature):
            raise ValueError("La transacción finalizada no acredita la creación de esta mint.")
    except (ConfigError, SolanaError, ValueError) as error:
        raise SystemExit(str(error)) from None
    data = {"mint": mint, "pumpfun": url, "verified_at": utc_now(), "creation_signature": signature}
    pending = TARGET.with_suffix(".tmp")
    pending.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    pending.replace(TARGET)
    print(f"Mint verificada en Solana y registrada en {TARGET}. Publica una nueva versión de la web.")


if __name__ == "__main__":
    main()
