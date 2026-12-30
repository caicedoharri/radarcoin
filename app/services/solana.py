"""Read-only normalization of mint and token account data from Solana JSON-RPC."""

import math
import re
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from itertools import islice
from urllib.parse import urlsplit

from solders.pubkey import Pubkey

from app.model import decimal_text, metric, parse_mint, utc_now
from app.services.http import HttpError
from app.services.metaplex import PROGRAM_ID as METAPLEX_PROGRAM_ID, SLICE_LENGTH, metadata_address, read_metadata


SPL_TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
TOKEN_PROGRAMS = {SPL_TOKEN_PROGRAM: "SPL Token", TOKEN_2022_PROGRAM: "Token-2022"}
NATIVE_MINTS = {
    "So11111111111111111111111111111111111111112",
    "9pan9bMn5HatX4EJdBwg9VgCa7Uz5HL8N1m5D3NdXejP",
}
COMMITMENT = "finalized"
MAX_U64 = 2**64 - 1
MAX_WALLETS = 5
SOL_DECIMALS = 9
UNAVAILABLE = "no disponible"
ACCOUNT = "getAccountInfo"
SUPPLY = "getTokenSupply"
LARGEST = "getTokenLargestAccounts"
BALANCE = "getBalance"
TOKENS_BY_OWNER = "getTokenAccountsByOwner"
SIGNATURES = "getSignaturesForAddress"
PROGRAM_ACCOUNTS = "getProgramAccounts"
SCAN_MAX_ACCOUNTS = 5000
PUBLIC_HOSTS_WITHOUT_LARGEST = frozenset({
    "api.mainnet.solana.com", "api.mainnet-beta.solana.com", "public-solana-mainnet.rpcnode.dev",
})
METAPLEX = "Metaplex MetadataV1"
EXTENSION_UNKNOWN = "Extensiones sin decodificar"


class SolanaError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _provider(method):
    return f"Solana RPC · {method}"


def _amount(value):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        raw = int(value)
        if raw <= MAX_U64:
            return raw
    return None


def _decimals(value):
    return value if type(value) is int and 0 <= value <= 255 else None


def _address(value):
    if isinstance(value, str):
        try:
            if parse_mint(value) == value:
                return value
        except ValueError:
            pass
    return None


def _token_amount(raw, decimals):
    if raw is not None and decimals is not None:
        return decimal_text(Decimal(raw).scaleb(-decimals))
    return None


def _wallet_token_row(entry, owner, program_id):
    try:
        account = entry["account"]
        parsed = account["data"]["parsed"]
        info = parsed["info"]
        balance = info["tokenAmount"]
        address = _address(entry["pubkey"])
        mint = _address(info["mint"])
        raw = _amount(balance["amount"])
        decimals = _decimals(balance["decimals"])
        if (account["owner"] != program_id or account.get("executable", False) is not False
                or parsed["type"] != "account" or info["owner"] != owner
                or address is None or mint is None or raw is None or decimals is None):
            return None
    except (KeyError, TypeError):
        return None
    return address, mint, raw, decimals


def _wallet_tokens(entries, owner, program_id):
    seen = {}
    duplicates = set()
    rejected = 0
    for entry in entries:
        row = _wallet_token_row(entry, owner, program_id)
        if row is None:
            rejected += 1
            continue
        address, mint, raw, decimals = row
        if address in seen:
            duplicates.add(address)
            rejected += 1
            continue
        seen[address] = (mint, raw, decimals)

    totals = {}
    inconsistent = set()
    for address, (mint, raw, decimals) in seen.items():
        if address in duplicates:
            rejected += 1
            continue
        total, previous_decimals, accounts = totals.get(mint, (0, decimals, 0))
        total += raw
        if decimals != previous_decimals or total > MAX_U64:
            inconsistent.add(mint)
        totals[mint] = (total, previous_decimals, accounts + 1)

    tokens = []
    for mint, (total, decimals, accounts) in sorted(totals.items()):
        if mint in inconsistent:
            rejected += accounts
            continue
        tokens.append({
            "mint": mint,
            "amount_raw": str(total),
            "amount": _token_amount(total, decimals),
            "decimals": decimals,
            "accounts": accounts,
        })
    return tokens, rejected


def _percentage(raw, supply):
    # The exact integers used here are retained in the report's audit record.
    with localcontext() as context:
        context.prec = 48
        return decimal_text(Decimal(raw * 100) / Decimal(supply))


