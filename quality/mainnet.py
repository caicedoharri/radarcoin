"""Revisa una muestra congelada usando el formulario real y un RPC independiente."""

import argparse
import csv
import json
from base64 import b64decode, b64encode
from collections import Counter
from pathlib import Path
from statistics import median, quantiles
from time import monotonic, sleep
from urllib.parse import urlsplit

from app import create_app
from app.config import validate_rpc
from app.model import parse_mint, utc_now
from app.services.http import HttpError, JsonHttp
from app.services.metaplex import SLICE_LENGTH, metadata_address, read_metadata
from app.services.solana import SPL_TOKEN_PROGRAM, TOKEN_2022_PROGRAM


FIELDS = ("token_program_id", "decimals", "supply_raw", "mint_authority", "freeze_authority")
ABSENT = object()


class PacedHttp:
    def __init__(self, interval):
        self.interval = interval
        self.last = 0.0
        self.http = JsonHttp(24, retries=0)

    def request_json(self, method, url, *, payload=None, params=None):
        sleep(max(0, self.last + self.interval - monotonic()))
        self.last = monotonic()
        return self.http.request_json(method, url, payload=payload, params=params)


def load_sample(path):
    sample = json.loads(path.read_text(encoding="utf-8"))["mints"]
    addresses = {parse_mint(row["mint"]) for row in sample}
    if len(sample) != 100 or len(addresses) != 100:
        raise ValueError("La muestra debe contener 100 mints distintas.")
    if sum(row["cross_check"] is True for row in sample) != 20:
        raise ValueError("La muestra debe preseleccionar 20 contrastes.")
    return sample


def parsed_info(account, expected_type):
    parsed = (account or {}).get("data")
    if isinstance(parsed, dict):
        parsed = parsed.get("parsed")
        if isinstance(parsed, dict) and parsed.get("type") == expected_type:
            info = parsed.get("info")
            if isinstance(info, dict):
                return info
    raise ValueError("invalid_account")


def independent_fields(url, http, mint, program, balances):
    keys = [mint]
    include_metadata = program == SPL_TOKEN_PROGRAM
    if include_metadata:
        keys.append(metadata_address(mint))
    keys.extend(row["address"] for row in balances)
    response = http.request_json("POST", url, payload={
        "jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
        "params": [keys, {"encoding": "jsonParsed", "commitment": "finalized"}],
    })
    if not isinstance(response, dict) or response.get("error") or response.get("id") != 1:
        raise ValueError("invalid_rpc_response")
    result = response.get("result")
    if not isinstance(result, dict):
        raise ValueError("invalid_rpc_result")
    accounts, context = result.get("value"), result.get("context")
    slot = (context or {}).get("slot")
    if type(slot) is not int or not isinstance(accounts, list) or len(accounts) != len(keys):
        raise ValueError("invalid_rpc_context")

    info = parsed_info(accounts[0], "mint")
    observed = {
        "token_program_id": accounts[0].get("owner", ABSENT),
        "decimals": info.get("decimals", ABSENT),
        "supply_raw": info.get("supply", ABSENT),
        "mint_authority": info.get("mintAuthority", ABSENT),
        "freeze_authority": info.get("freezeAuthority", ABSENT),
    }
    if include_metadata and accounts[1] is not None:
        try:
            metadata = accounts[1]
            data = metadata.get("data")
            if isinstance(data, list) and len(data) == 2 and data[1] == "base64":
                raw = b64decode(data[0], validate=True)
                prefix = b64encode(raw[:SLICE_LENGTH]).decode("ascii")
                observed.update(read_metadata({**metadata, "data": [prefix, "base64"]}, mint))
        except ValueError:
            pass
    if program == TOKEN_2022_PROGRAM:
        extensions = info.get("extensions", [])
        if isinstance(extensions, list):
            entries = {
                entry["extension"]: entry.get("state") for entry in extensions
                if isinstance(entry, dict) and isinstance(entry.get("extension"), str)
            }
            observed["token_extensions"] = sorted(entries)
            pointer, metadata = entries.get("metadataPointer"), entries.get("tokenMetadata")
            if (isinstance(pointer, dict) and pointer.get("metadataAddress") == mint
                    and isinstance(metadata, dict) and metadata.get("mint") == mint):
                observed.update({field: metadata[field] for field in ("name", "symbol")
                                 if isinstance(metadata.get(field), str)})
    amounts = []
    for account in accounts[1 + include_metadata:]:
        info = parsed_info(account, "account")
        token_amount = info.get("tokenAmount")
        raw = (token_amount or {}).get("amount")
        if info.get("mint") != mint or not isinstance(raw, str) or not raw.isascii() or not raw.isdigit():
            raise ValueError("invalid_token_balance")
        amounts.append(raw)
    return observed, amounts, slot


