"""Deterministic matching. The database owns ticket order and existing work."""
import ctypes as ct
from pathlib import Path
import sys
from fractions import Fraction

LANGUAGES = {"en": 1, "ky": 2, "ru": 4, "tr": 8, "kk": 16}
MAX_SLOTS = 128
_EXT = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
LIBRARY = Path(__file__).resolve().parents[1] / "build" / ("matcher" + _EXT)


def check_masks(requests, skills):
    if len(skills) > MAX_SLOTS or any(s < 1 or s > 31 for s in skills):
        raise ValueError("Invalid skill masks or too many slots")
    if any(r not in LANGUAGES.values() for r in requests):
        raise ValueError("Each ticket requires one supported language")


def python_match(requests, skills):
    """Portable implementation with the same tie-breaks as the C engine."""
    check_masks(requests, skills)
    owner = [-1] * len(skills)

    def augment(ticket, seen):
        for slot, mask in enumerate(skills):
            if owner[slot] == -1 and mask & requests[ticket]:
                owner[slot] = ticket
                return True
        for slot, mask in enumerate(skills):
            if slot in seen or not mask & requests[ticket]:
                continue
            seen.add(slot)
            if augment(owner[slot], seen):
                owner[slot] = ticket
                return True
        return False

    filled = 0
    for ticket in range(len(requests)):
        if filled == len(skills):
            break
        filled += augment(ticket, set())
    result = [-1] * len(requests)
    for slot, ticket in enumerate(owner):
        if ticket != -1:
            result[ticket] = slot
    return result


def load_engine(mode="auto"):
    if mode not in {"python", "native", "auto"}:
        raise ValueError("Unknown engine")
    if mode == "python" or (mode == "auto" and not LIBRARY.exists()):
        return python_match
    if not LIBRARY.is_file():
        raise FileNotFoundError("Run python tools/build_native.py first")
    match = ct.CDLL(str(LIBRARY)).oper_match
    byte_ptr = ct.POINTER(ct.c_uint8)
    match.argtypes = [byte_ptr, ct.c_int, byte_ptr, ct.c_int, ct.POINTER(ct.c_int)]
    match.restype = ct.c_int

    def native_match(requests, skills):
        check_masks(requests, skills)
        a = (ct.c_uint8 * len(requests))(*requests)
        b = (ct.c_uint8 * len(skills))(*skills)
        out = (ct.c_int * len(requests))()
        count = match(a, len(a), b, len(b), out)
        if count < 0 or count != sum(s >= 0 for s in out):
            raise RuntimeError("Invalid result from C matcher")
        return list(out)

    return native_match


def plan(agents, tickets, match):
    """One vertex per free slot. A busy or paused agent keeps existing work."""
    slots = []
    available = set()
    for agent in agents:
        if not agent["online"]:
            continue
        available.update(agent["languages"])
        mask = sum(LANGUAGES[code] for code in agent["languages"])
        for seat in range(agent["load"], agent["capacity"]):
            # Prefer lower projected utilization, then a stable ID.
            slots.append((Fraction(seat + 1, agent["capacity"]), agent["id"], mask))
    slots.sort()
    queue = [t for t in tickets if t["status"] == "waiting"]
    selections = match([LANGUAGES[t["language"]] for t in queue], [s[2] for s in slots])
    rows = []
    for ticket, slot in zip(queue, selections, strict=True):
        reason = None
        if slot < 0:
            reason = "at_capacity" if ticket["language"] in available else "no_coverage"
        rows.append({
            "ticket": ticket["id"],
            "agent": slots[slot][1] if slot >= 0 else None,
            "reason": reason,
        })
    return rows
