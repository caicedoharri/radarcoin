"""Verify optional 30-day Radar Pro access paid in Solana mainnet USDC."""

import time
from decimal import Decimal
from urllib.parse import urlencode

from flask import current_app
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from . import db


USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ASSOCIATED_PROGRAM = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
MONTH = 30 * 24 * 60 * 60


def enabled():
    return bool(current_app.config["RADAR_PRO_RECIPIENT"] and current_app.config["RADAR_PRO_USDC"])


def active_until(wallet):
    row = db.connection().execute("SELECT expires_at FROM pro_memberships WHERE wallet = ?", (wallet,)).fetchone()
    return row["expires_at"] if row is not None and row["expires_at"] > time.time() else None


def find_invoice(wallet, reference):
    row = db.connection().execute(
        "SELECT * FROM pro_invoices WHERE wallet = ? AND reference = ?", (wallet, reference)
    ).fetchone()
    return dict(row) if row is not None else None


def create_invoice(wallet):
    database = db.connection()
    now = int(time.time())
    recipient = current_app.config["RADAR_PRO_RECIPIENT"]
    raw_amount = int(current_app.config["RADAR_PRO_USDC"] * 1_000_000)
    with database:
        # Serialize checkout creation so simultaneous clicks use the same reference.
        database.execute("DELETE FROM pro_invoices WHERE signature IS NULL AND expires_at < ?", (now - MONTH,))
        row = database.execute(
            """SELECT * FROM pro_invoices WHERE wallet = ? AND recipient = ? AND raw_amount = ?
               AND signature IS NULL AND expires_at > ? ORDER BY issued_at DESC LIMIT 1""",
            (wallet, recipient, raw_amount, now),
        ).fetchone()
        if row is not None:
            return dict(row)
        reference = str(Keypair().pubkey())
        database.execute(
            "INSERT INTO pro_invoices (reference, wallet, recipient, raw_amount, issued_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (reference, wallet, recipient, raw_amount, now, now + 30 * 60),
        )
    return find_invoice(wallet, reference)


def payment_url(invoice):
    query = urlencode({
        "amount": format(Decimal(invoice["raw_amount"]).scaleb(-6), "f"),
        "spl-token": USDC_MINT,
        "reference": invoice["reference"],
        "label": "MEME RADAR",
        "message": "Radar Pro · 30 días",
    })
    return f"solana:{invoice['recipient']}?{query}"


def _recipient_account(recipient):
    return str(Pubkey.find_program_address(
        [bytes(Pubkey.from_string(key)) for key in (recipient, TOKEN_PROGRAM, USDC_MINT)],
        Pubkey.from_string(ASSOCIATED_PROGRAM),
    )[0])


def matches_invoice(transaction, invoice, signature):
    if not transaction:
        return False
    try:
        when = transaction["blockTime"]
        details = transaction["meta"]
        signed = transaction["transaction"]
        message = signed["message"]
        keys = message["accountKeys"]
        if not (
            invoice["issued_at"] <= when <= invoice["expires_at"]
            and details["err"] is None
            and signed["signatures"][0] == signature
            and any(key["pubkey"] == invoice["wallet"] and key["signer"] for key in keys)
            and any(key["pubkey"] == invoice["reference"] and not key["signer"] and not key["writable"] for key in keys)
        ):
            return False
        receiver = _recipient_account(invoice["recipient"])
        index = next(index for index, key in enumerate(keys) if key["pubkey"] == receiver)
        balances = []
        for field in ("preTokenBalances", "postTokenBalances"):
            matches = [balance for balance in details[field] or [] if balance["accountIndex"] == index]
            if not matches and field == "preTokenBalances":
                balances.append(0)
                continue
            if len(matches) != 1 or matches[0]["mint"] != USDC_MINT or matches[0]["owner"] != invoice["recipient"]:
                return False
            balances.append(int(matches[0]["uiTokenAmount"]["amount"]))
        if balances[1] - balances[0] != invoice["raw_amount"]:
            return False
        for instruction in message["instructions"]:
            parsed = instruction.get("parsed") or {}
            if instruction.get("programId") != TOKEN_PROGRAM or parsed.get("type") not in {"transfer", "transferChecked"}:
                continue
            info = parsed["info"]
            raw_amount = info.get("amount") or (info.get("tokenAmount") or {}).get("amount")
            if (
                info.get("destination") == receiver and info.get("authority") == invoice["wallet"]
                and int(raw_amount) == invoice["raw_amount"]
            ):
                return True
    except (AttributeError, IndexError, KeyError, StopIteration, TypeError, ValueError):
        return False
    return False


def record_payment(invoice, signature):
    database = db.connection()
    now = int(time.time())
    with database:
        changed = database.execute(
            "UPDATE OR IGNORE pro_invoices SET signature = ? WHERE reference = ? AND signature IS NULL",
            (signature, invoice["reference"]),
        ).rowcount
        if changed:
            database.execute(
                """INSERT INTO pro_memberships (wallet, expires_at) VALUES (?, ?)
                   ON CONFLICT(wallet) DO UPDATE SET expires_at = MAX(pro_memberships.expires_at, ?) + ?""",
                (invoice["wallet"], now + MONTH, now, MONTH),
            )
    return find_invoice(invoice["wallet"], invoice["reference"])["signature"] == signature
