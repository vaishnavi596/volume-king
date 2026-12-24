"""Momentum shares, PAPER ONLY (owner 23 Dec "कैश में शेयर खरीद के और वेट करके"): the 20 strongest of the 500 most traded NSE shares, equal money each, changed four times a year.

Pure rules + one JSON file; no order route, no broker import. The signal runner calls day_job() on trading evenings after 16:20 IST; it never
works between 09:00 and 15:45. Rule and 2006-2026 test: bot-king/momentum-plan-2026-12-23.md. Prices come once per evening: the list is made
on evening D and bought at the close of the next trading day, exactly as in the test."""
import json
import math
import os
import time
from datetime import datetime, timedelta, timezone

LIVE_ORDERS_ENABLED = False
IST = timezone(timedelta(hours=5, minutes=30))
CAP = 100000.0        # paper money at the start
N = 20                # shares held
KEEP = 40             # a held share stays while its rank is within this
TOP = 500             # ranked among the 500 most traded (126-day median of close x volume)
PRE = 1000            # only the 1000 most traded of the day get a history call (in 40 quarter ends of 2017-26 none of the 800 picks was outside)
MIN_PX = 20.0
MIN_BARS = 240
MAX_LOCK = 0.05       # share of the last 126 sessions with high == low (stuck in a circuit)
SLIP = 0.002          # each side, on top of the charges
BUY_FEE = 0.001 + 0.00015 + 0.0000307 * 1.18 + 0.000001 * 1.18   # STT, stamp, exchange + GST, SEBI + GST (Dhan and Zerodha pages, 23 Dec 2026)
SELL_FEE = 0.001 + 0.0000307 * 1.18 + 0.000001 * 1.18
DP = 14.75            # Rs 12.50 + GST per share name sold
MIN_GAP_DAYS = 45     # a first list made close to a quarter end is not made again a few days later
SCAN_MONTHS = (3, 6, 9, 12)
GAP_S = 1.3           # between two history calls
FUNDS = frozenset((   # exchange-traded funds in the EQ series on 18 Dec 2026 (ISIN INF...); a newer fund needs a year of prices before it could be ranked, and is
    "ABGSEC ABSL10BANK ABSLBANETF ABSLLIQUID ABSLMSCIN ABSLNN50ET ABSLPSE ALPHA ALPHAETF ALPL30IETF AONEGOLD AONELIQUID AONENIFTY AONESILVER AONETMMQ50 "
    "AONETOTAL AUTOBEES AUTOIETF AXISBPSETF BANK10ADD BANK10BETF BANKADD BANKBEES BANKBETA BANKBETF BANKCASE BANKETF BANKIETF BANKNIFTY1 BANKPSU BBETF0432 "
    "BBNPNBETF BBNPPGOLD BFSI BIRLALIQID BIRLATOTAL BNKETFAXIS BSE500IETF BSLGOLDETF BSLNIFTY BSLSENETFG CASHIETF CEMNTGROWW CHEMICAL CHOICEGOLD COMMOIETF "
    "CONS CONSUMAXIS CONSUMBEES CONSUMER CONSUMIETF CPSEETF DEFENCE DIVIDEND DIVOPPBEES EBANK10 EBANKNIFTY EBBETF0430 EBBETF0431 EBBETF0433 ECAPINSURE "
    "EENERGY EGOLD ELIQUID ELM250 ELMDIV EMETAL EMULTIMQ ENERGY ENERGYAXIS ENEXT50 ENIFTY EQUAL200 EQUAL50 EQUAL50ADD ESENSEX ESG ESILVER EVIETF EVINDIA "
    "FARBEES FINIETF FLEXIADD FMCGADD FMCGIETF GILT10BETA GILT5BETA GILT5YBEES GOLD1 GOLD360 GOLDADD GOLDAXIS GOLDBEES GOLDBETA GOLDBND GOLDCASE GOLDETF "
    "GOLDIETF GROWWCAPM GROWWCHEM GROWWDEFNC GROWWEV GROWWGOLD GROWWHOSPI GROWWLIQID GROWWLOVOL GROWWMC150 GROWWMETAL GROWWMOM50 GROWWN200 GROWWNET "
    "GROWWNIFTY GROWWNXT50 GROWWPOWER GROWWPSE GROWWPSUBK GROWWRAIL GROWWRLTY GROWWSC250 GROWWSLVR GSEC10ABSL GSEC10ADD GSEC10IETF GSEC10YEAR GSEC5IETF "
    "HDFCBSE500 HDFCGOLD HDFCGROWTH HDFCLIQUID HDFCLOWVOL HDFCMID150 HDFCMOMENT HDFCNEXT50 HDFCNIF100 HDFCNIFBAN HDFCNIFIT HDFCNIFTY HDFCNIMEG HDFCPSUBK "
    "HDFCPVTBAN HDFCQUAL HDFCSENSEX HDFCSILVER HDFCSML250 HDFCVALUE HEALTHADD HEALTHAXIS HEALTHCARE HEALTHIETF HEALTHY HFTSEINDIA HNGSNGBEES HSBCGOLD "
    "HYBRIDETF ICICIB22 IDFNIFTYET INFRA INFRABEES INFRAIETF INSURADD INSUREIETF INTERNET IT ITADD ITAXIS ITBEES ITBETA ITETF ITIETF IVZBANKNF IVZBSEBK10 "
    "IVZINGOLD IVZINNIFTY IVZSENSEX IVZSILVER JUNIORBEES LARGEMID50 LICMFGOLD LICNETFGSC LICNETFN50 LICNETFSEN LICNFNHGP LICNMID100 LIQGRWBEES LIQUID "
    "LIQUID1 LIQUIDADD LIQUIDBEES LIQUIDBETA LIQUIDBETF LIQUIDCASE LIQUIDETF LIQUIDIETF LIQUIDPLUS LIQUIDSBI LIQUIDSHRI LOWVOL LOWVOL1 LOWVOLIETF "
    "LTGILTBEES LTGILTCASE MAFANG MAHKTECH MAKEINDIA MANUFGBEES MASPTOP50 METAL METALIETF MID150 MID150BEES MID150CASE MIDBANKADD MIDCAP MIDCAPADD "
    "MIDCAPBETA MIDCAPETF MIDCAPIETF MIDQ50ADD MIDSELIETF MIDSMALL MNC MO10YGSEC MOALPHA50 MOBANK10 MOCAPITAL MODEFENCE MOENERGY MOGOLD MOGROWTH MOGSEC "
    "MOHEALTH MOINFRA MOIPO MOLOWVOL MOM30IETF MOMENTUM MOMENTUM30 MOMENTUM50 MOMETAL MOMGF MOMID100 MOMIDMTM MOMMIDCAP MOMNC MOMOMENTUM MON100 MON50EQUAL "
    "MONEXT50 MONIFTY MONIFTY100 MONIFTY500 MONQ50 MOOILGAS MOPSE MOPSUBANK MOPVTBANK MOQUALITY MOREALTY MOREIT MOSERVICE MOSILVER MOSMALL250 MOTOUR "
    "MOVALUE MSCI360 MSCIADD MSCIINDIA MULTICAP NETF NEXT30ADD NEXT50 NEXT50ADD NEXT50BETA NEXT50ETF NEXT50IETF NIF100BEES NIF100IETF NIF500BETA NIFTY1 "
    "NIFTY100EW NIFTYADD NIFTYAXIS NIFTYBEES NIFTYBETA NIFTYBETF NIFTYCASE NIFTYETF NIFTYIETF NIFTYJBLK NIFTYQLITY NPBET NV20 NV20BEES NV20IETF NXT100CASE "
    "OILIETF PHARMABEES PHARMAIETF POWERIETF PSUBANK PSUBANKADD PSUBNKBEES PSUBNKIETF PVTBANIETF PVTBANK PVTBANKADD PVTBKGROWW QGOLDHALF QNIFTY QUAL30IETF "
    "QUALITY30 SBI10YGILT SBIBANKNIF SBICONS SBIDEFETF SBIEQLWT50 SBIGOLD SBIIT SBILIQETF SBIMID150 SBIMIDMOM SBINEXT50 SBINIFTY50 SBIPSUBNK SBIPVTBNK "
    "SBIQUALITY SBISILVER SBISMLETF SBIVALETF SDL26BEES SECLEDBETA SELECTIPO SENSEXADD SENSEXAXIS SENSEXBETA SENSEXETF SENSEXIETF SHARIABEES SILVER "
    "SILVER001 SILVER1 SILVER360 SILVERADD SILVERAG SILVERAXIS SILVERBEES SILVERBETA SILVERBND SILVERCASE SILVERIETF SMALL250 SMALLADD SMALLCAP SMALLGROWW "
    "SMALLIETF SML100CASE SNXT30BEES SNXT50BETA TATAGOLD TATSILV TECH TNIDETF TOP100CASE TOP10ADD TOP15IETF TOP20 TWCGOLDETF UNIONGOLD VAL30IETF VALUE "
    "VALUEAXIS "
).split())            # caught by its type in the contract list or by its small daily moves (vol < 10%)