def compare(candidate, report, url, http):
    mint = candidate["mint"]
    metrics = report["metrics"]
    audit = report["audit"]["solana"]
    base_slot = audit.get("getAccountInfo", {}).get("slot")
    supply_slot = audit.get("concentration", {}).get("supply_slot")
    if supply_slot is None:
        supply_slot = audit.get("getTokenSupply", {}).get("slot", base_slot)
    program = metrics["token_program_id"]["value"]
    balances = report["largest_accounts"][:10] if metrics["top10_pct"]["value"] is not None else []
    row = {
        "mint": mint, "grupo": candidate["group"], "utc": utc_now(), "slot_mint_principal": base_slot,
        "slot_suministro_principal": supply_slot, "slot_cuentas_principal": audit.get("getTokenLargestAccounts", {}).get("slot"),
        "slot_independiente": None, "campos_comparados": 0, "coincidencias": 0,
        "diferencias": "", "sin_dato": "", "concentracion": "sin observación primaria", "error": "",
    }
    try:
        secondary, amounts, slot = independent_fields(url, http, mint, program, balances)
    except (HttpError, ValueError, AttributeError, TypeError) as error:
        row["error"] = error.code if isinstance(error, HttpError) else str(error)[:100]
        return row
    row["slot_independiente"] = slot
    differences, missing = {}, []
    for field in (*FIELDS, "name", "symbol", "token_extensions"):
        primary = metrics.get(field, {})
        value = secondary.get(field, ABSENT)
        comparison_required = field in FIELDS or (value is not ABSENT and primary.get("value") is not None)
        if not comparison_required:
            continue
        if value is ABSENT or primary.get("status") not in {"verificado", "parcial"}:
            missing.append(field)
            continue
        row["campos_comparados"] += 1
        if primary["value"] == value:
            row["coincidencias"] += 1
        else:
            differences[field] = [primary["value"], value]
    row["diferencias"] = json.dumps(differences, ensure_ascii=False)
    row["sin_dato"] = ", ".join(missing)
    if balances:
        matching = all(row_a["amount_raw"] == amount for row_a, amount in zip(balances, amounts, strict=True))
        same_supply = secondary.get("supply_raw") == metrics["supply_raw"]["value"]
        row["concentracion"] = (
            "saldos y suministro coinciden, orden provisto por RPC principal"
            if matching and same_supply else "difieren saldos o suministro entre observaciones"
        )
    return row


def baseline(candidate, response, report, elapsed, host):
    metrics = (report or {}).get("metrics", {})
    audit = (report or {}).get("audit", {}).get("solana", {})
    return {
        "mint": candidate["mint"], "grupo": candidate["group"], "contraste_preseleccionado": candidate["cross_check"],
        "proveedor": host, "utc": (report or {}).get("created_at", utc_now()), "http": response.status_code,
        "id_informe": (report or {}).get("id"), "evaluacion": (report or {}).get("status"),
        "duracion_ms": round(elapsed * 1000), "programa": metrics.get("token_program", {}).get("value"),
        "programa_esperado_id": candidate.get("program_id"),
        "programa_observado_id": metrics.get("token_program_id", {}).get("value"),
        "decimales": metrics.get("decimals", {}).get("value"), "suministro_base": metrics.get("supply_raw", {}).get("value"),
        "estado_suministro": metrics.get("supply_raw", {}).get("status"),
        "nombre_verificado": metrics.get("name", {}).get("status") == "verificado",
        "autoridades_disponibles": all(metrics.get(name, {}).get("status") == "verificado"
                                       for name in ("mint_authority", "freeze_authority")),
        "slot_mint": audit.get("getAccountInfo", {}).get("slot"),
        "slot_cuentas": audit.get("getTokenLargestAccounts", {}).get("slot"),
        "error_suministro": audit.get("getTokenSupply", {}).get("error"),
        "error_cuentas": audit.get("getTokenLargestAccounts", {}).get("error"),
        "cuentas": metrics.get("largest_accounts", {}).get("value"),
        "concentracion_disponible": metrics.get("top10_pct", {}).get("value") is not None,
    }


def write_row(stream, row):
    first = stream.tell() == 0
    writer = csv.DictWriter(stream, fieldnames=list(row))
    if first:
        writer.writeheader()
    writer.writerow(row)
    stream.flush()