def _metadata_text(value, limit):
    if isinstance(value, str) and 0 < len(value) <= limit and value.isprintable():
        return value if value.strip() else None
    return None


def _extensions(info, space, mint):
    raw = info.get("extensions", [])
    if not isinstance(raw, list) or len(raw) > 64:
        return [EXTENSION_UNKNOWN], [EXTENSION_UNKNOWN], {}
    if not raw and (type(space) is not int or space != 82):
        return [EXTENSION_UNKNOWN], [EXTENSION_UNKNOWN], {}

    entries = {}
    duplicates = set()
    for entry in raw:
        name = entry.get("extension") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9]{0,47}", name):
            entries[EXTENSION_UNKNOWN] = None
            continue
        if name in entries:
            duplicates.add(name)
        entries[name] = entry.get("state")

    interpreted = set()
    metadata = {}
    pointer = entries.get("metadataPointer")
    if "metadataPointer" not in duplicates and isinstance(pointer, dict):
        if pointer.get("metadataAddress") == mint:
            interpreted.add("metadataPointer")
            data = entries.get("tokenMetadata")
            if "tokenMetadata" not in duplicates and isinstance(data, dict):
                if data.get("mint") == mint:
                    metadata = {
                        "name": _metadata_text(data.get("name"), 100),
                        "symbol": _metadata_text(data.get("symbol"), 32),
                    }
                    if all(metadata.values()):
                        interpreted.add("tokenMetadata")
    return sorted(entries), sorted(set(entries) - interpreted), metadata


def _activity_score(sol_amount, token_accounts, signatures):
    """Transparent 0-100 activity score from public, observable data only."""
    sol_points = 0.0
    if sol_amount is not None:
        try:
            sol_points = min(30.0, math.log1p(float(Decimal(str(sol_amount)))) * 6)
        except (ValueError, OverflowError):
            sol_points = 0.0
    tx_points = min(signatures, 100) / 100 * 40
    diversity_points = min(token_accounts, 50) / 50 * 30
    return int(round(tx_points + diversity_points + sol_points))


def _group_wallets(wallets):
    """Greedy grouping by shared token mints (Jaccard >= 0.25 or >= 2 shared mints)."""
    buckets = []
    for wallet in wallets:
        mints = set(wallet["mints"])
        placed = False
        for bucket in buckets:
            union = set().union(*(member["mints"] for member in bucket)) if bucket else set()
            shared = len(mints & union)
            jaccard = shared / len(mints | union) if (mints | union) else 0.0
            if shared >= 2 or jaccard >= 0.25:
                bucket.append(wallet)
                placed = True
                break
        if not placed:
            buckets.append([wallet])
    groups = []
    for index, bucket in enumerate(buckets):
        if len(bucket) > 1:
            common = set(bucket[0]["mints"])
            for member in bucket[1:]:
                common &= set(member["mints"])
        else:
            common = set(bucket[0]["mints"])
        total_sol = sum(
            (Decimal(str(member["sol"])) for member in bucket if member["sol"] is not None),
            Decimal(0),
        )
        groups.append({
            "label": f"Grupo {chr(65 + index) if index < 26 else index + 1}",
            "members": [member["address"] for member in bucket],
            "member_count": len(bucket),
            "avg_score": int(round(sum(member["score"] for member in bucket) / len(bucket))),
            "common_mints": sorted(common)[:10],
            "total_sol": decimal_text(total_sol),
        })
    return groups


