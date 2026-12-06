import json
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from . import rules


class Problem(Exception):
    pass


class Pool(NamedTuple):
    tick_spacing: int
    tick_current: int
    sqrt_price_x64: int


class Position(NamedTuple):
    ident: str
    tick_lower: int
    tick_upper: int


class TickArray(NamedTuple):
    start: int
    ticks: List[int]


class Snapshot(NamedTuple):
    pool: Pool
    positions: List[Position]
    arrays: List[TickArray]


def show(text: str, limit: int = 40) -> str:
    out = "".join(c if " " <= c <= "~" else "?" for c in text)
    if out == "":
        return "(empty)"
    return out if len(out) <= limit else out[:limit] + "..."


def span_of(spacing: int) -> int:
    return rules.TICK_ARRAY_SIZE * spacing


def start_index(tick: int, spacing: int) -> int:
    """Start of the tick array that holds tick: floor division, so negative ticks round down."""
    span = span_of(spacing)
    return (tick // span) * span


def parse_int_text(text: str) -> int:
    if len(text) > rules.MAX_DIGITS:
        raise ValueError("number too long")
    return int(text)


def parse_float_text(text: str) -> None:
    return None


def as_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise Problem("%s must be a whole number" % label)
    return value


def as_price(value: Any) -> int:
    if isinstance(value, str):
        body = value[1:] if value[:1] == "-" else value
        if body == "" or len(body) > rules.MAX_DIGITS or not all(c in "0123456789" for c in body):
            raise Problem("pool.sqrt_price_x64 must be a decimal string or a whole number")
        return int(value)
    return as_int(value, "pool.sqrt_price_x64")


def need(obj: Any, key: str, label: str) -> Any:
    if not isinstance(obj, dict):
        raise Problem("%s must be an object" % label)
    if key not in obj:
        raise Problem("%s is missing the key %s" % (label, key))
    return obj[key]


def as_list(value: Any, label: str) -> List[Any]:
    if not isinstance(value, list):
        raise Problem("%s must be an array" % label)
    return value


def build(doc: Any) -> Snapshot:
    pool = need(doc, "pool", "the snapshot")
    spacing = as_int(need(pool, "tick_spacing", "pool"), "pool.tick_spacing")
    current = as_int(need(pool, "tick_current", "pool"), "pool.tick_current")
    price = as_price(need(pool, "sqrt_price_x64", "pool"))
    positions: List[Position] = []
    for i, item in enumerate(as_list(need(doc, "positions", "the snapshot"), "positions")):
        label = "positions[%d]" % i
        ident = need(item, "id", label)
        if not isinstance(ident, str):
            raise Problem("%s.id must be a string" % label)
        lower = as_int(need(item, "tick_lower", label), label + ".tick_lower")
        upper = as_int(need(item, "tick_upper", label), label + ".tick_upper")
        positions.append(Position(ident, lower, upper))
    arrays: List[TickArray] = []
    for i, item in enumerate(as_list(need(doc, "tick_arrays", "the snapshot"), "tick_arrays")):
        label = "tick_arrays[%d]" % i
        start = as_int(need(item, "start_tick_index", label), label + ".start_tick_index")
        raw = as_list(need(item, "initialized_ticks", label), label + ".initialized_ticks")
        arrays.append(TickArray(start, [as_int(t, "%s.initialized_ticks[%d]" % (label, j)) for j, t in enumerate(raw)]))
    return Snapshot(Pool(spacing, current, price), positions, arrays)


def parse_snapshot(blob: bytes) -> Tuple[Optional[Snapshot], Optional[str]]:
    if len(blob) > rules.MAX_BYTES:
        return None, "input is too large (limit is %d bytes)" % rules.MAX_BYTES
    try:
        doc = json.loads(blob.decode("utf-8"), parse_int=parse_int_text, parse_float=parse_float_text)
    except (ValueError, RecursionError):
        return None, "not JSON (or a number longer than %d digits)" % rules.MAX_DIGITS
    try:
        return build(doc), None
    except Problem as exc:
        return None, str(exc)