def ist_day(now):
    return datetime.fromtimestamp(now, IST).date()


def shares_from_master(lines):
    """Dhan's contract list, line by line -> (all share rows on NSE, {security id: symbol} of the EQ series without funds)."""
    import csv
    seen, out = 0, {}
    for row in csv.DictReader(lines):
        if row.get("SEM_EXM_EXCH_ID") != "NSE" or row.get("SEM_SEGMENT") != "E" or str(row.get("SEM_INSTRUMENT_NAME", "")).upper() != "EQUITY":
            continue
        sym = str(row.get("SEM_TRADING_SYMBOL") or "").strip().upper()
        kind = str(row.get("SEM_EXCH_INSTRUMENT_TYPE") or "").strip().upper()
        series = str(row.get("SEM_SERIES") or "").strip().upper()
        sid = str(row.get("SEM_SMST_SECURITY_ID") or "").strip()
        if (series not in ("EQ", "BE", "BZ") or "ETF" in kind or "MF" in kind or not sid.isdigit() or not sym or sym in FUNDS
                or sym.endswith("BEES") or sym.endswith("ETF") or "-RE" in sym):
            continue
        seen += 1
        if series == "EQ":
            out[sid] = sym
    return seen, out


def preselect(quotes, n=PRE):
    """{sid: [price, volume, ...]} -> the n security ids with the most money traded today."""
    val = [(float(q[0]) * float(q[1]), sid) for sid, q in quotes.items() if q and q[0] and q[1]]
    val.sort(reverse=True)
    return [sid for _v, sid in val[:n]]


