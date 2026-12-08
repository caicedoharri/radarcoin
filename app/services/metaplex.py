"""Decode only the on-chain name and symbol of a Metaplex MetadataV1 account."""

from base64 import b64decode

from solders.pubkey import Pubkey


PROGRAM_ID = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
PROGRAM = Pubkey.from_string(PROGRAM_ID)
METADATA_V1 = 4
NAME_LIMIT = 32
SYMBOL_LIMIT = 10
PREFIX_LENGTH = 1 + 32 + 32  # Key, update authority and mint.
SLICE_LENGTH = PREFIX_LENGTH + 4 + NAME_LIMIT + 4 + SYMBOL_LIMIT


def metadata_address(mint):
    address, _ = Pubkey.find_program_address([b"metadata", bytes(PROGRAM), bytes(Pubkey.from_string(mint))], PROGRAM)
    return str(address)


def _read_string(data, offset, limit):
    start = offset + 4
    if start > len(data):
        raise ValueError("Cadena truncada")
    length = int.from_bytes(data[offset:start], "little")
    end = start + length
    if length > limit or end > len(data):
        raise ValueError("Longitud de cadena inválida")
    text = data[start:end].rstrip(b"\0").decode("utf-8")
    if text and not text.isprintable():
        raise ValueError("Cadena no imprimible")
    return (text if text.strip() else None), end


def read_metadata(account, mint):
    if not isinstance(account, dict) or account.get("owner") != PROGRAM_ID or account.get("executable") is True:
        raise ValueError("Propietario de la cuenta de metadatos inválido")
    encoded = account.get("data")
    if (not isinstance(encoded, list) or len(encoded) != 2 or encoded[1] != "base64"
            or not isinstance(encoded[0], str) or len(encoded[0]) > ((SLICE_LENGTH + 2) // 3) * 4):
        raise ValueError("Datos de metadatos inválidos")
    raw = b64decode(encoded[0], validate=True)
    if len(raw) < PREFIX_LENGTH or len(raw) > SLICE_LENGTH or raw[0] != METADATA_V1:
        raise ValueError("Cabecera de metadatos inválida")
    if raw[33:PREFIX_LENGTH] != bytes(Pubkey.from_string(mint)):
        raise ValueError("La cuenta de metadatos contiene otra mint")
    name, offset = _read_string(raw, PREFIX_LENGTH, NAME_LIMIT)
    symbol, _ = _read_string(raw, offset, SYMBOL_LIMIT)
    return {"name": name, "symbol": symbol}
