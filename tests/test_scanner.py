import base64
import csv
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest
from solders.pubkey import Pubkey

from app import create_app
from app.services.http import HttpError, JsonHttp
from app.services.solana import SPL_TOKEN_PROGRAM, TOKEN_2022_PROGRAM


NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
PUBLIC_RPC = "https://api.mainnet.solana.com"
PRIVATE_RPC = "https://mainnet.helius-rpc.com/?api-key=private-test-key"
QUOTE_MINT = "So11111111111111111111111111111111111111112"
SUPPLY = 1_000_000_000_000
DISCOVERY_HOSTS = {"api.dexscreener.com", "api.rugcheck.xyz", "api.dexpaprika.com"}


def address(number):
    return str(Pubkey.from_bytes(number.to_bytes(32, "big")))


def pair(mint, pool, *, created=None):
    if created is None:
        created = NOW - timedelta(hours=2)
    return {
        "chainId": "solana",
        "dexId": "raydium",
        "pairAddress": pool,
        "baseToken": {"address": mint, "name": "Prueba", "symbol": "TST"},
        "quoteToken": {"address": QUOTE_MINT},
        "liquidity": {"usd": 60_000},
        "marketCap": 100_000,
        "fdv": 100_000,
        "volume": {"h24": 12_000},
        "pairCreatedAt": int(created.timestamp() * 1000),
    }


def mint_account():
    return {
        "owner": SPL_TOKEN_PROGRAM, "executable": False,
        "data": {"program": "spl-token", "parsed": {"type": "mint", "info": {
            "mintAuthority": None, "freezeAuthority": None, "isInitialized": True,
            "supply": str(SUPPLY), "decimals": 6,
        }}, "space": 82},
    }


def rug_report(mint, pool, score):
    return {
        "mint": mint, "rugged": False, "score": 100 - score, "score_normalised": score,
        "token": {"supply": SUPPLY, "decimals": 6},
        "topHolders": [{
            "address": address(300 + i), "owner": address(400 + i),
            "amount": SUPPLY // 100, "decimals": 6, "pct": 1, "insider": False,
        } for i in range(10)],
        "graphInsidersDetected": 0, "insiderNetworks": None, "risks": [],
        "markets": [{"pubkey": pool, "mintA": mint, "mintB": QUOTE_MINT,
                     "lp": {"baseMint": mint, "quoteMint": QUOTE_MINT, "lpLockedPct": 100}}],
    }