def metrics(bars, days):
    """One share's daily bars [[ts,o,h,l,c,v],...] + the index's session dates -> {"m6","m12","vol","med","px"} or {"no": reason}."""
    by = {}
    for b in bars or []:
        if len(b) >= 6 and b[4] > 0:
            by[datetime.fromtimestamp(b[0], IST).date().isoformat()] = b
    days = list(days)
    if len(days) < 253 or days[-1] not in by:
        return {"no": "today"}
    year = [by[d] for d in days[-252:] if d in by]
    half = [by[d] for d in days[-126:] if d in by]
    if len(year) < MIN_BARS or len(half) < 0.95 * 126:
        return {"no": "short"}
    if by[days[-1]][4] < MIN_PX:
        return {"no": "price"}
    if sum(1 for b in half if b[2] == b[3]) > MAX_LOCK * len(half):
        return {"no": "circuit"}
    last, closes = None, []
    for d in days[-253:]:   # a session without a trade carries the last close
        last = by[d][4] if d in by else last
        closes.append(last)
    first = next(c for c in closes if c)
    closes = [c or first for c in closes]
    r = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    if min(r) < math.log(0.65) or max(r) > math.log(1.5):
        return {"no": "jump"}   # a split the price list did not adjust looks like this; such a share is left out, not guessed
    mean = sum(r) / len(r)
    vol = math.sqrt(sum((x - mean) ** 2 for x in r) / (len(r) - 1) * 252)
    if vol < 0.10:
        return {"no": "fund"}   # cash-like: no share moves this little
    money = sorted(b[4] * b[5] for b in half)
    k = len(money)
    med = (money[k // 2] + money[(k - 1) // 2]) / 2.0
    return {"m6": closes[-1] / closes[-127] - 1, "m12": closes[-1] / closes[0] - 1, "vol": vol, "med": med, "px": closes[-1]}


def _z(xs):
    m = sum(xs) / len(xs)
    s = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs)) or 1.0
    return [(x - m) / s for x in xs]


