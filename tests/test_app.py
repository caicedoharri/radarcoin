import csv
import io
import os
import re
from decimal import Decimal

import pytest

from app import create_app
from app.config import ConfigError, load_env_file, validate_ollama, validate_rpc
from app.model import metric, parse_mint
from app.risk import ALERTS, CAUTION, CLEAR, INSUFFICIENT, evaluate
from app.services.solana import SolanaError


MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
OLD_TIME = "2026-01-03T12:00:00Z"
PROVIDER = "Solana RPC de prueba"
RPC_SECRET = "clave-de-prueba-privada"
THRESHOLDS = {
    "TOP10_THRESHOLD": Decimal("40"),
    "LARGEST_THRESHOLD": Decimal("10"),
    "LIQUIDITY_THRESHOLD": Decimal("10000"),
}


def observed(value, unit="dirección", status="verificado"):
    return metric(value, unit, PROVIDER, OLD_TIME, status)


def real_observation(supply=1000, count=10, balance=40):
    rows = [{
        "address": MINT, "amount_raw": str(balance), "amount": str(balance),
        "percentage": str(Decimal(balance) * 100 / supply), "provider": PROVIDER,
        "observed_at": OLD_TIME, "status": "verificado",
    } for _ in range(count)]
    metrics = {
        "mint": observed(MINT),
        "name": observed("Activo de prueba", "texto"),
        "token_program": observed("SPL Token", "programa"),
        "supply_raw": observed(str(supply), "unidades base"),
        "mint_authority": observed(None),
        "freeze_authority": observed(None),
        "top10_pct": observed(str(Decimal(min(10, count) * balance) * 100 / supply), "%"),
        "largest_pct": observed(rows[0]["percentage"], "%"),
    }
    return metrics, rows, {"slot": 1}, []


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True, "DATABASE": str(tmp_path / "reports.sqlite3"), "MARKET_ENABLED": False,
        "OLLAMA_ENABLED": False, "SOLANA_RPC_URL": "https://mainnet.helius-rpc.com/?api-key=" + RPC_SECRET,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def post(client, path, **values):
    html = client.get("/").get_data(as_text=True)
    csrf_token = re.search(r'name="csrf_token"[^>]* value="([^"]+)"', html)[1]
    return client.post(path, data={"csrf_token": csrf_token, **values})


def unexpected(*_args, **_kwargs):
    pytest.fail("Se hizo una solicitud externa inesperada")


@pytest.mark.parametrize("address", ["0OIl", "1" * 31, "1" * 33, "z" * 44, "https://127.0.0.1"])
def test_mint_base58_rejected(address):
    with pytest.raises(ValueError):
        parse_mint(address)


def test_parse_mint_valid():
    assert parse_mint(" " + MINT + "\n") == MINT
    assert parse_mint("1" * 32) == "1" * 32


def test_invalid_mint_never_reaches_provider(app, client, monkeypatch):
    monkeypatch.setattr(app.extensions["analyzer"].solana, "fetch", unexpected)
    response = post(client, "/analizar", mint='<img src=x onerror=alert(1)>')
    assert response.status_code == 422
    assert b"<img src=x" not in response.data
    assert "base58" in response.get_data(as_text=True)


@pytest.mark.parametrize("code, status", [("not_found", 404), ("not_mint", 422), ("rate_limited", 503)])
def test_provider_errors_are_localized(app, client, monkeypatch, code, status):
    def failed(_mint):
        raise SolanaError(code, "No se pudo analizar esta mint.")

    monkeypatch.setattr(app.extensions["analyzer"].solana, "fetch", failed)
    response = post(client, "/analizar", mint=MINT)
    assert response.status_code == status
    assert "No se pudo analizar esta mint." in response.get_data(as_text=True)


def test_demo_history_and_both_exports_without_external_requests(app, client, monkeypatch):
    monkeypatch.setattr("requests.Session.request", unexpected)
    demo = post(client, "/demo")
    assert demo.status_code == 303
    location = demo.headers["Location"]
    page = client.get(location).get_data(as_text=True)
    assert "DEMO-FICTICIA" in page
    assert "explorer.solana.com/address/" not in page
    assert "Patito Cósmico" in client.get("/historial").get_data(as_text=True)
    exported = client.get(location + "/exportar/json")
    report = exported.get_json()
    assert report["mode"] == "demo"
    assert all(data["status"] == "demo" for data in report["metrics"].values())
    assert all(row["status"] == "demo" for row in report["largest_accounts"])
    assert "attachment" in exported.headers["Content-Disposition"]
    assert report["metrics"]["market_cap_usd"]["value"] is None
    assert report["created_at"].endswith("Z")
    csv_response = client.get(location + "/exportar/csv")
    rows = list(csv.DictReader(io.StringIO(csv_response.data.decode("utf-8-sig"))))
    assert len(rows) == len(report["metrics"])
    assert all(row["modo"] == "demo" and row["estado"] == "demo" for row in rows)
    assert next(row["valor"] for row in rows if row["metrica"] == "price_change_24h_pct") == "-3.4"
    assert client.get(location + "/exportar/html").status_code == 404


