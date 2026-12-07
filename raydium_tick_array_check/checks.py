from typing import Dict, List, NamedTuple

from . import rules
from .model import Snapshot, show, span_of, start_index


class Finding(NamedTuple):
    check: str
    where: str
    message: str


def check_ticks(snap: Snapshot) -> List[Finding]:
    out: List[Finding] = []
    pool = snap.pool
    spacing_ok = 1 <= pool.tick_spacing <= rules.MAX_TICK_SPACING
    if not spacing_ok:
        out.append(Finding("tick-bounds", "pool.tick_spacing", "%d is not from 1 to %d" % (pool.tick_spacing, rules.MAX_TICK_SPACING)))
    if not rules.MIN_TICK <= pool.tick_current <= rules.MAX_TICK:
        out.append(Finding("tick-bounds", "pool.tick_current", "%d is outside %d to %d" % (pool.tick_current, rules.MIN_TICK, rules.MAX_TICK)))
    for pos in snap.positions:
        name = show(pos.ident)
        if pos.tick_lower >= pos.tick_upper:
            out.append(Finding("tick-bounds", name, "tick_lower %d is not below tick_upper %d" % (pos.tick_lower, pos.tick_upper)))
        for label, tick in (("tick_lower", pos.tick_lower), ("tick_upper", pos.tick_upper)):
            if not rules.MIN_TICK <= tick <= rules.MAX_TICK:
                out.append(Finding("tick-bounds", name, "%s %d is outside %d to %d" % (label, tick, rules.MIN_TICK, rules.MAX_TICK)))
            elif spacing_ok and tick % pool.tick_spacing != 0:
                out.append(Finding("tick-bounds", name, "%s %d is not a multiple of tick_spacing %d" % (label, tick, pool.tick_spacing)))
    return out


def check_price(snap: Snapshot) -> List[Finding]:
    price = snap.pool.sqrt_price_x64
    if price < rules.MIN_SQRT_PRICE_X64:
        return [Finding("price-bounds", "pool.sqrt_price_x64", "%d is below the minimum %d" % (price, rules.MIN_SQRT_PRICE_X64))]
    if price >= rules.MAX_SQRT_PRICE_X64:
        return [Finding("price-bounds", "pool.sqrt_price_x64", "%d is not below the maximum %d (the top is exclusive)" % (price, rules.MAX_SQRT_PRICE_X64))]
    return []


def check_arrays(snap: Snapshot) -> List[Finding]:
    out: List[Finding] = []
    spacing = snap.pool.tick_spacing
    if not 1 <= spacing <= rules.MAX_TICK_SPACING:
        return out
    span = span_of(spacing)
    left_edge = start_index(rules.MIN_TICK, spacing)
    seen: Dict[int, int] = {}
    for i, array in enumerate(snap.arrays):
        where = "tick_arrays[%d]" % i
        s = array.start
        if s > rules.MAX_TICK:
            out.append(Finding("array-start", where, "start_tick_index %d is above %d" % (s, rules.MAX_TICK)))
        elif s < left_edge:
            out.append(Finding("array-start", where, "start_tick_index %d is below the left-edge start %d" % (s, left_edge)))
        elif s % span != 0:
            out.append(Finding("array-start", where, "start_tick_index %d is not a multiple of the span %d" % (s, span)))
        if s in seen:
            out.append(Finding("array-start", where, "start_tick_index %d repeats tick_arrays[%d]" % (s, seen[s])))
        else:
            seen[s] = i
    for i, array in enumerate(snap.arrays):
        for j, tick in enumerate(array.ticks):
            where = "tick_arrays[%d].initialized_ticks[%d]" % (i, j)
            if not array.start <= tick < array.start + span:
                out.append(Finding("array-coverage", where, "tick %d is outside [%d, %d)" % (tick, array.start, array.start + span)))
            elif tick % spacing != 0:
                out.append(Finding("array-coverage", where, "tick %d is not a multiple of tick_spacing %d" % (tick, spacing)))
    for pos in snap.positions:
        for label, tick in (("tick_lower", pos.tick_lower), ("tick_upper", pos.tick_upper)):
            if rules.MIN_TICK <= tick <= rules.MAX_TICK and start_index(tick, spacing) not in seen:
                out.append(Finding("array-missing", show(pos.ident), "%s %d needs a tick array that starts at %d" % (label, tick, start_index(tick, spacing))))
    return out


def run_checks(snap: Snapshot) -> List[Finding]:
    return check_ticks(snap) + check_price(snap) + check_arrays(snap)


def render(found: List[Finding]) -> str:
    lines = ["%s %s: %s" % (f.check, f.where, f.message) for f in found]
    counts = ", ".join("%s %d" % (c, len([f for f in found if f.check == c])) for c in rules.CHECK_IDS)
    lines.append("findings: %d (%s)" % (len(found), counts))
    return chr(10).join(lines) + chr(10)