def rank(rows, top=TOP):
    """[{"sid","sym","m6","m12","vol","med","px"}] -> the `top` most traded, strongest first, with "score"."""
    pool = sorted(rows, key=lambda r: -r["med"])[:top]
    if len(pool) < 2:
        return []
    a, b = _z([r["m6"] / r["vol"] for r in pool]), _z([r["m12"] / r["vol"] for r in pool])
    for r, x, y in zip(pool, a, b):
        r["score"] = round((x + y) / 2.0, 4)
    return sorted(pool, key=lambda r: (-r["score"], r["sym"]))


def choose(ranked, held, slot, n=N, keep=KEEP):
    """Held shares still within the first `keep` stay (best first); free places go to the strongest shares that one slot can pay for."""
    pos = {r["sid"]: i for i, r in enumerate(ranked)}
    stay = sorted([s for s in held if pos.get(s, 10 ** 9) < keep], key=lambda s: pos[s])[:n]
    new = [r["sid"] for r in ranked[:3 * n] if r["sid"] not in stay and r["px"] * 1.03 <= slot][:n - len(stay)]
    return stay, new


def new_state(now):
    return {"v": 1, "start": None, "cap": CAP, "cash": CAP, "pos": {}, "closed": [], "eq": [], "list": [], "funnel": [], "pending": None,
            "scan": None, "last_scan": None, "last_look": None, "marked": None, "done": None, "guard": {"on": True, "v": CAP, "m": ""}, "charges": 0.0, "div_note": 1, "at": int(now)}


def value(st):
    return st["cash"] + sum(p["q"] * p["px"] for p in st["pos"].values())


def fill(st, px, day):
    """Carry out the waiting list at today's close: sell what left the list, then buy whole shares, then use what is left for one more share where
    a holding is furthest below its slot. A share without a price today is skipped (a sale waits for the next evening)."""
    want = st["pending"]
    stay, new = set(want["stay"]), list(want["new"])
    waiting = False
    for sid in [s for s in st["pos"] if s not in stay]:
        if sid not in px:
            waiting = True
            continue
        p = st["pos"].pop(sid)
        gross = p["q"] * px[sid] * (1 - SLIP)
        fee = gross * SELL_FEE + DP
        st["cash"] += gross - fee
        st["charges"] += fee
        st["closed"].append({"sym": p["sym"], "q": p["q"], "buy": p["buy"], "sell": round(px[sid], 2), "d0": p["d"], "d1": day,
                             "net": round(gross - fee - p["cost"], 2)})
        st["closed"] = st["closed"][-120:]
    slot = value(st) / N
    names = {r["sid"]: r for r in st["list"]}

    def buy(sid, q):
        each = px[sid] * (1 + SLIP)
        cost = q * each * (1 + BUY_FEE)
        st["cash"] -= cost
        st["charges"] += q * each * BUY_FEE
        p = st["pos"].get(sid)
        if p:
            p["buy"] = round((p["buy"] * p["q"] + each * q) / (p["q"] + q), 2)
            p["q"] += q
            p["cost"] = round(p["cost"] + cost, 2)
        else:
            st["pos"][sid] = {"sym": names[sid]["sym"], "q": q, "buy": round(each, 2), "cost": round(cost, 2), "px": px[sid], "d": day}
    fresh = [s for s in new if s in px and s in names and s not in st["pos"]]
    for sid in fresh:
        q = int(min(slot, st["cash"]) / (px[sid] * (1 + SLIP) * (1 + BUY_FEE)))
        if q > 0:
            buy(sid, q)
    for _i in range(3 * N):
        room = [(st["pos"][s]["q"] * px[s] / slot, s) for s in fresh if s in st["pos"]
                and px[s] * (1 + SLIP) * (1 + BUY_FEE) <= st["cash"] and (st["pos"][s]["q"] + 1) * px[s] <= 1.5 * slot]
        if not room:
            break
        buy(min(room)[1], 1)
    st["pending"] = {"stay": want["stay"] + new, "new": [], "d": want["d"]} if waiting else None
    st["start"] = st["start"] or day


