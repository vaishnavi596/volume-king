"""B309: display-only colour helpers for the option chain. No I/O, never a vote or advice.

lean(): the chain's own OI-change lean (put side minus call side, same rule as the server's 9:20 lock).
Colour flips only after STABLE_N identical readings in a row, so it does not flicker every refresh.
"""
from math import isfinite

THRESHOLD = 2.0     # percentage points of (PE change% - CE change%)
STABLE_N = 2        # identical readings needed before the colour flips

NEUTRAL_ITM = "#16293d"
BULL_ITM = "#14452b"
BEAR_ITM = "#4a1d24"
BULL_FAINT = "#0f2a1c"
BEAR_FAINT = "#2b1519"
ATM_ROW = "#2a2f12"
CHOSEN_ROW = "#17324d"


def side_change(rows):
    """(ce%, pe%) of OI change over the shown window, or (None, None)."""
    out = []
    for side in ("ce", "pe"):
        cur = prev = 0.0
        for r in rows or ():
            leg = r.get(side) or {}
            o, p = leg.get("oi"), leg.get("previous_oi")
            if type(o) in (int, float) and type(p) in (int, float) and isfinite(o) and isfinite(p):
                cur += o
                prev += p
        out.append((cur - prev) / prev * 100.0 if prev > 0 else None)
    return out[0], out[1]


def raw_lean(ce, pe):
    if ce is None or pe is None:
        return "NONE"
    d = pe - ce
    return "BULL" if d > THRESHOLD else "BEAR" if d < -THRESHOLD else "NONE"


class LeanState:
    """Per (symbol, expiry) debounced lean."""

    def __init__(self):
        self._s = {}

    def update(self, key, ce, pe):
        raw = raw_lean(ce, pe)
        st = self._s.setdefault(key, {"shown": "NONE", "cand": "NONE", "n": 0})
        if raw == st["shown"]:
            st["cand"], st["n"] = raw, 0
        elif raw == st["cand"]:
            st["n"] += 1
            if st["n"] >= STABLE_N - 1:
                st["shown"], st["n"] = raw, 0
        else:
            st["cand"], st["n"] = raw, 0
        while len(self._s) > 60:
            self._s.pop(next(iter(self._s)))
        return st["shown"]


def is_itm(strike, spot, call):
    if type(spot) not in (int, float) or not isfinite(spot) or spot <= 0:
        return False
    return strike < spot if call else strike > spot


def cell_colour(strike, spot, call, lean):
    """Background for one CE (call=True) or PE cell, or None."""
    itm = is_itm(strike, spot, call)
    if lean == "BULL":
        if call:
            return BULL_ITM if itm else BULL_FAINT
    elif lean == "BEAR":
        if not call:
            return BEAR_ITM if itm else BEAR_FAINT
    return NEUTRAL_ITM if itm else None


def lean_text(lean, ce, pe):
    if lean == "NONE" or ce is None or pe is None:
        return "OI झुकाव: साफ़ नहीं"
    return "OI झुकाव: " + ("बुलिश" if lean == "BULL" else "बेरिश") + " (PE %+.0f%% / CE %+.0f%%)" % (pe, ce)
