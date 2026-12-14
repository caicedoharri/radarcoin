import os
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, unquote, urlsplit

from .model import parse_mint


DEFAULT_RPC = "https://api.mainnet.solana.com"
DEFAULT_OLLAMA = "http://127.0.0.1:11434"
RPC_HOSTS = frozenset({"api.mainnet.solana.com", "api.mainnet-beta.solana.com", "mainnet.helius-rpc.com"})
REFERRAL_PROVIDERS = (
    ("Trojan", "RADAR_REFERRAL_TROJAN", {"trojanonsolana.com", "www.trojanonsolana.com", "t.me"}),
    ("Photon", "RADAR_REFERRAL_PHOTON", {"photon-sol.tinyastro.io"}),
    ("BullX", "RADAR_REFERRAL_BULLX", {"bullx.io", "neo.bullx.io", "bull-x.io", "neo.bull-x.io"}),
)


class ConfigError(ValueError):
    pass


def load_env_file(path):
    """Read literal KEY=value pairs. Existing process variables take precedence."""
    if not path.is_file():
        return
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        name, value = name.strip(), value.strip()
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            raise ConfigError(f"Formato inválido de .env en línea {line_no}.")
        if value.startswith(('"', "'")):
            if len(value) < 2 or value[-1] != value[0]:
                raise ConfigError(f"Comillas incompletas en .env, línea {line_no}.")
            value = value[1:-1]
        os.environ.setdefault(name, value)


def flag(name):
    value = os.getenv(name, "0").strip().lower()
    if value not in {"0", "1", "false", "true"}:
        raise ConfigError(f"{name} debe ser 0 o 1.")
    return value in {"1", "true"}


def integer(name, default, minimum, maximum):
    try:
        value = int(os.getenv(name, str(default)))
        if minimum <= value <= maximum:
            return value
    except ValueError:
        pass
    raise ConfigError(f"{name} debe ser un entero entre {minimum} y {maximum}.")


def threshold(name, default, maximum):
    try:
        raw = os.getenv(name, default)
        if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,8})?", raw):
            raise InvalidOperation
        value = Decimal(raw)
        if 0 <= value <= maximum:
            return value
    except InvalidOperation:
        pass
    raise ConfigError(f"{name} debe ser un número entre 0 y {maximum}, con punto decimal.")


def optional_pubkey(name):
    raw = os.getenv(name, "").strip()
    if not raw:
        return ""
    try:
        return parse_mint(raw)
    except ValueError:
        raise ConfigError(f"{name} debe ser una dirección pública de Solana en base58.") from None


def parse_url(value, name):
    try:
        if len(value) > 2048 or any(c.isspace() or ord(c) < 32 or c == "\\" for c in value):
            raise ValueError
        parts = urlsplit(value)
        port = parts.port
        if not parts.hostname or parts.username is not None or parts.password is not None or parts.fragment:
            raise ValueError
        return parts, port
    except ValueError:
        raise ConfigError(f"{name} contiene una URL inválida.") from None


def validate_rpc(url):
    allowed = RPC_HOSTS | {
        name.strip().lower() for name in os.getenv("SOLANA_RPC_ALLOWED_HOSTS", "").split(",") if name.strip()
    }
    parts, port = parse_url(url, "SOLANA_RPC_URL")
    domain = r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]"
    if parts.scheme != "https" or port not in {None, 443} or not re.fullmatch(domain, parts.hostname):
        raise ConfigError("SOLANA_RPC_URL debe usar HTTPS, un nombre DNS y el puerto 443.")
    if parts.hostname not in allowed:
        raise ConfigError("Autoriza el dominio de SOLANA_RPC_URL en SOLANA_RPC_ALLOWED_HOSTS.")
    if parts.hostname.endswith((".local", ".localhost", ".internal", ".home.arpa")):
        raise ConfigError("SOLANA_RPC_URL debe corresponder a un proveedor externo.")
    return url


def validate_ollama(url):
    parts, _ = parse_url(url, "OLLAMA_URL")
    if (parts.scheme != "http" or parts.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parts.path not in {"", "/"} or parts.query):
        raise ConfigError("OLLAMA_URL debe ser una dirección HTTP de bucle local sin ruta ni consulta.")
    return url.rstrip("/")


