"""Offline contract tests for the three Solana RPC methods used by the app."""

from base64 import b64encode
from decimal import Decimal

import pytest
from solders.pubkey import Pubkey

from app.model import BASE58
from app.services.http import HttpError
from app.services.metaplex import PROGRAM_ID as METAPLEX_PROGRAM, SLICE_LENGTH, metadata_address
from app.services.solana import (
    ACCOUNT,
    LARGEST,
    MAX_U64,
    METAPLEX,
    SPL_TOKEN_PROGRAM,
    SUPPLY,
    TOKEN_2022_PROGRAM,
    Solana,
    SolanaError,
)


MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
AUTHORITY = "11111111111111111111111111111112"
SLOT = 300_123_456
RPC_URL = "https://rpc.example.invalid/?api-key=secret-test-value"


def rpc_result(value, *, slot=SLOT):
    return {"jsonrpc": "2.0", "id": 1, "result": {"context": {"slot": slot}, "value": value}}


def balances(amounts, *, decimals=2):
    return [
        {"address": "1" * 31 + BASE58[index], "amount": str(amount), "decimals": decimals}
        for index, amount in enumerate(amounts, 1)
    ]


class OfflineRpc:
    def __init__(self):
        self.info = {
            "isInitialized": True,
            "supply": "1000",
            "decimals": 2,
            "mintAuthority": AUTHORITY,
            "freezeAuthority": None,
        }
        self.parsed = {"type": "mint", "info": self.info}
        self.data = {"program": "spl-token", "space": 82, "parsed": self.parsed}
        self.account = {"owner": SPL_TOKEN_PROGRAM, "executable": False, "data": self.data}
        self.responses = {
            ACCOUNT: rpc_result(self.account),
            SUPPLY: rpc_result({"amount": "1000", "decimals": 2}),
            LARGEST: rpc_result(balances(range(4, 49, 4))),
        }
        self.metaplex = rpc_result(None)
        self.calls = []

    def request_json(self, method, url, *, payload):
        self.calls.append((method, url, payload))
        if payload["method"] == ACCOUNT and payload["params"][1].get("encoding") == "base64":
            response = self.metaplex
        else:
            response = self.responses[payload["method"]]
        if isinstance(response, Exception):
            raise response
        return response

    def token_2022(self, extensions):
        self.account["owner"] = TOKEN_2022_PROGRAM
        self.data.update(program="spl-token-2022", space=250)
        self.info["extensions"] = extensions

    def supply(self, amount, *, slot=SLOT):
        self.responses[SUPPLY] = rpc_result({"amount": amount, "decimals": 2}, slot=slot)

    def fetch(self, mint=MINT):
        return Solana(RPC_URL, self).fetch(mint)


@pytest.fixture
def rpc():
    return OfflineRpc()


def test_uses_three_read_only_methods_and_the_ten_largest_balances(rpc):
    metrics, accounts, audit, notes = rpc.fetch(f" {MINT} ")

    assert [(method, url, body["method"]) for method, url, body in rpc.calls] == [
        ("POST", RPC_URL, ACCOUNT), ("POST", RPC_URL, SUPPLY), ("POST", RPC_URL, LARGEST),
        ("POST", RPC_URL, ACCOUNT),
    ]
    assert [body["params"] for _, _, body in rpc.calls] == [
        [MINT, {"commitment": "finalized", "encoding": "jsonParsed"}],
        [MINT, {"commitment": "finalized"}],
        [MINT, {"commitment": "finalized"}],
        [metadata_address(MINT), {"commitment": "finalized", "encoding": "base64",
                                  "dataSlice": {"offset": 0, "length": 115}, "minContextSlot": SLOT}],
    ]
    assert metrics["mint"]["value"] == MINT
    assert metrics["token_program"]["value"] == "SPL Token"
    assert metrics["token_program_id"]["value"] == SPL_TOKEN_PROGRAM
    assert metrics["supply"]["value"] == "10"
    assert metrics["decimals"]["value"] == 2
    assert metrics["mint_authority"]["value"] == AUTHORITY
    assert metrics["freeze_authority"]["status"] == "verificado"
    assert metrics["freeze_authority"]["value"] is None
    assert metrics["top10_pct"]["value"] == "30"
    assert metrics["largest_pct"]["value"] == "4.8"
    assert metrics["largest_accounts"]["value"] == 12
    assert accounts[0]["amount_raw"] == "48"
    assert accounts[0]["amount"] == "0.48"
    assert accounts[0]["percentage"] == "4.8"
    assert all(row["observed_at"].endswith("Z") for row in accounts)
    assert audit["concentration"]["supply_raw"] == "1000"
    assert audit["concentration"]["top10_raw"] == "300"
    assert audit["concentration"]["account_count"] == 10
    assert audit[LARGEST]["slot"] == SLOT
    assert audit[METAPLEX]["error"] == "not_found"
    assert "secret-test-value" not in repr((metrics, accounts, audit, notes))


