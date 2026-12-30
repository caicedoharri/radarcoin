import os
from pathlib import Path
from secrets import token_bytes

from flask import Flask, request

from . import db
from .access_routes import access_bp
from .analysis import Analyzer
from .config import secrets_from_rpc, settings
from .routes import csrf_token, index_page, main
from .services.scanner import SafeScanner


def create_app(overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        settings(),
        SECRET_KEY=os.getenv("SECRET_KEY") or token_bytes(32),
        DATABASE=str(Path(app.instance_path) / "meme-radar.sqlite3"),
        TRUSTED_HOSTS=["127.0.0.1", "localhost", "::1"],
        MAX_CONTENT_LENGTH=4096,
        MAX_FORM_MEMORY_SIZE=4096,
        MAX_FORM_PARTS=8,
        SESSION_COOKIE_SAMESITE="Strict",
    )
    if overrides:
        app.config.update(overrides)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.json.sort_keys = False
    app.extensions["analyzer"] = Analyzer(app.config)
    app.extensions["safe_scanner"] = SafeScanner()
    app.extensions["rpc_secrets"] = secrets_from_rpc(app.config["SOLANA_RPC_URL"])
    db.init_app(app)
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.register_blueprint(main)
    app.register_blueprint(access_bp)

    @app.after_request
    def local_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
            "script-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; "
            "frame-ancestors 'none'"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(403)
    def expired_form(_error):
        return index_page("El formulario ha caducado. Vuelve a intentar el análisis.", status=403)

    @app.errorhandler(404)
    def not_found(_error):
        return index_page("La página o el informe solicitado no existe.", status=404)

    @app.errorhandler(413)
    def too_large(_error):
        return index_page("La petición supera el límite permitido.", status=413)

    return app
