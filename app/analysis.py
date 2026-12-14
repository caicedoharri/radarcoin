import json
from decimal import Decimal
from threading import BoundedSemaphore

from .demo import DEMO_MINT, sample
from .model import decimal_text, utc_now
from .risk import VERSION, evaluate
from .services.cache import ObservationCache
from .services.explainer import Explainer
from .services.http import JsonHttp
from .services.market import Market
from .services.solana import Solana, SolanaError


TRANSIENT = {"rate_limited", "timeout", "network", "upstream", "limit", "busy", "rpc_error"}
MAX_AUDIT_BYTES = 24 * 1024


class Analyzer:
    def __init__(self, config):
        self.config = config
        self.solana = Solana(config["SOLANA_RPC_URL"], JsonHttp(24))
        self.market = Market(JsonHttp(10), enabled=config["MARKET_ENABLED"])
        self.explainer = Explainer(
            JsonHttp(8, timeout=(1, config["OLLAMA_TIMEOUT_SECONDS"]), max_bytes=64 * 1024, retries=0),
            config["OLLAMA_URL"], config["OLLAMA_MODEL"], enabled=config["OLLAMA_ENABLED"],
        )
        self.cache = ObservationCache(config["CACHE_TTL_SECONDS"], config["CACHE_STALE_SECONDS"])
        self.market_cache = ObservationCache(config["CACHE_TTL_SECONDS"], config["CACHE_STALE_SECONDS"])
        self.concurrent = BoundedSemaphore(3)

    def _solana(self, mint):
        cached, freshness = self.cache.get(mint)
        if freshness == "fresh":
            return cached
        try:
            observation = self.solana.fetch(mint)
        except SolanaError as error:
            if error.code in {"not_found", "not_mint"}:
                self.cache.discard(mint)
            if freshness != "stale" or error.code not in TRANSIENT:
                raise
            metrics, accounts, audit, notes = cached
            _mark_obsolete((*metrics.values(), *accounts))
            audit["cache_fallback"] = error.code
            notes.append("Solana RPC no respondió correctamente. Se muestran observaciones anteriores con su hora original.")
            return cached
        metrics, _, _, _ = observation
        if all(metrics.get(key, {}).get("value") is not None
               for key in ("supply_raw", "top10_pct", "largest_pct")):
            self.cache.put(mint, observation)
        return observation

    def _market(self, mint):
        cached, freshness = self.market_cache.get(mint)
        if freshness == "fresh":
            return cached
        observation = self.market.fetch(mint)
        _, pool, audit, notes = observation
        reason = audit.get("reason")
        if pool is not None or reason == "no_eligible_pools":
            self.market_cache.put(mint, observation)
        elif freshness == "stale" and reason in {"timeout", "rate_limited", "request_failed"}:
            metrics, former_pool, former_audit, former_notes = cached
            if former_pool is not None:
                _mark_obsolete(metrics.values())
                former_audit["cache_fallback"] = reason
                return metrics, former_pool, former_audit, former_notes + notes + [
                    "Se muestran valores anteriores del pool con su hora original.",
                ]
        return observation

    def _render_data(self, mint, mode, created_at, metrics, accounts, pool, audit, notes):
        market_scope = mode == "demo" or self.config["MARKET_ENABLED"]
        status, signals = evaluate(metrics, accounts, self.config, market_enabled=market_scope)
        explanation, source = self.explainer.explain(metrics, signals, status, mode)
        audit["rule_config"] = {
            field: decimal_text(self.config[field])
            for field in ("TOP10_THRESHOLD", "LARGEST_THRESHOLD", "LIQUIDITY_THRESHOLD")
        }
        audit["rule_config"]["market_enabled_for_rules"] = market_scope
        audit = json.loads(json.dumps(audit, ensure_ascii=False, default=_audit_scalar))
        if len(json.dumps(audit, ensure_ascii=False).encode("utf-8")) > MAX_AUDIT_BYTES:
            audit = {"limit_exceeded": True, "rule_config": audit["rule_config"]}
        return {
            "mint": mint,
            "mode": mode,
            "created_at": created_at,
            "status": status,
            "metrics": metrics,
            "largest_accounts": accounts,
            "pool": pool,
            "signals": signals,
            "notes": notes,
            "explanation": explanation,
            "explanation_source": source,
            "audit": audit,
            "rule_version": VERSION,
        }

    def real(self, mint):
        if not self.concurrent.acquire(blocking=False):
            raise SolanaError("busy", "Hay análisis en curso. Inténtalo de nuevo en unos segundos.")
        try:
            metrics, accounts, solana_audit, notes = self._solana(mint)
            market_metrics, pool, market_audit, market_notes = self._market(mint)
            notes.extend(market_notes)
            if self.config["MARKET_UNAUTHORIZED"]:
                notes.append("El adaptador de mercado está desactivado hasta confirmar el permiso para esta prueba.")
            return self._render_data(
                mint, "real", utc_now(), {**metrics, **market_metrics}, accounts, pool,
                {"solana": solana_audit, "market": market_audit}, notes,
            )
        finally:
            self.concurrent.release()

    def wallets(self, addresses):
        if not self.concurrent.acquire(blocking=False):
            raise SolanaError("busy", "Hay análisis en curso. Inténtalo de nuevo en unos segundos.")
        try:
            return self.solana.fetch_wallets(addresses)
        finally:
            self.concurrent.release()

    def discover(self, mint, holder_limit=12):
        if not self.concurrent.acquire(blocking=False):
            raise SolanaError("busy", "Hay análisis en curso. Inténtalo de nuevo en unos segundos.")
        try:
            return self.solana.discover_groups(mint, holder_limit)
        finally:
            self.concurrent.release()

    def demo(self):
        instant = utc_now()
        metrics, accounts, pool = sample(instant)
        return self._render_data(
            DEMO_MINT, "demo", instant, metrics, accounts, pool, {"fixture": "patito-cosmico-v1"},
            ["Todos los valores de este informe son ficticios."],
        )


def _audit_scalar(value):
    if isinstance(value, Decimal):
        return decimal_text(value)
    raise TypeError(f"Valor de auditoría no admitido: {type(value).__name__}")


def _mark_obsolete(records):
    for record in records:
        if record["status"] in {"verificado", "parcial"}:
            record["status"] = "obsoleto"
