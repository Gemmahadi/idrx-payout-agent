"""ERC-8021 attribution suffix (Celo).

The suffix is invisible to the contract being called (the EVM discards
trailing calldata bytes), so appending it never changes execution
semantics — it just makes the transaction identifiable as having come
through our app.

Wire format (Schema 0), verified byte-for-byte against the reference SDK
@celo/attribution-tags `toDataSuffix` (see tests/test_attribution.py):

    suffix = utf8(codes) + uint8(len(utf8(codes))) + 0x00 + MARKER
    MARKER = 0x80218021802180218021802180218021   (16 bytes)

For our issued code "celo_c3ece60ffbbf" (17 bytes) the suffix is:
    0x63656c6f5f633365636536306666626266110080218021802180218021802180218021
and `fromDataSuffix` round-trips it to {codes: ["celo_c3ece60ffbbf"],
schemaId: 0}.

Usage: append the suffix to the END of a transaction's calldata
(swap data from Textile, ERC-20 transfer data for the payout). Never
append it to the approval calldata — Textile's approval is plain
`approve` calldata and must stay untagged.
"""
from .config import ATTRIBUTION_CODE

_MARKER = bytes.fromhex("80218021802180218021802180218021")


def suffix_for_codes(codes):
    """Return the ERC-8021 Schema 0 suffix bytes for one or more codes."""
    if isinstance(codes, str):
        codes = [codes]
    joined = ",".join(codes)
    raw = joined.encode("utf-8")
    if not 1 <= len(raw) <= 255:
        raise ValueError("codes must encode to 1-255 bytes")
    for code in codes:
        if not code or len(code) > 32 or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in code
        ):
            raise ValueError(f"invalid attribution code: {code!r}")
    return raw + bytes([len(raw)]) + b"\x00" + _MARKER


def suffix_for_code(code=ATTRIBUTION_CODE):
    """Suffix bytes for a single code (default: our issued hackathon code)."""
    return suffix_for_codes([code])


def suffix_hex(code=ATTRIBUTION_CODE):
    """Suffix as a 0x-prefixed hex string, ready to concatenate."""
    return "0x" + suffix_for_code(code).hex()


def tag_data(data_hex, code=ATTRIBUTION_CODE):
    """Append the attribution suffix to 0x-prefixed calldata hex."""
    data = data_hex[2:] if data_hex.startswith("0x") else data_hex
    return "0x" + data + suffix_for_code(code).hex()


def parse_suffix(data_hex):
    """Decode a trailing Schema 0 suffix from calldata hex.

    Returns {"codes": [...], "schema_id": 0} or None if no valid suffix
    is present. Mirrors the SDK's fromDataSuffix.
    """
    raw = bytes.fromhex(data_hex[2:] if data_hex.startswith("0x") else data_hex)
    if len(raw) < 18:
        return None
    marker = raw[-16:]
    if marker != _MARKER:
        return None
    if raw[-17] != 0x00:
        return None
    length = raw[-18]
    if length <= 0 or len(raw) < 18 + length:
        return None
    codes_raw = raw[-18 - length : -18]
    try:
        codes = codes_raw.decode("utf-8").split(",")
    except UnicodeDecodeError:
        return None
    if any(not c for c in codes):
        return None
    return {"codes": codes, "schema_id": 0}
