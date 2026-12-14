"""Rutas de acceso con $RADAR y del panel Radar Pro."""

import re
import secrets
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for
from solders.signature import Signature

from . import access, billing, db
from .access import AccessError
from .model import decimal_text, parse_mint, utc_now
from .services.solana import SolanaError


access_bp = Blueprint("access", __name__)


def form_csrf_ok():
    token = request.form.get("csrf_token", "")
    expected = session.get("_csrf")
    return bool(expected and token.isascii() and secrets.compare_digest(token, expected))


def json_csrf_ok():
    token = request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf")
    return bool(expected and token.isascii() and secrets.compare_digest(token, expected))


def access_context():
    config = current_app.config
    return {
        "gate_enabled": config["RADAR_GATE_ENABLED"] or billing.enabled(),
        "holder_enabled": config["RADAR_GATE_ENABLED"],
        "billing_enabled": billing.enabled(),
        "billing_wallet": session.get("pro_wallet") if billing.enabled() else None,
        "radar_mint": config["RADAR_MINT"],
        "min_tokens": decimal_text(config["RADAR_MIN_TOKENS"]),
        "token_decimals": config["RADAR_TOKEN_DECIMALS"],
        "access_hours": config["RADAR_ACCESS_HOURS"],
    }


def snapshot_from_result(result):
    sol = result.get("sol") if isinstance(result, dict) else None
    tokens = []
    for program in (result.get("token_programs") or []) if isinstance(result, dict) else []:
        if not isinstance(program, dict):
            continue
        for token in program.get("tokens") or []:
            if isinstance(token, dict):
                tokens.append({**token, "program": program.get("program", "")})
    return {
        "status": result.get("status", "no disponible") if isinstance(result, dict) else "no disponible",
        "sol": sol,
        "tokens": tokens,
    }


def raw_amount(record):
    try:
        return int(record["amount_raw"])
    except (KeyError, TypeError, ValueError):
        return None


def compare_snapshots(previous, latest):
    if previous is None or latest is None:
        return {"sol": None, "tokens": []}
    sol_delta = None
    old_sol = raw_amount(previous.get("sol") or {})
    new_sol = raw_amount(latest.get("sol") or {})
    if old_sol is not None and new_sol is not None:
        sol_delta = decimal_text(Decimal(new_sol - old_sol).scaleb(-9))
    old_tokens = {token.get("mint"): token for token in previous.get("tokens") or [] if token.get("mint")}
    new_tokens = {token.get("mint"): token for token in latest.get("tokens") or [] if token.get("mint")}
    changes = []
    for mint in set(old_tokens) | set(new_tokens):
        old = raw_amount(old_tokens.get(mint) or {})
        new = raw_amount(new_tokens.get(mint) or {})
        if mint not in old_tokens and previous.get("status") == "verificado":
            old = 0
        if mint not in new_tokens and latest.get("status") == "verificado":
            new = 0
        if old is None or new is None or old == new:
            continue
        token = new_tokens.get(mint) or old_tokens.get(mint)
        decimals = token.get("decimals") if isinstance(token, dict) else None
        if not isinstance(decimals, int) or not 0 <= decimals <= 18:
            continue
        if mint in old_tokens and mint in new_tokens and old_tokens[mint].get("decimals") != decimals:
            continue
        changes.append({
            "mint": mint,
            "amount": decimal_text(Decimal(new - old).scaleb(-decimals)),
            "positive": new > old,
        })
    changes.sort(key=lambda item: (-abs(Decimal(item["amount"])), item["mint"]))
    return {"sol": sol_delta, "tokens": changes[:6]}


def build_watches(owner):
    watches = []
    for row in db.watch_rows(owner):
        snapshots = db.watch_snapshots(owner, row["id"], 2)
        latest = snapshots[0] if snapshots else None
        previous = snapshots[1] if len(snapshots) > 1 else None
        watches.append({
            "id": row["id"], "address": row["address"], "label": row["label"],
            "created_at": row["created_at"], "latest": latest, "previous": previous,
            "diff": compare_snapshots(previous, latest),
        })
    return watches