def test_u64_supply_and_sub_float_threshold_differences_remain_precise(rpc):
    supply = MAX_U64
    top10 = supply * 40 // 100 + 1
    largest = supply * 10 // 100 + 1
    remaining, remainder = divmod(top10 - largest, 9)
    amounts = [1, largest, remaining + remainder] + [remaining] * 8
    rpc.info["supply"] = str(supply)
    rpc.supply(str(supply))
    rpc.responses[LARGEST] = rpc_result(balances(amounts))

    metrics, accounts, audit, _ = rpc.fetch()

    assert metrics["supply_raw"]["value"] == "18446744073709551615"
    assert metrics["supply"]["value"] == "184467440737095516.15"
    assert Decimal(metrics["top10_pct"]["value"]) > Decimal("40")
    assert Decimal(metrics["largest_pct"]["value"]) > Decimal("10")
    assert audit["concentration"]["top10_raw"] == str(top10)
    assert audit["concentration"]["largest_raw"] == str(largest)
    assert accounts[0]["amount_raw"] == str(largest)


@pytest.mark.parametrize("value", ["", "0" * 32, "1" * 31, "1" * 33, "A" * 45, None])
def test_rejects_invalid_mint_before_network(rpc, value):
    with pytest.raises(SolanaError) as error:
        rpc.fetch(value)
    assert error.value.code == "invalid_mint"
    assert not rpc.calls


@pytest.mark.parametrize(
    ("value", "code"),
    [
        (None, "not_found"),
        ({"owner": "11111111111111111111111111111111"}, "not_mint"),
        ({"owner": SPL_TOKEN_PROGRAM, "data": {"parsed": {"type": "account"}}}, "not_mint"),
        ({"owner": SPL_TOKEN_PROGRAM, "data": {"parsed": {"type": "multisig"}}}, "not_mint"),
        ({"owner": SPL_TOKEN_PROGRAM, "data": ["ABCD", "base64"]}, "invalid_response"),
    ],
)
def test_distinguishes_missing_mints_non_mints_and_uninterpretable_data(rpc, value, code):
    rpc.responses[ACCOUNT] = rpc_result(value)

    with pytest.raises(SolanaError) as error:
        rpc.fetch()
    assert error.value.code == code
    assert len(rpc.calls) == 1


def test_missing_authority_does_not_look_like_explicit_absence(rpc):
    del rpc.info["mintAuthority"]
    metrics, _, _, _ = rpc.fetch()
    assert metrics["mint_authority"]["value"] is None
    assert metrics["mint_authority"]["status"] == "no disponible"
    assert metrics["freeze_authority"]["value"] is None
    assert metrics["freeze_authority"]["status"] == "verificado"


def test_zero_supply_is_real_and_ratios_are_unavailable(rpc):
    rpc.info["supply"] = "0"
    rpc.supply("0")
    rpc.responses[LARGEST] = rpc_result([])

    metrics, accounts, audit, notes = rpc.fetch()

    assert metrics["supply"]["value"] == "0"
    assert metrics["supply"]["status"] == "verificado"
    assert metrics["top10_pct"]["value"] is None
    assert metrics["largest_pct"]["status"] == "no disponible"
    assert "concentration" not in audit
    assert not accounts
    assert any("suministro total es cero" in note for note in notes)


