"""B286 memory bank (server only, pure Python + SQLite; no network, never places or changes an order).

It RECORDS: every paper trade with the market context at entry, every change of the advisor's opinion while the trade ran
(best/worst R reached) and the final outcome, plus the entry plan the owner was shown before ordering. The file lives in the private
directory, outside the code, so app installs/uninstalls/logins and server code updates never touch it. A dated backup is kept.
Nothing here feeds back into advice yet: learning from these rows is a separate, later step with minimum sample sizes."""
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
ADVICE_SAMPLE_SECONDS = 300          # a row on every change of opinion, else at most one per 5 minutes per trade
PLAN_DEDUPE_SECONDS = 60
KEEP_BACKUPS = 7
KEEP_ADVICE_DAYS = 400

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades(
  id TEXT PRIMARY KEY, symbol TEXT, kind TEXT, side TEXT, status TEXT, opened_at REAL, closed_at REAL,
  entry0 REAL, stop0 REAL, target0 REAL, qty0 REAL, lots0 INTEGER, win TEXT,
  ctx TEXT, mfe_r REAL, mae_r REAL, exit_price REAL, reason TEXT, pnl REAL, r_final REAL, hold_min REAL, averaged INTEGER,
  pos_json TEXT, ctx_missing INTEGER DEFAULT 0, first_seen REAL);
CREATE TABLE IF NOT EXISTS advice(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, pos_id TEXT, action TEXT, level TEXT, agree_pct INTEGER, r REAL, px REAL, yes TEXT, no TEXT);
CREATE INDEX IF NOT EXISTS advice_pos ON advice(pos_id, ts);
CREATE TABLE IF NOT EXISTS plans(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, underlying TEXT, expiry TEXT, strike REAL, side TEXT, premium REAL, plan TEXT,
  agree_pct INTEGER, max_pay REAL, stop_premium REAL, target_premium REAL, rr_now REAL, iv REAL, delta REAL, yes TEXT, no TEXT);
CREATE INDEX IF NOT EXISTS plans_ts ON plans(ts);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""


def _num(x):
    return float(x) if type(x) in (int, float) and x == x and abs(x) != float("inf") else None


def _js(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))[:6000]


def entry_snapshot(ctx, agreement_fn, direction):
    """Market context for one name at the moment a trade is first seen. `ctx` is trade_advisor.build_context output."""
    if not ctx:
        return None
    ag = agreement_fn(ctx, direction)
    box = ctx.get("box") or {}
    leans = {}
    for k in ("T", "C", "N", "F", "O", "M", "H"):
        v = box.get(k)
        if isinstance(v, dict):
            leans[k] = {"b": v.get("b"), "s": v.get("s")}
    prof = ctx.get("profile") or {}
    return {"price": ctx.get("price"), "vwap": ctx.get("vwap"), "atr5": ctx.get("atr5"), "day_high": ctx.get("day_high"),
            "day_low": ctx.get("day_low"), "tone": ctx.get("tone"), "agree": {"pct": ag.get("pct"), "n": ag.get("n"), "yes": ag.get("yes"), "no": ag.get("no")},
            "boxes": leans, "m60": ((box.get("M") or {}).get("h60") or {}).get("lean"),
            "daily": {k: prof.get(k) for k in ("atr14", "range10", "move5", "move30", "prev_close")} if prof else None,
            "scan": {tf: (ctx.get("scan") or {}).get(tf, {}).get("bias") for tf in ("1m", "5m", "15m")}}