def referral_links():
    links = []
    for label, variable, hosts in REFERRAL_PROVIDERS:
        value = os.getenv(variable, "").strip()
        if not value:
            continue
        parts, port = parse_url(value, variable)
        if parts.scheme != "https" or parts.hostname not in hosts or port not in {None, 443}:
            raise ConfigError(f"{variable} debe usar una dirección HTTPS del proveedor.")
        if parts.hostname == "t.me" and (
            not re.fullmatch(r"/[A-Za-z0-9_]{5,64}", parts.path)
            or not any(key == "start" and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value)
                       for key, value in parse_qsl(parts.query))
        ):
            raise ConfigError(f"{variable} debe apuntar al enlace personal del bot de Telegram.")
        links.append((label, value))
    return links


def secrets_from_rpc(url):
    parts = urlsplit(url)
    values = set()
    if parts.query or parts.path not in {"", "/"}:
        values.add(url)
    values.update(value for _, value in parse_qsl(parts.query) if value)
    values.update(unquote(segment) for segment in parts.path.split("/") if len(segment) >= 12)
    values.update(segment for segment in parts.path.split("/") if len(segment) >= 12)
    return sorted(values, key=len, reverse=True)


def settings():
    market_requested = flag("MARKET_ENABLED")
    market_authorized = flag("DEXSCREENER_AUTHORIZED")
    model = os.getenv("OLLAMA_MODEL", "mistral").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model):
        raise ConfigError("OLLAMA_MODEL contiene caracteres inválidos.")
    cache = integer("CACHE_TTL_SECONDS", 90, 5, 3600)
    stale = integer("CACHE_STALE_SECONDS", 900, 30, 86400)
    if stale < cache:
        raise ConfigError("CACHE_STALE_SECONDS debe ser mayor o igual a CACHE_TTL_SECONDS.")
    gate_enabled = flag("RADAR_GATE_ENABLED")
    radar_mint = optional_pubkey("RADAR_MINT")
    radar_min = threshold("RADAR_MIN_TOKENS", "0", 10 ** 18)
    radar_decimals = integer("RADAR_TOKEN_DECIMALS", 6, 0, 18)
    if gate_enabled and (not radar_mint or radar_min <= 0):
        raise ConfigError("Con RADAR_GATE_ENABLED=1 define RADAR_MINT y RADAR_MIN_TOKENS mayores que cero.")
    if radar_min * 10 ** radar_decimals > (1 << 64) - 1:
        raise ConfigError("El saldo mínimo de $RADAR supera el máximo admitido por Solana.")
    pro_recipient = optional_pubkey("RADAR_PRO_RECIPIENT")
    pro_usdc = threshold("RADAR_PRO_USDC", "0", 10_000)
    if bool(pro_recipient) != bool(pro_usdc) or pro_usdc * 1_000_000 % 1:
        raise ConfigError("Configura RADAR_PRO_RECIPIENT y RADAR_PRO_USDC con un precio mayor que cero y hasta 6 decimales.")
    return {
        "PORT": integer("PORT", 8008, 1024, 65535),
        "SOLANA_RPC_URL": validate_rpc(os.getenv("SOLANA_RPC_URL", DEFAULT_RPC)),
        "MARKET_ENABLED": market_requested and market_authorized,
        "MARKET_UNAUTHORIZED": market_requested and not market_authorized,
        "OLLAMA_ENABLED": flag("OLLAMA_ENABLED"),
        "OLLAMA_URL": validate_ollama(os.getenv("OLLAMA_URL", DEFAULT_OLLAMA)),
        "OLLAMA_MODEL": model,
        "OLLAMA_TIMEOUT_SECONDS": integer("OLLAMA_TIMEOUT_SECONDS", 30, 3, 60),
        "CACHE_TTL_SECONDS": cache,
        "CACHE_STALE_SECONDS": stale,
        "TOP10_THRESHOLD": threshold("TOP10_THRESHOLD_PCT", "40", 100),
        "LARGEST_THRESHOLD": threshold("LARGEST_THRESHOLD_PCT", "10", 100),
        "LIQUIDITY_THRESHOLD": threshold("LIQUIDITY_THRESHOLD_USD", "10000", 1_000_000_000),
        "RADAR_GATE_ENABLED": gate_enabled,
        "RADAR_MINT": radar_mint,
        "RADAR_MIN_TOKENS": radar_min,
        "RADAR_TOKEN_DECIMALS": radar_decimals,
        "RADAR_ACCESS_HOURS": integer("RADAR_ACCESS_HOURS", 24, 1, 720),
        "RADAR_REFERRALS": referral_links(),
        "RADAR_PRO_RECIPIENT": pro_recipient,
        "RADAR_PRO_USDC": pro_usdc,
    }