@pytest.mark.parametrize("code", ["rate_limited", "timeout", "invalid_json"])
def test_supply_failure_uses_partial_getaccountinfo_evidence(rpc, code):
    rpc.responses[SUPPLY] = HttpError(code)

    metrics, _, audit, _ = rpc.fetch()

    assert metrics["supply"]["value"] == "10"
    assert metrics["supply"]["status"] == "parcial"
    assert metrics["supply"]["provider"].endswith(ACCOUNT)
    assert metrics["top10_pct"]["status"] == "parcial"
    assert audit[SUPPLY]["error"] == code


@pytest.mark.parametrize("code", ["rate_limited", "timeout", "invalid_json"])
def test_critical_account_transport_failure_surfaces_sanitized_code(rpc, code):
    rpc.responses[ACCOUNT] = HttpError(code)

    with pytest.raises(SolanaError) as error:
        rpc.fetch()
    assert error.value.code == code
    assert "secret-test-value" not in str(error.value)
    assert len(rpc.calls) == 1


def test_rpc_error_message_does_not_echo_upstream_payload(rpc):
    rpc.responses[ACCOUNT] = {
        "jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": RPC_URL},
    }
    with pytest.raises(SolanaError) as error:
        rpc.fetch()
    assert error.value.code == "rpc_error"
    assert RPC_URL not in str(error.value)


@pytest.mark.parametrize("bad_slot", [None, True, "12", -1, MAX_U64 + 1])
def test_rejects_unusable_rpc_slot(rpc, bad_slot):
    rpc.responses[ACCOUNT] = rpc_result(rpc.account, slot=bad_slot)
    with pytest.raises(SolanaError) as error:
        rpc.fetch()
    assert error.value.code == "invalid_response"


@pytest.mark.parametrize("amount", ["01", "-1", "+1", "1e2", "１", str(MAX_U64 + 1), 1, 1.0, True])
def test_requires_canonical_u64_amount_strings(rpc, amount):
    rpc.info["supply"] = amount
    rpc.supply(amount)

    metrics, _, audit, _ = rpc.fetch()

    assert metrics["supply_raw"]["value"] is None
    assert metrics["largest_pct"]["value"] is None
    assert audit[SUPPLY]["error"] == "invalid_response"


@pytest.mark.parametrize(("slot", "supply"), [(SLOT, None), (SLOT + 1, "2000"), (SLOT - 1, "1000")])
def test_conflicting_supply_snapshots_withhold_concentration(rpc, slot, supply):
    rpc.supply("2000", slot=slot)

    metrics, accounts, audit, _ = rpc.fetch()

    assert metrics["supply_raw"]["value"] == supply
    assert metrics["top10_pct"]["value"] is None
    assert all(row["percentage"] is None for row in accounts)
    assert "concentration" not in audit


def test_invalid_and_duplicate_balance_rows_prevent_aggregation(rpc):
    rows = balances([1, 25, 100, 4, 5])
    rows[0]["amount"] = str(MAX_U64 + 1)
    rows[3]["decimals"] = True
    rows[4]["address"] = rows[1]["address"]
    rpc.responses[LARGEST] = rpc_result(rows)

    metrics, accounts, audit, _ = rpc.fetch()

    assert [account["amount_raw"] for account in accounts] == ["100"]
    assert accounts[0]["status"] == "parcial"
    assert audit[LARGEST]["rows_rejected"] == 4
    assert metrics["top10_pct"]["value"] is None


def test_rejects_more_than_twenty_largest_accounts(rpc):
    rpc.responses[LARGEST] = rpc_result(balances(range(1, 22)))

    metrics, accounts, audit, _ = rpc.fetch()

    assert not accounts
    assert metrics["largest_accounts"]["status"] == "no disponible"
    assert audit[LARGEST]["error"] == "invalid_response"


def test_positive_supply_and_empty_accounts_do_not_claim_zero_concentration(rpc):
    rpc.responses[LARGEST] = rpc_result([])

    metrics, _, _, _ = rpc.fetch()

    assert metrics["largest_accounts"]["value"] == 0
    assert metrics["top10_pct"]["value"] is None


def test_balances_above_total_never_claim_concentration_over_one_hundred(rpc):
    rpc.responses[LARGEST] = rpc_result(balances([600, 401]))

    metrics, accounts, audit, _ = rpc.fetch()

    assert len(accounts) == 2
    assert all(account["percentage"] is None for account in accounts)
    assert metrics["largest_pct"]["value"] is None
    assert "concentration" not in audit


