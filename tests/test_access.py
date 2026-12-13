import re
from decimal import Decimal

import pytest
from solders.keypair import Keypair

from app import create_app
from app.access import AccessError, required_raw
from app.config import ConfigError, settings


TOKEN_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
OTHER_MINT = "So11111111111111111111111111111111111111112"


def wallet_result(wallet, mint=TOKEN_MINT, raw=500_000_000, decimals=6, status="verificado"):
    return {
        "address": wallet, "status": "verificado", "error": None,
        "sol": {"amount_raw": "1000000000", "amount": "1", "status": "verificado",
                "slot": 1, "observed_at": "2026-01-03T12:00:00Z", "error": None, "error_code": None},
        "token_programs": [
            {
                "program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "program": "SPL Token",
                "status": status, "slot": 1, "observed_at": "2026-01-03T12:00:00Z",
                "error": None if status == "verificado" else "sin datos", "error_code": None,
                "rows_rejected": 0,
                "tokens": [{"mint": mint, "amount_raw": str(raw), "amount": str(Decimal(raw).scaleb(-decimals)),
                            "decimals": decimals, "accounts": 1}],
            },
            {
                "program_id": "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb", "program": "Token-2022",
                "status": "verificado", "slot": 1, "observed_at": "2026-01-03T12:00:00Z",
                "error": None, "error_code": None, "rows_rejected": 0, "tokens": [],
            },
        ],
    }


@pytest.fixture
def keypair():
    return Keypair()


@pytest.fixture
def app(tmp_path, keypair, monkeypatch):
    def unexpected(*_args, **_kwargs):
        pytest.fail("La prueba intentó conectarse a un proveedor externo.")

    monkeypatch.setattr("requests.Session.request", unexpected)
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "access.sqlite3"),
        "MARKET_ENABLED": False,
        "OLLAMA_ENABLED": False,
        "SOLANA_RPC_URL": "https://api.mainnet.solana.com",
        "RADAR_GATE_ENABLED": True,
        "RADAR_MINT": TOKEN_MINT,
        "RADAR_MIN_TOKENS": Decimal("100"),
        "RADAR_TOKEN_DECIMALS": 6,
        "RADAR_ACCESS_HOURS": 1,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def visit_csrf(client, path="/acceso"):
    page = client.get(path)
    assert page.status_code == 200
    match = re.search(r'name="csrf-token" content="([^"]+)"', page.get_data(as_text=True))
    assert match
    return match[1]


def get_challenge(client, wallet):
    csrf = visit_csrf(client)
    response = client.post(
        "/acceso/reto", json={"wallet": wallet}, headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json(), csrf


def verify(client, keypair, message, csrf, signature=None):
    if signature is None:
        signature = str(keypair.sign_message(message.encode("utf-8")))
    return client.post(
        "/acceso/verificar",
        json={"wallet": str(keypair.pubkey()), "signature": signature},
        headers={"X-CSRF-Token": csrf},
    )


def test_access_page_starts_closed_without_token(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "closed.sqlite3"),
        "MARKET_ENABLED": False,
        "OLLAMA_ENABLED": False,
        "SOLANA_RPC_URL": "https://api.mainnet.solana.com",
        "RADAR_GATE_ENABLED": False,
        "RADAR_MINT": "",
    })
    body = app.test_client().get("/acceso").get_data(as_text=True)
    assert "El acceso con $RADAR aún no está abierto." in body
    assert "Conectar wallet" not in body


def test_required_raw_rounds_up():
    assert required_raw({"RADAR_MIN_TOKENS": Decimal("1.5"), "RADAR_TOKEN_DECIMALS": 6}) == 1_500_000
    assert required_raw({"RADAR_MIN_TOKENS": Decimal("0.0000001"), "RADAR_TOKEN_DECIMALS": 6}) == 1


def test_gate_requires_mint_and_threshold(monkeypatch):
    monkeypatch.setenv("RADAR_GATE_ENABLED", "1")
    monkeypatch.setenv("RADAR_MINT", "")
    monkeypatch.setenv("RADAR_MIN_TOKENS", "1")
    with pytest.raises(ConfigError):
        settings()
    monkeypatch.setenv("RADAR_MINT", TOKEN_MINT)
    monkeypatch.setenv("RADAR_MIN_TOKENS", "0")
    with pytest.raises(ConfigError):
        settings()


