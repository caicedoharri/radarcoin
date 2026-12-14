"""Verificación de acceso con firma de wallet y saldo de $RADAR en Solana."""

import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING, localcontext

from flask import current_app, session
from solders.pubkey import Pubkey
from solders.signature import Signature

from . import db
from .model import decimal_text, parse_mint
from .services.solana import MAX_U64, SolanaError


SESSION_KEY = "radar_access"
CHALLENGE_KEY = "radar_challenge"
CHALLENGE_MINUTES = 5
RECHECK_MINUTES = 10
MESSAGE_PREFIX = "MEME RADAR · Acceso $RADAR"


class AccessError(Exception):
    def __init__(self, code, message, status=422):
        super().__init__(message)
        self.code = code
        self.status = status


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _utc_after(minutes=0, hours=0):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes, hours=hours)).isoformat(
        timespec="seconds"
    ).replace("+00:00", "Z")


def _parse_utc(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def build_message(domain, wallet, nonce, issued_at, expires_at):
    return "\n".join((
        MESSAGE_PREFIX,
        "",
        f"Dominio: {domain}",
        f"Wallet: {wallet}",
        f"Nonce: {nonce}",
        f"Emitido: {issued_at}",
        f"Caduca: {expires_at}",
        "",
        "Firma este mensaje para comprobar que la wallet es tuya.",
        "No es una transacción y no cuesta comisiones.",
    ))


def create_challenge(domain, wallet):
    if not isinstance(domain, str) or not domain or len(domain) > 255:
        raise AccessError("invalid_domain", "No se pudo identificar el dominio de acceso.")
    try:
        wallet = parse_mint(wallet)
    except ValueError:
        raise AccessError("invalid_wallet", "Introduce una dirección pública de Solana válida.") from None
    issued_at = utc_now()
    expires_at = _utc_after(minutes=CHALLENGE_MINUTES)
    challenge = {
        "domain": domain,
        "wallet": wallet,
        "nonce": secrets.token_hex(16),
        "issued_at": issued_at,
        "expires_at": expires_at,
    }
    session[CHALLENGE_KEY] = challenge
    return {
        "message": build_message(**challenge),
        "issued_at": issued_at,
        "expires_at": expires_at,
    }


def consume_challenge(domain, wallet):
    challenge = session.pop(CHALLENGE_KEY, None)
    if not isinstance(challenge, dict):
        raise AccessError("challenge_missing", "El reto de acceso no está disponible. Vuelve a conectar la wallet.")
    if challenge.get("domain") != domain or challenge.get("wallet") != wallet:
        raise AccessError("challenge_mismatch", "El reto de acceso no corresponde a esta wallet o dominio.")
    expires = _parse_utc(challenge.get("expires_at"))
    if expires is None or expires <= datetime.now(timezone.utc):
        raise AccessError("challenge_expired", "El reto de acceso ha caducado. Vuelve a conectar la wallet.")
    try:
        expected = build_message(
            challenge["domain"], challenge["wallet"], challenge["nonce"],
            challenge["issued_at"], challenge["expires_at"],
        )
    except KeyError:
        raise AccessError("challenge_invalid", "El reto de acceso no es válido.") from None
    if not db.claim_wallet_challenge(challenge["nonce"], challenge["expires_at"], utc_now()):
        raise AccessError("challenge_used", "El reto ya se usó. Solicita un nuevo mensaje.")
    return expected


def verify_signature(wallet, message, signature):
    """Verify an Ed25519 wallet signature over the exact server challenge."""
    if not isinstance(signature, str) or not 80 <= len(signature) <= 120 or not signature.isascii():
        raise AccessError("invalid_signature", "La firma de la wallet no tiene un formato válido.")
    try:
        pubkey = Pubkey.from_string(wallet)
        parsed = Signature.from_string(signature)
        valid = parsed.verify(pubkey, message.encode("utf-8"))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise AccessError("invalid_signature", "La firma no corresponde a la wallet indicada.")


def required_raw(config):
    with localcontext() as context:
        context.prec = 40
        raw = (config["RADAR_MIN_TOKENS"] * (Decimal(10) ** config["RADAR_TOKEN_DECIMALS"])).to_integral_value(
            rounding=ROUND_CEILING
        )
    if raw <= 0 or raw > MAX_U64:
        raise AccessError("invalid_threshold", "El umbral de $RADAR no está configurado correctamente.", 503)
    return int(raw)


def _wallet_token_programs(wallet):
    try:
        wallets = current_app.extensions["analyzer"].wallets([wallet])
    except SolanaError as error:
        raise AccessError("rpc_unavailable", str(error), 503) from None
    if not isinstance(wallets, list) or len(wallets) != 1 or not isinstance(wallets[0], dict):
        raise AccessError("rpc_invalid", "El RPC no devolvió una lectura válida de la wallet.", 503)
    result = wallets[0]
    if result.get("address") != wallet:
        raise AccessError("rpc_invalid", "El RPC devolvió una wallet distinta de la solicitada.", 503)
    programs = result.get("token_programs")
    if not isinstance(programs, list) or len(programs) != 2:
        raise AccessError("rpc_invalid", "El RPC no devolvió los programas de token esperados.", 503)
    return result, programs


def read_balance(wallet, config):
    """Read the confirmed balance of the project mint, failing closed on incomplete data."""
    result, programs = _wallet_token_programs(wallet)
    mint = config["RADAR_MINT"]
    decimals = config["RADAR_TOKEN_DECIMALS"]
    total = 0
    for program in programs:
        if not isinstance(program, dict) or program.get("status") != "verificado":
            raise AccessError(
                "rpc_incomplete",
                "El RPC no pudo verificar todas las cuentas de token. El acceso queda bloqueado hasta reintentar.",
                503,
            )
        tokens = program.get("tokens")
        if not isinstance(tokens, list):
            raise AccessError("rpc_invalid", "El RPC devolvió una lista de tokens inválida.", 503)
        for token in tokens:
            if not isinstance(token, dict) or token.get("mint") != mint:
                continue
            if token.get("decimals") != decimals:
                raise AccessError(
                    "decimals_mismatch",
                    "Los decimales de la mint no coinciden con la configuración del acceso.",
                    503,
                )
            try:
                value = int(token.get("amount_raw"))
            except (TypeError, ValueError):
                raise AccessError("rpc_invalid", "El RPC devolvió un saldo de token inválido.", 503) from None
            if value < 0 or total + value > MAX_U64:
                raise AccessError("rpc_invalid", "El saldo de token excede el rango admitido.", 503)
            total += value
    return total, decimal_text(Decimal(total).scaleb(-decimals)), result


def grant_access(wallet, raw, amount, config):
    now = utc_now()
    session[SESSION_KEY] = {
        "wallet": wallet,
        "balance_raw": str(raw),
        "balance": amount,
        "verified_at": now,
        "checked_at": now,
        "expires_at": _utc_after(hours=config["RADAR_ACCESS_HOURS"]),
        "mint": config["RADAR_MINT"],
        "minimum_raw": str(required_raw(config)),
    }
    session.pop(CHALLENGE_KEY, None)


def access_state():
    config = current_app.config
    if not config["RADAR_GATE_ENABLED"]:
        session.pop(SESSION_KEY, None)
        return None
    state = session.get(SESSION_KEY)
    if not isinstance(state, dict):
        return None
    if not all(isinstance(state.get(key), str) for key in ("wallet", "balance_raw", "expires_at")):
        session.pop(SESSION_KEY, None)
        return None
    if state.get("mint") != config["RADAR_MINT"] or state.get("minimum_raw") != str(required_raw(config)):
        session.pop(SESSION_KEY, None)
        return None
    expires = _parse_utc(state["expires_at"])
    if expires is None or expires <= datetime.now(timezone.utc):
        session.pop(SESSION_KEY, None)
        return None
    try:
        parse_mint(state["wallet"])
    except ValueError:
        session.pop(SESSION_KEY, None)
        return None
    return state


def refresh_access(state):
    """Recheck the balance every ten minutes before serving protected actions."""
    if not isinstance(state, dict):
        return None, None
    checked = _parse_utc(state.get("checked_at"))
    if checked is not None and datetime.now(timezone.utc) - checked < timedelta(minutes=RECHECK_MINUTES):
        return state, None
    config = current_app.config
    try:
        raw, amount, _result = read_balance(state["wallet"], config)
    except AccessError as error:
        if error.status != 503:
            session.pop(SESSION_KEY, None)
        return None, error.args[0]
    if raw < required_raw(config):
        session.pop(SESSION_KEY, None)
        return None, "El saldo de $RADAR ya no alcanza el mínimo. El acceso se ha cerrado."
    now = utc_now()
    state = {**state, "balance_raw": str(raw), "balance": amount, "checked_at": now}
    session[SESSION_KEY] = state
    return state, None


def clear_access():
    session.pop(SESSION_KEY, None)
    session.pop(CHALLENGE_KEY, None)
