"""B401: "पैसा कहाँ लगा" recorder (shadow only, read-only; never trades).

Every ~3 minutes, per name, one line goes to market-flow.jsonl: price, futures build-up state, and the seven-strike option
window as MONEY (open interest x premium) for calls and puts. Later lines give the real intraday change
(call money / put money over the last 15 / 30 min), because the chain's own OI change is only vs yesterday's close.
`flow(...)` turns that into a plain verdict; `outcomes(...)` checks what the price did next, so the owner can see from a
report whether the verdict is worth acting on before it is allowed to touch a trade."""
import json
import os
import re
import time
from array import array
from pathlib import Path

EVERY_S = 60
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


def make_row(name, now, px, fut, chain, obox=None):
    row = {"t": int(now), "n": name, "px": px}
    if isinstance(obox, dict) and type(obox.get("b")) in (int, float) and type(obox.get("s")) in (int, float):   # B463: the live option-chain (O) box, so the simulator can rebuild the same box
        row["ob"] = [obox["b"], obox["s"], obox.get("pcr"), obox.get("expiry")]
    if isinstance(fut, dict):
        row["bu"] = fut.get("buildup"); row["fo"] = fut.get("oi_change_pct")
        if type(fut.get("t")) in (int, float):
            row["ft"] = int(fut["t"])
    metrics = (chain or {}).get("metrics") if isinstance(chain, dict) else None
    wm = window_money(metrics)
    if wm:
        row["cm"], row["pm"], row["co"], row["po"] = [round(x, 1) for x in wm]
        w = strike_window(metrics)
        if w:
            row["w"] = w
    return row


def strike_window(metrics, half=5):
    """Compact per-strike copy of the centre (2*half+1) strikes: [strike, call OI, call price, put OI, put price]. The window slides with the price,
    so a change is only ever measured on strikes that are in BOTH snapshots (see _common)."""
    win = metrics.get("atm_window") if isinstance(metrics, dict) else None
    rows = win.get("rows") if isinstance(win, dict) else None
    if not isinstance(rows, (list, tuple)) or len(rows) < 7:
        return None
    mid = len(rows) // 2
    out = []
    for r in rows[max(0, mid - half):mid + half + 1]:
        try:
            out.append([r["strike"], r["ce"]["oi"], r["ce"]["last_price"], r["pe"]["oi"], r["pe"]["last_price"]])
        except (KeyError, TypeError):
            return None
        if any(_num(x) is None for x in out[-1]):
            return None
    return out


def _common(old, last):
    """Call/put OI and money summed over the strikes present in BOTH rows (None when fewer than 3 are shared); falls back to the stored sums for rows without a window."""
    wo, wl = old.get("w"), last.get("w")
    if wo and wl:
        mo = {r[0]: r for r in wo}
        c0 = c1 = cm0 = cm1 = p0 = p1 = pm0 = pm1 = 0.0
        n = 0
        for r in wl:
            o = mo.get(r[0])
            if not o:
                continue
            n += 1
            c0 += o[1]; c1 += r[1]; cm0 += o[1] * o[2]; cm1 += r[1] * r[2]
            p0 += o[3]; p1 += r[3]; pm0 += o[3] * o[4]; pm1 += r[3] * r[4]
        if n < 3:
            return None
        return c0, c1, cm0, cm1, p0, p1, pm0, pm1
    if None in (last.get("co"), last.get("po"), old.get("co"), old.get("po")):
        return None
    return old["co"], last["co"], old["cm"], last["cm"], old["po"], last["po"], old["pm"], last["pm"]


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
            with open(path, "rb") as fh:   # B661: line by line (the whole file twice in memory was ~50 MB every hour)
                n = sum(1 for _ in fh)
            if n > KEEP_LINES:
                tmp = path.with_name(path.name + ".trim")
                with open(path, "rb") as fh, open(tmp, "wb") as out:
                    for i, ln in enumerate(fh):
                        if i >= n - KEEP_LINES:
                            out.write(ln)
                os.chmod(tmp, path.stat().st_mode & 0o777)
                os.replace(tmp, path)
        except OSError:
            pass


# ---- B461: a permanent day-by-day copy of the recorder rows (real spot, futures build-up, call/put money and the ATM+-5 strike window with REAL option prices + OI) ----
ARCHIVE_KEEP_DAYS = 90


