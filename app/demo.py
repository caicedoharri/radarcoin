from decimal import Decimal

from .model import decimal_text, metric


DEMO_MINT = "DEMO-FICTICIA"


def sample(observed_at):
    provider = "Simulación local"

    def metric_demo(value, unit):
        return metric(value, unit, provider, observed_at, "demo")

    metrics = {
        "mint": metric_demo(DEMO_MINT, "dirección"),
        "name": metric_demo("Patito Cósmico", "texto"),
        "symbol": metric_demo("PATITO", "texto"),
        "token_program": metric_demo("SPL Token", "programa"),
        "supply_raw": metric_demo("1000000000000", "unidades base"),
        "supply": metric_demo("1000000", "tokens"),
        "decimals": metric_demo(6, "decimales"),
        "mint_authority": metric_demo("AUTORIDAD-DEMO", "dirección"),
        "freeze_authority": metric_demo(None, "dirección"),
        "top10_pct": metric_demo("38.5", "%"),
        "largest_pct": metric_demo("14.2", "%"),
        "price_usd": metric_demo("0.0125", "USD"),
        "price_change_24h_pct": metric_demo("-3.4", "%"),
        "liquidity_usd": metric_demo("42500", "USD"),
        "volume_24h_usd": metric_demo("18700", "USD"),
        "fdv_usd": metric_demo("12500", "USD"),
        "market_cap_usd": metric_demo(None, "USD"),
        "pool_id": metric_demo("DEMO-POOL", "dirección"),
    }
    accounts = [{
        "address": f"CUENTA-DEMO-{index:02d}",
        "amount_raw": str(balance * 10**6),
        "amount": str(balance),
        "percentage": decimal_text(Decimal(balance) / 10_000),
        "provider": provider,
        "observed_at": observed_at,
        "status": "demo",
    } for index, balance in enumerate(
        [142000, 65000, 45000, 36000, 25000, 20000, 18000, 15000, 11000, 8000], 1
    )]
    pool = {"id": "DEMO-POOL", "dex": "Simulación local", "url": None}
    return metrics, accounts, pool