class BrainMemory:
    def __init__(self, path, clock=time.time):
        self.path = str(path)
        self.clock = clock
        self.lock = threading.Lock()
        self.last_error = None
        self.last_write_at = None
        self._plan_seen = {}
        self._last_advice = {}
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        self.db.commit()
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    # ---- writers (all swallow-and-count errors at the call site; they must never break the paper engine) ----
    def _w(self, sql, args=()):
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            self.last_write_at = self.clock()
            return cur

    def record_plan(self, underlying, expiry, strike, side, premium, res):
        """The entry plan shown to the owner before ordering (deduped per contract/premium)."""
        if not isinstance(res, dict) or not res.get("plan"):
            return False
        key = (underlying, str(expiry), strike, side, round(float(premium), 2))
        now = self.clock()
        if now - self._plan_seen.get(key, 0) < PLAN_DEDUPE_SECONDS:
            return False
        self._plan_seen[key] = now
        if len(self._plan_seen) > 500:
            self._plan_seen = {k: v for k, v in self._plan_seen.items() if now - v < PLAN_DEDUPE_SECONDS}
        self._w("INSERT INTO plans(ts,underlying,expiry,strike,side,premium,plan,agree_pct,max_pay,stop_premium,target_premium,rr_now,iv,delta,yes,no) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (now, underlying, str(expiry), strike, side, float(premium), res.get("plan"), res.get("agree_pct"), res.get("max_pay"),
                 res.get("stop_premium"), res.get("target_premium"), res.get("rr_now"), res.get("iv"), res.get("delta"),
                 _js(res.get("yes")), _js(res.get("no"))))
        return True

    def record_advice(self, item, now=None):
        """One opinion on one open trade; also keeps the best/worst R the trade reached."""
        pid = item.get("id")
        if not pid:
            return False
        now = now or self.clock()
        r = _num(item.get("r"))
        if r is not None:
            self._w("UPDATE trades SET mfe_r=CASE WHEN mfe_r IS NULL OR ?>mfe_r THEN ? ELSE mfe_r END, "
                    "mae_r=CASE WHEN mae_r IS NULL OR ?<mae_r THEN ? ELSE mae_r END WHERE id=? AND status='OPEN'", (r, r, r, r, pid))
        last = self._last_advice.get(pid)
        changed = last is None or last[0] != item.get("action")
        if not changed and now - last[1] < ADVICE_SAMPLE_SECONDS:
            return False
        self._last_advice[pid] = (item.get("action"), now)
        self._w("INSERT INTO advice(ts,pos_id,action,level,agree_pct,r,px,yes,no) VALUES(?,?,?,?,?,?,?,?,?)",
                (now, pid, item.get("action"), item.get("level"), item.get("agree_pct"), r, _num(item.get("px")),
                 _js(item.get("yes")), _js(item.get("no"))))
        return True

    def sync(self, positions, snapshot_fn=None, now=None):
        """Reconcile with the paper engine's position list: first sight of a trade stores its entry context; a closed one is finalised.
        Returns (opened, closed) counts."""
        now = now or self.clock()
        opened = closed = 0
        for p in positions or []:
            pid = p.get("id")
            if not pid:
                continue
            with self.lock:
                row = self.db.execute("SELECT status FROM trades WHERE id=?", (pid,)).fetchone()
            status = p.get("status")
            if row is None:
                if status in ("OPEN", "CLOSED"):          # earlier closed trades are kept too (outcome only, no entry context)
                    ctx = None
                    if snapshot_fn and status == "OPEN":
                        try:
                            ctx = snapshot_fn(p)
                        except Exception as exc:                       # a missing snapshot must not lose the trade itself
                            self.last_error = type(exc).__name__
                    fills = p.get("fills") or []
                    f0 = fills[0] if fills else None
                    qty0 = f0["qty"] if f0 else p.get("qty")
                    entry0 = f0["price"] if f0 else p.get("entry")
                    self._w("INSERT OR IGNORE INTO trades(id,symbol,kind,side,status,opened_at,entry0,stop0,target0,qty0,lots0,win,ctx,ctx_missing,first_seen) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (pid, p.get("symbol"), p.get("kind") or "EQUITY", p.get("side"), "OPEN", p.get("opened_at"), entry0, p.get("stop"),
                             p.get("target"), qty0, (f0 or {}).get("lots") or p.get("lots"), p.get("window"), _js(ctx) if ctx else None,
                             0 if ctx else 1, now))
                    opened += 1
                    row = ("OPEN",)
            if status == "CLOSED" and row and row[0] == "OPEN":
                self._finalise(p, now)
                closed += 1
        return opened, closed

    def _finalise(self, p, now):
        with self.lock:
            t = self.db.execute("SELECT entry0,stop0,qty0,opened_at FROM trades WHERE id=?", (p["id"],)).fetchone()
        entry0, stop0, qty0, opened_at = t if t else (None, None, None, None)
        risk = abs(entry0 - stop0) * qty0 if (entry0 and stop0 and qty0) else None
        pnl = _num(p.get("pnl"))
        r_final = round(pnl / risk, 3) if (risk and pnl is not None) else None
        closed_at = p.get("closed_at") or now
        hold = round((closed_at - (opened_at or closed_at)) / 60.0, 1) if opened_at else None
        self._w("UPDATE trades SET status='CLOSED', closed_at=?, exit_price=?, reason=?, pnl=?, r_final=?, hold_min=?, averaged=?, pos_json=? WHERE id=?",
                (closed_at, _num(p.get("exit")), p.get("reason"), pnl, r_final, hold, 1 if p.get("averaged") else 0, _js(p)[:6000], p["id"]))
        self._last_advice.pop(p["id"], None)

    # ---- readers ----
    def closed_rows(self, limit=40, pid=None):
        """B312: closed trades (newest first) with the columns the trade review needs."""
        cols = "id,symbol,side,reason,pnl,r_final,mfe_r,mae_r,hold_min,averaged,ctx,closed_at,pos_json"
        with self.lock:
            if pid:
                cur = self.db.execute("SELECT %s FROM trades WHERE id=? AND status='CLOSED'" % cols, (pid,))
            else:
                cur = self.db.execute("SELECT %s FROM trades WHERE status='CLOSED' ORDER BY closed_at DESC LIMIT ?" % cols, (int(limit),))
            names = [d[0] for d in cur.description]
            rows = [dict(zip(names, r)) for r in cur.fetchall()]
        for r in rows:   # B715: the net the order list shows ("pnl" is before costs)
            try:
                r["net"] = _num(json.loads(r.pop("pos_json") or "{}").get("net_pnl"))
            except (ValueError, AttributeError):
                r["net"] = None
        return rows

    def summary(self):
        with self.lock:
            c = self.db.cursor()
            n_t, n_open = c.execute("SELECT COUNT(*), SUM(status='OPEN') FROM trades").fetchone()
            n_closed_ctx = c.execute("SELECT COUNT(*) FROM trades WHERE status='CLOSED' AND ctx_missing=0").fetchone()[0]
            n_a = c.execute("SELECT COUNT(*) FROM advice").fetchone()[0]
            n_p = c.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
        try:
            size = os.path.getsize(self.path)
        except OSError:
            size = None
        return {"trades": n_t or 0, "open": n_open or 0, "closed_with_context": n_closed_ctx, "advice_rows": n_a, "plans": n_p,
                "bytes": size, "last_write_at": self.last_write_at, "last_error": self.last_error}

    # ---- daily backup + trim ----
    def backup_daily(self, now=None):
        """After the close (16:00 IST+), once per day: consistent copy next to the database; keeps the last 7; trims very old advice rows."""
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        if t.hour < 16:
            return None
        day = t.strftime("%Y%m%d")
        dest = "%s.bak-%s" % (self.path, day)
        if os.path.exists(dest):
            return None
        tmp = dest + ".tmp"
        with self.lock:
            out = sqlite3.connect(tmp)
            try:
                self.db.backup(out)
            finally:
                out.close()
            os.replace(tmp, dest)
            self.db.execute("DELETE FROM advice WHERE ts<?", (now - KEEP_ADVICE_DAYS * 86400,))
            self.db.commit()
        base = os.path.basename(self.path) + ".bak-"
        folder = os.path.dirname(self.path) or "."
        old = sorted(f for f in os.listdir(folder) if f.startswith(base) and not f.endswith(".tmp"))
        for f in old[:-KEEP_BACKUPS]:
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass
        return dest