def metadata_extensions(*, pointed_to=MINT, stated_mint=MINT):
    return [
        {"extension": "metadataPointer", "state": {"metadataAddress": pointed_to}},
        {"extension": "tokenMetadata", "state": {
            "mint": stated_mint, "name": "Ejemplo", "symbol": "EJ", "uri": "https://example.invalid/data",
        }},
    ]


def test_token_2022_verifies_self_contained_metadata_and_retains_coverage_gaps(rpc):
    rpc.token_2022(metadata_extensions() + [{"extension": "transferHook", "state": {}}])

    metrics, _, audit, _ = rpc.fetch()

    assert metrics["token_program"]["value"] == "Token-2022"
    assert metrics["name"]["value"] == "Ejemplo"
    assert metrics["name"]["status"] == "verificado"
    assert metrics["symbol"]["value"] == "EJ"
    assert metrics["uninterpreted_extensions"]["value"] == ["transferHook"]
    assert metrics["uninterpreted_extensions"]["status"] == "parcial"
    assert audit[ACCOUNT]["metadata"]["metadataAddress"] == MINT
    assert len(rpc.calls) == 3
    assert all("https://example.invalid/data" not in url for _, url, _ in rpc.calls)
    assert "uri" not in audit[ACCOUNT]["metadata"]


@pytest.mark.parametrize("fields", [{"pointed_to": AUTHORITY}, {"stated_mint": AUTHORITY}])
def test_token_2022_does_not_verify_external_or_mismatched_metadata(rpc, fields):
    rpc.token_2022(metadata_extensions(**fields))
    metrics, _, _, _ = rpc.fetch()
    assert metrics["name"]["value"] is None
    assert metrics["symbol"]["status"] == "no disponible"
    assert "tokenMetadata" in metrics["uninterpreted_extensions"]["value"]


@pytest.mark.parametrize("extension", ["confidentialMintBurn", "unparseableExtension"])
def test_opaque_token_2022_supply_and_concentration_are_unavailable(rpc, extension):
    rpc.token_2022([{"extension": extension}])
    metrics, accounts, _, _ = rpc.fetch()
    assert metrics["supply_raw"]["status"] == "parcial"
    assert metrics["supply"]["value"] is None
    assert metrics["top10_pct"]["value"] is None
    assert all(account["percentage"] is None for account in accounts)


@pytest.mark.parametrize(
    ("mint", "owner"),
    [
        ("So11111111111111111111111111111111111111112", SPL_TOKEN_PROGRAM),
        ("9pan9bMn5HatX4EJdBwg9VgCa7Uz5HL8N1m5D3NdXejP", TOKEN_2022_PROGRAM),
    ],
)
def test_wrapped_sol_raw_supply_is_unfit_for_concentration(rpc, mint, owner):
    rpc.account["owner"] = owner
    rpc.info["supply"] = "0"
    rpc.supply("0")

    metrics, accounts, audit, notes = rpc.fetch(mint)

    assert metrics["supply_raw"]["value"] == "0"
    assert metrics["supply"]["value"] is None
    assert metrics["top10_pct"]["value"] is None
    assert accounts[0]["amount_raw"] == "48"
    assert "concentration" not in audit
    assert any("Wrapped SOL" in note for note in notes)


def borsh_text(value, limit):
    padded = value.ljust(limit, b"\0")
    return len(padded).to_bytes(4, "little") + padded


def metaplex_account(owner=METAPLEX_PROGRAM, state_key=4, mint=MINT, name=b"Ejemplo", symbol=b"EJ", truncate=False):
    raw = bytes([state_key]) + bytes(Pubkey.from_string(AUTHORITY)) + bytes(Pubkey.from_string(mint))
    raw += borsh_text(name, 32) + borsh_text(symbol, 10)
    if truncate:
        raw = raw[:-1]
    return {"owner": owner, "executable": False, "data": [b64encode(raw).decode("ascii"), "base64"]}