def pro_permission():
    state, warning = access.refresh_access(access.access_state())
    wallet = session.get("pro_wallet") if billing.enabled() else None
    until = billing.active_until(wallet) if wallet else None
    if state is None and until:
        expiry = datetime.fromtimestamp(until, tz=timezone.utc).isoformat(timespec="seconds")
        return {"wallet": wallet, "subscription": True, "expires_at": expiry}, None
    return state, warning


def pro_page(error=None, status=200):
    state, warning = pro_permission()
    context = {
        **access_context(), "state": state, "warning": warning, "error": error,
        "watches": build_watches(state["wallet"]) if state else [], "watch_limit": db.WATCH_LIMIT,
    }
    return render_template("pro.html", **context), status


@access_bp.get("/acceso")
def page():
    state, warning = pro_permission()
    return render_template(
        "access.html", **access_context(), state=state, error=warning,
    )


@access_bp.post("/acceso/reto")
def challenge():
    if not json_csrf_ok():
        return jsonify(error="La sesión del formulario ha caducado. Recarga la página."), 403
    if not current_app.config["RADAR_GATE_ENABLED"] and not billing.enabled():
        return jsonify(error="El acceso con $RADAR todavía no está abierto."), 409
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="La solicitud no contiene una wallet válida."), 422
    try:
        data = access.create_challenge(request.host, payload.get("wallet"))
    except AccessError as error:
        return jsonify(error=str(error), code=error.code), error.status
    return jsonify(data)


@access_bp.post("/acceso/verificar")
def verify():
    if not json_csrf_ok():
        return jsonify(error="La sesión del formulario ha caducado. Recarga la página."), 403
    config = current_app.config
    if not config["RADAR_GATE_ENABLED"] and not billing.enabled():
        return jsonify(error="El acceso con $RADAR todavía no está abierto."), 409
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="La solicitud no contiene una firma válida."), 422
    wallet = payload.get("wallet")
    signature = payload.get("signature")
    try:
        wallet = parse_mint(wallet)
    except ValueError:
        return jsonify(error="La solicitud no contiene una wallet válida."), 422
    try:
        message = access.consume_challenge(request.host, wallet)
        access.verify_signature(wallet, message, signature)
        previous = session.get(access.SESSION_KEY)
        if isinstance(previous, dict) and previous.get("wallet") != wallet:
            access.clear_access()
        if billing.enabled():
            session["pro_wallet"] = wallet
        if config["RADAR_GATE_ENABLED"]:
            raw, amount, _result = access.read_balance(wallet, config)
            required = access.required_raw(config)
            if raw >= required:
                access.grant_access(wallet, raw, amount, config)
                return jsonify(
                    ok=True, wallet=wallet, balance=amount,
                    required=decimal_text(config["RADAR_MIN_TOKENS"]),
                    expires_at=session[access.SESSION_KEY]["expires_at"],
                )
            if not billing.enabled():
                return jsonify(
                    error=f"Necesitas al menos {decimal_text(config['RADAR_MIN_TOKENS'])} $RADAR. "
                          f"Saldo verificado: {amount}.",
                    code="insufficient", balance=amount,
                    required=decimal_text(config["RADAR_MIN_TOKENS"]),
                ), 403
    except AccessError as error:
        return jsonify(error=str(error), code=error.code), error.status
    return jsonify(ok=True, wallet=wallet, subscription=True)


@access_bp.post("/acceso/salir")
def logout():
    if not form_csrf_ok():
        abort(403)
    access.clear_access()
    session.pop("pro_wallet", None)
    return redirect(url_for("access.page"), code=303)


@access_bp.get("/pro")
def pro():
    if not current_app.config["RADAR_GATE_ENABLED"] and not billing.enabled():
        return pro_page(error="Radar Pro se abrirá cuando el acceso con $RADAR esté activo.", status=200)
    return pro_page()


