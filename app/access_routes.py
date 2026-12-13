"""Rutas de acceso con $RADAR y del panel Radar Pro."""

import re
import secrets
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

from . import access, db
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
        "gate_enabled": config["RADAR_GATE_ENABLED"],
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
    if latest is None:
        return {"sol": None, "tokens": []}
    previous = previous or {}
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
        if old is None or new is None or old == new:
            continue
        token = new_tokens.get(mint) or old_tokens.get(mint)
        decimals = token.get("decimals") if isinstance(token, dict) else None
        if not isinstance(decimals, int) or not 0 <= decimals <= 18:
            continue
        changes.append({
            "mint": mint,
            "amount": decimal_text(Decimal(new - old).scaleb(-decimals)),
            "positive": new > old,
        })
    changes.sort(key=lambda item: abs(Decimal(item["amount"])), reverse=True)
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


def pro_page(error=None, status=200):
    state = access.access_state()
    warning = None
    if state:
        state, warning = access.refresh_access(state)
    context = {
        **access_context(), "state": state, "warning": warning, "error": error,
        "watches": build_watches(state["wallet"]) if state else [], "watch_limit": db.WATCH_LIMIT,
    }
    return render_template("pro.html", **context), status


@access_bp.get("/acceso")
def page():
    return render_template(
        "access.html", **access_context(), state=access.access_state(), error=None,
    )


@access_bp.post("/acceso/reto")
def challenge():
    if not json_csrf_ok():
        return jsonify(error="La sesión del formulario ha caducado. Recarga la página."), 403
    if not current_app.config["RADAR_GATE_ENABLED"]:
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
    if not config["RADAR_GATE_ENABLED"]:
        return jsonify(error="El acceso con $RADAR todavía no está abierto."), 409
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="La solicitud no contiene una firma válida."), 422
    wallet = payload.get("wallet")
    signature = payload.get("signature")
    try:
        wallet = parse_mint(wallet)
        message = access.consume_challenge(request.host, wallet)
        access.verify_signature(wallet, message, signature)
        raw, amount, _result = access.read_balance(wallet, config)
        required = access.required_raw(config)
        if raw < required:
            return jsonify(
                error=f"Necesitas al menos {decimal_text(config['RADAR_MIN_TOKENS'])} $RADAR. "
                      f"Saldo verificado: {amount}.",
                code="insufficient", balance=amount,
                required=decimal_text(config["RADAR_MIN_TOKENS"]),
            ), 403
        access.grant_access(wallet, raw, amount, config)
    except AccessError as error:
        return jsonify(error=str(error), code=error.code), error.status
    return jsonify(
        ok=True, wallet=wallet, balance=amount,
        required=decimal_text(config["RADAR_MIN_TOKENS"]),
        expires_at=session[access.SESSION_KEY]["expires_at"],
    )


@access_bp.post("/acceso/salir")
def logout():
    if not form_csrf_ok():
        abort(403)
    access.clear_access()
    return redirect(url_for("access.page"), code=303)


@access_bp.get("/pro")
def pro():
    if not current_app.config["RADAR_GATE_ENABLED"]:
        return pro_page(error="Radar Pro se abrirá cuando el acceso con $RADAR esté activo.", status=200)
    return pro_page()


@access_bp.post("/pro/agregar")
def watch_add():
    if not form_csrf_ok():
        abort(403)
    state = access.access_state()
    if state is None:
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
    state = access.access_state()
    if state is None:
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
    state = access.access_state()
    if state is None:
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
        return pro_page(error=str(error), status=503)
    snapshot = snapshot_from_result(result)
    db.watch_snapshot(watch_id, utc_now(), snapshot["status"], snapshot["sol"], snapshot["tokens"])
    return redirect(url_for("access.pro"), code=303)
