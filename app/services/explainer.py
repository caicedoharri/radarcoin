"""Resumen en español con selección editorial opcional de Ollama."""

import json
import re

from app.services.http import HttpError


DETERMINISTIC_SOURCE = "Reglas deterministas"
OLLAMA_SOURCE = "Ollama local"
_LEADS = {
    "Alertas detectadas": "Las reglas identificaron alertas en los datos consultados.",
    "Precaución": "Las reglas identificaron una señal de precaución.",
    "Sin señales en datos consultados": "Los indicadores evaluados quedaron dentro de los umbrales configurados.",
    "Información insuficiente": "La cobertura disponible deja parte del análisis sin evaluar.",
}
_SIGNALS = {
    "mint_authority",
    "freeze_authority",
    "top10_concentration",
    "largest_concentration",
    "low_liquidity",
    "insufficient_data",
}
_STYLES = ("directo", "contextual")
_NUMERIC_METRICS = ("top10_pct", "largest_pct", "liquidity_usd")
_METRIC_STATES = {"verificado", "parcial", "obsoleto", "no disponible"}
_PLAIN_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?", re.ASCII)
_LOCAL_MODEL = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}(?::[A-Za-z0-9][A-Za-z0-9._-]{0,119})?",
    re.ASCII,
)


def _summary_parts(rule_ids, status):
    parts = {}
    if "mint_authority" in rule_ids and "freeze_authority" in rule_ids:
        parts["permisos"] = (
            "Siguen activos los permisos de emisión y congelación.",
            "Las autoridades registradas conservan las facultades de emitir unidades y congelar cuentas de token.",
        )
    elif "mint_authority" in rule_ids:
        parts["permisos"] = (
            "El permiso de emisión sigue activo.",
            "La autoridad de emisión conserva la facultad de crear unidades nuevas.",
        )
    elif "freeze_authority" in rule_ids:
        parts["permisos"] = (
            "El permiso de congelación sigue activo.",
            "La autoridad de congelación conserva la facultad de congelar cuentas de token.",
        )

    if rule_ids & {"top10_concentration", "largest_concentration"}:
        parts["concentracion"] = (
            "La concentración bruta en cuentas supera al menos un umbral.",
            "Los saldos de las cuentas mayores superan al menos un umbral de concentración bruta sobre el suministro total.",
        )
    if "low_liquidity" in rule_ids:
        parts["liquidez"] = (
            "La liquidez declarada del pool queda por debajo del umbral.",
            "La liquidez informada para el pool seleccionado queda por debajo del mínimo configurado.",
        )
    if "insufficient_data" in rule_ids and status != "Información insuficiente":
        parts["cobertura"] = (
            "Parte de los indicadores quedó sin evaluar.",
            "Los campos sin cobertura limitan la interpretación de las señales.",
        )
    if not parts:
        parts["alcance"] = (
            "Consulta los estados de cada métrica para conocer el alcance de esta evaluación.",
            "La evaluación se limita a las fuentes y los campos identificados en el informe.",
        )
    return parts


def _numeric_inputs(metrics):
    inputs = {}
    for key in _NUMERIC_METRICS:
        entry = metrics.get(key, {})
        state = entry.get("status")
        if state not in _METRIC_STATES:
            continue
        value = entry.get("value")
        if type(value) is int:
            value = str(value)
        if not isinstance(value, str) or len(value) > 64 or not _PLAIN_NUMBER.fullmatch(value):
            value = None
        inputs[key] = {"valor": value, "estado": state}
    return inputs


def _schema(topics):
    return {
        "type": "object",
        "properties": {
            "orden": {
                "type": "array",
                "items": {"type": "string", "enum": topics},
                "uniqueItems": True,
                "minItems": len(topics),
                "maxItems": len(topics),
            },
            "estilo": {"type": "string", "enum": list(_STYLES)},
        },
        "required": ["orden", "estilo"],
        "additionalProperties": False,
    }


def _read_selection(result, topics):
    if not isinstance(result, dict) or result.get("done") is not True:
        return None
    if result.get("remote_model") or result.get("remote_host"):
        return None
    raw = result.get("response")
    if not isinstance(raw, str) or len(raw) > 1024:
        return None
    try:
        selection = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(selection, dict) or selection.keys() != {"orden", "estilo"}:
        return None
    order = selection["orden"]
    style = selection["estilo"]
    if (
        not isinstance(order, list)
        or not all(isinstance(topic, str) for topic in order)
        or len(order) != len(topics)
        or set(order) != set(topics)
        or style not in _STYLES
    ):
        return None
    return order, _STYLES.index(style)


class Explainer:
    def __init__(self, http, url, model, enabled=False):
        self.http = http
        self.url = url.rstrip("/")
        self.model = model
        self.enabled = enabled

    def explain(self, metrics, signals, status, mode):
        rule_ids = {signal["id"] for signal in signals if signal.get("id") in _SIGNALS}
        parts = _summary_parts(rule_ids, status)
        topics = list(parts)
        lead = _LEADS.get(status, _LEADS["Información insuficiente"])
        if mode == "demo":
            lead = "Los datos de este informe son simulados. " + lead
        fallback = (" ".join([lead, *(parts[topic][0] for topic in topics)]), DETERMINISTIC_SOURCE)
        if not self.enabled or mode != "real":
            return fallback
        if not _LOCAL_MODEL.fullmatch(self.model) or re.search(r"(?:[:-]|^)cloud(?:$|[:-])", self.model, re.I):
            return fallback

        schema = _schema(topics)
        app_data = {"estado": status, "reglas": sorted(rule_ids), "metricas": _numeric_inputs(metrics)}
        prompt = (
            "Ordena los temas para un resumen breve en español. Coloca al principio el hallazgo "
            "más importante y elige un estilo. Usa cada tema una sola vez y responde con el JSON "
            "del esquema. Datos evaluados: "
            + json.dumps(app_data, ensure_ascii=False)
            + "\nEsquema: "
            + json.dumps(schema, ensure_ascii=False)
        )
        try:
            # Verifica el modelo instalado antes de enviar métricas. Un alias puede ser remoto.
            model_info = self.http.request_json("POST", self.url + "/api/show", payload={"model": self.model})
            if (
                not isinstance(model_info, dict)
                or not isinstance(model_info.get("details"), dict)
                or model_info.get("remote_host")
                or model_info.get("remote_model")
            ):
                return fallback
            result = self.http.request_json(
                "POST",
                self.url + "/api/generate",
                payload={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": schema,
                    "options": {"temperature": 0, "num_predict": 160},
                },
            )
        except HttpError:
            return fallback

        selection = _read_selection(result, topics)
        if selection is None:
            return fallback
        order, style = selection
        return " ".join([lead, *(parts[topic][style] for topic in order)]), OLLAMA_SOURCE
