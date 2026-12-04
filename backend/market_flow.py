"""B401: "पैसा कहाँ लगा" recorder (shadow only, read-only; never trades).

Every ~3 minutes, per name, one line goes to market-flow.jsonl: price, futures build-up state, and the seven-strike option
window as MONEY (open interest x premium) for calls and puts. Later lines give the real intraday change
(call money / put money over the last 15 / 30 min), because the chain's own OI change is only vs yesterday's close.
`flow(...)` turns that into a plain verdict; `outcomes(...)` checks what the price did next, so the owner can see from a
report whether the verdict is worth acting on before it is allowed to touch a trade."""
import json
import time
from pathlib import Path

EVERY_S = 180
KEEP_LINES = 40000
HORIZONS = (900, 1800)
MIN_PCT = 0.15          # price move (%) below which a 15-min window counts as flat


def _num(v):
    return v if type(v) in (int, float) and v == v else None


def window_money(metrics):
    """(call_money, put_money, call_oi, put_oi) over the centre seven strikes; None when the window is missing."""
    win = metrics.get("atm_window") if isinstance(metrics, dict) else None
    rows = win.get("rows") if isinstance(win, dict) else None
    if not isinstance(rows, (list, tuple)) or len(rows) < 7:
        return None
    if len(rows) > 7:
        mid = len(rows) // 2
        rows = rows[mid - 3:mid + 4]
    cm = pm = co = po = 0.0
    for r in rows:
        if not isinstance(r, dict):
            return None
        for side in ("ce", "pe"):
            leg = r.get(side)
            oi = _num(leg.get("oi")) if isinstance(leg, dict) else None
            lp = _num(leg.get("last_price")) if isinstance(leg, dict) else None
            if oi is None or lp is None:
                return None
            if side == "ce":
                cm += oi * lp; co += oi
            else:
                pm += oi * lp; po += oi
    return cm, pm, co, po


def make_row(name, now, px, fut, chain):
    row = {"t": int(now), "n": name, "px": px}
    if isinstance(fut, dict):
        row["bu"] = fut.get("buildup"); row["fo"] = fut.get("oi_change_pct")
    wm = window_money((chain or {}).get("metrics")) if isinstance(chain, dict) else None
    if wm:
        row["cm"], row["pm"], row["co"], row["po"] = [round(x, 1) for x in wm]
    return row


def append(path, rows, now):
    """Append rows; trim the file to the last KEEP_LINES lines about once an hour."""
    path = Path(path)
    if not rows:
        return
    with open(path, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    if int(now) % 3600 < EVERY_S:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > KEEP_LINES:
                path.write_text("\n".join(lines[-KEEP_LINES:]) + "\n", encoding="utf-8")
        except OSError:
            pass


def load(path):
    out = {}
    try:
        for ln in Path(path).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("n"):
                out.setdefault(r["n"], []).append(r)
    except OSError:
        pass
    return out


def _at(rows, t):
    """Latest row at or before t."""
    best = None
    for r in rows:
        if r["t"] <= t:
            best = r
        else:
            break
    return best


def flow(rows, now=None, span=900):
    """Plain verdict for one name from its recent rows.

    BULL  = put money building and/or call money leaving, price not falling   (पैसा ऊपर की तरफ़)
    BEAR  = call money building and/or put money leaving, price not rising    (पैसा नीचे की तरफ़)
    None  = not enough data / mixed.  Returns dict(verdict, dcm, dpm, dpx_pct, fut)."""
    if not rows:
        return None
    last = rows[-1]
    now = now or last["t"]
    old = _at(rows, last["t"] - span)
    if not old or last["t"] - old["t"] < span * 0.6:
        return None
    if None in (last.get("cm"), last.get("pm"), old.get("cm"), old.get("pm")):
        return {"verdict": None, "why": "no option money", "fut": last.get("bu")}
    base = max(last["cm"] + last["pm"], 1.0)
    dcm = (last["cm"] - old["cm"]) / base * 100.0
    dpm = (last["pm"] - old["pm"]) / base * 100.0
    dpx = ((last["px"] - old["px"]) / old["px"] * 100.0) if old.get("px") else 0.0
    net = dpm - dcm                      # put build minus call build
    verdict = None
    if net >= 1.0:
        verdict = "BULL"
    elif net <= -1.0:
        verdict = "BEAR"
    fut = last.get("bu") or ""
    if verdict == "BULL" and "SHORT" in fut.upper() and "COVER" not in fut.upper():
        verdict = None                   # futures say fresh shorts: not a clean "money up"
    if verdict == "BEAR" and ("LONG BUILD" in fut.upper() or "LONG_BUILD" in fut.upper()):
        verdict = None
    return {"verdict": verdict, "dcm": round(dcm, 2), "dpm": round(dpm, 2), "dpx_pct": round(dpx, 2), "fut": fut}


def outcomes(data, horizon=1800):
    """Hit rate of the verdict: share of BULL/BEAR calls where price went that way over the next `horizon` seconds."""
    stat = {"BULL": [0, 0, 0], "BEAR": [0, 0, 0]}     # right, wrong, flat
    for name, rows in data.items():
        for i, r in enumerate(rows):
            if r["t"] - rows[0]["t"] < 900:
                continue
            f = flow(rows[:i + 1])
            if not f or not f.get("verdict"):
                continue
            nxt = _at(rows, r["t"] + horizon)
            if not nxt or nxt["t"] - r["t"] < horizon * 0.8 or not r.get("px"):
                continue
            mv = (nxt["px"] - r["px"]) / r["px"] * 100.0
            k = f["verdict"]
            if abs(mv) < MIN_PCT:
                stat[k][2] += 1
            elif (mv > 0) == (k == "BULL"):
                stat[k][0] += 1
            else:
                stat[k][1] += 1
    return stat


def report_lines(path):
    data = load(path)
    if not data:
        return ["पैसा-कहाँ रिकॉर्ड: अभी कोई डेटा नहीं"]
    n_rows = sum(len(v) for v in data.values())
    lines = ["पैसा-कहाँ रिकॉर्ड (सिर्फ़ गिनती, सौदे पर असर नहीं): %d नाम • %d लाइनें" % (len(data), n_rows)]
    for hz in HORIZONS:
        st = outcomes(data, hz)
        for k, lab in (("BULL", "ऊपर"), ("BEAR", "नीचे")):
            r, w, f = st[k]
            tot = r + w
            lines.append("  %d मिनट बाद • पैसा %s कहे: सही %d • ग़लत %d • सपाट %d%s" % (
                hz // 60, lab, r, w, f, (" • सही %d%%" % round(100 * r / tot)) if tot else ""))
    now_rows = []
    for name, rows in data.items():
        f = flow(rows)
        if f and f.get("verdict"):
            now_rows.append("%s %s" % (name, "ऊपर" if f["verdict"] == "BULL" else "नीचे"))
    if now_rows:
        lines.append("  अभी पैसा: " + " • ".join(sorted(now_rows)[:14]))
    return lines


class Recorder:
    def __init__(self, path):
        self.path = Path(path)
        self.last = 0.0

    def tick(self, now, names, price_of, fut_of, chain_of):
        if now - self.last < EVERY_S:
            return 0
        self.last = now
        rows = []
        for n in names:
            try:
                px = price_of(n)
                if not px:
                    continue
                rows.append(make_row(n, now, px, fut_of(n), chain_of(n)))
            except Exception:
                continue
        append(self.path, rows, now)
        return len(rows)
