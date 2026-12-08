import re

import pytest
from solders.pubkey import Pubkey

from app import create_app


WALLET_PATH = "/billeteras"
OBSERVED_AT = "2026-01-03T12:00:00Z"
ADDRESSES = [str(Pubkey.from_bytes(bytes([value]) * 32)) for value in range(1, 7)]
TOKEN_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


@pytest.fixture
def app(tmp_path, monkeypatch):
    def unexpected_request(*_args, **_kwargs):
        pytest.fail("La prueba intentó conectarse a un proveedor externo.")

    monkeypatch.setattr("requests.Session.request", unexpected_request)
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "wallets.sqlite3"),
        "MARKET_ENABLED": False,
        "OLLAMA_ENABLED": False,
        "SOLANA_RPC_URL": "https://api.mainnet.solana.com",
    })


@pytest.fixture
def client(app):
    return app.test_client()


def post_wallets(client, addresses):
    response = client.get(WALLET_PATH)
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    csrf_token = re.search(r'name="csrf_token"[^>]* value="([^"]+)"', body)[1]
    return client.post(WALLET_PATH, data={"csrf_token": csrf_token, "addresses": addresses})


def observation(status, *, error=None):
    return {"status": status, "slot": None if error else 731, "observed_at": OBSERVED_AT, "error": error}


def token_program(name, *, status="verificado", error=None, tokens=None):
    return {
        "program": name,
        **observation(status, error=error),
        "rows_rejected": 0,
        "tokens": [] if tokens is None else tokens,
    }


def test_wallets_page_requires_csrf_before_querying(app, client, monkeypatch):
    def unexpected_query(_addresses):
        pytest.fail("Un formulario sin CSRF llegó al servicio de billeteras.")

    monkeypatch.setattr(app.extensions["analyzer"], "wallets", unexpected_query)
    page = client.get(WALLET_PATH)
    assert page.status_code == 200
    assert re.search(r'<textarea\b[^>]*\bname="addresses"', page.get_data(as_text=True))
    assert client.post(WALLET_PATH, data={"addresses": ADDRESSES[0]}).status_code == 403


@pytest.mark.parametrize(
    "addresses",
    ["", ", ", " ".join(ADDRESSES), f"{ADDRESSES[0]}, frase-privada"],
    ids=["empty", "separators-only", "too-many", "contains-invalid"],
)
def test_wallets_rejects_bad_batches_without_querying(app, client, monkeypatch, addresses):
    def unexpected_query(_addresses):
        pytest.fail("Un lote inválido llegó al servicio de billeteras.")

    monkeypatch.setattr(app.extensions["analyzer"], "wallets", unexpected_query)
    response = post_wallets(client, addresses)
    assert response.status_code == 422
    assert "frase-privada" not in response.get_data(as_text=True)


def test_wallets_renders_unique_ordered_results_without_creating_a_report(app, client, monkeypatch):
    first, second, third = ADDRESSES[:3]
    calls = []

    def fetch_wallets(addresses):
        calls.append(list(addresses))
        return [
            {
                "address": first,
                "status": "verificado",
                "sol": {"amount": "0", **observation("verificado")},
                "token_programs": [token_program("SPL Token"), token_program("Token-2022")],
                "error": None,
            },
            {
                "address": second,
                "status": "parcial",
                "sol": {"amount": "1.234567891", **observation("verificado")},
                "token_programs": [
                    token_program("SPL Token", tokens=[{"mint": TOKEN_MINT, "amount": "27.345", "accounts": 2}]),
                    token_program("Token-2022", status="no disponible", error="timeout"),
                ],
                "error": None,
            },
            {
                "address": third,
                "status": "no disponible",
                "sol": {"amount": None, **observation("no disponible", error="timeout")},
                "token_programs": [
                    token_program("SPL Token", status="no disponible", error="timeout"),
                    token_program("Token-2022", status="no disponible", error="timeout"),
                ],
                "error": None,
            },
        ]

    monkeypatch.setattr(app.extensions["analyzer"].solana, "fetch_wallets", fetch_wallets)
    history = client.get("/historial").get_data(as_text=True)
    response = post_wallets(client, f" {first},\n{second}\t{first} {second},{first}\n{third} ")
    assert response.status_code == 200
    assert calls == [[first, second, third]]

    body = response.get_data(as_text=True).split("</textarea>", maxsplit=1)[1]
    assert body.index(first) < body.index(second) < body.index(third)
    assert re.search(r">\s*0(?:\.0+)?(?:\s+SOL)?\s*<", body)
    assert "1.234567891" in body
    assert "parcial" in body.casefold()
    assert "no disponible" in body.casefold()
    assert TOKEN_MINT in body
    assert "27.345" in body
    assert client.get("/historial").get_data(as_text=True) == history
