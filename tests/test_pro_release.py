from solders.keypair import Keypair

from app import billing, create_app
from app.access_routes import compare_snapshots
from app.services.solana import SPL_TOKEN_PROGRAM


def test_incoming_and_closed_accounts_only_count_with_complete_data():
    token = {"mint": "example", "amount_raw": "14", "decimals": 0}
    empty = {"status": "verificado", "tokens": []}
    funded = {"status": "verificado", "tokens": [token]}
    partial = {**empty, "status": "parcial"}
    assert compare_snapshots(empty, funded)["tokens"][0]["amount"] == "14"
    assert compare_snapshots(funded, empty)["tokens"][0]["amount"] == "-14"
    assert compare_snapshots(funded, partial)["tokens"] == []
    assert compare_snapshots(None, funded)["tokens"] == []


def test_invoice_rejects_mismatches_and_credits_exactly_once(tmp_path):
    merchant, payer = (str(Keypair().pubkey()) for _ in range(2))
    app = create_app({
        "TESTING": True, "DATABASE": str(tmp_path / "billing.sqlite3"),
        "RADAR_PRO_RECIPIENT": merchant, "RADAR_PRO_USDC": 10,
    })
    with app.app_context():
        invoice = billing.create_invoice(payer)
        assert billing.create_invoice(payer)["reference"] == invoice["reference"]
        account = billing._recipient_account(merchant)
        signature = str(Keypair().sign_message(b"test receipt"))
        raw = str(invoice["raw_amount"])
        transaction = {
            "blockTime": invoice["issued_at"],
            "transaction": {
                "signatures": [signature],
                "message": {
                    "accountKeys": [
                        {"pubkey": payer, "signer": True, "writable": True},
                        {"pubkey": account, "signer": False, "writable": True},
                        {"pubkey": invoice["reference"], "signer": False, "writable": False},
                    ],
                    "instructions": [{
                        "programId": SPL_TOKEN_PROGRAM,
                        "parsed": {"type": "transferChecked", "info": {
                            "authority": payer, "destination": account, "tokenAmount": {"amount": raw},
                        }},
                    }],
                },
            },
            "meta": {"err": None, "preTokenBalances": [], "postTokenBalances": [{
                "accountIndex": 1, "mint": billing.USDC_MINT, "owner": merchant,
                "uiTokenAmount": {"amount": raw},
            }]},
        }
        assert billing.matches_invoice(transaction, invoice, signature)
        for field, value in (("wallet", merchant), ("reference", account), ("raw_amount", 1)):
            assert not billing.matches_invoice(transaction, {**invoice, field: value}, signature)
        before = billing.active_until(payer)
        assert before is None and billing.record_payment(invoice, signature)
        activated = billing.active_until(payer)
        assert billing.record_payment(invoice, signature)
        assert billing.active_until(payer) == activated
        renewal = billing.create_invoice(payer)
        assert not billing.record_payment(renewal, signature)
        assert billing.active_until(payer) == activated


def test_subscription_checkout_is_available_after_wallet_verification(tmp_path):
    merchant, payer = Keypair(), Keypair()
    app = create_app({
        "TESTING": True, "DATABASE": str(tmp_path / "checkout.sqlite3"),
        "RADAR_GATE_ENABLED": False, "RADAR_PRO_RECIPIENT": str(merchant.pubkey()),
        "RADAR_PRO_USDC": 10,
    })
    client = app.test_client()
    assert client.get("/acceso").status_code == 200
    with client.session_transaction() as session:
        csrf = session["_csrf"]
    headers = {"X-CSRF-Token": csrf}
    wallet = str(payer.pubkey())
    challenge = client.post("/acceso/reto", json={"wallet": wallet}, headers=headers).get_json()
    signed = str(payer.sign_message(challenge["message"].encode()))
    verify = client.post("/acceso/verificar", json={"wallet": wallet, "signature": signed}, headers=headers)
    assert verify.get_json() == {"ok": True, "wallet": wallet, "subscription": True}
    invoice = client.post("/pro/suscripcion", data={"csrf_token": csrf}, follow_redirects=True)
    assert invoice.status_code == 200
    assert "img" not in invoice.request.path
    assert f"solana:{merchant.pubkey()}?" in invoice.get_data(as_text=True)
    assert "Verifica tu acceso a Radar Pro." in client.get("/pro").get_data(as_text=True)
