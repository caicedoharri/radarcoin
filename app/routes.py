import csv
import io
import re
import secrets

from flask import (
    Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, session, url_for,
)

from . import db
from .model import parse_mint
from .services.solana import MAX_WALLETS, SolanaError


main = Blueprint("main", __name__)
RPC_STATUS = {
    "invalid_mint": 422, "not_mint": 422, "not_found": 404, "invalid_response": 502,
    "invalid_json": 502, "too_large": 502, "http_error": 502, "redirect": 502,
}


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def check_form():
    token = request.form.get("csrf_token", "")
    expected = session.get("_csrf")
    if not expected or not token.isascii() or not secrets.compare_digest(token, expected):
        abort(403)


def private_values():
    return current_app.extensions["rpc_secrets"]


def redact(value):
    if isinstance(value, str):
        for secret in private_values():
            value = value.replace(secret, "[oculto]")
    elif isinstance(value, dict):
        value = {key: redact(item) for key, item in value.items()}
    elif isinstance(value, (list, tuple)):
        value = [redact(item) for item in value]
    return value


def index_page(error=None, mint_input="", status=200):
    return render_template(
        "index.html", error=error, mint_input=redact(mint_input)[:80],
        market_enabled=current_app.config["MARKET_ENABLED"], ollama_enabled=current_app.config["OLLAMA_ENABLED"],
    ), status


@main.get("/")
def index():
    return index_page()


@main.get("/api/safe-top")
def safe_top():
    result = current_app.extensions["safe_scanner"].scan()
    return jsonify(result), 200 if result["available"] else 503


@main.post("/analizar")
def analyze():
    check_form()
    mint = request.form.get("mint", "")
    try:
        address = parse_mint(mint)
    except ValueError as error:
        return index_page(str(error), mint, 422)
    if any(secret in address for secret in private_values()):
        return index_page("Introduce únicamente la dirección pública del token.", status=422)
    try:
        report = current_app.extensions["analyzer"].real(address)
    except SolanaError as error:
        return index_page(str(error), address, RPC_STATUS.get(error.code, 503))
    return redirect(url_for("main.report", report_id=db.store(redact(report))), code=303)


@main.post("/demo")
def demo():
    check_form()
    report = current_app.extensions["analyzer"].demo()
    return redirect(url_for("main.report", report_id=db.store(report)), code=303)


def wallets_page(addresses=(), results=(), error=None, status=200, discovery=None,
                 discovery_mint="", discovery_limit=5):
    return render_template(
        "wallets.html", addresses="\n".join(addresses), results=results,
        error=error, max_wallets=MAX_WALLETS, discovery=discovery, discovery_mint=discovery_mint,
        discovery_limit=discovery_limit,
    ), status


@main.route("/billeteras", methods=["GET", "POST"])
def wallets():
    if request.method == "GET":
        return wallets_page()

    check_form()
    entries = re.split(r"[\s,]+", request.form.get("addresses", "").strip())
    try:
        addresses = list(dict.fromkeys(parse_mint(entry) for entry in entries if entry))
    except ValueError:
        return wallets_page(error="Hay una dirección inválida. Usa direcciones públicas de Solana.", status=422)
    if not addresses or len(addresses) > MAX_WALLETS:
        return wallets_page(error=f"Introduce de 1 a {MAX_WALLETS} direcciones públicas distintas.", status=422)
    if any(secret in address for secret in private_values() for address in addresses):
        return wallets_page(error="Introduce únicamente direcciones públicas de Solana.", status=422)

    try:
        results = current_app.extensions["analyzer"].wallets(addresses)
    except SolanaError as error:
        return wallets_page(addresses, error=redact(str(error)), status=RPC_STATUS.get(error.code, 503))
    return wallets_page(addresses, results=redact(results))


@main.post("/descubrir")
def discover():
    check_form()
    # Plan Básico: vista previa con 5 dueños. Radar Pro (holder $RADAR o suscripción): 12.
    holder_limit = 12 if session.get("pro_wallet") else 5
    mint_input = request.form.get("mint", "")
    try:
        address = parse_mint(mint_input)
    except ValueError as error:
        return wallets_page(error=str(error), discovery_mint=mint_input, status=422,
                            discovery_limit=holder_limit)
    if any(secret in address for secret in private_values()):
        return wallets_page(error="Introduce únicamente la dirección pública del token.",
                            discovery_mint=address, status=422, discovery_limit=holder_limit)
    try:
        result = current_app.extensions["analyzer"].discover(address, holder_limit)
    except SolanaError as error:
        return wallets_page(error=redact(str(error)), discovery_mint=address,
                            status=RPC_STATUS.get(error.code, 503), discovery_limit=holder_limit)
    return wallets_page(discovery=redact(result), discovery_mint=address,
                        discovery_limit=holder_limit)


@main.get("/historial")
def history():
    page = request.args.get("pagina", 1, type=int)
    if not 1 <= page <= 100_000:
        abort(404)
    reports, has_next = db.history(page)
    return render_template("history.html", reports=reports, page=page, has_next=has_next)


def saved_report(report_id):
    report = db.load(report_id)
    if report is None:
        abort(404)
    return report


@main.get("/informe/<uuid:report_id>")
def report(report_id):
    return render_template("report.html", report=saved_report(report_id))


def csv_cell(value):
    if value is None:
        return ""
    value = " | ".join(str(part) for part in value) if isinstance(value, list) else str(value)
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


@main.get("/informe/<uuid:report_id>/exportar/<file_type>")
def export_report(report_id, file_type):
    if file_type not in {"json", "csv"}:
        abort(404)
    report = saved_report(report_id)
    filename = f"meme-radar-{report['mode']}-{report_id}.{file_type}"
    if file_type == "json":
        response = jsonify(report)
    else:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("modo", "mint", "informe_utc", "metrica", "valor", "unidad",
                         "proveedor", "observacion_utc", "estado"))
        for name, metric in report["metrics"].items():
            writer.writerow([
                csv_cell(value) for value in (
                    report["mode"], report["mint"], report["created_at"], name, metric["value"],
                    metric["unit"], metric["provider"], metric["observed_at"], metric["status"],
                )
            ])
        response = Response("\ufeff" + output.getvalue(), content_type="text/csv; charset=utf-8")
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