def test_successful_verification_opens_pro(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    monkeypatch.setattr(app.extensions["analyzer"], "wallets", lambda addresses: [wallet_result(wallet)])
    challenge, csrf = get_challenge(client, wallet)
    response = verify(client, keypair, challenge["message"], csrf)
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.get_json()["balance"] == "500"
    page = client.get("/pro")
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert "Añadir billetera" in body
    assert "Acceso restringido" not in body


def test_insufficient_balance_stays_locked(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    monkeypatch.setattr(
        app.extensions["analyzer"], "wallets",
        lambda addresses: [wallet_result(wallet, raw=1_000_000)],
    )
    challenge, csrf = get_challenge(client, wallet)
    response = verify(client, keypair, challenge["message"], csrf)
    assert response.status_code == 403
    assert response.get_json()["code"] == "insufficient"
    assert "Acceso restringido" in client.get("/pro").get_data(as_text=True)


def test_challenge_is_one_time_and_signature_must_match(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    monkeypatch.setattr(app.extensions["analyzer"], "wallets", lambda addresses: [wallet_result(wallet)])
    challenge, csrf = get_challenge(client, wallet)
    assert verify(client, keypair, challenge["message"] + "!", csrf).status_code == 422
    assert verify(client, keypair, challenge["message"], csrf).status_code == 422


def test_wrong_wallet_cannot_use_challenge(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    other = Keypair()
    monkeypatch.setattr(app.extensions["analyzer"], "wallets", lambda addresses: [wallet_result(wallet)])
    challenge, csrf = get_challenge(client, wallet)
    signature = str(other.sign_message(challenge["message"].encode("utf-8")))
    response = client.post(
        "/acceso/verificar",
        json={"wallet": str(other.pubkey()), "signature": signature},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 422


def test_incomplete_rpc_fails_closed(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    result = wallet_result(wallet)
    result["token_programs"][0]["status"] = "no disponible"
    monkeypatch.setattr(app.extensions["analyzer"], "wallets", lambda addresses: [result])
    challenge, csrf = get_challenge(client, wallet)
    response = verify(client, keypair, challenge["message"], csrf)
    assert response.status_code == 503
    assert response.get_json()["code"] == "rpc_incomplete"


def test_json_endpoints_require_csrf(client, keypair):
    wallet = str(keypair.pubkey())
    assert client.post("/acceso/reto", json={"wallet": wallet}).status_code == 403
    assert client.post("/acceso/verificar", json={"wallet": wallet, "signature": "x"}).status_code == 403


def test_watchlist_add_update_and_delete(app, client, keypair, monkeypatch):
    wallet = str(keypair.pubkey())
    watched = str(Keypair().pubkey())
    monkeypatch.setattr(app.extensions["analyzer"], "wallets", lambda addresses: [wallet_result(wallet)])
    challenge, csrf = get_challenge(client, wallet)
    assert verify(client, keypair, challenge["message"], csrf).status_code == 200

    csrf = visit_csrf(client, "/pro")
    response = client.post(
        "/pro/agregar",
        data={"csrf_token": csrf, "address": watched, "label": "Ballena alpha"},
    )
    assert response.status_code == 303
    body = client.get("/pro").get_data(as_text=True)
    assert "Ballena alpha" in body
    assert watched in body

    with client.session_transaction() as state:
        assert state.get("radar_access", {}).get("wallet") == wallet

    response = client.post(
        "/pro/actualizar", data={"csrf_token": csrf, "id": "1"},
    )
    assert response.status_code == 303
    body = client.get("/pro").get_data(as_text=True)
    assert "1 SOL" in body
    assert "500" in body

    response = client.post("/pro/eliminar", data={"csrf_token": csrf, "id": "1"})
    assert response.status_code == 303
    assert "<h2 id=\"watch-title-1\">Ballena alpha</h2>" not in client.get("/pro").get_data(as_text=True)


def test_watchlist_requires_access(client):
    csrf = visit_csrf(client, "/pro")
    response = client.post(
        "/pro/agregar",
        data={"csrf_token": csrf, "address": str(Keypair().pubkey()), "label": "Sin acceso"},
    )
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/acceso")


def test_access_error_status_is_preserved():
    error = AccessError("rpc_unavailable", "sin RPC", 503)
    assert error.status == 503
    assert error.code == "rpc_unavailable"