class PublicProviders:
    def __init__(self, count=1):
        self.mints = [address(i) for i in range(1, count + 1)]
        self.dex_mints = self.mints
        self.rug_mints = []
        self.paprika_token_mints = []
        self.paprika_pool_mints = []
        self.dex_discovery_timeout = False
        self.bad_rug_discovery = False
        self.paprika_timeout = False
        self.pairs = {}
        self.rugs = {}
        self.accounts = {}
        self.balances = {}
        self.reports_read = []
        self.rpc_reads = []
        self.census_reads = []
        for i, mint in enumerate(self.mints):
            pool = address(100 + i)
            self.pairs[mint] = pair(mint, pool)
            self.rugs[mint] = rug_report(mint, pool, count - i)
            self.accounts[mint] = mint_account()
            self.balances[mint] = [(address(400 + n), SUPPLY // 100) for n in range(100)]

    def request_json(self, method, url, *, payload=None, params=None):
        parts = urlsplit(url)
        assert parts.scheme == "https" and not parts.query
        if parts.hostname == "api.dexscreener.com":
            assert method == "GET" and payload is None and params is None
            if parts.path.startswith("/tokens/v1/solana/"):
                mints = parts.path.rsplit("/", 1)[1].split(",")
                assert len(mints) == len(set(mints)) <= 30
                return [self.pairs[mint] for mint in mints]
            assert parts.path in {
                "/token-profiles/latest/v1", "/token-boosts/latest/v1", "/token-boosts/top/v1",
                "/token-profiles/recent-updates/v1", "/community-takeovers/latest/v1", "/ads/latest/v1",
            }
            if self.dex_discovery_timeout:
                raise HttpError("timeout")
            return [{"chainId": "solana", "tokenAddress": mint} for mint in self.dex_mints] + [
                {"chainId": "ethereum", "tokenAddress": address(711)},
                {"chainId": "solana", "tokenAddress": "entrada inválida"},
            ]
        if parts.hostname == "api.rugcheck.xyz":
            assert method == "GET" and payload is None
            if parts.path in {"/v1/stats/recent", "/v1/stats/verified"}:
                if parts.path.endswith("/recent"):
                    assert params in ({"limit": 100, "window": "24h"}, {"limit": 100, "window": "1w"})
                else:
                    assert params is None
                if self.bad_rug_discovery:
                    return {"unexpected": []}
                return [{"mint": mint} for mint in self.rug_mints] + [{"mint": "entrada inválida"}]
            assert params is None
            assert parts.path.startswith("/v1/tokens/") and parts.path.endswith("/report")
            mint = parts.path.split("/")[3]
            self.reports_read.append(mint)
            return self.rugs[mint]
        if parts.hostname == "api.dexpaprika.com":
            assert method == "GET" and payload is None
            assert parts.path in {"/networks/solana/tokens/search", "/networks/solana/pools/search"}
            assert 0 < params["limit"] <= 100 and params["liquidity_usd_min"] >= 30_000
            if self.paprika_timeout:
                raise HttpError("timeout")
            if parts.path.endswith("/tokens/search"):
                return {"results": [
                    {"chain": "solana", "address": mint} for mint in self.paprika_token_mints
                ] + [{"chain": "ethereum", "address": address(712)}]}
            return {"results": [{"chain": "solana", "tokens": [
                {"chain": "solana", "id": mint} for mint in self.paprika_pool_mints
            ]}]}
        assert url.rstrip("/") == PUBLIC_RPC and method == "POST" and params is None
        if payload["method"] == "getMultipleAccounts":
            mints, config = payload["params"]
            assert config["encoding"] == "jsonParsed"
            self.rpc_reads.extend(mints)
            value = [self.accounts[mint] for mint in mints]
        else:
            assert payload["method"] == "getProgramAccounts"
            program, config = payload["params"]
            assert config["encoding"] == "base64"
            assert config["withContext"] is True
            data_slice = config["dataSlice"]
            assert data_slice == {"offset": 0, "length": 72}
            mint, = [rule["memcmp"]["bytes"] for rule in config["filters"]
                     if isinstance(rule, dict) and "memcmp" in rule]
            assert program == self.accounts[mint]["owner"]
            self.census_reads.append(mint)
            value = []
            for n, (owner, amount) in enumerate(self.balances[mint]):
                raw = (
                    bytes(Pubkey.from_string(mint)) + bytes(Pubkey.from_string(owner)) + amount.to_bytes(8, "little")
                )
                value.append({"pubkey": address(300 + n), "account": {
                    "owner": program, "executable": False,
                    "data": [base64.b64encode(raw).decode("ascii"), "base64"],
                }})
        return {"jsonrpc": "2.0", "id": payload["id"], "result": {
            "context": {"slot": 300_000_000}, "value": value,
        }}

    def scan(self):
        from app.services.scanner import SafeScanner

        return SafeScanner(dex=self, rug=self, paprika=self, rpc=self, now=lambda: NOW, rug_interval=0).scan()


def test_scanner_orders_all_verified_candidates_before_cutting_to_top_ten():
    providers = PublicProviders(count=12)
    report = providers.scan()
    assert report["available"] is True
    assert report["candidates"] == report["market_matches"] == 12
    assert report["skipped_unverified"] == 0
    assert sorted(providers.reports_read) == sorted(providers.mints)
    assert sorted(providers.rpc_reads) == sorted(providers.mints)
    assert sorted(providers.census_reads) == sorted(providers.mints)
    assert [token["score"] for token in report["tokens"]] == list(range(1, 11))
    assert [token["mint"] for token in report["tokens"]] == list(reversed(providers.mints[2:]))
    for token in report["tokens"]:
        assert token["gmgn_url"] == f"https://gmgn.ai/sol/token/{token['mint']}"
        assert token["solscan_url"] == f"https://solscan.io/token/{token['mint']}"


@pytest.mark.parametrize("dex_discovery_timeout", [False, True])
def test_scanner_deduplicates_and_checks_candidates_discovered_only_in_supplemental_sources(dex_discovery_timeout):
    providers = PublicProviders(count=4)
    shared, rug_only, paprika_token_only, paprika_pool_only = providers.mints
    providers.dex_mints = [shared]
    providers.rug_mints = [shared, rug_only]
    providers.paprika_token_mints = [shared, paprika_token_only]
    providers.paprika_pool_mints = [paprika_token_only, paprika_pool_only]
    providers.dex_discovery_timeout = dex_discovery_timeout
    report = providers.scan()
    assert report["available"] is True
    assert report["discovery"] == {"DEX Screener": 0 if dex_discovery_timeout else 1, "RugCheck": 2, "DexPaprika": 3}
    assert report["candidates"] == report["market_matches"] == 4
    assert sorted(providers.reports_read) == sorted(providers.mints)
    assert [token["mint"] for token in report["tokens"]] == list(reversed(providers.mints))


def test_scanner_keeps_valid_candidates_if_supplemental_discovery_is_unavailable():
    providers = PublicProviders()
    mint, = providers.mints
    providers.bad_rug_discovery = True
    providers.paprika_timeout = True
    report = providers.scan()
    assert report["available"] is True
    assert report["discovery"] == {"DEX Screener": 1, "RugCheck": 0, "DexPaprika": 0}
    assert [token["mint"] for token in report["tokens"]] == [mint]
    assert any("RugCheck" in warning for warning in report["warnings"])
    assert any("DexPaprika" in warning for warning in report["warnings"])


@pytest.mark.parametrize("field,value", [
    ("liquidity", {"usd": 30_000}),
    ("pairCreatedAt", int((NOW - timedelta(hours=1)).timestamp() * 1000)),
    ("volume", {"h24": 2_400_000}),
    ("volume", {}),
    ("marketCap", None),
    ("marketCap", 59_999),
    ("marketCap", 2_000_001),
])
def test_scanner_rejects_strict_market_boundaries_and_missing_metrics(field, value):
    providers = PublicProviders(count=2)
    rejected, eligible = providers.mints
    providers.pairs[rejected][field] = value
    providers.pairs[eligible]["marketCap"] = 60_000
    report = providers.scan()
    assert report["market_matches"] == 1
    assert rejected not in providers.reports_read
    assert [token["mint"] for token in report["tokens"]] == [eligible]


@pytest.mark.parametrize("reason", [
    "still mintable", "still freezable", "unknown freeze", "transfer hook", "lp for another pool", "unlocked lp",
    "no holders", "holders exactly 20%", "missing graph", "missing score", "linked wallets exactly 5%",
])
def test_scanner_rejects_risk_or_unverified_security_even_with_eligible_market(reason):
    providers = PublicProviders(count=2)
    rejected, eligible = providers.mints
    rug = providers.rugs[rejected]
    mint_info = providers.accounts[rejected]["data"]["parsed"]["info"]
    if reason == "still mintable":
        mint_info["mintAuthority"] = address(599)
    elif reason == "still freezable":
        mint_info["freezeAuthority"] = address(599)
    elif reason == "unknown freeze":
        del mint_info["freezeAuthority"]
    elif reason == "transfer hook":
        account = providers.accounts[rejected]
        account.update(owner=TOKEN_2022_PROGRAM, space=180)
        account["data"]["program"] = "spl-token-2022"
        mint_info["extensions"] = [{"extension": "transferHook", "state": {"programId": address(598)}}]
    elif reason == "lp for another pool":
        rug["markets"][0]["pubkey"] = address(599)
    elif reason == "unlocked lp":
        rug["markets"][0]["lp"]["lpLockedPct"] = 0
    elif reason == "no holders":
        del rug["topHolders"]
    elif reason == "holders exactly 20%":
        for holder in rug["topHolders"]:
            holder.update(amount=SUPPLY // 50, pct=2)
    elif reason == "missing graph":
        del rug["graphInsidersDetected"]
    elif reason == "missing score":
        del rug["score_normalised"]
    elif reason == "linked wallets exactly 5%":
        rug["graphInsidersDetected"] = 2
        rug["insiderNetworks"] = [{
            "id": "fixture-transfer-network", "size": 2, "type": "transfer", "activeAccounts": 2,
            "tokenAmount": SUPPLY // 20, "currentHolding": SUPPLY // 20,
        }]
    report = providers.scan()
    assert report["market_matches"] == 2
    assert [token["mint"] for token in report["tokens"]] == [eligible]


def test_scanner_keeps_low_linked_wallet_exposure_with_a_verified_graph():
    providers = PublicProviders()
    mint, = providers.mints
    providers.rugs[mint].update(graphInsidersDetected=2, insiderNetworks=[{
        "id": "fixture-transfer-network", "size": 2, "type": "transfer", "activeAccounts": 2,
        "tokenAmount": SUPPLY // 100, "currentHolding": SUPPLY // 100,
    }])
    token, = providers.scan()["tokens"]
    assert token["insiders_pct"] == 1


def test_scanner_uses_owner_balances_across_accounts_and_requires_full_supply_coverage():
    providers = PublicProviders(count=3)
    eligible, concentrated, partial = providers.mints
    # Eleven accounts for the same owner plus nine other owners make the top ten exactly 20%.
    providers.balances[concentrated][:11] = [(address(899), SUPPLY // 100)] * 11
    providers.balances[partial].pop()
    report = providers.scan()
    assert [token["mint"] for token in report["tokens"]] == [eligible]
    assert report["tokens"][0]["top10_pct"] == 10
    assert report["skipped_unverified"] == 1


@pytest.fixture
def client(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "scanner.sqlite3"),
        "SOLANA_RPC_URL": PRIVATE_RPC,
    })
    app.extensions["safe_scanner"].rug_interval = 0
    return app.test_client()


def test_scanner_page_does_not_query_providers_on_load(client, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Cargar la página no debe consultar proveedores externos.")

    monkeypatch.setattr(JsonHttp, "request_json", unexpected)
    page = client.get("/")
    assert page.status_code == 200
    assert b"Safe Top 10 (Auto-Filter)" in page.data


def test_scanner_endpoint_uses_only_public_reads_without_wallet_or_api_key(client, monkeypatch):
    providers = PublicProviders()
    mint, = providers.mints
    providers.pairs[mint] = pair(
        mint, providers.pairs[mint]["pairAddress"], created=datetime.now(timezone.utc) - timedelta(hours=2),
    )

    def request_json(_client, method, url, **kwargs):
        return providers.request_json(method, url, **kwargs)

    monkeypatch.setattr(JsonHttp, "request_json", request_json)
    response = client.get("/api/safe-top")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json["tokens"][0]["mint"] == mint
    assert providers.rpc_reads == [mint]
    assert providers.census_reads == [mint]
    assert "private-test-key" not in response.get_data(as_text=True)


def test_scanner_endpoint_returns_json_when_discovery_unavailable(client, monkeypatch):
    attempted_hosts = set()

    def failed(_http, method, url, **kwargs):
        assert method == "GET"
        attempted_hosts.add(urlsplit(url).hostname)
        raise HttpError("upstream")

    monkeypatch.setattr(JsonHttp, "request_json", failed)
    response = client.get("/api/safe-top")
    assert attempted_hosts == DISCOVERY_HOSTS
    assert response.status_code == 503
    assert response.is_json
    assert response.json["tokens"] == []
    assert response.json["discovery"] == {"DEX Screener": 0, "RugCheck": 0, "DexPaprika": 0}
    assert response.json["warnings"]
    assert "private-test-key" not in response.get_data(as_text=True)


def test_scanner_cli_exports_json_and_spreadsheet_safe_csv(tmp_path, monkeypatch):
    import scanner
    from app.services.scanner import SafeScanner

    mint = address(1)
    token = {
        "symbol": "TST", "name": "=2+2", "mint": mint, "liq": 60_000,
        "mcap": 100_000, "vol24": 12_000, "age_h": 2.0, "ratio": 0.2,
        "score": 5, "top10_pct": 10.0, "lp_locked_pct": 100.0, "insiders_pct": 0.0,
        "gmgn_url": f"https://gmgn.ai/sol/token/{mint}", "solscan_url": f"https://solscan.io/token/{mint}",
    }
    result = {
        "tokens": [token], "candidates": 1, "market_matches": 1,
        "scanned_at": NOW.isoformat(), "skipped_unverified": 0, "warnings": [],
        "available": True, "discovery": {"DEX Screener": 1, "RugCheck": 0, "DexPaprika": 0},
    }
    monkeypatch.setattr(SafeScanner, "scan", lambda _scanner: result)
    assert scanner.main(["--output-dir", str(tmp_path)]) == 0

    json_file, = tmp_path.glob("*.json")
    csv_file, = tmp_path.glob("*.csv")
    assert json.loads(json_file.read_text(encoding="utf-8-sig"))["tokens"] == [token]
    with csv_file.open(encoding="utf-8-sig", newline="") as exported:
        row, = csv.DictReader(exported)
    assert row["name"] == "'=2+2"
    assert row["gmgn_url"] == token["gmgn_url"]
    assert row["solscan_url"] == token["solscan_url"]