def mark(st, px, nifty, above200, day):
    """New closes into the holdings and one point on the value line."""
    for sid, p in st["pos"].items():
        if sid not in px:
            p["stale"] = p.get("stale", 0) + 1
            continue
        p["px"] = px[sid]
        p.pop("stale", None)
    if not st["start"]:
        return
    v = value(st)
    g = st["guard"]
    if st["eq"] and st["eq"][-1][0] == day:
        return
    if st["eq"]:
        if g["on"]:
            g["v"] *= v / st["eq"][-1][1]
    else:
        g["v"], g["on"], g["m"] = v, bool(above200), day[:7]
    if g["m"] != day[:7]:   # looked at once a month: NIFTY under its 200-day average -> this second line sits in cash
        g["m"] = day[:7]
        if bool(above200) != g["on"]:
            g["on"] = bool(above200)
            g["v"] *= 1 - (SLIP + BUY_FEE)
    st["eq"].append([day, round(v, 2), round(nifty, 2), round(g["v"], 2)])
    if len(st["eq"]) > 900:   # after ~3.5 years keep every 5th old point
        st["eq"] = st["eq"][:-400:5] + st["eq"][-400:]


def scan_due(st, day, next_day):
    """First list at once; then on the last trading evening of March, June, September and December (or the first evening after it when that one was missed)."""
    if st.get("scan") and not st["scan"].get("look"):
        return True
    if (st.get("pending") or {}).get("new"):   # bought first; a sale that waits for a suspended share does not hold the next list back
        return False
    if not st.get("last_scan"):
        return True
    gap = (datetime.fromisoformat(day) - datetime.fromisoformat(st["last_scan"])).days
    if gap < MIN_GAP_DAYS:
        return False
    if int(day[5:7]) in SCAN_MONTHS and next_day[:7] != day[:7]:
        return True
    q_start = "%s-%02d-01" % (day[:4], (int(day[5:7]) - 1) // 3 * 3 + 1)
    return st["last_scan"] < (datetime.fromisoformat(q_start) - timedelta(days=MIN_GAP_DAYS)).date().isoformat()


def next_change(st):
    """Month of the next look at the list, "2027-03"."""
    if not st.get("last_scan"):
        return None
    d = (datetime.fromisoformat(st["last_scan"]) + timedelta(days=MIN_GAP_DAYS)).date()
    while d.month not in SCAN_MONTHS:
        d = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
    return d.isoformat()[:7]


def look_due(st, day, next_day):
    """The other month ends: the list is read again only to show which shares have dropped out of the first KEEP; nothing is bought or sold."""
    sc = st.get("scan")
    if sc and sc.get("look") and sc["d"] == day:
        return True
    if st.get("pending") or not st.get("last_scan") or next_day[:7] == day[:7]:
        return False
    seen = max(st["last_scan"], st.get("last_look") or "")
    return (datetime.fromisoformat(day) - datetime.fromisoformat(seen)).days >= 20


def view(st):
    """What the phone card needs, small (~5 KB)."""
    if not isinstance(st, dict) or st.get("v") != 1:
        return {"ok": False}
    ranks = {r["sid"]: r["r"] for r in st.get("list") or []}
    rows = [{"s": p["sym"], "q": p["q"], "b": p["buy"], "p": p["px"], "d": p["d"], "r": ranks.get(sid), "g": round((p["q"] * p["px"] / p["cost"] - 1) * 100, 1),
             "old": p.get("stale", 0)} for sid, p in st["pos"].items()]
    rows.sort(key=lambda r: (r["r"] or 999, r["s"]))
    eq = st.get("eq") or []
    v = value(st)
    nif = (eq[-1][2] / eq[0][2] - 1) * 100 if eq else None
    names = {r["sid"]: r["sym"] for r in st.get("list") or []}
    pend = st.get("pending")
    sc = st.get("scan")
    return {"ok": True, "at": st.get("at"), "start": st.get("start"), "cap": st["cap"], "v": round(v, 2), "cash": round(st["cash"], 2), "pct": round((v / st["cap"] - 1) * 100, 2),
            "nifty": None if nif is None else round(nif, 2), "guard": round((st["guard"]["v"] / st["cap"] - 1) * 100, 2) if eq else None, "guard_on": st["guard"]["on"],
            "rows": rows, "closed": st["closed"][-20:], "funnel": st.get("funnel") or [], "last_scan": st.get("last_scan"), "next": next_change(st),
            "look": st.get("last_look"), "leave": [r["s"] for r in rows if (r["r"] or 999) > KEEP] if not pend else [],
            "wait": [names.get(s, s) for s in (pend or {}).get("new", [])], "out": [st["pos"][s]["sym"] for s in st["pos"] if pend and s not in pend["stay"]],
            "on": (pend or {}).get("on"),
            "scan": [sc.get("i", 0), len(sc.get("ids") or [])] if sc and not sc.get("look") else None, "err": st.get("err"), "charges": round(st["charges"], 2),
            "worst": round(min([e[1] / max(x[1] for x in eq[:i + 1]) - 1 for i, e in enumerate(eq)] or [0]) * 100, 1)}


# ---- file + the evening job (called by the signal runner; every network step is a function passed in, so tests need no network) ----
def path():
    return os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "momentum-paper.json")


