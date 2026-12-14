"""Discovery must resolve largest holders, score observable activity and group by shared tokens."""

from solders.keypair import Keypair

from app import create_app
from app.services.solana import (
    ACCOUNT,
    BALANCE,
    LARGEST,
    PROGRAM_ACCOUNTS,
    SIGNATURES,
    SPL_TOKEN_PROGRAM,
    TOKEN_2022_PROGRAM,
    TOKENS_BY_OWNER,
    Solana,
    _activity_score,
    _group_wallets,
)


def key():
    return str(Keypair().pubkey())


def rpc_result(value, slot=300_000_000):
    return {"jsonrpc": "2.0", "id": 1, "result": {"context": {"slot": slot}, "value": value}}


class DiscoveryRpc:
    def __init__(self):
        self.block_largest = False
        self.mint = key()
        self.mints = [key() for _ in range(4)]
        self.owners = [key(), key(), key()]
        self.token_accounts = [key(), key(), key()]
        self.lamports = {
            self.owners[0]: 5_000_000_000,
            self.owners[1]: 2_000_000_000,
            self.owners[2]: 500_000_000,
        }
        self.tokens = {
            self.owners[0]: [self.mints[0], self.mints[1], self.mints[2]],
            self.owners[1]: [self.mints[0], self.mints[1]],
            self.owners[2]: [self.mints[3]],
        }
        self.signatures = {
            self.owners[0]: 100,
            self.owners[1]: 40,
            self.owners[2]: 3,
        }
        amounts = ["300", "200", "100"]
        self.largest = [
            {"address": account, "amount": amount, "decimals": 2}
            for account, amount in zip(self.token_accounts, amounts)
        ]

    def request_json(self, method, url, *, payload):
        call = payload["method"]
        params = payload["params"]
        if call == LARGEST:
            if self.block_largest:
                return {"jsonrpc": "2.0", "id": 1,
                        "error": {"code": -32602, "message": "Request blocked"}}
            return rpc_result(self.largest)
        if call == PROGRAM_ACCOUNTS:
            entries = []
            if params[0] == TOKEN_2022_PROGRAM:
                for account, owner, amount in zip(
                        self.token_accounts, self.owners, ["300", "200", "100"]):
                    entries.append({
                        "pubkey": account,
                        "account": {
                            "owner": TOKEN_2022_PROGRAM,
                            "executable": False,
                            "data": {"program": "spl-token-2022", "parsed": {
                                "type": "account",
                                "info": {
                                    "mint": self.mint,
                                    "owner": owner,
                                    "tokenAmount": {"amount": amount, "decimals": 2,
                                                    "uiAmountString": "1"},
                                },
                            }},
                        },
                    })
            return rpc_result(entries)
        if call == ACCOUNT:
            owner = self.owners[self.token_accounts.index(params[0])]
            parsed = {"type": "account", "info": {"mint": self.mint, "owner": owner}}
            account = {"owner": SPL_TOKEN_PROGRAM, "executable": False,
                       "data": {"program": "spl-token", "parsed": parsed}}
            return rpc_result(account)
        if call == BALANCE:
            return rpc_result(self.lamports[params[0]])
        if call == TOKENS_BY_OWNER:
            owner, program = params[0], params[1]["programId"]
            entries = []
            if program == SPL_TOKEN_PROGRAM:
                for mint in self.tokens[owner]:
                    entries.append({
                        "pubkey": key(),
                        "account": {
                            "owner": SPL_TOKEN_PROGRAM,
                            "executable": False,
                            "data": {"program": "spl-token", "parsed": {
                                "type": "account",
                                "info": {
                                    "mint": mint,
                                    "owner": owner,
                                    "tokenAmount": {"amount": "100", "decimals": 2, "uiAmountString": "1"},
                                },
                            }},
                        },
                    })
            return rpc_result(entries)
        if call == SIGNATURES:
            count = self.signatures.get(params[0], 0)
            entries = [
                {"signature": f"sig{index}", "slot": 1, "blockTime": 1_700_000_000 + index,
                 "err": {"InstructionError": [0, "Custom"] } if index == 0 else None}
                for index in range(count)
            ]
            return {"jsonrpc": "2.0", "id": 1, "result": entries}
        raise AssertionError(f"unexpected RPC method: {call}")


def make_solana():
    return Solana("https://rpc.example.invalid/", DiscoveryRpc())


def test_discover_groups_scores_and_clusters_by_shared_mints():
    rpc = DiscoveryRpc()
    result = Solana("https://rpc.example.invalid/", rpc).discover_groups(rpc.mint)

    assert result["mint"] == rpc.mint
    assert result["holders_examined"] == 3
    assert [wallet["address"] for wallet in result["wallets"]] == rpc.owners
    scores = [wallet["score"] for wallet in result["wallets"]]
    assert scores[0] > scores[1] > scores[2]
    assert all(0 <= score <= 100 for score in scores)
    assert result["wallets"][0]["recent_txs"] == 100
    assert result["wallets"][0]["failed_txs"] == 1
    assert result["wallets"][0]["token_accounts"] == 3
    assert result["wallets"][0]["last_activity"] is not None
    assert result["status"] == "verificado"

    assert len(result["groups"]) == 2
    first, second = result["groups"]
    assert first["label"] == "Grupo A"
    assert first["members"] == rpc.owners[:2]
    assert first["common_mints"] == sorted(rpc.mints[:2])
    assert second["members"] == rpc.owners[2:]


def test_discover_via_scan_when_largest_accounts_blocked():
    rpc = DiscoveryRpc()
    rpc.block_largest = True
    result = Solana("https://rpc.example.invalid/", rpc).discover_groups(rpc.mint)

    assert result["holders_examined"] == 3
    assert [wallet["address"] for wallet in result["wallets"]] == rpc.owners
    assert result["groups"][0]["members"] == rpc.owners[:2]


def test_activity_score_bounds():
    assert _activity_score(None, 0, 0) == 0
    assert _activity_score("1000", 50, 100) == 100
    assert _activity_score("1", 10, 10) > _activity_score("1", 0, 0)


def test_group_wallets_singletons_and_empty():
    assert _group_wallets([]) == []
    groups = _group_wallets([{"address": "a", "score": 10, "sol": None, "mints": ["m1"]}])
    assert groups[0]["label"] == "Grupo A"
    assert groups[0]["members"] == ["a"]


def test_discovery_form_renders_on_wallets_page(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "discovery.sqlite3")})
    with app.test_client() as client:
        page = client.get("/billeteras")
    assert page.status_code == 200
    assert "Descubrir grupos desde un token".encode() in page.data
    assert "/descubrir".encode() in page.data


class StubAnalyzer:
    def __init__(self):
        self.limits = []

    def discover(self, mint, holder_limit=12):
        self.limits.append(holder_limit)
        return {
            "mint": mint, "status": "verificado", "observed_at": "2026-12-14T00:00:00Z",
            "holders_examined": 0, "wallets": [], "groups": [], "notes": [],
        }


def test_discovery_limit_depends_on_plan(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "discovery-plan.sqlite3")})
    stub = StubAnalyzer()
    app.extensions["analyzer"] = stub
    mint = key()
    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_csrf"] = "tok"
        basic = client.post("/descubrir", data={"csrf_token": "tok", "mint": mint})
        assert basic.status_code == 200
        assert stub.limits == [5]
        with client.session_transaction() as session:
            session["pro_wallet"] = key()
        pro = client.post("/descubrir", data={"csrf_token": "tok", "mint": mint})
        assert pro.status_code == 200
        assert stub.limits == [5, 12]