@access_bp.post("/pro/agregar")
def watch_add():
    if not form_csrf_ok():
        abort(403)
    state, warning = pro_permission()
    if state is None:
        if warning:
            return pro_page(error=warning, status=403)
        return redirect(url_for("access.page"), code=303)
    try:
        address = parse_mint(request.form.get("address", ""))
    except ValueError:
        return pro_page(error="La dirección de la billetera no es válida.", status=422)
    label = re.sub(r"\s+", " ", request.form.get("label", "")).strip()[:40] or "Billetera"
    if db.watch_count(state["wallet"]) >= db.WATCH_LIMIT:
        return pro_page(error=f"Puedes guardar hasta {db.WATCH_LIMIT} billeteras en Radar Pro.", status=422)
    if not db.watch_add(state["wallet"], address, label, utc_now()):
        return pro_page(error="Esa billetera ya está en tu seguimiento.", status=409)
    return redirect(url_for("access.pro"), code=303)


@access_bp.post("/pro/eliminar")
def watch_delete():
    if not form_csrf_ok():
        abort(403)
    state, warning = pro_permission()
    if state is None:
        if warning:
            return pro_page(error=warning, status=403)
        return redirect(url_for("access.page"), code=303)
    watch_id = request.form.get("id", type=int)
    if watch_id is None or watch_id < 1:
        abort(404)
    db.watch_delete(state["wallet"], watch_id)
    return redirect(url_for("access.pro"), code=303)


@access_bp.post("/pro/actualizar")
def watch_update():
    if not form_csrf_ok():
        abort(403)
    json_requested = request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json"
    state, warning = pro_permission()
    if state is None:
        if json_requested:
            return jsonify(error=warning or "Vuelve a verificar el acceso a Radar Pro."), 403
        if warning:
            return pro_page(error=warning, status=403)
        return redirect(url_for("access.page"), code=303)
    watch_id = request.form.get("id", type=int)
    if watch_id is None or watch_id < 1:
        abort(404)
    row = db.watch_get(state["wallet"], watch_id)
    if row is None:
        abort(404)
    try:
        result = current_app.extensions["analyzer"].wallets([row["address"]])[0]
    except SolanaError as error:
        if json_requested:
            return jsonify(error=str(error)), 503
        return pro_page(error=str(error), status=503)
    snapshot = snapshot_from_result(result)
    took_at = utc_now()
    previous = db.watch_snapshots(state["wallet"], watch_id, 1)
    db.watch_snapshot(watch_id, took_at, snapshot["status"], snapshot["sol"], snapshot["tokens"])
    if json_requested:
        return jsonify(
            taken_at=took_at, status=snapshot["status"],
            changes=compare_snapshots(previous[0] if previous else None, snapshot),
        )
    return redirect(url_for("access.pro"), code=303)


@access_bp.post("/pro/suscripcion")
def start_subscription():
    if not form_csrf_ok():
        abort(403)
    wallet = session.get("pro_wallet")
    if not billing.enabled() or not wallet:
        return redirect(url_for("access.page"), code=303)
    invoice = billing.create_invoice(wallet)
    return redirect(url_for("access.subscription", reference=invoice["reference"]), code=303)


@access_bp.route("/pro/suscripcion/<reference>", methods=["GET", "POST"])
def subscription(reference):
    wallet = session.get("pro_wallet")
    if not billing.enabled() or not wallet:
        return redirect(url_for("access.page"), code=303)
    invoice = billing.find_invoice(wallet, reference)
    if invoice is None:
        abort(404)
    error = None
    status = 200
    if request.method == "POST":
        if not form_csrf_ok():
            abort(403)
        try:
            signature = str(Signature.from_string(request.form.get("signature", "").strip()))
            if invoice["signature"] == signature:
                return redirect(url_for("access.pro"), code=303)
            transaction = current_app.extensions["analyzer"].solana.transaction(signature)
            if billing.matches_invoice(transaction, invoice, signature) and billing.record_payment(invoice, signature):
                return redirect(url_for("access.pro"), code=303)
            error = "El pago todavía no está confirmado o no coincide con esta solicitud."
            status = 422
        except ValueError:
            error, status = "La firma de la transacción no es válida.", 422
        except SolanaError as failure:
            error, status = str(failure), 503
    expires = datetime.fromtimestamp(invoice["expires_at"], tz=timezone.utc).isoformat(timespec="seconds")
    return render_template(
        "subscription.html", pay_url=billing.payment_url(invoice), expires=expires,
        invoice=invoice, price=decimal_text(Decimal(invoice["raw_amount"]).scaleb(-6)), error=error,
    ), status