def load(p=None):
    try:
        with open(p or path(), encoding="utf-8") as fh:
            st = json.load(fh)
        return st if isinstance(st, dict) and st.get("v") == 1 else None
    except (OSError, ValueError):
        return None


def save(st, p=None):
    p = p or path()
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, separators=(",", ":"), ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, 0o640)
    os.replace(tmp, p)


def quiet(now):
    """Work only on weekdays 16:20-23:00 IST."""
    t = datetime.fromtimestamp(now, IST)
    return t.weekday() < 5 and 16 * 60 + 20 <= t.hour * 60 + t.minute < 23 * 60


def split_factor(stored, bars, day):
    """Dhan's daily list is adjusted for splits and bonuses: the close we stored on `day` against the same day's close read now gives the factor."""
    for b in reversed(bars or []):
        if datetime.fromtimestamp(b[0], IST).date().isoformat() == day and b[4] > 0:
            k = stored / b[4]
            return k if (k > 1.15 or k < 0.87) else 1.0
    return 1.0


def with_today(bars, q, now):
    """Dhan's daily list can lack today's bar in the evening: today's quote [price, volume, open, high, low] stands in for it."""
    bars = list(bars or [])
    if not q or not q[0] or (bars and ist_day(bars[-1][0]) >= ist_day(now)):
        return bars
    c = float(q[0])
    o, h, low = [float(x) if x else c for x in (list(q) + [0, 0, 0])[2:5]]
    ts = int(datetime.fromtimestamp(now, IST).replace(hour=9, minute=15, second=0, microsecond=0).timestamp())
    return bars + [[ts, o, max(h, c), min(low, c), c, float(q[1] or 0)]]