class Solana:
    def __init__(self, url, http):
        self.url = url
        self.http = http

    def _rpc(self, method, address, *, program_filter=None, with_context=True, **options):
        params = [address]
        if program_filter is not None:
            params.append({"programId": program_filter})
        params.append({"commitment": COMMITMENT, **options})
        try:
            reply = self.http.request_json(
                "POST",
                self.url,
                payload={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": method,
                    "params": params,
                },
            )
        except HttpError as exc:
            friendly = {
                "rate_limited": "El RPC de Solana ha limitado temporalmente las solicitudes.",
                "429": "El RPC de Solana ha limitado temporalmente las solicitudes.",
                "limit": "Se alcanzó el límite local de solicitudes RPC. Vuelve a intentarlo en unos segundos.",
                "timeout": "El RPC de Solana no respondió a tiempo.",
                "invalid_json": "El RPC de Solana devolvió JSON inválido.",
                "too_large": "La respuesta del RPC excedió el tamaño permitido.",
            }
            raise SolanaError(
                exc.code,
                friendly.get(str(exc.code), "No se pudo obtener respuesta del RPC de Solana."),
            ) from None

        if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0":
            raise SolanaError("invalid_response", "El RPC de Solana devolvió una respuesta inesperada.")
        if reply.get("error") is not None:
            raise SolanaError("rpc_error", "El RPC de Solana no pudo completar la consulta.")
        if type(reply.get("id")) is not int or reply["id"] != 1:
            raise SolanaError("invalid_response", "El RPC de Solana devolvió un identificador inesperado.")

        result = reply.get("result")
        if not with_context:
            return result
        context = result.get("context") if isinstance(result, dict) else None
        slot = context.get("slot") if isinstance(context, dict) else None
        if type(slot) is not int or not 0 <= slot <= MAX_U64 or "value" not in result:
            raise SolanaError("invalid_response", "La respuesta de Solana carece de contexto válido.")
        return result["value"], {"slot": slot, "observed_at": utc_now()}

    def transaction(self, signature):
        return self._rpc(
            "getTransaction", signature, with_context=False,
            encoding="jsonParsed", maxSupportedTransactionVersion=0,
        )

    def mint_accounts(self, mints):
        value, _ = self._rpc("getMultipleAccounts", mints, encoding="jsonParsed")
        if not isinstance(value, list) or len(value) != len(mints):
            raise SolanaError("invalid_response", "El RPC devolvió un lote de cuentas inesperado.")
        return value

    def holder_balances(self, mint, program, supply):
        mint_bytes = bytes(Pubkey.from_string(mint))
        state_filter = {"dataSize": 165} if program == SPL_TOKEN_PROGRAM else "tokenAccountState"
        entries, _ = self._rpc(
            PROGRAM_ACCOUNTS, program, encoding="base64", withContext=True,
            filters=[{"memcmp": {"offset": 0, "bytes": mint}}, state_filter],
            dataSlice={"offset": 0, "length": 72},
        )
        invalid = "El RPC devolvió un censo de cuentas inválido o incompleto."
        if not isinstance(entries, list):
            raise SolanaError("invalid_response", invalid)

        balances = {}
        accounts = set()
        for entry in entries:
            try:
                address = _address(entry["pubkey"])
                account = entry["account"]
                data = account["data"]
                if not isinstance(data, list) or len(data) != 2:
                    raise ValueError
                encoded, encoding = data
                if (address is None or address in accounts or account["owner"] != program
                        or encoding != "base64" or not isinstance(encoded, str) or len(encoded) != 96):
                    raise ValueError
                raw = b64decode(encoded, validate=True)
                if len(raw) != 72 or raw[:32] != mint_bytes:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                raise SolanaError("invalid_response", invalid) from None
            accounts.add(address)
            # The SPL account prefix is mint (32), owner (32), and raw balance (u64 LE).
            owner = raw[32:64]
            balance = int.from_bytes(raw[64:72], "little")
            balances[owner] = balances.get(owner, 0) + balance
        if sum(balances.values()) != supply:
            raise SolanaError("invalid_response", invalid)
        return balances.values()

    def _wallet_sol(self, address):
        try:
            raw, evidence = self._rpc(BALANCE, address)
            if type(raw) is not int or not 0 <= raw <= MAX_U64:
                raise SolanaError("invalid_response", "El RPC devolvió un saldo SOL inválido.")
        except SolanaError as exc:
            return {
                "amount_raw": None, "amount": None, "status": UNAVAILABLE,
                "slot": None, "observed_at": utc_now(), "error": str(exc), "error_code": exc.code,
            }
        return {
            "amount_raw": str(raw), "amount": _token_amount(raw, SOL_DECIMALS),
            "status": "verificado", **evidence, "error": None, "error_code": None,
        }

    def _wallet_token_program(self, address, program_id, program):
        result = {"program_id": program_id, "program": program}
        try:
            entries, evidence = self._rpc(
                TOKENS_BY_OWNER, address, program_filter=program_id, encoding="jsonParsed",
            )
            if not isinstance(entries, list):
                raise SolanaError("invalid_response", "El RPC devolvió una lista inválida de cuentas de token.")
        except SolanaError as exc:
            return {
                **result, "status": UNAVAILABLE, "slot": None, "observed_at": utc_now(),
                "error": str(exc), "error_code": exc.code, "rows_rejected": 0, "tokens": [],
            }

        tokens, rejected = _wallet_tokens(entries, address, program_id)
        status = "verificado"
        message = None
        if rejected:
            status = "parcial" if tokens else UNAVAILABLE
            message = "El RPC devolvió cuentas inválidas, duplicadas o incompatibles. Los saldos mostrados pueden estar incompletos."
        return {
            **result, **evidence, "status": status, "error": message,
            "error_code": "invalid_rows" if rejected else None,
            "rows_rejected": rejected, "tokens": tokens,
        }

    def fetch_wallet(self, address):
        """Read a public address's SOL and publicly reported token balances."""
        try:
            address = parse_mint(address)
        except ValueError as exc:
            return {
                "address": "", "status": "inválido", "error": str(exc),
                "sol": {"amount_raw": None, "amount": None, "status": "inválido", "slot": None,
                        "observed_at": None, "error": str(exc), "error_code": "invalid_address"},
                "token_programs": [],
            }

        sol = self._wallet_sol(address)
        programs = [self._wallet_token_program(address, program_id, program)
                    for program_id, program in TOKEN_PROGRAMS.items()]
        statuses = {sol["status"], *(program["status"] for program in programs)}
        if statuses == {"verificado"}:
            status = "verificado"
        elif statuses == {UNAVAILABLE}:
            status = UNAVAILABLE
        else:
            status = "parcial"
        return {"address": address, "status": status, "sol": sol, "token_programs": programs, "error": None}

    def fetch_wallets(self, addresses):
        """Read a bounded batch, preserve input order, and avoid duplicate queries."""
        if isinstance(addresses, str):
            raise SolanaError("invalid_batch", "Introduce una lista de direcciones públicas de Solana.")
        addresses = list(islice(addresses, MAX_WALLETS + 1))
        if len(addresses) > MAX_WALLETS:
            raise SolanaError("too_many_wallets", f"Introduce hasta {MAX_WALLETS} direcciones por consulta.")
        addresses = list(dict.fromkeys(address.strip() if isinstance(address, str) else None for address in addresses))
        if len(addresses) < 2:
            return [self.fetch_wallet(address) for address in addresses]
        with ThreadPoolExecutor(max_workers=3) as executor:
            return list(executor.map(self.fetch_wallet, addresses))

    def wallet_activity(self, address, limit=100):
        """Recent transaction signatures for a public address (read-only)."""
        try:
            entries = self._rpc(SIGNATURES, address, with_context=False, limit=limit)
        except SolanaError:
            return {"status": UNAVAILABLE, "signatures": 0, "failed": 0, "latest_at": None}
        if not isinstance(entries, list):
            return {"status": UNAVAILABLE, "signatures": 0, "failed": 0, "latest_at": None}
        times = [
            entry["blockTime"] for entry in entries
            if isinstance(entry, dict) and type(entry.get("blockTime")) is int
        ]
        failed = sum(1 for entry in entries if isinstance(entry, dict) and entry.get("err") is not None)
        latest = None
        if times:
            latest = datetime.fromtimestamp(max(times), tz=timezone.utc).isoformat().replace("+00:00", "Z")
        return {"status": "verificado", "signatures": len(entries), "failed": failed, "latest_at": latest}

    def _scan_holders(self, mint, limit=12):
        """Fallback: scan token-program accounts filtered by mint and rank owners by balance.

        Works on public RPCs that block getTokenLargestAccounts, for mints with a bounded
        number of token accounts. Returns [] when the mint has too many accounts to scan.
        """
        totals = {}
        for program_id in TOKEN_PROGRAMS:
            try:
                entries = self._rpc(
                    PROGRAM_ACCOUNTS, program_id, with_context=False,
                    encoding="jsonParsed",
                    filters=[{"memcmp": {"offset": 0, "bytes": mint}}],
                )
            except SolanaError:
                continue
            if isinstance(entries, dict):
                entries = entries.get("value")
            if not isinstance(entries, list) or len(entries) > SCAN_MAX_ACCOUNTS:
                continue
            for entry in entries:
                try:
                    info = entry["account"]["data"]["parsed"]["info"]
                    if info["mint"] != mint:
                        continue
                    owner = _address(info["owner"])
                    amount = _amount(info["tokenAmount"]["amount"])
                    decimals = _decimals(info["tokenAmount"]["decimals"])
                except (KeyError, TypeError, IndexError):
                    continue
                if owner is None or amount is None or decimals is None:
                    continue
                current = totals.get(owner)
                if current is None:
                    totals[owner] = {"address": owner, "token_account": entry.get("pubkey"),
                                     "amount_raw": amount, "decimals": decimals}
                elif current["decimals"] == decimals:
                    current["amount_raw"] += amount
        ranked = sorted(totals.values(), key=lambda row: (-row["amount_raw"], row["address"]))
        for row in ranked:
            row["amount_raw"] = str(row["amount_raw"])
        return ranked[:limit]

    def largest_owners(self, mint, limit=12):
        """Resolve the owners of the largest token accounts of a mint."""
        audit, notes = {}, []
        rows, status = self._read_largest(mint, None, audit, notes)
        if status == UNAVAILABLE:
            configured_host = urlsplit(self.url).hostname
            for endpoint in ("https://api.mainnet-beta.solana.com", "https://solana.api.pocket.network"):
                if urlsplit(endpoint).hostname == configured_host:
                    continue
                alt_rows, alt_status = Solana(endpoint, self.http)._read_largest(mint, None, {}, notes)
                if alt_status != UNAVAILABLE and alt_rows:
                    rows, status = alt_rows, alt_status
                    notes.append("Las cuentas más grandes se consultaron en un RPC público de respaldo.")
                    break
        if status == UNAVAILABLE or not rows:
            scanned = []
            for candidate in (self, Solana("https://api.mainnet.solana.com", self.http)):
                scanned = candidate._scan_holders(mint, limit)
                if scanned:
                    break
            if scanned:
                return scanned
            raise SolanaError(
                "discovery_unavailable",
                "No se pudieron obtener las cuentas más grandes de este token: el RPC bloquea "
                "getTokenLargestAccounts y el escaneo directo no aplica (demasiadas cuentas o "
                "también bloqueado). Configura un proveedor RPC propio que admita "
                "getTokenLargestAccounts en tu .env (p. ej. el plan gratuito de Helius).",
            )
        owners, order = {}, []
        for token_account, amount, decimals in rows:
            try:
                account, _evidence = self._rpc(ACCOUNT, token_account, encoding="jsonParsed")
            except SolanaError:
                continue
            owner = None
            if isinstance(account, dict):
                data = account.get("data") or {}
                parsed = data.get("parsed") or {} if isinstance(data, dict) else {}
                info = parsed.get("info") or {} if isinstance(parsed, dict) else {}
                owner = _address(info.get("owner")) if isinstance(info, dict) else None
            if owner is None:
                continue
            if owner not in owners:
                order.append(owner)
                owners[owner] = {
                    "address": owner, "token_account": token_account,
                    "amount_raw": amount, "decimals": decimals,
                }
            if len(order) >= limit:
                break
        if not owners:
            raise SolanaError(
                "discovery_unavailable",
                "No se pudo resolver el dueño de las cuentas más grandes de este token.",
            )
        return [owners[address] for address in order]

    def discover_groups(self, mint, holder_limit=12):
        """Find active wallets from a mint's largest holders and group them by shared tokens."""
        mint = parse_mint(mint)
        owners = self.largest_owners(mint, holder_limit)
        wallets = []
        for owner in owners:
            data = self.fetch_wallet(owner["address"])
            activity = self.wallet_activity(owner["address"])
            mints = sorted({
                token["mint"]
                for program in data["token_programs"] for token in program["tokens"]
            })
            token_accounts = sum(
                token["accounts"]
                for program in data["token_programs"] for token in program["tokens"]
            )
            sol = data["sol"]["amount"]
            wallets.append({
                "address": owner["address"],
                "score": _activity_score(sol, token_accounts, activity["signatures"]),
                "sol": sol,
                "token_accounts": token_accounts,
                "mints": mints,
                "mint_count": len(mints),
                "recent_txs": activity["signatures"],
                "failed_txs": activity["failed"],
                "last_activity": activity["latest_at"],
                "activity_status": activity["status"],
                "seed_mint_amount_raw": owner["amount_raw"],
            })
        wallets.sort(key=lambda wallet: (-wallet["score"], wallet["address"]))
        status = "verificado" if all(w["activity_status"] == "verificado" for w in wallets) else "parcial"
        return {
            "mint": mint,
            "status": status,
            "observed_at": utc_now(),
            "holders_examined": len(owners),
            "wallets": wallets,
            "groups": _group_wallets(wallets),
            "notes": [
                "Puntuación de actividad (0-100): firmas recientes (40), diversidad de tokens (30) y saldo SOL (30).",
                "Los grupos se forman por tokens compartidos entre billeteras; no son etiquetas de identidad.",
                "La concentración y el seguimiento requieren métodos RPC que algunos proveedores públicos no admiten.",
            ],
        }

    def _mint(self, mint):
        account, evidence = self._rpc(ACCOUNT, mint, encoding="jsonParsed")
        if account is None:
            raise SolanaError("not_found", "La mint no existe en la red consultada.")
        if not isinstance(account, dict) or _address(account.get("owner")) is None:
            raise SolanaError("invalid_response", "La respuesta de la cuenta de Solana es inválida.")
        owner = account["owner"]
        if owner not in TOKEN_PROGRAMS or account.get("executable") is True:
            raise SolanaError("not_mint", "La dirección no corresponde a una mint SPL Token o Token-2022.")
        data = account.get("data")
        parsed = data.get("parsed") if isinstance(data, dict) else None
        if not isinstance(parsed, dict) or not isinstance(parsed.get("type"), str):
            raise SolanaError("invalid_response", "El RPC no pudo interpretar esta cuenta como jsonParsed.")
        if parsed["type"] != "mint":
            raise SolanaError("not_mint", "La dirección pertenece a una cuenta de token u otro tipo de cuenta.")
        info = parsed.get("info")
        if not isinstance(info, dict) or type(info.get("isInitialized")) is not bool:
            raise SolanaError("invalid_response", "Faltan los datos de inicialización de la mint.")
        if not info["isInitialized"]:
            raise SolanaError("not_mint", "La cuenta mint aún no está inicializada.")

        space = data.get("space", account.get("space"))
        evidence["program_id"] = owner
        return owner, info, space, evidence

    def _read_supply(self, mint, base, audit, notes):
        base_slot = audit[ACCOUNT]["slot"]
        selected_method = ACCOUNT
        amount, decimals = base["amount"], base["decimals"]
        status = "parcial"
        comparable = True

        try:
            value, record = self._rpc(SUPPLY, mint)
            raw = _amount(value.get("amount")) if isinstance(value, dict) else None
            scale = _decimals(value.get("decimals")) if isinstance(value, dict) else None
            if raw is None or scale is None:
                raise SolanaError("invalid_response", "El RPC devolvió un suministro inválido.")

            audit[SUPPLY] = {**record, "amount_raw": str(raw), "decimals": scale}
            if decimals is not None and decimals != scale:
                comparable = False
                notes.append("Las dos consultas RPC devuelven decimales distintos. Se conserva la escala de la mint.")
            elif amount is not None and amount != raw:
                comparable = False
                if base_slot == record["slot"]:
                    amount = None
                    notes.append("El RPC devolvió dos suministros distintos para el mismo slot.")
                else:
                    if record["slot"] > base_slot:
                        amount, decimals = raw, scale
                        selected_method = SUPPLY
                    notes.append("El suministro cambió entre slots. Se muestra la observación más reciente.")
            else:
                amount, decimals = raw, scale
                selected_method = SUPPLY
                status = "verificado" if base["amount"] is not None and base["decimals"] is not None else "parcial"
                if status == "parcial":
                    notes.append("El suministro o la escala solo pudieron comprobarse con getTokenSupply.")
        except SolanaError as exc:
            audit[SUPPLY] = {"error": exc.code, "observed_at": utc_now()}
            notes.append("getTokenSupply no entregó un suministro válido. " + str(exc))
            if amount is not None:
                notes.append("El suministro mostrado procede de getAccountInfo.")

        if amount is None:
            status = UNAVAILABLE
        return amount, decimals, selected_method, status, comparable

    def _read_largest(self, mint, decimals, audit, notes):
        endpoint = urlsplit(self.url)
        if endpoint.hostname in PUBLIC_HOSTS_WITHOUT_LARGEST and endpoint.path in {"", "/"} and not endpoint.query:
            audit[LARGEST] = {"error": "unsupported_public_rpc", "observed_at": utc_now()}
            notes.append(
                "El RPC público configurado tiene deshabilitada la consulta de mayores cuentas (getTokenLargestAccounts). "
                "El cálculo de concentración requiere un proveedor RPC que admita ese método."
            )
            return [], UNAVAILABLE

        try:
            data, record = self._rpc(LARGEST, mint)
            if not isinstance(data, list) or len(data) > 20:
                raise SolanaError("invalid_response", "El RPC devolvió una lista de cuentas inválida.")
        except SolanaError as exc:
            notes.append("No se pudieron consultar las cuentas más grandes. " + str(exc))
            audit[LARGEST] = {"error": exc.code, "observed_at": utc_now()}
            return [], UNAVAILABLE

        seen = {}
        invalid = 0
        duplicates = set()
        for item in data:
            if not isinstance(item, dict):
                invalid += 1
                continue
            address = _address(item.get("address"))
            amount = _amount(item.get("amount"))
            scale = _decimals(item.get("decimals"))
            wrong_scale = decimals is not None and scale != decimals
            if address is None or amount is None or scale is None or wrong_scale:
                invalid += 1
                continue
            if address in seen:
                duplicates.add(address)
                invalid += 1
            seen[address] = (amount, scale)
        ordered = sorted(
            ((address, *value) for address, value in seen.items() if address not in duplicates),
            key=lambda row: (-row[1], row[0]),
        )
        audit[LARGEST] = {**record, "returned": len(data), "rows_rejected": len(data) - len(ordered)}
        if invalid:
            notes.append("La lista RPC contiene filas inválidas o duplicadas. Se muestran solo los saldos utilizables.")
        return ordered, "parcial" if invalid else "verificado"

    def _legacy_metadata(self, mint, audit, notes):
        address = metadata_address(mint)
        metadata = {}
        try:
            account, record = self._rpc(
                ACCOUNT, address, encoding="base64",
                dataSlice={"offset": 0, "length": SLICE_LENGTH},
                minContextSlot=audit[ACCOUNT]["slot"],
            )
            if account is None:
                record["error"] = "not_found"
            else:
                try:
                    metadata = read_metadata(account, mint)
                except ValueError:
                    record["error"] = "invalid_metadata"
                else:
                    record.update(program_id=METAPLEX_PROGRAM_ID, mint=mint, **metadata)
        except SolanaError as exc:
            record = {"error": exc.code, "observed_at": utc_now()}
            notes.append("La consulta de metadatos de Metaplex no se completó. " + str(exc))
        audit[METAPLEX] = {**record, "address": address}
        return metadata, record["observed_at"]

    def fetch(self, mint):
        try:
            mint = parse_mint(mint)
        except ValueError as exc:
            raise SolanaError("invalid_mint", "Introduce una dirección Solana base58 de 32 bytes.") from exc

        owner, info, space, account_record = self._mint(mint)
        account_time = account_record["observed_at"]
        base_raw = _amount(info.get("supply"))
        base_scale = _decimals(info.get("decimals"))
        account_record.update(amount_raw=str(base_raw) if base_raw is not None else None,
                              decimals=base_scale)
        audit = {"commitment": COMMITMENT, ACCOUNT: account_record}
        notes = []
        metrics = {
            "mint": metric(mint, "dirección", _provider(ACCOUNT), account_time),
            "token_program": metric(TOKEN_PROGRAMS[owner], "programa", _provider(ACCOUNT), account_time),
            "token_program_id": metric(owner, "dirección", _provider(ACCOUNT), account_time),
        }

        for key, field in (("mint_authority", "mintAuthority"), ("freeze_authority", "freezeAuthority")):
            address = _address(info.get(field))
            known = address is not None or (field in info and info[field] is None)
            status = "verificado" if known else UNAVAILABLE
            metrics[key] = metric(address, "dirección", _provider(ACCOUNT), account_time, status)
            account_record[field] = {"value": address, "status": status}
            if not known:
                notes.append(f"El RPC no informó correctamente la autoridad {field}.")

        extensions, uninterpreted, metadata = [], [], {}
        if owner == TOKEN_2022_PROGRAM:
            extensions, uninterpreted, metadata = _extensions(info, space, mint)
        extension_status = "parcial" if uninterpreted else "verificado"
        metrics["token_extensions"] = metric(extensions, "extensiones", _provider(ACCOUNT), account_time, extension_status)
        metrics["uninterpreted_extensions"] = metric(uninterpreted, "extensiones", _provider(ACCOUNT), account_time, extension_status)
        account_record["extensions"] = extensions
        if uninterpreted:
            notes.append("La revisión solo interpreta los metadatos propios de la mint. Quedan extensiones pendientes.")

        amount, decimals, selected_method, supply_status, comparable = self._read_supply(
            mint, {"amount": base_raw, "decimals": base_scale}, audit, notes,
        )
        supply_time = audit[selected_method]["observed_at"]
        is_native = mint in NATIVE_MINTS
        confidential_supply = "confidentialMintBurn" in extensions
        confidential_balances = any(name in extensions for name in ("confidentialTransferMint", "confidentialMintBurn"))
        extension_coverage_unknown = any(name in extensions for name in (EXTENSION_UNKNOWN, "unparseableExtension"))
        if is_native:
            notes.append("Wrapped SOL representa SOL en cuentas de token. El campo de suministro de la mint excluye esos saldos.")
        if confidential_supply:
            notes.append("La extensión de emisión confidencial mantiene cifrado el suministro total.")
        elif confidential_balances:
            notes.append("La lista del RPC solo refleja saldos públicos. Puede haber saldos confidenciales.")
        if is_native or confidential_supply or extension_coverage_unknown:
            supply_status = "parcial" if amount is not None else UNAVAILABLE

        metrics["supply_raw"] = metric(str(amount) if amount is not None else None, "unidades mínimas",
                                       _provider(selected_method), supply_time, supply_status)
        supply_meaningful = not (is_native or confidential_supply or extension_coverage_unknown)
        shown_supply = _token_amount(amount, decimals) if supply_meaningful else None
        metrics["supply"] = metric(shown_supply, "tokens", _provider(selected_method), supply_time,
                                   supply_status if shown_supply is not None else UNAVAILABLE)
        scale_method = ACCOUNT if base_scale is not None else selected_method
        scale_status = UNAVAILABLE
        if decimals is not None:
            scale_status = "verificado" if base_scale is not None else "parcial"
        metrics["decimals"] = metric(decimals, "decimales", _provider(scale_method),
                                     audit[scale_method]["observed_at"], scale_status)

        ordered, largest_status = self._read_largest(mint, decimals, audit, notes)
        if confidential_balances and largest_status == "verificado":
            largest_status = "parcial"
        balances_time = audit[LARGEST]["observed_at"]
        metrics["largest_accounts"] = metric(
            len(ordered) if largest_status != UNAVAILABLE else None,
            "cuentas de token", _provider(LARGEST), balances_time, largest_status,
        )

        ratio_status = UNAVAILABLE
        if shown_supply is not None and amount == 0:
            notes.append("El suministro total es cero. No se puede calcular un porcentaje de concentración.")
        ratio_meaningful = comparable and not (is_native or confidential_balances or extension_coverage_unknown)
        if amount and ordered and ratio_meaningful:
            if sum(row[1] for row in ordered) > amount:
                notes.append("Los saldos devueltos superan el suministro observado. No se calcula la concentración.")
            elif largest_status == "verificado":
                ratio_status = supply_status
                audit["concentration"] = {
                    "supply_raw": str(amount),
                    "largest_raw": str(ordered[0][1]),
                    "top10_raw": str(sum(row[1] for row in ordered[:10])),
                    "account_count": min(10, len(ordered)),
                    "scope": "cuentas de token, concentración bruta",
                    "supply_slot": audit[selected_method]["slot"],
                    "balances_slot": audit[LARGEST]["slot"],
                }
        elif comparable and amount and largest_status == "verificado" and not ordered:
            notes.append("El RPC devolvió una lista vacía para una mint con suministro positivo.")

        provider = f"{_provider(LARGEST)} + {selected_method}"
        for key, raw_key in (("top10_pct", "top10_raw"), ("largest_pct", "largest_raw")):
            ratio = _percentage(int(audit["concentration"][raw_key]), amount) if "concentration" in audit else None
            metrics[key] = metric(ratio, "%", provider, balances_time, ratio_status)

        rows = [
            {
                "address": address,
                "amount_raw": str(raw),
                "amount": _token_amount(raw, scale),
                "percentage": _percentage(raw, amount) if "concentration" in audit else None,
                "provider": _provider(LARGEST),
                "observed_at": balances_time,
                "status": largest_status,
            }
            for address, raw, scale in ordered
        ]

        if owner == SPL_TOKEN_PROGRAM:
            metadata, metadata_time = self._legacy_metadata(mint, audit, notes)
            metadata_provider = f"{_provider(ACCOUNT)} · {METAPLEX}"
        else:
            metadata_time = account_time
            metadata_provider = f"{_provider(ACCOUNT)} · Token-2022"
            if metadata:
                account_record["metadata"] = {"mint": mint, "metadataAddress": mint, **metadata}
        for key in ("name", "symbol"):
            value = metadata.get(key)
            metrics[key] = metric(value, "texto", metadata_provider, metadata_time, "verificado" if value else UNAVAILABLE)
        if all(metadata.get(key) for key in ("name", "symbol")):
            notes.append("El nombre y el símbolo proceden de metadatos publicados en cadena por quien los administra.")
        else:
            notes.append("El nombre o el símbolo quedaron sin verificar.")
        return metrics, rows, audit, notes
