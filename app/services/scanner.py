"""Read-only market and token screening for Safe Top 10."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from threading import Lock
from time import monotonic, sleep

from app.config import DEFAULT_RPC
from app.services.http import HttpError, JsonHttp
from app.services.market import _amount as market_amount, _candidate as market_candidate, _object, _priority
from app.services.solana import (
    MAX_U64, TOKEN_2022_PROGRAM, TOKEN_PROGRAMS, Solana, SolanaError,
    _address, _amount as rpc_amount, _decimals, _extensions, _metadata_text,
)


MIN_LIQUIDITY_USD = 30_000
MIN_MCAP_USD = 60_000
MAX_MCAP_USD = 2_000_000
MIN_AGE_HOURS = 1
MAX_VOL_TO_LIQ_RATIO = 40
MAX_TOP10_PERCENT = 20
MIN_LP_LOCKED_PERCENT = 99
MAX_INSIDER_PERCENT = 5
MAX_ACTIVE_INSIDERS = 5
TOP_RESULTS = 10

DEX = "https://api.dexscreener.com"
DEX_FEEDS = (
    "/token-profiles/latest/v1", "/token-profiles/recent-updates/v1", "/token-boosts/latest/v1",
    "/token-boosts/top/v1", "/community-takeovers/latest/v1", "/ads/latest/v1",
)
RUG = "https://api.rugcheck.xyz/v1"
RUG_FEEDS = (
    ("/stats/recent", {"limit": 100, "window": "24h"}),
    ("/stats/recent", {"limit": 100, "window": "1w"}),
    ("/stats/verified", None),
)
PAPRIKA = "https://api.dexpaprika.com/networks/solana"
# Different bands give older and less promoted tokens a chance to enter the candidate set.
# DexPaprika's figures only guide discovery. The hard market checks use DEX Screener.
PAPRIKA_SEARCHES = (
    ("tokens", {"fdv_usd_min": 45_000, "fdv_usd_max": 300_000}),
    ("tokens", {"fdv_usd_min": 300_000, "fdv_usd_max": 800_000}),
    ("tokens", {"fdv_usd_min": 800_000, "fdv_usd_max": 2_500_000}),
    ("tokens", {"fdv_usd_min": 45_000, "fdv_usd_max": 2_500_000, "created_before": "-30d",
                "order_by": "volume_usd_30d"}),
    ("pools", {"liquidity_usd_max": 65_000, "order_by": "volume_usd_7d"}),
    ("pools", {"liquidity_usd_min": 65_000, "liquidity_usd_max": 160_000, "order_by": "volume_usd_7d"}),
    ("pools", {"liquidity_usd_min": 160_000, "liquidity_usd_max": 500_000, "order_by": "volume_usd_7d"}),
    ("pools", {"dex_name": "pumpswap", "created_after": "-7d", "created_before": "-2d",
               "liquidity_usd_max": 200_000, "order_by": "liquidity_usd", "limit": 75}),
    ("pools", {"dex_name": "pumpswap", "created_after": "-30d", "created_before": "-7d",
               "liquidity_usd_max": 200_000, "order_by": "liquidity_usd", "limit": 75}),
    ("pools", {"dex_name": "pumpswap", "created_after": "-120d", "created_before": "-30d",
               "liquidity_usd_max": 200_000, "order_by": "liquidity_usd", "limit": 75}),
)
MILLISECONDS_PER_HOUR = 3_600_000


class Unverified(Exception):
    """The available evidence cannot establish a mandatory check."""


def _raw_integer(value):
    if isinstance(value, Decimal) and 0 <= value <= MAX_U64 and value == value.to_integral_value():
        value = int(value)
    return value if type(value) is int and 0 <= value <= MAX_U64 else None


def _batches(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def _market_metrics(mint, selected, now_ms):
    pair, candidate = selected
    liquidity = candidate["liquidity_usd"]
    market_cap = candidate["market_cap_usd"]
    volume = candidate["volume_24h_usd"]
    created = market_amount(pair.get("pairCreatedAt"))
    if None in (liquidity, market_cap, volume, created):
        return None
    age = now_ms - created
    if not (liquidity > MIN_LIQUIDITY_USD and MIN_MCAP_USD <= market_cap <= MAX_MCAP_USD
            and created > 0 and age > MIN_AGE_HOURS * MILLISECONDS_PER_HOUR
            and volume < MAX_VOL_TO_LIQ_RATIO * liquidity):
        return None

    base = pair["baseToken"]
    return {
        "symbol": _metadata_text(base.get("symbol"), 32) or "?",
        "name": _metadata_text(base.get("name"), 100) or "",
        "mint": mint,
        "pool": candidate["pool_id"],
        "liq": float(liquidity),
        "mcap": float(market_cap),
        "vol24": float(volume),
        "age_h": round(float(age / MILLISECONDS_PER_HOUR), 4),
        "ratio": round(float(volume / liquidity), 4),
        "gmgn_url": "https://gmgn.ai/sol/token/" + mint,
        "solscan_url": "https://solscan.io/token/" + mint,
    }


def _mint_evidence(account, mint):
    account = _object(account)
    program = account.get("owner")
    if not isinstance(program, str):
        raise Unverified
    if program not in TOKEN_PROGRAMS or account.get("executable") is True:
        return None
    data = _object(account.get("data"))
    parsed = _object(data.get("parsed"))
    info = _object(parsed.get("info"))
    if parsed.get("type") != "mint" or info.get("isInitialized") is not True:
        raise Unverified
    for authority in ("mintAuthority", "freezeAuthority"):
        if authority not in info:
            raise Unverified
        if info[authority] is not None:
            return None
    if program == TOKEN_2022_PROGRAM:
        space = data.get("space", account.get("space"))
        _, unsupported, _ = _extensions(info, space, mint)
        if unsupported:
            return None
    supply = rpc_amount(info.get("supply"))
    decimals = _decimals(info.get("decimals"))
    if supply is None or decimals is None:
        raise Unverified
    return (program, supply, decimals) if supply else None


def _lp_locked(report, pool):
    markets = report.get("markets")
    if not isinstance(markets, list):
        raise Unverified
    matches = [market for market in markets if _object(market).get("pubkey") == pool]
    if len(matches) != 1:
        raise Unverified
    locked = market_amount(_object(matches[0].get("lp")).get("lpLockedPct"))
    if locked is None or locked > 100:
        raise Unverified
    return locked


def _holder_totals(report, supply, decimals):
    holders = report.get("topHolders")
    if not isinstance(holders, list) or not holders:
        raise Unverified
    accounts = set()
    balances = defaultdict(int)
    insider_amount = 0
    for holder in holders:
        holder = _object(holder)
        address = _address(holder.get("address"))
        owner = _address(holder.get("owner"))
        amount = _raw_integer(holder.get("amount"))
        insider = holder.get("insider")
        if (address is None or address in accounts or owner is None or amount is None
                or _decimals(holder.get("decimals")) != decimals or type(insider) is not bool):
            raise Unverified
        accounts.add(address)
        if amount:
            balances[owner] += amount
        if insider:
            insider_amount += amount
    if sum(balances.values()) > supply:
        raise Unverified
    top10 = sum(sorted(balances.values(), reverse=True)[:10])
    return top10, insider_amount


def _insider_total(report, holder_amount):
    active = _raw_integer(report.get("graphInsidersDetected"))
    if active is None or "insiderNetworks" not in report:
        raise Unverified
    networks = report["insiderNetworks"]
    if active > MAX_ACTIVE_INSIDERS:
        return None
    if networks is None and active == 0:
        return holder_amount
    if not isinstance(networks, list) or (active and not networks):
        raise Unverified
    amounts = [_raw_integer(_object(network).get("currentHolding")) for network in networks]
    if None in amounts:
        raise Unverified
    # The report does not identify overlap between these balances. Use their sum as an upper estimate.
    return holder_amount + sum(amounts)


def _rug_metrics(report, token, supply, decimals):
    report = _object(report)
    if report.get("mint") != token["mint"]:
        raise Unverified
    risks = report.get("risks")
    if not isinstance(risks, list) or any(_object(risk).get("level") not in ("warn", "danger") for risk in risks):
        raise Unverified
    if report.get("rugged") is True or any(risk["level"] == "danger" for risk in risks):
        return None
    checked_mint = _object(report.get("token"))
    if (_raw_integer(checked_mint.get("supply")) != supply or _decimals(checked_mint.get("decimals")) != decimals
            or any(checked_mint.get(authority) is not None for authority in ("mintAuthority", "freezeAuthority"))):
        raise Unverified
    locked = _lp_locked(report, token["pool"])
    if locked < MIN_LP_LOCKED_PERCENT:
        return None
    top10, holder_insiders = _holder_totals(report, supply, decimals)
    if top10 * 100 >= MAX_TOP10_PERCENT * supply:
        return None
    insiders = _insider_total(report, holder_insiders)
    if insiders is None or insiders * 100 >= MAX_INSIDER_PERCENT * supply:
        return None
    score = market_amount(report.get("score_normalised"))
    if score is None or score > 100:
        raise Unverified
    return {
        "score": float(score),
        "lp_locked_pct": float(locked),
        "insiders_pct": insiders * 100 / supply,
    }


class SafeScanner:
    def __init__(self, *, dex=None, rug=None, paprika=None, rpc=None, now=None, rug_interval=1.05):
        self.dex = dex if dex is not None else JsonHttp(40, max_bytes=2 * 1024 * 1024, retries=0)
        self.rug = rug if rug is not None else JsonHttp(10, max_bytes=2 * 1024 * 1024, retries=0)
        self.paprika = paprika if paprika is not None else JsonHttp(10, retries=0)
        self.solana = Solana(DEFAULT_RPC, rpc if rpc is not None else JsonHttp(12, max_bytes=4 * 1024 * 1024, retries=0))
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.rug_interval = rug_interval
        self.rug_lock = Lock()
        self.next_rug_call = 0
        self.scan_lock = Lock()
        self.cached_result = None
        self.cached_until = 0

    def scan(self):
        # Concurrent clicks share one scan and reuse its report briefly within the UTC day.
        with self.scan_lock:
            when = self.now().astimezone(timezone.utc)
            stamp = when.isoformat(timespec="seconds").replace("+00:00", "Z")
            if (self.cached_result and self.cached_result["scanned_at"][:10] == stamp[:10]
                    and monotonic() < self.cached_until):
                return self.cached_result
            result = self._scan(when, stamp)
            self.cached_result = result
            self.cached_until = monotonic() + (90 if result["available"] else 15)
            return result

    def _dex_discovery(self):
        mints = set()
        failed = 0
        for path in DEX_FEEDS:
            try:
                feed = self.dex.request_json("GET", DEX + path)
                if not isinstance(feed, list):
                    raise Unverified
            except (HttpError, Unverified):
                failed += 1
                continue
            for entry in feed:
                entry = _object(entry)
                mint = _address(entry.get("tokenAddress"))
                if entry.get("chainId") == "solana" and mint:
                    mints.add(mint)
        return mints, failed

    def _rug_get(self, path, *, params=None):
        with self.rug_lock:
            sleep(max(0, self.next_rug_call - monotonic()))
            self.next_rug_call = monotonic() + self.rug_interval
        return self.rug.request_json("GET", RUG + path, params=params)

    def _rug_discovery(self):
        mints = set()
        failed = 0
        for path, params in RUG_FEEDS:
            try:
                feed = self._rug_get(path, params=params)
                if not isinstance(feed, list):
                    raise Unverified
            except (HttpError, Unverified):
                failed += 1
                continue
            for entry in feed:
                mint = _address(_object(entry).get("mint"))
                if mint:
                    mints.add(mint)
        return mints, failed

    def _paprika_discovery(self):
        mints = set()
        failed = 0
        for category, filters in PAPRIKA_SEARCHES:
            params = {"limit": 100, "liquidity_usd_min": MIN_LIQUIDITY_USD, **filters}
            try:
                response = self.paprika.request_json("GET", f"{PAPRIKA}/{category}/search", params=params)
                rows = _object(response).get("results")
                if not isinstance(rows, list):
                    raise Unverified
            except (HttpError, Unverified):
                failed += 1
                continue
            for row in rows:
                row = _object(row)
                if row.get("chain") != "solana":
                    continue
                if category == "tokens":
                    mint = _address(row.get("address"))
                    if mint:
                        mints.add(mint)
                else:
                    tokens = row.get("tokens")
                    if isinstance(tokens, list):
                        for token in tokens:
                            token = _object(token)
                            mint = _address(token.get("id"))
                            if token.get("chain") == "solana" and mint:
                                mints.add(mint)
        return mints, failed

    def _discover(self):
        with ThreadPoolExecutor(max_workers=3) as workers:
            dex = workers.submit(self._dex_discovery)
            rug = workers.submit(self._rug_discovery)
            paprika = workers.submit(self._paprika_discovery)
        counts = {}
        failures = {}
        mints = set()
        for name, result in (("DEX Screener", dex), ("RugCheck", rug), ("DexPaprika", paprika)):
            source_mints, failed = result.result()
            counts[name] = len(source_mints)
            failures[name] = failed
            mints.update(source_mints)
        return sorted(mints), counts, failures

    def _markets(self, mints, now_ms):
        selected = {}
        failed = 0
        for batch in _batches(mints, 30):
            try:
                pairs = self.dex.request_json("GET", DEX + "/tokens/v1/solana/" + ",".join(batch))
                if not isinstance(pairs, list):
                    raise Unverified
            except (HttpError, Unverified):
                failed += len(batch)
                continue
            for pair in pairs:
                pair = _object(pair)
                mint = _object(pair.get("baseToken")).get("address")
                if mint not in batch:
                    continue
                candidate = market_candidate(pair, mint)
                if candidate is not None and (mint not in selected or _priority(candidate) < _priority(selected[mint][1])):
                    selected[mint] = (pair, candidate)
        matches = [_market_metrics(mint, pair, now_ms) for mint, pair in selected.items()]
        return [match for match in matches if match is not None], failed

    def _mint_checks(self, tokens):
        verified = []
        missing = 0
        for batch in _batches(tokens, 100):
            try:
                accounts = self.solana.mint_accounts([token["mint"] for token in batch])
            except SolanaError:
                missing += len(batch)
                continue
            for token, account in zip(batch, accounts, strict=True):
                try:
                    evidence = _mint_evidence(account, token["mint"])
                except Unverified:
                    missing += 1
                    continue
                if evidence is not None:
                    verified.append((token, *evidence))
        return verified, missing

    def _security(self, evidence):
        token, program, supply, decimals = evidence
        report = self._rug_get(f"/tokens/{token['mint']}/report")
        risk = _rug_metrics(report, token, supply, decimals)
        if risk is None:
            return None
        balances = self.solana.holder_balances(token["mint"], program, supply)
        top10 = sum(sorted(balances, reverse=True)[:10])
        if top10 * 100 >= MAX_TOP10_PERCENT * supply:
            return None
        return {**token, **risk, "top10_pct": top10 * 100 / supply}

    def _scan(self, when, stamp):
        mints, discovery, failed_feeds = self._discover()
        markets, failed_markets = self._markets(mints, Decimal(int(when.timestamp() * 1000)))
        verified, missing_rpc = self._mint_checks(markets)
        approved = []
        missing_rug = 0
        with ThreadPoolExecutor(max_workers=4) as workers:
            for future in [workers.submit(self._security, evidence) for evidence in verified]:
                try:
                    token = future.result()
                except SolanaError:
                    missing_rpc += 1
                    continue
                except (HttpError, Unverified):
                    missing_rug += 1
                    continue
                if token is not None:
                    approved.append(token)
        approved.sort(key=lambda t: (t["score"], t["insiders_pct"], t["top10_pct"], -t["liq"], t["mint"]))

        warnings = []
        if failed_feeds["DEX Screener"] or failed_markets:
            warnings.append("DEX Screener devolvió datos incompletos o no respondió a alguna consulta.")
        for provider in ("RugCheck", "DexPaprika"):
            if failed_feeds[provider]:
                warnings.append(f"El descubrimiento de candidatos en {provider} tuvo cobertura parcial o no respondió.")
        if missing_rpc:
            warnings.append(f"Solana RPC no permitió verificar la mint o la concentración de {missing_rpc} token(s).")
        if missing_rug:
            warnings.append(f"RugCheck no aportó evidencia suficiente para {missing_rug} token(s).")
        missing_security = missing_rpc + missing_rug
        discovery_requests = len(DEX_FEEDS) + len(RUG_FEEDS) + len(PAPRIKA_SEARCHES)
        available = (sum(failed_feeds.values()) < discovery_requests and (not mints or failed_markets < len(mints))
                     and (not markets or missing_security < len(markets)))
        return {
            "tokens": approved[:TOP_RESULTS], "scanned_at": stamp, "candidates": len(mints),
            "market_matches": len(markets), "skipped_unverified": failed_markets + missing_security,
            "warnings": warnings, "available": available, "discovery": discovery,
        }
