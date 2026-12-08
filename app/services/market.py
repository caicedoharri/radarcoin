"""Consulta opcional de un único pool de DEX Screener."""

import re
from decimal import Decimal, InvalidOperation

from app.model import decimal_text, metric, parse_mint, utc_now
from app.services.http import HttpError


MARKET_PROVIDER = "DEX Screener"
MARKET_URL = "https://api.dexscreener.com/token-pairs/v1/solana/"
PAIR_PAGE = "https://dexscreener.com/solana/"
MARKET_UNITS = {
    "price_usd": "USD/token",
    "liquidity_usd": "USD",
    "volume_24h_usd": "USD",
    "price_change_24h_pct": "%",
    "fdv_usd": "USD",
    "market_cap_usd": "USD",
    "pool_id": "dirección",
}
_DEX_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}", re.IGNORECASE | re.ASCII)
_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", re.ASCII)


def _object(value):
    return value if isinstance(value, dict) else {}


def _amount(value, *, signed=False):
    if not isinstance(value, (str, int, float, Decimal)) or isinstance(value, bool):
        return None
    raw = str(value)
    if len(raw) > 80 or not _NUMBER.fullmatch(raw):
        return None
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        return None
    if not -60 <= amount.adjusted() <= 60 or (amount < 0 and not signed):
        return None
    return Decimal(0) if amount.is_zero() else amount


def _candidate(pair, mint):
    pair = _object(pair)
    if pair.get("chainId") != "solana" or _object(pair.get("baseToken")).get("address") != mint:
        return None
    address = pair.get("pairAddress")
    if not isinstance(address, str):
        return None
    try:
        pool_id = parse_mint(address)
    except ValueError:
        return None
    dex = pair.get("dexId")
    return {
        "pool_id": pool_id,
        "dex": dex if isinstance(dex, str) and _DEX_ID.fullmatch(dex) else None,
        "price_usd": _amount(pair.get("priceUsd")),
        "liquidity_usd": _amount(_object(pair.get("liquidity")).get("usd")),
        "volume_24h_usd": _amount(_object(pair.get("volume")).get("h24")),
        "price_change_24h_pct": _amount(_object(pair.get("priceChange")).get("h24"), signed=True),
        "fdv_usd": _amount(pair.get("fdv")),
        "market_cap_usd": _amount(pair.get("marketCap")),
    }


def _priority(candidate):
    liquidity = candidate["liquidity_usd"]
    # Orden total reproducible incluso ante registros duplicados y conflictivos.
    observed = tuple(
        "" if candidate[key] is None else decimal_text(candidate[key])
        for key in MARKET_UNITS
        if key != "pool_id"
    )
    return (
        liquidity is None,
        liquidity.copy_negate() if liquidity is not None else Decimal(0),
        candidate["pool_id"],
        sum(value == "" for value in observed),
        candidate["dex"] or "",
        observed,
    )


class Market:
    def __init__(self, http, enabled=False):
        self.http = http
        self.enabled = enabled

    def fetch(self, mint):
        if not self.enabled:
            return self._unavailable("disabled", "La consulta de mercado está desactivada.")

        mint = parse_mint(mint)
        try:
            response = self.http.request_json("GET", MARKET_URL + mint)
        except HttpError as error:
            messages = {
                "rate_limited": "DEX Screener limitó temporalmente las consultas.",
                "timeout": "DEX Screener tardó demasiado en responder.",
                "invalid_json": "DEX Screener devolvió una respuesta de mercado ilegible.",
                "too_large": "La respuesta de DEX Screener excedió el límite de tamaño.",
            }
            reason = error.code if error.code in messages else "request_failed"
            return self._unavailable(reason, messages.get(error.code, "DEX Screener no está disponible."))

        if not isinstance(response, list):
            return self._unavailable("invalid_shape", "DEX Screener devolvió datos de mercado en un formato inesperado.")

        eligible = {}
        eligible_rows = 0
        for pair in response:
            candidate = _candidate(pair, mint)
            if candidate is None:
                continue
            eligible_rows += 1
            pool_id = candidate["pool_id"]
            priority = _priority(candidate)
            if pool_id not in eligible or priority < eligible[pool_id][0]:
                eligible[pool_id] = (priority, candidate)
        if not eligible:
            return self._unavailable(
                "no_eligible_pools",
                "DEX Screener no devolvió pools elegibles de Solana con esta mint como activo base.",
            )

        ranked = sorted(eligible.values(), key=lambda row: row[0])
        selected = ranked[0][1]
        pool_id = selected["pool_id"]
        has_liquidity = selected["liquidity_usd"] is not None
        strategy = "Mayor liquidez USD informada, con desempate por ID de pool."
        if not has_liquidity:
            strategy = "Primer ID de pool por orden lexicográfico ante ausencia de liquidez USD."
        pool = {"id": pool_id, "dex": selected["dex"], "url": PAIR_PAGE + pool_id, "selection": strategy}
        notes = [
            "El precio, la liquidez, el volumen y la variación se refieren al pool seleccionado.",
            "La hora UTC corresponde a la consulta. DEX Screener no publica en esta respuesta la hora de cada cotización.",
        ]
        if not has_liquidity:
            notes.append("Los pools elegibles carecen de liquidez USD informada para compararlos.")
        if selected["market_cap_usd"] is not None:
            notes.append("La capitalización proviene de DEX Screener y su oferta circulante no se verificó de forma independiente.")
        observed_at = utc_now()
        metrics = {}
        for key, unit in MARKET_UNITS.items():
            value = selected[key]
            state = "verificado"
            if value is None:
                state = "no disponible"
            elif key == "market_cap_usd":
                state = "parcial"
            metrics[key] = metric(
                decimal_text(value) if isinstance(value, Decimal) else value,
                unit,
                MARKET_PROVIDER,
                observed_at,
                status=state,
            )
        audit = {
            "source": MARKET_PROVIDER,
            "endpoint": "GET /token-pairs/v1/solana/{mint}",
            "observed_at": observed_at,
            "received_pairs": len(response),
            "eligible_rows": eligible_rows,
            "eligible_pools": len(eligible),
            "selection": strategy,
            "selected_pool_id": pool_id,
            "dex": pool["dex"],
            "selected_values": {key: entry["value"] for key, entry in metrics.items()},
            "runner_up_pools": [
                {
                    "id": candidate["pool_id"],
                    "liquidity_usd": (
                        decimal_text(candidate["liquidity_usd"]) if candidate["liquidity_usd"] is not None else None
                    ),
                }
                for _, candidate in ranked[1:10]
            ],
            "omitted_pool_count": max(0, len(ranked) - 10),
        }
        return metrics, pool, audit, notes

    @staticmethod
    def _unavailable(reason, message):
        observed_at = utc_now()
        metrics = {
            key: metric(None, unit, MARKET_PROVIDER, observed_at, status="no disponible")
            for key, unit in MARKET_UNITS.items()
        }
        return metrics, None, {"source": MARKET_PROVIDER, "observed_at": observed_at, "reason": reason}, [message]