def test_real_separation_secrets_and_csv_cell_safety(app, client, monkeypatch):
    metrics, accounts, audit, notes = real_observation()
    metrics["name"] = observed(" =MALICIOSO(" + RPC_SECRET + ")", "texto")
    audit["detail"] = RPC_SECRET
    notes.append("Detalle " + RPC_SECRET)
    analyzer = app.extensions["analyzer"]
    monkeypatch.setattr(analyzer.solana, "fetch", lambda mint: (metrics, accounts, audit, notes))
    demo_location = post(client, "/demo").headers["Location"]
    real_location = post(client, "/analizar", mint=MINT).headers["Location"]
    assert demo_location != real_location
    response = client.get(real_location + "/exportar/json")
    record = response.get_json()
    assert record["mode"] == "real"
    assert record["mint"] == MINT
    assert all(data["status"] != "demo" for data in record["metrics"].values())
    assert "Patito Cósmico" not in response.get_data(as_text=True)
    assert record["audit"]["solana"]["detail"] == "[oculto]"
    assert f"https://explorer.solana.com/address/{MINT}" in client.get(real_location).get_data(as_text=True)
    for path in (real_location, real_location + "/exportar/json", real_location + "/exportar/csv", "/historial"):
        assert RPC_SECRET.encode() not in client.get(path).data
    assert b"' =MALICIOSO(" in client.get(real_location + "/exportar/csv").data


def test_obsolete_cache_keeps_source_time_and_never_drives_alerts(app, client, monkeypatch):
    clock = [1000]
    monkeypatch.setattr("app.services.cache.monotonic", lambda: clock[0])
    calls = []

    def fetch(mint):
        calls.append(mint)
        if len(calls) > 1:
            raise SolanaError("network", "RPC no disponible.")
        return real_observation(balance=70)

    monkeypatch.setattr(app.extensions["analyzer"].solana, "fetch", fetch)
    for interval, expected_status, expected_metric, call_count in (
        (0, ALERTS, "verificado", 1), (80, ALERTS, "verificado", 1), (20, INSUFFICIENT, "obsoleto", 2),
    ):
        clock[0] += interval
        location = post(client, "/analizar", mint=MINT).headers["Location"]
        report = client.get(location + "/exportar/json").get_json()
        assert len(calls) == call_count
        assert report["status"] == expected_status
        assert report["metrics"]["top10_pct"]["status"] == expected_metric
        assert report["metrics"]["top10_pct"]["observed_at"] == OLD_TIME
    clock[0] += 900
    assert post(client, "/analizar", mint=MINT).status_code == 503


def test_mint_not_found_invalidates_obsolete_cache(app, client, monkeypatch):
    clock = [1000]
    monkeypatch.setattr("app.services.cache.monotonic", lambda: clock[0])

    def fetch(_mint):
        if clock[0] == 1000:
            return real_observation()
        if clock[0] == 1100:
            raise SolanaError("not_found", "Mint inexistente.")
        raise SolanaError("network", "RPC no disponible.")

    monkeypatch.setattr(app.extensions["analyzer"].solana, "fetch", fetch)
    assert post(client, "/analizar", mint=MINT).status_code == 303
    clock[0] += 100
    assert post(client, "/analizar", mint=MINT).status_code == 404
    clock[0] += 10
    assert post(client, "/analizar", mint=MINT).status_code == 503


def test_market_opt_in_cache_and_stale_liquidity(app, client, monkeypatch):
    clock = [1000]
    monkeypatch.setattr("app.services.cache.monotonic", lambda: clock[0])
    app.config["MARKET_ENABLED"] = True
    analyzer = app.extensions["analyzer"]
    monkeypatch.setattr(analyzer.solana, "fetch", lambda _mint: real_observation())
    calls = []

    def market_fetch(mint):
        calls.append(mint)
        if len(calls) == 1:
            return {"liquidity_usd": observed("500", "USD")}, {"id": MINT}, {}, []
        return {"liquidity_usd": observed(None, "USD", "no disponible")}, None, {"reason": "timeout"}, []

    monkeypatch.setattr(analyzer.market, "fetch", market_fetch)
    for interval, status, freshness, call_count in (
        (0, CAUTION, "verificado", 1), (80, CAUTION, "verificado", 1), (20, INSUFFICIENT, "obsoleto", 2),
    ):
        clock[0] += interval
        location = post(client, "/analizar", mint=MINT).headers["Location"]
        report = client.get(location + "/exportar/json").get_json()
        assert report["status"] == status
        assert len(calls) == call_count
        assert report["metrics"]["liquidity_usd"]["status"] == freshness
        assert report["metrics"]["liquidity_usd"]["observed_at"] == OLD_TIME