def run(args):
    sample = load_sample(args.muestra)
    primary_url, secondary_url = map(validate_rpc, (args.rpc, args.contraste))
    primary_host, secondary_host = (urlsplit(value).hostname for value in (primary_url, secondary_url))
    if primary_host == secondary_host:
        raise ValueError("El contraste requiere un operador distinto.")
    args.salida.mkdir(parents=True, exist_ok=True)
    database = Path("instance") / f"qa-mainnet-{utc_now().replace(':', '').replace('-', '')}.sqlite3"
    app = create_app({
        "TESTING": True, "DATABASE": str(database), "SOLANA_RPC_URL": primary_url,
        "MARKET_ENABLED": False, "MARKET_UNAUTHORIZED": False, "OLLAMA_ENABLED": False,
    })
    app.extensions["analyzer"].solana.http = PacedHttp(args.intervalo)
    independent_http = PacedHttp(args.intervalo)
    client = app.test_client()
    assert client.get("/").status_code == 200
    with client.session_transaction() as session:
        csrf = session["_csrf"]

    observations, contrasts = [], []
    with (args.salida / "resultados.csv").open("x", newline="", encoding="utf-8-sig") as data, (
        args.salida / "contrastes.csv"
    ).open("x", newline="", encoding="utf-8-sig") as cross:
        for candidate in sample:
            started = monotonic()
            response = client.post("/analizar", data={"mint": candidate["mint"], "csrf_token": csrf})
            report = None
            if response.status_code == 303:
                report_url = response.headers["Location"]
                exported = client.get(report_url + "/exportar/json")
                report = exported.get_json()
                assert exported.status_code == 200 and report["mode"] == "real" and report["mint"] == candidate["mint"]
            row = baseline(candidate, response, report, monotonic() - started, primary_host)
            write_row(data, row)
            observations.append(row)
            if candidate["cross_check"]:
                if report:
                    checked = compare(candidate, report, secondary_url, independent_http)
                else:
                    checked = {
                        "mint": candidate["mint"], "grupo": candidate["group"], "utc": utc_now(),
                        "slot_mint_principal": None, "slot_suministro_principal": None, "slot_cuentas_principal": None,
                        "slot_independiente": None, "campos_comparados": 0, "coincidencias": 0,
                        "diferencias": "", "sin_dato": "", "concentracion": "sin observación primaria",
                        "error": f"rpc_principal_http_{response.status_code}",
                    }
                write_row(cross, checked)
                contrasts.append(checked)
            if len(observations) % 10 == 0:
                print(f"{len(observations)}/100 mints consultadas y {len(contrasts)}/20 contrastes intentados", flush=True)

    latencies = [row["duracion_ms"] for row in observations]
    summary = {
        "utc": utc_now(), "rpc_principal": primary_host, "rpc_independiente": secondary_host,
        "mints_consultadas": len(observations), "informes_guardados": sum(row["http"] == 303 for row in observations),
        "estado_http": dict(Counter(row["http"] for row in observations)),
        "programas": dict(Counter(row["programa"] or "sin dato" for row in observations)),
        "programas_coinciden_con_muestra": sum(
            row["programa_observado_id"] is not None and row["programa_observado_id"] == row["programa_esperado_id"]
            for row in observations
        ),
        "suministros_disponibles": sum(row["suministro_base"] is not None for row in observations),
        "nombres_verificados": sum(row["nombre_verificado"] for row in observations),
        "autoridades_disponibles": sum(row["autoridades_disponibles"] for row in observations),
        "concentraciones_disponibles": sum(row["concentracion_disponible"] for row in observations),
        "errores_cuentas": dict(Counter(row["error_cuentas"] for row in observations if row["error_cuentas"])),
        "contrastes_intentados": len(contrasts), "contrastes_con_datos": sum(row["campos_comparados"] > 0 for row in contrasts),
        "campos_comparados": sum(row["campos_comparados"] for row in contrasts),
        "campos_coincidentes": sum(row["coincidencias"] for row in contrasts),
        "contrastes_con_diferencias": sum(row["diferencias"] not in {"", "{}"} for row in contrasts),
        "errores_contraste": dict(Counter(row["error"] for row in contrasts if row["error"])),
        "latencia_p50_ms": round(median(latencies)), "latencia_p95_ms": round(quantiles(latencies, n=100, method="inclusive")[94]),
        "sqlite_local": database.name,
    }
    (args.salida / "resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--muestra", required=True, type=Path)
    parser.add_argument("--rpc", required=True)
    parser.add_argument("--contraste", required=True)
    parser.add_argument("--salida", required=True, type=Path)
    parser.add_argument("--intervalo", type=float, default=0.55)
    options = parser.parse_args()
    if not 0.45 <= options.intervalo <= 30:
        parser.error("Usa un intervalo de 0.45 a 30 segundos según la cuota de ambos proveedores.")
    run(options)
