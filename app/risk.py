from decimal import Decimal

from .model import decimal_text


VERSION = "1.0.0"
ALERTS = "Alertas detectadas"
CAUTION = "Precaución"
CLEAR = "Sin señales en datos consultados"
INSUFFICIENT = "Información insuficiente"
DECISION_RULES = ("mint_authority", "freeze_authority", "supply_raw", "top10_pct", "largest_pct")
MEASURED = {"verificado", "parcial", "demo"}


def evaluate(metrics, accounts, config, *, market_enabled):
    signals = []
    incomplete = []

    def add(rule_id, level, message, key, comparison, threshold):
        measured = metrics[key]
        signals.append({
            "id": rule_id,
            "version": VERSION,
            "level": level,
            "message": message,
            "observed": measured["value"],
            "threshold": threshold,
            "evidence": {
                "metric": key,
                "comparison": comparison,
                **{field: measured[field] for field in ("unit", "provider", "observed_at", "status")},
            },
        })

    for key in DECISION_RULES:
        measured = metrics.get(key, {})
        if measured.get("status") not in MEASURED or (
            key not in {"mint_authority", "freeze_authority"} and measured.get("value") is None
        ):
            incomplete.append(key)

    for key, description in (
        ("mint_authority", "La autoridad de emisión está activa y puede incrementar el suministro."),
        ("freeze_authority", "La autoridad de congelación está activa y puede congelar cuentas del token."),
    ):
        if key not in incomplete and metrics[key]["value"] is not None:
            add(key, "alta", description, key, "activo", "autoridad activa")

    for key, name, threshold_key, count, description in (
        ("top10_pct", "top10_concentration", "TOP10_THRESHOLD", 10,
         "Las diez cuentas mayores superan el umbral de concentración bruta."),
        ("largest_pct", "largest_concentration", "LARGEST_THRESHOLD", 1,
         "La cuenta más grande supera el umbral de concentración bruta."),
    ):
        if key in incomplete:
            continue
        threshold = config[threshold_key]
        limit_numerator, limit_denominator = threshold.as_integer_ratio()
        supply = int(metrics.get("supply_raw", {}).get("value") or 0)
        total = sum(int(row["amount_raw"]) for row in accounts[:count])
        if supply > 0 and total * 100 * limit_denominator > supply * limit_numerator:
            add(name, "alta", description, key, ">", decimal_text(threshold))
            signals[-1]["evidence"].update(total_base=str(total), supply_base=str(supply))

    token_program = metrics.get("token_program", {}).get("value")
    extensions = metrics.get("uninterpreted_extensions", {})
    if token_program == "Token-2022" and (
        extensions.get("status") not in MEASURED or extensions.get("value") != []
    ):
        incomplete.append("uninterpreted_extensions")

    if market_enabled:
        liquidity = metrics.get("liquidity_usd", {})
        if liquidity.get("status") not in MEASURED or liquidity.get("value") is None:
            incomplete.append("liquidity_usd")
        elif Decimal(liquidity["value"]) < config["LIQUIDITY_THRESHOLD"]:
            add("low_liquidity", "precaución", "La liquidez observada en el pool seleccionado está por debajo del umbral.",
                "liquidity_usd", "<", decimal_text(config["LIQUIDITY_THRESHOLD"]))

    if incomplete:
        signals.append({
            "id": "insufficient_data",
            "version": VERSION,
            "level": "cobertura",
            "message": "Faltan observaciones actuales o cobertura de extensiones para evaluar todas las reglas.",
            "observed": ", ".join(incomplete),
            "threshold": None,
            "evidence": {key: metrics.get(key) for key in incomplete},
        })

    if any(signal["level"] == "alta" for signal in signals):
        status = ALERTS
    elif any(signal["level"] == "precaución" for signal in signals):
        status = CAUTION
    else:
        status = INSUFFICIENT if incomplete else CLEAR
    return status, signals