def test_classic_mint_verifies_bounded_metaplex_metadata(rpc):
    rpc.metaplex = rpc_result(metaplex_account(name="Peñón".encode("utf-8")), slot=SLOT + 1)

    metrics, _, audit, _ = rpc.fetch()

    assert metrics["name"]["value"] == "Peñón"
    assert metrics["symbol"]["value"] == "EJ"
    assert metrics["symbol"]["status"] == "verificado"
    assert METAPLEX in metrics["symbol"]["provider"]
    record = audit[METAPLEX]
    assert record["slot"] == SLOT + 1
    assert record["mint"] == MINT
    assert record["program_id"] == METAPLEX_PROGRAM
    assert record["name"] == "Peñón"
    assert "data" not in record
    assert rpc.calls[-1][2]["params"][1]["dataSlice"]["length"] == SLICE_LENGTH == 115


@pytest.mark.parametrize("hostname", [
    "api.mainnet.solana.com", "api.mainnet-beta.solana.com", "public-solana-mainnet.rpcnode.dev",
])
def test_public_rpc_with_known_restriction_skips_largest_and_still_reads_metaplex(rpc, hostname):
    rpc.metaplex = rpc_result(metaplex_account())

    metrics, accounts, audit, notes = Solana(f"https://{hostname}/", rpc).fetch(MINT)

    assert [body["method"] for _, _, body in rpc.calls] == [ACCOUNT, SUPPLY, ACCOUNT]
    assert rpc.calls[-1][2]["params"][0] == metadata_address(MINT)
    assert metrics["name"]["value"] == "Ejemplo"
    assert metrics["supply"]["value"] == "10"
    assert metrics["top10_pct"]["status"] == "no disponible"
    assert metrics["largest_accounts"]["value"] is None
    assert not accounts
    assert audit[LARGEST]["error"] == "unsupported_public_rpc"
    assert audit[LARGEST]["observed_at"].endswith("Z")
    assert any("RPC público configurado" in note and LARGEST in note for note in notes)


@pytest.mark.parametrize("url", [
    "https://api.mainnet.solana.com.example.invalid", "https://public-solana-mainnet.rpcnode.dev?key=test",
])
def test_other_rpc_endpoints_still_query_largest(rpc, url):
    metrics, _, _, _ = Solana(url, rpc).fetch(MINT)
    assert LARGEST in [body["method"] for _, _, body in rpc.calls]
    assert metrics["top10_pct"]["value"] == "30"


@pytest.mark.parametrize(
    "fields",
    [
        {"owner": SPL_TOKEN_PROGRAM},
        {"state_key": 1},
        {"mint": AUTHORITY},
        {"name": b"X" * 33},
        {"name": b"\xff"},
        {"symbol": b"F\0OO"},
        {"truncate": True},
    ],
)
def test_invalid_metaplex_metadata_leaves_core_analysis_intact(rpc, fields):
    rpc.metaplex = rpc_result(metaplex_account(**fields))

    metrics, _, audit, _ = rpc.fetch()

    assert metrics["name"]["value"] is None
    assert metrics["symbol"]["status"] == "no disponible"
    assert metrics["supply"]["value"] == "10"
    assert metrics["top10_pct"]["value"] == "30"
    assert audit[METAPLEX]["error"] == "invalid_metadata"


def test_overlong_borsh_length_is_rejected_inside_the_rpc_slice(rpc):
    metadata = metaplex_account()
    header = bytes([4]) + bytes(Pubkey.from_string(AUTHORITY)) + bytes(Pubkey.from_string(MINT))
    corrupted = header + (2**32 - 1).to_bytes(4, "little") + b"X" * 46
    metadata["data"][0] = b64encode(corrupted).decode("ascii")
    rpc.metaplex = rpc_result(metadata)

    metrics, _, audit, _ = rpc.fetch()

    assert len(corrupted) == SLICE_LENGTH
    assert metrics["name"]["status"] == "no disponible"
    assert audit[METAPLEX]["error"] == "invalid_metadata"


def test_optional_metaplex_timeout_preserves_core_metrics(rpc):
    rpc.metaplex = HttpError("timeout")

    metrics, _, audit, notes = rpc.fetch()

    assert metrics["name"]["value"] is None
    assert metrics["top10_pct"]["value"] == "30"
    assert audit[METAPLEX]["error"] == "timeout"
    assert any("Metaplex" in note for note in notes)