def test_market_requires_both_environment_flags(monkeypatch):
    from app.config import settings

    monkeypatch.setenv("MARKET_ENABLED", "1")
    monkeypatch.setenv("DEXSCREENER_AUTHORIZED", "0")
    assert settings()["MARKET_UNAUTHORIZED"]
    assert not settings()["MARKET_ENABLED"]
    monkeypatch.setenv("DEXSCREENER_AUTHORIZED", "1")
    assert not settings()["MARKET_UNAUTHORIZED"]
    assert settings()["MARKET_ENABLED"]


def test_form_and_host_controls(client):
    assert client.post("/demo").status_code == 403
    assert client.post("/demo", data={"csrf_token": "á"}).status_code == 403
    assert client.get("/", headers={"Host": "externo.example"}).status_code == 400
    assert client.post("/analizar", data=b"a" * 5000,
                       content_type="application/x-www-form-urlencoded").status_code == 413
    assert "frame-ancestors 'none'" in client.get("/").headers["Content-Security-Policy"]


def test_rules_strict_thresholds_and_context():
    metrics, accounts, _, _ = real_observation()
    metrics["liquidity_usd"] = observed("10000", "USD")
    assert evaluate(metrics, accounts, THRESHOLDS, market_enabled=True) == (CLEAR, [])
    metrics["liquidity_usd"]["value"] = "9999.99"
    status, findings = evaluate(metrics, accounts, THRESHOLDS, market_enabled=True)
    assert status == CAUTION
    assert {finding["id"] for finding in findings} == {"low_liquidity"}
    metrics["mint_authority"]["value"] = MINT
    metrics["freeze_authority"]["value"] = MINT
    status, findings = evaluate(metrics, accounts, THRESHOLDS, market_enabled=True)
    assert status == ALERTS
    assert {finding["id"] for finding in findings} == {"mint_authority", "freeze_authority", "low_liquidity"}
    assert all(finding["version"] == "1.0.0" and finding["evidence"] for finding in findings)


def test_concentration_comparison_uses_exact_raw_integers():
    supply = 10**19
    metrics, accounts, _, _ = real_observation(supply=supply, count=1, balance=supply // 10 + 1)
    metrics["largest_pct"]["value"] = "10"
    status, findings = evaluate(metrics, accounts, THRESHOLDS, market_enabled=False)
    assert status == ALERTS
    assert findings[0]["id"] == "largest_concentration"
    assert findings[0]["evidence"]["total_base"] == str(supply // 10 + 1)


def test_missing_and_token_2022_unknown():
    metrics, accounts, _, _ = real_observation()
    metrics["token_program"]["value"] = "Token-2022"
    metrics["uninterpreted_extensions"] = observed(["transferHook"], "extensiones", "parcial")
    status, findings = evaluate(metrics, accounts, THRESHOLDS, market_enabled=True)
    assert status == INSUFFICIENT
    assert set(findings[0]["evidence"]) == {"uninterpreted_extensions", "liquidity_usd"}


@pytest.mark.parametrize("url", [
    "http://api.mainnet.solana.com", "https://user:secret@api.mainnet.solana.com",
    "https://127.0.0.1", "https://api.mainnet.solana.com.externo.example",
    "https://api.mainnet.solana.com:8443", "https://api.mainnet.solana.com/#private",
])
def test_rpc_rejects_unconfigured_or_unsafe_targets(url):
    with pytest.raises(ConfigError) as error:
        validate_rpc(url)
    assert url not in str(error.value)


@pytest.mark.parametrize("url", ["http://localhost.bad.example", "https://127.0.0.1", "http://127.0.0.1/api"])
def test_ollama_loopback_only(url):
    with pytest.raises(ConfigError):
        validate_ollama(url)


def test_env_file_literal_values_without_overriding_process(tmp_path, monkeypatch):
    monkeypatch.setenv("RADAR_TEST_EXISTING", "original")
    monkeypatch.delenv("RADAR_TEST_URL", raising=False)
    path = tmp_path / ".env"
    path.write_text("# xx\nRADAR_TEST_EXISTING=ignored\nRADAR_TEST_URL='https://example.com/?key=123#abc'\n",
                    encoding="utf-8")
    load_env_file(path)
    assert os.environ["RADAR_TEST_EXISTING"] == "original"
    assert os.environ["RADAR_TEST_URL"] == "https://example.com/?key=123#abc"
    monkeypatch.delenv("RADAR_TEST_URL")