def day_job(io, now=None, p=None, sleep=time.sleep, budget_s=3000):
    """One evening step. io: nifty() -> [[ts,o,h,l,c,v]], next_day(day) -> iso, shares() -> (seen, {sid: sym}), quotes([sid]) -> {sid: [price, volume, open, high, low]},
    daily(sid) -> bars. Everything done is saved at once, so a restart in the middle carries on where it stopped. Returns a short word for the log."""
    now = now or time.time()
    st = load(p) or new_state(now)
    day = ist_day(now).isoformat()
    if st.get("done") == day:
        return "done"
    idx = io.nifty()
    days = [datetime.fromtimestamp(b[0], IST).date().isoformat() for b in idx]
    if not days or days[-1] != day:
        return "no-session"   # a holiday, or today's index price has not come yet
    nifty = idx[-1][4]
    above = nifty >= sum(b[4] for b in idx[-200:]) / min(200, len(idx))
    if st.get("marked") != day:
        ids = set(st["pos"]) | set((st.get("pending") or {}).get("new", []))
        px = {s: float(q[0]) for s, q in (io.quotes(sorted(ids)) if ids else {}).items() if q and q[0] and q[0] > 0}
        if ids and len(px) < 0.8 * len(ids):
            return "few-prices"

        for sid, pos in st["pos"].items():   # a big one-day jump: split or bonus? Then the share count changes, not the value
            new = px.get(sid)
            if new and not 0.75 < new / pos["px"] < 1.33:
                k = split_factor(pos["px"], io.daily(sid), st.get("marked") or pos["d"])
                if k != 1.0:
                    pos["q"], pos["buy"], pos["px"] = max(1, int(round(pos["q"] * k))), round(pos["buy"] / k, 2), pos["px"] / k
        if st.get("pending") and st["pending"]["d"] < day:
            fill(st, px, day)
        mark(st, px, nifty, above, day)
        st["marked"], st["at"] = day, int(now)
        save(st, p)
    nxt = io.next_day(day)
    trade = scan_due(st, day, nxt)
    if trade or look_due(st, day, nxt):
        sc = st.get("scan")
        if not sc or sc["d"] != day or bool(sc.get("look")) == trade:   # a scan that did not end the same evening starts again on fresh prices
            seen, shares = io.shares()
            if len(shares) < 1200:
                st["err"] = "सूची छोटी (%d)" % len(shares)
                save(st, p)
                return "small-list"
            sids, quotes = sorted(shares), {}
            for i in range(0, len(sids), 900):
                quotes.update(io.quotes(sids[i:i + 900]))
                sleep(2)
            ids = preselect(quotes)
            if len(ids) < 600:
                st["err"] = "भाव कम मिले (%d)" % len(ids)
                save(st, p)
                return "few-quotes"
            sc = st["scan"] = {"d": day, "look": not trade, "ids": ids, "names": {s: shares[s] for s in ids}, "q": {s: quotes[s] for s in ids}, "i": 0, "rows": [], "no": {}, "seen": seen, "eq": len(shares), "miss": []}
            save(st, p)
        def ask(sid):
            """One share's history into the scan; False when it did not come."""
            bars = None
            for k in range(3):
                try:
                    bars = io.daily(sid)
                    break
                except Exception as exc:
                    if getattr(exc, "code", None) == 502:   # this share's own history is not usable: one quick second try, not two minutes
                        if k:
                            break
                        sleep(3)
                    else:   # Dhan is busy or the gateway is away
                        sleep(20 * (k + 1))
            if bars is None:
                return False
            m = metrics(with_today(bars, sc["q"].get(sid), now), days)
            if "no" in m:
                sc["no"][m["no"]] = sc["no"].get(m["no"], 0) + 1
            else:
                sc["rows"].append({"sid": sid, "sym": sc["names"][sid], **{x: round(y, 5) for x, y in m.items()}})
            return True
        t0 = time.time()
        while sc["i"] < len(sc["ids"]):
            if time.time() - t0 > budget_s or not quiet(now + time.time() - t0):
                save(st, p)
                return "scan %d/%d" % (sc["i"], len(sc["ids"]))
            sid = sc["ids"][sc["i"]]
            if not ask(sid):
                sc["miss"].append(sid)
            sc["i"] += 1
            if sc["i"] % 50 == 0:
                save(st, p)
            sleep(GAP_S)
        if len(sc["miss"]) <= 0.05 * len(sc["ids"]):   # the few that did not come are asked once more at the end
            sc["miss"] = [sid for sid in sc["miss"] if not (sleep(GAP_S) or ask(sid))]
        st["missed"] = [sc["names"][sid] for sid in sc["miss"]][:60]
        if len(sc["miss"]) > 0.05 * len(sc["ids"]) or len(sc["rows"]) < 400:
            st["err"] = "%d शेयरों का भाव नहीं आया" % len(sc["miss"])
            st["scan"] = None
            save(st, p)
            return "scan-bad"
        ranked = rank(sc["rows"])
        held = set(st["pos"])
        st["list"] = [{"sid": r["sid"], "sym": r["sym"], "r": i + 1, "px": r["px"], "m6": round(r["m6"] * 100, 1), "m12": round(r["m12"] * 100, 1), "score": r["score"]}
                      for i, r in enumerate(ranked) if i < 3 * N or r["sid"] in held]
        st["no"], st["scan"], st["err"], st["last_look"] = sc["no"], None, None, day
        if trade:
            stay, new = choose(ranked, list(st["pos"]), value(st) / N)
            st["funnel"] = [sc["seen"], sc["eq"], len(sc["ids"]), len(sc["rows"]), len(ranked), len(stay) + len(new)]
            st["pending"], st["last_scan"] = {"stay": stay, "new": new, "d": day, "on": nxt}, day
    st["done"], st["at"] = day, int(now)
    save(st, p)
    return "ok"