def archive_days(path, arch_dir, now):
    """Copy the recorder rows of every FINISHED day (before today, or today after 15:31 IST) into arch_dir/YYYY-MM-DD.jsonl.gz, once. Old files beyond ARCHIVE_KEEP_DAYS are removed.
    Returns the list of day names written."""
    import gzip
    from datetime import datetime, timezone, timedelta
    ist = timezone(timedelta(hours=5, minutes=30))
    cur = datetime.fromtimestamp(now, ist)
    today = cur.date()
    done_today = cur.hour * 60 + cur.minute >= 15 * 60 + 31
    out_dir = Path(arch_dir)
    by = {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                    d = datetime.fromtimestamp(int(r["t"]), ist).date()
                except (ValueError, KeyError, TypeError):
                    continue
                if d < today or (d == today and done_today):
                    by.setdefault(d, []).append(ln.rstrip("\n"))
    except OSError:
        return []
    wrote = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for d, lines in sorted(by.items()):
        if d.weekday() >= 5 or len(lines) < 200:
            continue
        f = out_dir / ("%s.jsonl.gz" % d.isoformat())
        if f.exists():
            try:
                with gzip.open(f, "rt", encoding="utf-8") as fh:
                    if sum(1 for _ in fh) >= len(lines):
                        continue
            except (OSError, EOFError):
                pass
        tmp = f.with_name(f.name + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        tmp.replace(f)
        wrote.append(d.isoformat())
    try:
        for f in sorted(out_dir.glob("*.jsonl.gz"))[:-ARCHIVE_KEEP_DAYS]:
            f.unlink()
    except OSError:
        pass
    return wrote


def load_archive(arch_dir):
    """{day 'YYYY-MM-DD': {name: [rows oldest first]}} from the archive files (empty when there are none)."""
    import gzip
    out = {}
    for f in sorted(Path(arch_dir).glob("*.jsonl.gz")) if Path(arch_dir).exists() else []:
        day = f.name[:10]
        names = {}
        try:
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                for ln in fh:
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and r.get("n"):
                        names.setdefault(r["n"], []).append(r)
        except (OSError, EOFError):
            continue
        for rows in names.values():
            rows.sort(key=lambda x: x.get("t", 0))
        out[day] = names
    return out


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


FUT_SCORE = {"LONG_BUILDUP": 2, "SHORT_COVERING": 1, "SHORT_BUILDUP": -2, "LONG_UNWINDING": -1}
FUT_MAX_AGE_S = 300         # B413: was 1500 - on 07 Dec an old LONG_BUILDUP (10+ min) kept TECHM 'FAVOUR' while the premium fell -16%. A futures row older than 5 min is ignored (no verdict -> the old rules protect the trade)
ROW_MAX_AGE_S = 240         # the newest recorder row must be this fresh, else no verdict (never act on old money)
SPAN_S = 600
MIN_OI_PCT = 0.5            # a side's OI must change by this % of itself to count
MIN_PREM_PCT = 1.0          # ... and its average premium by this % to say buyers / writers


def side_state(oi0, oi1, m0, m1, call):
    """One option side over the span -> score for 'money goes UP' (+) or DOWN (-), and a plain label.
    OI up + premium up = BUYING; OI up + premium down = WRITING (sellers); OI down + premium up = COVERING (writers leave);
    OI down + premium down = UNWIND (buyers leave). Call buying / put writing / call covering are bullish; the mirror is bearish."""
    if not (oi0 and oi1 and m0 and m1):
        return 0.0, None
    p0, p1 = m0 / oi0, m1 / oi1
    doi = (oi1 - oi0) / oi0 * 100.0
    dpr = (p1 - p0) / p0 * 100.0 if p0 else 0.0
    if abs(doi) < MIN_OI_PCT or abs(dpr) < MIN_PREM_PCT:
        return 0.0, None
    if doi > 0 and dpr > 0:
        lab, sc = "BUYING", 1.0
    elif doi > 0:
        lab, sc = "WRITING", -1.0
    elif dpr > 0:
        lab, sc = "COVERING", 1.0
    else:
        lab, sc = "UNWIND", -0.5
    # for calls: buying/covering are bullish, writing/unwind bearish; for puts the signs flip
    return (sc if call else -sc), lab


def flow(rows, now=None, span=SPAN_S):
    """The money verdict for one name. Futures are the master (price + open interest), the option window is the map.
    net = futures score (+-2 build-up, +-1 covering/unwinding) + options score (+-1); positive = money going UP.
    Returns None when there is not enough fresh data, else {net, fut, opt, t, cl, pl, fut_state}."""
    if not rows:
        return None
    last = rows[-1]
    now = now or time.time()
    if now - last["t"] > ROW_MAX_AGE_S:
        return None
    old = _at(rows, last["t"] - span)
    cm_ = _common(old, last) if (old and span * 0.6 <= last["t"] - old["t"] <= span * 2) else None   # an old row from yesterday / hours ago is never a baseline
    have_opt = cm_ is not None
    fut_state = last.get("bu")
    ft = last.get("ft")
    fut = FUT_SCORE.get(fut_state, 0) if (fut_state and (not ft or now - ft <= FUT_MAX_AGE_S)) else 0
    opt, cl, pl = 0, None, None
    if have_opt:
        c0, c1, cm0, cm1, p0, p1, pm0, pm1 = cm_
        cs, cl = side_state(c0, c1, cm0, cm1, True)
        ps, pl = side_state(p0, p1, pm0, pm1, False)
        tot = cs + ps
        opt = 1 if tot >= 1 else (-1 if tot <= -1 else 0)
    if not fut and not have_opt:
        return None
    return {"net": fut + opt, "fut": fut, "opt": opt, "t": last["t"], "cl": cl, "pl": pl, "fut_state": fut_state, "ft": ft}   # B585: ft = time of the futures reading (FAVOUR needs it fresh)


def trade_view(ev, d):
    """Verdict seen from a trade of direction d (+1 CE / long, -1 PE): FAVOUR (>=2), ADVERSE (<=-2), else NEUTRAL; s = signed score."""
    if not ev:
        return None
    s = ev["net"] * d
    return {"s": s, "state": "FAVOUR" if s >= 2 else ("ADVERSE" if s <= -2 else "NEUTRAL"), "t": ev["t"], "ev": ev}


RECENT_KEEP_S = 1800   # flow() looks back at most 2 x SPAN_S = 1200 s
_rc = {"sig": None, "pos": 0, "part": b"", "names": {}, "path": None}
try:
    import threading as _thr
    _rc_lock = _thr.Lock()
except ImportError:   # pragma: no cover
    _rc_lock = None


def _rc_match(line, wanted):
    for n in wanted:
        if ('"n":"%s"' % n).encode() in line or ('"n": "%s"' % n).encode() in line:
            return True
    return False


def _rc_add(line, wanted):
    try:
        r = json.loads(line)
    except ValueError:
        return
    if isinstance(r, dict) and r.get("n") in wanted and type(r.get("t")) is int:
        rows = wanted[r["n"]]
        rows.append(r)
        cut = r["t"] - RECENT_KEEP_S
        while rows and rows[0]["t"] < cut:
            rows.pop(0)


def recent(path, name, max_bytes=1500000):
    """Rows of one name (last ~30 min) from the recorder file.

    B553 (RAM): the old version parsed the WHOLE 1.5 MB tail into dicts for every name each time the file grew (once a minute):
    +17 MB and 220k objects in the 12 Dec memory profile. Now only the names asked for are kept, new bytes are read
    incrementally, and a line is parsed only when it belongs to one of those names. A trimmed/replaced file starts over."""
    path = Path(path)
    lock = _rc_lock
    if lock:
        lock.acquire()
    try:
        try:
            st = path.stat()
            with open(path, "rb") as fh:
                sig = (st.st_ino, fh.read(64))
                if _rc["path"] != str(path) or _rc["sig"] != sig or st.st_size < _rc["pos"]:
                    _rc.update(sig=sig, path=str(path), pos=st.st_size, part=b"", names={})
                wanted = _rc["names"]
                if name not in wanted:
                    # first ask for this name: one filtered scan of the tail up to the current read position
                    rows = []
                    wanted[name] = rows
                    lo = max(0, _rc["pos"] - max_bytes)
                    fh.seek(lo)
                    raw = fh.read(_rc["pos"] - lo)
                    lines = raw.split(b"\n")
                    if lo > 0:
                        lines = lines[1:]
                    one = {name: rows}
                    for ln in lines:
                        if _rc_match(ln, one):
                            _rc_add(ln, one)
                if st.st_size > _rc["pos"]:
                    fh.seek(_rc["pos"])
                    raw = _rc["part"] + fh.read(st.st_size - _rc["pos"])
                    _rc["pos"] = st.st_size
                    lines = raw.split(b"\n")
                    _rc["part"] = lines.pop()
                    for ln in lines:
                        if _rc_match(ln, wanted):
                            _rc_add(ln, wanted)
        except OSError:
            return []
        return list(_rc["names"].get(name) or [])
    finally:
        if lock:
            lock.release()


def outcomes(data, horizon=1800):
    """Hit rate of the verdict: share of BULL/BEAR calls where price went that way over the next `horizon` seconds."""
    stat = {"BULL": [0, 0, 0], "BEAR": [0, 0, 0]}     # right, wrong, flat
    for name, rows in data.items():
        for i, r in enumerate(rows):
            if r["t"] - rows[0]["t"] < 900:
                continue
            f = flow(rows[max(0, i - 40):i + 1], now=r["t"])
            if not f or abs(f["net"]) < 2:
                continue
            nxt = _at(rows, r["t"] + horizon)
            if not nxt or nxt["t"] - r["t"] < horizon * 0.8 or not r.get("px"):
                continue
            mv = (nxt["px"] - r["px"]) / r["px"] * 100.0
            k = "BULL" if f["net"] > 0 else "BEAR"
            if abs(mv) < MIN_PCT:
                stat[k][2] += 1
            elif (mv > 0) == (k == "BULL"):
                stat[k][0] += 1
            else:
                stat[k][1] += 1
    return stat


_NAME_RE = re.compile(rb'"n": ?"([^"]+)"')


def by_name(path):
    """B661: (name, rows) one name at a time. The whole 24 MB recorder file as dicts took +200 MB on the 945 MB server each time a report was built;
    now only the line positions of the file and the rows of ONE name are in memory."""
    pos = {}
    try:
        with open(path, "rb") as fh:
            at = 0
            for ln in fh:
                m = _NAME_RE.search(ln)
                if m:
                    pos.setdefault(m.group(1), array("Q")).append(at)
                at += len(ln)
            for key, offs in pos.items():
                rows, name = [], key.decode("utf-8", "replace")
                for o in offs:
                    fh.seek(o)
                    try:
                        r = json.loads(fh.readline())
                    except ValueError:
                        continue
                    if isinstance(r, dict) and r.get("n") == name:
                        rows.append(r)
                if rows:
                    yield name, rows
    except OSError:
        return


def report_lines(path):
    n_names = n_rows = 0
    tot_ = {hz: {"BULL": [0, 0, 0], "BEAR": [0, 0, 0]} for hz in HORIZONS}
    now_rows = []
    for name, rows in by_name(path):
        n_names += 1
        n_rows += len(rows)
        for hz in HORIZONS:
            st = outcomes({name: rows}, hz)
            for k in st:
                tot_[hz][k] = [a + b for a, b in zip(tot_[hz][k], st[k])]
        f = flow(rows, now=rows[-1]["t"])
        if f and abs(f["net"]) >= 2:
            now_rows.append("%s %s" % (name, "ऊपर" if f["net"] > 0 else "नीचे"))
    if not n_names:
        return ["पैसा-कहाँ रिकॉर्ड: अभी कोई डेटा नहीं"]
    lines = ["पैसा-कहाँ रिकॉर्ड (सिर्फ़ गिनती, सौदे पर असर नहीं): %d नाम • %d लाइनें" % (n_names, n_rows)]
    for hz in HORIZONS:
        st = tot_[hz]
        for k, lab in (("BULL", "ऊपर"), ("BEAR", "नीचे")):
            r, w, f = st[k]
            tot = r + w
            lines.append("  %d मिनट बाद • पैसा %s कहे: सही %d • ग़लत %d • सपाट %d%s" % (
                hz // 60, lab, r, w, f, (" • सही %d%%" % round(100 * r / tot)) if tot else ""))
    if now_rows:
        lines.append("  अभी पैसा: " + " • ".join(sorted(now_rows)[:14]))
    return lines


class Recorder:
    def __init__(self, path):
        self.path = Path(path)
        self.last = 0.0

    def tick(self, now, names, price_of, fut_of, chain_of, obox_of=None):
        if now - self.last < EVERY_S:
            return 0
        self.last = now
        rows = []
        for n in names:
            try:
                px = price_of(n)
                if not px:
                    continue
                rows.append(make_row(n, now, px, fut_of(n), chain_of(n), obox_of(n) if obox_of else None))
            except Exception:
                continue
        append(self.path, rows, now)
        return len(rows)


def due(names, last, now, age, limit):
    """Names whose last refresh is older than `age` seconds (oldest first, at most `limit`). `last` maps name -> last refresh time (missing = never)."""
    cand = [(last.get(n) or 0, n) for n in names if now - (last.get(n) or 0) > age]
    cand.sort()
    return [n for _t, n in cand[:limit]]


def write_priority(path, open_names, pool_names, now, batch=None):
    """The bot tells the data runner which names matter right now: names with an open / waiting trade ('open') and the chosen shortlist ('pool').
    B442: 'batch' = the next group of the other shares the bot will compare against the shortlist (fetched before it is ranked)."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"at": int(now), "open": list(open_names), "pool": list(pool_names), "batch": list(batch or [])}), encoding="utf-8")
    tmp.replace(path)


def read_batch(path, now, max_age=900):
    """B442: the batch of other shares the bot compares next ([] when none / old file)."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if 0 <= now - d["at"] <= max_age:
            return list(d.get("batch") or [])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return []


def read_priority(path, now, max_age=900):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if 0 <= now - d["at"] <= max_age:
            return list(d.get("open") or []), list(d.get("pool") or [])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return [], []


# ---- B553: "fresh data first" - the bot asks the data runner for a name's futures + chain right before an entry ----
WANT_FILE_NAME = "fresh-want.json"
WANT_MAX_AGE_S = 120


def write_want(path, name, now):
    """Add one name to the want list (older wants are dropped). Never raises."""
    path = Path(path)
    try:
        try:
            d = json.loads(path.read_text(encoding="utf-8")).get("names") or {}
        except (OSError, ValueError, AttributeError):
            d = {}
        d = {n: t for n, t in d.items() if type(t) in (int, float) and 0 <= now - t <= WANT_MAX_AGE_S}
        d[str(name)] = int(now)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"at": int(now), "names": d}), encoding="utf-8")
        tmp.replace(path)
        return True
    except OSError:
        return False


def read_want(path, now, max_age=WANT_MAX_AGE_S):
    """name -> asked-at, only wants younger than max_age (newest first order not guaranteed)."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8")).get("names") or {}
        return {n: t for n, t in d.items() if type(t) in (int, float) and 0 <= now - t <= max_age}
    except (OSError, ValueError, AttributeError):
        return {}


# ---- B414: live futures (price + OI) taken from the gateway's own batch quote call - no extra Dhan call while a trade is open ----
LIVE_FILE_NAME = "fut-live.json"
LIVE_KEEP_S = 1500
LIVE_BASE_MIN_S, LIVE_BASE_MAX_S, LIVE_BASE_BEST_S = 360, 1200, 600
LIVE_MIN_PRICE_FRAC, LIVE_MIN_OI_FRAC = 0.0005, 0.001   # same thresholds as the candle build-up (v3_fut_buildup)


def live_state(samples, now):
    """samples = [(t, price, oi)...] oldest first. -> {"t","px","oi"} plus "buildup","fo" when a baseline 6-20 min old exists and both moved enough."""
    if not samples:
        return None
    t1, p1, o1 = samples[-1]
    out = {"t": int(t1), "px": p1, "oi": o1}
    cand = [s for s in samples if LIVE_BASE_MIN_S <= t1 - s[0] <= LIVE_BASE_MAX_S]
    if not cand or not (p1 and o1):
        return out
    t0, p0, o0 = min(cand, key=lambda s: abs((t1 - s[0]) - LIVE_BASE_BEST_S))
    if not (p0 and o0 and p0 > 0 and o0 > 0):
        return out
    dp, do = (p1 - p0) / p0, (o1 - o0) / o0
    if abs(dp) < LIVE_MIN_PRICE_FRAC or abs(do) < LIVE_MIN_OI_FRAC:
        return out
    out["buildup"] = ("LONG_BUILDUP" if do > 0 else "SHORT_COVERING") if dp > 0 else ("SHORT_BUILDUP" if do > 0 else "LONG_UNWINDING")
    out["fo"] = round(100 * do, 2)
    return out


class LiveFut:
    """Keeps a short ring of (time, futures price, OI) per name and publishes the current state of every name to fut-live.json (at most every 5 s)."""

    def __init__(self, path):
        self.path = Path(path)
        self.rings = {}
        self.last_write = 0.0

    def add(self, name, now, px, oi):
        try:
            px, oi = float(px), float(oi)
        except (TypeError, ValueError):
            return
        if not (px > 0 and oi > 0):
            return
        r = self.rings.setdefault(name, [])
        if r and now - r[-1][0] < 10:
            r[-1] = (now, px, oi)
        else:
            r.append((now, px, oi))
        while r and now - r[0][0] > LIVE_KEEP_S:
            r.pop(0)

    def flush(self, now):
        if now - self.last_write < 5:
            return False
        self.last_write = now
        out = {}
        for n, r in self.rings.items():
            st = live_state(r, now)
            if st:
                out[n] = st
        try:
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps({"at": int(now), "names": out}), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            return False
        return True


def read_live(path, now, max_age=60):
    """name -> live state, only for names whose last sample is younger than max_age seconds."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return {n: s for n, s in (d.get("names") or {}).items() if isinstance(s, dict) and type(s.get("t")) in (int, float) and 0 <= now - s["t"] <= max_age}
    except (OSError, ValueError, AttributeError):
        return {}


# ---- B564: 1-minute candles built from the live tick feed (gateway side); the runner uses them between Data-API checks ----
TICK_BARS_FILE = "tick-bars.json"
TICK_BARS_KEEP = 20


class TickBars:
    """Per name: the bar of the running minute from tick prices and the day's running volume; closed minutes kept (last 20).
    A minute is only published when the feed was already running at its start (no half minute after a restart)."""

    def __init__(self, path):
        self.path = Path(path)
        self.cur = {}      # name -> [ts, o, h, l, c, cumvol_at_end]
        self.done = {}     # name -> [[ts, o, h, l, c, v], ...]
        self.first = {}    # name -> first tick time seen
        self.endvol = {}   # name -> running volume at the end of the last closed minute
        self.last_write = 0.0

    def add(self, name, now, px, cumvol=None):
        try:
            px = float(px)
        except (TypeError, ValueError):
            return
        if not (px > 0 and px == px):
            return
        try:
            cv = float(cumvol) if cumvol is not None else None
        except (TypeError, ValueError):
            cv = None
        m = int(now // 60) * 60
        self.first.setdefault(name, now)
        b = self.cur.get(name)
        if b is not None and b[0] != m:
            self._close(name, b)
            b = None
        if b is None:
            self.cur[name] = [m, px, px, px, px, cv]
        else:
            b[2] = max(b[2], px)
            b[3] = min(b[3], px)
            b[4] = px
            if cv is not None:
                b[5] = cv

    def _close(self, name, b):
        prev = self.endvol.get(name)
        cv = b[5]
        if cv is not None:
            self.endvol[name] = cv
        if self.first.get(name, b[0] + 1) > b[0]:
            return   # the feed started inside this minute: open/volume incomplete
        if cv is not None and prev is None:
            return   # no volume mark before this minute: its volume is unknown
        vol = max(0.0, cv - prev) if cv is not None else 0.0   # indices carry no volume
        lst = self.done.setdefault(name, [])
        lst.append([b[0], b[1], b[2], b[3], b[4], vol])
        del lst[:-TICK_BARS_KEEP]

    def roll(self, now):
        """Close the bars of names that had no tick since their minute ended."""
        m = int(now // 60) * 60
        for n, b in list(self.cur.items()):
            if b[0] < m:
                self._close(n, b)
                self.cur.pop(n, None)

    def flush(self, now, every=5):
        if now - self.last_write < every:
            return False
        self.last_write = now
        self.roll(now)
        try:
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps({"at": int(now), "names": self.done}), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            return False
        return True


def read_tick_bars(path, now, max_age=30):
    """name -> closed tick bars, only when the file itself is fresh (the feed is running)."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        if not (type(d.get("at")) in (int, float) and 0 <= now - d["at"] <= max_age):
            return {}
        return {n: b for n, b in (d.get("names") or {}).items() if isinstance(b, list) and b}
    except (OSError, ValueError, AttributeError):
        return {}


def merge_tick_bars(api_bars, tick_bars, now):
    """API bars up to the first tick bar, then the tick bars. None when the tick bars do not reach the last closed minute
    (then the Data API is asked as before)."""
    if not api_bars or not tick_bars:
        return None
    last_closed = int(now // 60) * 60 - 60
    if int(tick_bars[-1][0]) < last_closed:
        return None
    first = int(tick_bars[0][0])
    keep = [list(b) for b in api_bars if int(b[0]) < first]   # a tick-built minute replaces the API's (maybe half-finished) bar
    return keep + [list(b) for b in tick_bars]


# ---- B572 (owner 14 Dec, item 4): live O box from the tick feed's option contracts ----
# The gateway keeps a second Dhan WebSocket for the 7 ATM strikes (CE + PE) of the indices and the names that matter
# (open trades + shortlist) and writes their OI / previous-day OI / premium here every ~5 s. The runner turns each
# window into the same premium-weighted O lean the option-chain call gives (window_oi_change) - seconds old instead of
# 45-120 s. The chain call stays as the backup and as the check line. Read-only market data; never places an order.
LIVE_OI_FILE = "live-oi.json"
LIVE_OI_MAX_AGE_S = 20
LIVE_OI35_FILE = "live-oi35.json"   # B662: the slow shares' live O (written once a minute by the gateway's slow-oi thread)
LIVE_OI35_MAX_AGE_S = 180
PREV_OI_FILE = "prev-oi.json"   # B662: closing OI per strike from the evening chain pass; name -> {"for": the day it is "yesterday" of, "exp", "oi": {strike: [CE, PE]}}
LIVE_O_OFF_FILE = "live-o-off"   # this file in the private dir (or BOTKING_LIVE_O=0) = back to the chain-only O box
SURGE_FILE = "opt-surge.jsonl"
SURGE_MULT, SURGE_MIN_HIST = 3.0, 5


def atm_window_pairs(strikes, spot, contract, half=3):
    """2*half+1 (default 7) listed strikes centred on the one nearest `spot`: (atm, [(strike, (seg, sid) CE, (seg, sid) PE), ...]) or None.
    contract(strike, side) -> {"seg","sid"} or None. B603: half=10 gives an index's +-10 strikes (live PCR).
    B736: a strike listed with only its CALL or only its PUT is passed over and the next whole one taken. Until now one such strike near the price left the name
    without any window for the day (INFY, 30 and 31 Dec: "win" in every half-hour line, no evening measurement). More than max(2, half) of them = None, as before."""
    ks = sorted(set(float(k) for k in (strikes or []) if type(k) in (int, float) and k > 0))
    if not (type(spot) in (int, float) and spot > 0):
        return None
    left = max(2, half)
    while len(ks) >= 2 * half + 1:
        i = min(range(len(ks)), key=lambda j: (abs(ks[j] - spot), ks[j]))
        i = max(half, min(len(ks) - half - 1, i))
        out, torn = [], set()
        for k in ks[i - half:i + half + 1]:
            ce, pe = contract(k, "CE"), contract(k, "PE")
            if not ce or not pe:
                torn.add(k)
            else:
                out.append((k, (str(ce["seg"]), str(ce["sid"])), (str(pe["seg"]), str(pe["sid"]))))
        if not torn:
            return ks[i], out
        left -= len(torn)
        if left < 0:
            return None
        ks = [k for k in ks if k not in torn]
    return None


def live_oi_entry(window, row, now, prev_oi=None, why=None):
    """window = (atm, pairs) from atm_window_pairs; row(seg, sid) -> feed row. Every leg needs OI, previous-day OI and a premium,
    else None. Adds the ATM best bid/ask spread % (median of the legs that have one) and the ATM CE+PE day volume (record only).
    B581: prev_oi(strike, side) gives the previous-day OI from the option chain when the feed has not sent it (15 Dec: lo=0 all day);
    why (a dict) counts the first missing field per failed window: oi / poi / ltp."""
    atm, pairs = window
    rows, sprs, vol = [], [], 0
    for k, ce, pe in pairs:
        leg = {}
        for side, p in (("ce", ce), ("pe", pe)):
            r = row(p[0], p[1]) or {}
            oi, poi, ltp = r.get("oi"), r.get("poi"), r.get("ltp")
            if type(poi) not in (int, float) and prev_oi is not None:
                poi = prev_oi(k, side)
            bad = "oi" if type(oi) not in (int, float) else "poi" if type(poi) not in (int, float) else "ltp" if not (type(ltp) in (int, float) and ltp > 0) else None
            if bad:
                if why is not None:
                    why[bad] = why.get(bad, 0) + 1
                return None
            leg[side] = {"oi": oi, "previous_oi": poi, "last_price": ltp}
            if k == atm:
                b, a = r.get("bid"), r.get("ask")
                if type(b) in (int, float) and type(a) in (int, float) and 0 < b <= a:
                    sprs.append(round(200.0 * (a - b) / (a + b), 2))
                vol += int(r.get("vol") or 0)
        rows.append({"strike": k, "ce": leg["ce"], "pe": leg["pe"]})
    sprs.sort()
    return {"t": int(now), "atm": atm, "rows": rows, "spr": sprs[len(sprs) // 2] if sprs else None, "vol": vol}


def live_o_metrics(entry):
    """The chain-shaped metrics window_oi_change reads."""
    return {"atm_window": {"source": "dhan", "atm": entry.get("atm"), "rows": entry.get("rows") or []}}


def live_o_on(private_dir):
    return os.environ.get("BOTKING_LIVE_O", "1") != "0" and not os.path.exists(os.path.join(str(private_dir), LIVE_O_OFF_FILE))


def write_live_oi(path, names, now, extra=None):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(dict(extra or {}, at=int(now), names=names), separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def read_json(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def live_oi_rows(d, now, max_age):
    try:
        return {n: s for n, s in (d.get("names") or {}).items() if isinstance(s, dict) and type(s.get("t")) in (int, float) and 0 <= now - s["t"] <= max_age}
    except AttributeError:
        return {}


def read_live_oi(path, now, max_age=LIVE_OI_MAX_AGE_S):
    """name -> entry (with its "exp"), only for entries younger than max_age seconds."""
    return live_oi_rows(read_json(path), now, max_age)


def prev_oi_read(path, day):
    """B662: name -> entry, only the ones saved FOR this day (the closing OI of the trading day before it)."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return {n: e for n, e in (d.get("names") or {}).items() if isinstance(e, dict) and e.get("for") == day and isinstance(e.get("oi"), dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def prev_oi_of(entry, exp):
    """B662: a prev_oi(strike, side) reader for live_oi_entry; it answers None for another expiry or a strike that was not saved."""
    oi = entry["oi"] if isinstance(entry, dict) and str(entry.get("exp")) == str(exp) else {}

    def get(k, side):
        v = oi.get("%g" % float(k))
        x = v[0 if side == "ce" else 1] if isinstance(v, (list, tuple)) and len(v) == 2 else None
        return x if type(x) in (int, float) else None
    return get


def closing_oi(metrics):
    """B662: {strike: [CE OI, PE OI]} of a chain fetched while the market is closed. The chain's own "oi" is the closing OI; when Dhan has already
    rolled the day over (every oi is 0) its "previous_oi" is. None when neither is usable."""
    rows = ((metrics or {}).get("atm_window") or {}).get("rows") or []
    for field in ("oi", "previous_oi"):
        out = {}
        for r in rows:
            try:
                a, b = r["ce"].get(field), r["pe"].get(field)
                if type(a) in (int, float) and type(b) in (int, float):
                    out["%g" % float(r["strike"])] = [a, b]
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        if len(out) >= 7 and sum(a + b for a, b in out.values()) > 0:
            return out
    return None


def prev_oi_check(saved, metrics):
    """B662: how the OI we saved in the evening compares with Dhan's own previous_oi of the next day: (legs compared, legs within 1%, largest gap %)."""
    oi = (saved or {}).get("oi") or {}
    n = same = 0
    worst = 0.0
    for r in ((metrics or {}).get("atm_window") or {}).get("rows") or []:
        try:
            v = oi.get("%g" % float(r["strike"]))
            for i, side in enumerate(("ce", "pe")):
                po = r[side].get("previous_oi")
                if v and type(po) in (int, float) and type(v[i]) in (int, float):
                    d = abs(po - v[i]) * 100.0 / max(po, v[i], 1)
                    n += 1
                    same += d <= 1.0
                    worst = max(worst, d)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return n, same, round(worst, 1)


class SurgeRec:
    """ATM option volume per minute per name; a minute whose volume is >= SURGE_MULT x the average of the earlier minutes
    (at least SURGE_MIN_HIST of them) is written to opt-surge.jsonl with the spread. Record only - nothing reads it to trade."""

    def __init__(self, path, keep=15):
        self.path, self.keep = str(path), keep
        self.cur = {}    # name -> (minute, first vol seen in the minute, last vol)
        self.hist = {}   # name -> [per-minute volume, ...]
        self.day = None
        self.n = 0

    def add(self, name, now, vol, spr=None, day=None):
        if day is not None and day != self.day:
            self.day, self.n, self.cur, self.hist = day, 0, {}, {}
        if type(vol) not in (int, float) or vol <= 0:
            return None
        m = int(now // 60)
        c = self.cur.get(name)
        if c is None:
            self.cur[name] = (m, vol, vol)
            return None
        if m == c[0]:
            self.cur[name] = (m, c[1], vol)
            return None
        dv = max(0, c[2] - c[1])
        self.cur[name] = (m, c[2], vol)
        if name not in self.hist:   # the first minute seen is only part of a minute: it starts the history, it is not counted
            self.hist[name] = []
            return None
        h = self.hist[name]
        ev = None
        if len(h) >= SURGE_MIN_HIST:
            avg = sum(h) / len(h)
            if avg > 0 and dv >= SURGE_MULT * avg:
                ev = {"t": int(now), "name": name, "dv": int(dv), "avg": int(avg), "x": round(dv / avg, 1), "spr": spr}
                self.n += 1
                try:
                    p = Path(self.path)
                    if p.exists() and p.stat().st_size > 2000000:
                        lines = p.read_text(encoding="utf-8").splitlines()[-2000:]
                        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    with open(self.path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(ev) + "\n")
                except OSError:
                    pass
        h.append(dv)
        del h[:-self.keep]
        return ev


class LiveOCompare:
    """Runner side: each new chain O lean is compared with the live O lean of the same name at that moment (same side?)."""

    def __init__(self):
        self.day, self.n, self.same, self.seen = None, 0, 0, {}

    def add(self, day, name, chain_t, chain_bull, live_bull):
        if day != self.day:
            self.day, self.n, self.same, self.seen = day, 0, 0, {}
        if self.seen.get(name) == chain_t or type(chain_bull) not in (int, float) or type(live_bull) not in (int, float):
            return
        self.seen[name] = chain_t
        if chain_bull == 50 or live_bull == 50:
            return
        self.n += 1
        if (chain_bull > 50) == (live_bull > 50):
            self.same += 1


def tick_bar_compare(tick_bars, rest_bars, tol_pct=0.05):
    """B603 item 12 (shadow check of the B564 tick candles): closed tick bars vs REST candles of the same minute (rows [epoch, o, h, l, c, ...]).
    Returns (minutes compared, minutes whose close is within tol_pct %, mean abs close gap in %)."""
    rest = {}
    for r in rest_bars or ():
        try:
            rest[int(r[0]) // 60 * 60] = float(r[4])
        except (TypeError, ValueError, IndexError):
            continue
    n = ok = 0
    gap = 0.0
    for r in (tick_bars or ()):   # B564 writes closed minutes only
        c = rest.get(int(r[0]))
        if not c:
            continue
        g = abs(r[4] - c) / c * 100.0
        n += 1
        gap += g
        ok += g <= tol_pct
    return n, ok, (gap / n if n else None)
