"""B244 server-side PAPER position manager (hold / sell / stop-loss / target).

Paper only. This module never talks to Dhan and never places an order of any
kind. It keeps simulated positions in a small JSON file and closes them when a
supplied last price crosses the stop-loss or target. A live adapter would be a
separate, fail-closed module and does not exist.
"""
import json
import os, math, os, threading, time, uuid

MAX_OPEN = 100   # B272: the owner places many paper orders in a day
MAX_QTY = 100000
MAX_LEVELS = 3
MAX_TOTAL_LOTS = 50
LIVE_ORDERS_ENABLED = False  # constant; nothing in this module reads a switch

# B295: ESTIMATED trading costs for a paper trade (rates change; these are planning figures, not a contract note).
ORDER_FEE = 25.0               # B501: flat cost per executed order
BROKERAGE_FLAT = 20.0          # per executed order, capped at BROKERAGE_PCT of turnover for equity
BROKERAGE_PCT = 0.0003
GST = 0.18
COST_RATES = {                 # sell-side STT, exchange charge (both sides), stamp (buy side), slippage guess per side
    "equity": {"stt_sell": 0.00025, "exch": 0.0000297, "stamp_buy": 0.00003, "slip": 0.0003},
    "option": {"stt_sell": 0.001, "exch": 0.0003503, "stamp_buy": 0.00003, "slip": 0.0025}}
SEBI_FEE = 0.000001


def estimate_costs(pos):
    """Estimated total cost (brokerage + STT + exchange + SEBI + stamp + GST + slippage guess) of a CLOSED paper position."""
    kind = "option" if isinstance(pos.get("instrument"), dict) else "equity"
    r = COST_RATES[kind]
    exit_px = float(pos.get("exit") or 0)
    if pos.get("fills"):
        buys = [(f["price"], f["qty"]) for f in pos["fills"]]
    else:
        buys = [(pos.get("entry") or 0, pos.get("qty") or 0)]
    qty = sum(q for _, q in buys)
    entry_val = sum(px * q for px, q in buys)
    exit_val = exit_px * qty
    if pos.get("side") == "SELL":
        buy_val, sell_val, n_buy, n_sell = exit_val, entry_val, 1, len(buys)
    else:
        buy_val, sell_val, n_buy, n_sell = entry_val, exit_val, len(buys), 1
    turnover = buy_val + sell_val
    orders = n_buy + n_sell
    return round(ORDER_FEE * orders, 2)   # B501 (owner 10 Dec): flat Rs25 per order (buy or sell), per trade not per lot; no STT/slippage/GST for now
    if kind == "equity":
        brokerage = sum(min(BROKERAGE_FLAT, BROKERAGE_PCT * v) for v in [buy_val / max(n_buy, 1)] * n_buy + [sell_val / max(n_sell, 1)] * n_sell)
    else:
        brokerage = BROKERAGE_FLAT * orders
    exch = r["exch"] * turnover
    sebi = SEBI_FEE * turnover
    total = (brokerage + r["stt_sell"] * sell_val + exch + sebi + r["stamp_buy"] * buy_val
             + GST * (brokerage + exch + sebi) + r["slip"] * turnover)
    return round(total, 2)


WINDOWS = (("OPEN_VOLATILE", 555, 585), ("SETTLING", 585, 600), ("BEST_TREND", 600, 690),
           ("MIDDAY_QUIET", 690, 810), ("AFTERNOON", 810, 900), ("LATE_RISKY", 900, 931))


def entry_window(ts):
    """IST time-window label for an epoch timestamp (general market-hours table; same table as the phone)."""
    from datetime import datetime, timezone, timedelta
    t = datetime.fromtimestamp(ts, timezone(timedelta(hours=5, minutes=30)))
    m = t.hour * 60 + t.minute
    for name, a, b in WINDOWS:
        if a <= m < b:
            return name
    return "OTHER"


class PaperEngine:
    """One paper book."""

    def __init__(self, path=None, clock=time.time):
        self.path = path
        self.clock = clock
        self.lock = threading.RLock()
        self.positions = []
        self.last_price = {}
        self.price_at = {}
        self.started_at = clock()
        self.last_eval_at = None
        self.last_error = None
        self.peak = {"day": "", "day_peak": 0.0, "day_at": 0, "all_peak": 0.0, "all_day": "", "all_at": 0}   # B326: most capital in trades at one time
        self._load()

    # ---- persistence ----
    def _load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data.get("positions"), list):
                self.positions = [p for p in data["positions"] if isinstance(p, dict)]
            if isinstance(data.get("peak"), dict):
                self.peak.update({k: data["peak"][k] for k in self.peak if k in data["peak"]})
        except (OSError, ValueError):
            self.last_error = "state file unreadable; started empty"

    def _save(self):
        if not self.path:
            return
        for p in self.positions:   # B661: the last seen price of an open trade survives a restart (used only if its contract expires unseen)
            if p.get("status") == "OPEN" and self._num(self.last_price.get(p.get("symbol"))):
                p["mark"] = self.last_price[p["symbol"]]
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"positions": self.positions, "peak": self.peak}, fh)
            os.replace(tmp, self.path)
        except OSError:
            self.last_error = "state file not writable"

    # ---- helpers ----
    @staticmethod
    def _num(v):
        return type(v) in (int, float) and math.isfinite(v) and v > 0

    @staticmethod
    def _fin(v):
        """B583: a P&L figure may be negative (_num is for prices/times and rejected every losing net_pnl, so a losing trade counted GROSS)."""
        return type(v) in (int, float) and math.isfinite(v)

    def open_positions(self):
        return [p for p in self.positions if p.get("status") == "OPEN"]

    @staticmethod
    def _invested(p):
        """Rupees held in one open position: bought fills minus what was sold back (partial profit)."""
        try:
            if p.get("fills"):
                return max(0.0, sum(f["price"] * f["qty"] for f in p["fills"]) - sum(sd["price"] * sd["qty"] for sd in p.get("sold", [])))
            return float(p.get("entry") or 0) * float(p.get("qty") or 0)
        except (KeyError, TypeError, ValueError):
            return 0.0

    def invested_now(self):
        return round(sum(self._invested(p) for p in self.open_positions()), 2)

    def _track_peak(self):
        """B326 (owner 02 Dec): remember the highest capital in open trades at one moment, today and overall. Called on every price tick and open."""
        now = self.clock()
        day = self._bucket(now, "day")
        cur = self.invested_now()
        pk = self.peak
        if pk.get("day") != day:
            pk.update({"day": day, "day_peak": 0.0, "day_at": 0})
        changed = False
        if cur > pk["day_peak"] + 0.5:
            pk["day_peak"], pk["day_at"] = cur, int(now)
            changed = True
        if cur > pk["all_peak"] + 0.5:
            pk["all_peak"], pk["all_day"], pk["all_at"] = cur, day, int(now)
            changed = True
        return changed

    def capital_view(self):
        with self.lock:
            self._track_peak()
            pk = self.peak
            return {"now": self.invested_now(), "day_peak": pk["day_peak"], "day_at": pk["day_at"], "all_peak": pk["all_peak"], "all_day": pk["all_day"], "all_at": pk["all_at"]}

    quote_fn = None   # B667: (segment, security id) -> {"bid", "ask", "ltp", "t"} of the live feed, set by the gateway; None in tests and tools

    def _ba(self, pos):
        """B667: [bid, ask] of a position's option right now (at most a minute old), or None. A record of the real buy / sell gap; never raises."""
        ins = pos.get("instrument")
        if self.quote_fn is None or not isinstance(ins, dict):
            return None
        try:
            q = self.quote_fn(ins["seg"], ins["sid"])
            if q and self._num(q.get("bid")) and self._num(q.get("ask")) and q["bid"] <= q["ask"] and self.clock() - q["t"] <= 60:
                return [q["bid"], q["ask"]]
        except Exception:
            pass
        return None

    def mark(self, pos_id, **kw):
        """B667: extra marks on an open position (who opened it, sold at the bid or not)."""
        with self.lock:
            pos = next((p for p in self.positions if p["id"] == pos_id), None)
            if pos is not None:
                pos.update({k: v for k, v in kw.items() if k in ("src", "at_bid", "tag", "ba")})
                self._save()
                return dict(pos)

    # ---- commands ----
    def _today_net(self):
        """Closed paper P&L (net of estimated costs) of the current IST day."""
        today = self._bucket(self.clock(), "day")
        tot = 0.0
        for p in self.positions:
            if p.get("status") == "CLOSED" and self._num(p.get("closed_at")) and self._bucket(p["closed_at"], "day") == today:
                tot += p["net_pnl"] if self._fin(p.get("net_pnl")) else float(p.get("pnl") or 0)   # B583
        return round(tot, 2)

    def _settings_file(self):
        return (self.path + ".settings.json") if self.path else None

    def get_settings(self):
        """B298: owner settings saved from the app (file wins; else the old environment variables). daily_loss 0 = no limit."""
        data = {}
        sp = self._settings_file()
        if sp and os.path.exists(sp):
            try:
                with open(sp, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except (OSError, ValueError):
                data = {}
        if not isinstance(data, dict):
            data = {}
        if "daily_loss" in data and isinstance(data["daily_loss"], (int, float)) and not isinstance(data["daily_loss"], bool):
            loss = float(data["daily_loss"])
        else:
            try:
                loss = float(os.environ.get("BOTKING_PAPER_DAILY_LOSS", "0"))
            except ValueError:
                loss = 0.0
        sq = data["square_off"] if isinstance(data.get("square_off"), bool) else os.environ.get("BOTKING_PAPER_SQUAREOFF", "") == "1"
        return {"daily_loss": loss if loss > 0 else 0.0, "square_off": bool(sq)}

    def set_settings(self, daily_loss, square_off):
        if isinstance(daily_loss, bool) or not isinstance(daily_loss, (int, float)) or not (0 <= daily_loss <= 10_000_000):
            raise ValueError("BAD_DAILY_LOSS")
        if not isinstance(square_off, bool):
            raise ValueError("BAD_SQUARE_OFF")
        sp = self._settings_file()
        if not sp:
            raise ValueError("NO_STATE_FILE")
        with self.lock:
            tmp = sp + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"daily_loss": float(daily_loss), "square_off": square_off}, fh)
            os.replace(tmp, sp)
        return self.get_settings()

    def daily_loss_limit(self):
        """B295/B298: rupees per day (app setting, else BOTKING_PAPER_DAILY_LOSS). None = no limit."""
        v = self.get_settings()["daily_loss"]
        return v if v > 0 else None

    def _check_daily_loss(self):
        lim = self.daily_loss_limit()
        if lim is not None and self._today_net() <= -lim:
            raise ValueError("DAILY_LOSS_LIMIT")

    def open(self, symbol, side, qty, entry, stop, target=None, meta=None):
        with self.lock:
            self._check_daily_loss()
            if not isinstance(symbol, str) or not symbol or len(symbol) > 32:
                raise ValueError("symbol required")
            if side not in ("BUY", "SELL"):
                raise ValueError("side must be BUY or SELL")
            if type(qty) is not int or not 1 <= qty <= MAX_QTY:
                raise ValueError("qty out of range")
            if not self._num(entry) or not self._num(stop):
                raise ValueError("entry and stop-loss are required")
            if target is not None and not self._num(target):
                raise ValueError("target invalid")
            if side == "BUY" and not (stop < entry and (target is None or target > entry)):
                raise ValueError("BUY needs stop below and target above entry")
            if side == "SELL" and not (stop > entry and (target is None or target < entry)):
                raise ValueError("SELL needs stop above and target below entry")
            if len(self.open_positions()) >= MAX_OPEN:
                raise ValueError("too many open paper positions")
            pos = {"id": uuid.uuid4().hex[:10], "symbol": symbol, "side": side,
                   "qty": qty, "entry": float(entry), "stop": float(stop),
                   "target": None if target is None else float(target),
                   "opened_at": self.clock(), "status": "OPEN",
                   "mode": "PAPER"}
            if isinstance(meta, dict):   # B270: where the entry price came from (audit trail)
                for k in ("entry_source", "entry_price_at", "phone_entry"):
                    if k in meta:
                        pos[k] = meta[k]
            self.positions.append(pos)
            self._save()
            return dict(pos)

    def open_option(self, label, instrument, lot_size, lots, entry, stop, target,
                    levels=None, target_avg=None, expires_at=None, stop_avg=None, pending=False, partial_pct=None):
        """B249: paper BUY of ONE option contract with optional averaging levels.

        Only BUY (long premium). Averaging adds lots to the SAME contract when its
        premium falls to an owner-typed level; the stop-loss is a fixed premium
        price that is never removed; two targets: one if never averaged, one after.
        """
        with self.lock:
            self._check_daily_loss()
            if not isinstance(label, str) or not label or len(label) > 40:
                raise ValueError("label required")
            if (not isinstance(instrument, dict) or not isinstance(instrument.get("seg"), str)
                    or type(instrument.get("sid")) is not int):
                raise ValueError("instrument required")
            if type(lot_size) is not int or not 1 <= lot_size <= MAX_QTY:
                raise ValueError("lot size invalid")
            if type(lots) is not int or not 1 <= lots <= MAX_TOTAL_LOTS:
                raise ValueError("lots out of range")
            if not self._num(entry) or (stop is not None and not self._num(stop)) or (target is not None and not self._num(target)):
                raise ValueError("entry must be a number; stop-loss and target must be numbers or left empty (editable later)")
            if (stop is not None and stop >= entry) or (target is not None and target <= entry):
                raise ValueError("BUY needs stop below and target above entry")
            clean = []
            for lv in (levels or []):
                if (not isinstance(lv, dict) or not self._num(lv.get("price"))
                        or type(lv.get("lots")) is not int or not 1 <= lv["lots"] <= MAX_TOTAL_LOTS):
                    raise ValueError("averaging level invalid")
                price = float(lv["price"])
                if not ((stop is None or stop < price) and price < entry):
                    raise ValueError("averaging level must be above stop-loss and below entry")
                clean.append({"price": price, "lots": lv["lots"]})
            if len(clean) > MAX_LEVELS:
                raise ValueError("too many averaging levels")
            clean.sort(key=lambda x: -x["price"])
            if len({x["price"] for x in clean}) != len(clean):
                raise ValueError("duplicate averaging level")
            if lots + sum(x["lots"] for x in clean) > MAX_TOTAL_LOTS:
                raise ValueError("total lots too high")
            ta = None
            if target_avg is not None:
                if not self._num(target_avg):
                    raise ValueError("averaged target invalid")
                ta = float(target_avg)
                if clean:
                    first_avg = (entry * lots + clean[0]["price"] * clean[0]["lots"]) / (lots + clean[0]["lots"])
                    if ta <= first_avg:
                        raise ValueError("averaged target must be above the averaged price")
                else:
                    raise ValueError("averaged target needs an averaging level")
            sa = None
            if stop_avg is not None:
                if not clean:
                    raise ValueError("averaged stop-loss needs an averaging level")
                if not self._num(stop_avg) or not 0 < stop_avg < clean[-1]["price"]:
                    raise ValueError("averaged stop-loss must be below the lowest averaging level")
                sa = float(stop_avg)
            pp = None
            if partial_pct is not None:   # B304: book part of the lots when this share of the way to the target is reached
                if not (self._num(partial_pct) and 10 <= partial_pct <= 90):
                    raise ValueError("partial profit % must be between 10 and 90")
                if lots < 2:
                    raise ValueError("partial profit needs at least 2 lots")
                if target is None:
                    raise ValueError("partial profit needs a target")
                pp = float(partial_pct)
            if len(self.open_positions()) + len(self.pending_positions()) >= MAX_OPEN:
                raise ValueError("too many open paper positions")
            qty = lots * lot_size
            if pending:   # B303: waiting (limit) entry: nothing is bought until the premium falls to the owner's price
                pos = {"id": uuid.uuid4().hex[:10], "symbol": label, "side": "BUY", "kind": "OPTION",
                       "instrument": {"seg": instrument["seg"], "sid": instrument["sid"]},
                       "lot_size": lot_size, "lots": lots, "qty": qty, "entry": float(entry), "limit": float(entry),
                       "stop": None if stop is None else float(stop), "target": None if target is None else float(target),
                       "target_if_averaged": ta, "stop_if_averaged": sa, "levels": clean, "level_expires_at": expires_at,
                       "averaged": False, "fills": [], "opened_at": self.clock(), "pending_expires_at": self._day_end(), "partial_pct": pp,
                       "window": entry_window(self.clock()), "status": "PENDING", "mode": "PAPER"}
                self.positions.append(pos)
                self._save()
                return dict(pos)
            pos = {"id": uuid.uuid4().hex[:10], "symbol": label, "side": "BUY", "kind": "OPTION",
                   "instrument": {"seg": instrument["seg"], "sid": instrument["sid"]},
                   "lot_size": lot_size, "lots": lots, "qty": qty, "entry": float(entry),
                   "stop": None if stop is None else float(stop), "target": None if target is None else float(target), "target_if_averaged": ta, "stop_if_averaged": sa,
                   "levels": clean, "level_expires_at": expires_at, "averaged": False, "partial_pct": pp,
                   "fills": [{"price": float(entry), "qty": qty, "lots": lots, "t": self.clock()}],
                   "opened_at": self.clock(), "window": entry_window(self.clock()), "status": "OPEN", "mode": "PAPER"}
            _ba = self._ba(pos)
            if _ba:
                pos["ba"] = _ba
            self.positions.append(pos)
            self._track_peak()
            self._save()
            return dict(pos)

    def pending_positions(self):
        return [p for p in self.positions if p.get("status") == "PENDING"]

    def _day_end(self):
        """B303: a waiting entry lapses at 15:30 IST of the day it was placed."""
        from datetime import datetime, timezone, timedelta
        ist = timezone(timedelta(hours=5, minutes=30))
        t = datetime.fromtimestamp(self.clock(), ist).replace(hour=15, minute=30, second=0, microsecond=0)
        return t.timestamp()

    def open_instruments(self):
        with self.lock:
            return {p["symbol"]: (p["instrument"]["seg"], p["instrument"]["sid"])
                    for p in self.open_positions() + self.pending_positions() if isinstance(p.get("instrument"), dict)}

    def cancel_pending(self, pos_id, reason="CANCELLED"):
        """B365: lapse ONE waiting entry (the auto-bot drops a pullback order that did not fill in time). False when it is not pending any more."""
        with self.lock:
            p = next((x for x in self.positions if x.get("id") == pos_id and x.get("status") == "PENDING"), None)
            if p is None:
                return False
            self._cancel(p, reason)
            self._level_dirty = True
            self._save()   # B388: persist at once - an unsaved cancel came back as a live waiting order after a server restart and then filled with nobody watching it
            return True

    def set_limit(self, pos_id, limit):
        """B383: move the waiting price of ONE pending entry (the auto-bot follows a dip that stopped short of its first price). Stop / levels / target must stay on their sides."""
        with self.lock:
            p = next((x for x in self.positions if x.get("id") == pos_id and x.get("status") == "PENDING"), None)
            if p is None or not self._num(limit) or limit <= 0:
                return False
            limit = round(float(limit), 2)
            if p.get("stop") is not None and limit <= p["stop"]:
                return False
            if p.get("target") is not None and limit >= p["target"]:
                return False
            if any(lv["price"] >= limit for lv in (p.get("levels") or [])):
                return False
            p["limit"] = limit
            p["entry"] = limit
            self._level_dirty = True
            self._save()
            return True

    def _cancel(self, pos, reason):
        pos["status"] = "CANCELLED"
        pos["reason"] = reason
        pos["closed_at"] = self.clock()

    def _trigger_pending(self, px_of, lows=None):
        """B303: fill waiting entries whose premium reached the owner's price (fill at the better of price/limit); lapse old ones.
        B651: lows = the lowest live tick per symbol since the previous check (taken after the order was placed) - a quick dip to the limit fills it at the limit."""
        for p in self.pending_positions():
            if self.clock() > (p.get("pending_expires_at") or 0):
                self._cancel(p, "EXPIRED")
                self._level_dirty = True
                continue
            px = px_of(p)
            lo = (lows or {}).get(p["symbol"])
            by_lo = (px is None or px > p["limit"]) and isinstance(lo, (int, float)) and 0 < lo <= p["limit"]
            if not by_lo and (px is None or px > p["limit"]):
                continue
            try:
                self._check_daily_loss()
            except ValueError:
                self._cancel(p, "DAILY_LOSS")
                self._level_dirty = True
                continue
            fill = p["limit"] if by_lo else min(float(px), p["limit"])
            now = self.clock()
            p["status"] = "OPEN"
            p["entry"] = fill
            p["fills"] = [{"price": fill, "qty": p["qty"], "lots": p["lots"], "t": now}]
            p["triggered_at"] = now
            p["fill_wait_s"] = round(now - (p.get("opened_at") or now), 1); p["fill_px"] = float(lo if by_lo else px)   # B420: how long a waiting order really waited (0-3 s = the wait price was already reached when placed)
            p["window"] = entry_window(now)
            _ba = self._ba(p)
            if _ba:
                p["ba"] = _ba
            if by_lo:
                p["fill_by"] = "low"
            self._level_dirty = True

    def _close(self, pos, price, reason):
        pos["status"] = "CLOSED"
        pos["exit"] = float(price)
        pos["reason"] = reason
        pos["closed_at"] = self.clock()
        sign = 1 if pos["side"] == "BUY" else -1
        if pos.get("fills"):
            # B304: lots sold earlier at their own price: (exit - cost) on every fill, corrected by (exit - sale price) on the sold qty
            pos["pnl"] = round(sum((pos["exit"] - f["price"]) * f["qty"] for f in pos["fills"])
                               - sum((pos["exit"] - sd["price"]) * sd["qty"] for sd in pos.get("sold", [])), 2)
        else:
            pos["pnl"] = round(sign * (pos["exit"] - pos["entry"]) * pos["qty"], 2)
        try:   # B295: pnl stays GROSS; the estimated costs and the net figure are stored beside it
            pos["costs"] = round(estimate_costs(pos) + ORDER_FEE * len(pos.get("sold", [])), 2)   # B304: + one more sell order per partial booking (estimate)
            pos["net_pnl"] = round(pos["pnl"] - pos["costs"], 2)
        except Exception:
            pos["costs"] = None
            pos["net_pnl"] = None
        _ba = self._ba(pos)   # B667: half the gap on the way in + half on the way out = what the last-price booking leaves out
        if _ba:
            pos["ba_out"] = _ba
            if pos.get("ba"):
                pos["spread_cost"] = round((pos["ba"][1] - pos["ba"][0] + _ba[1] - _ba[0]) / 2.0 * pos["qty"], 2)

    def set_tag(self, pos_id, tag):
        """B498: a short label on a position (the bot marks straight / inverted trades); display only."""
        with self.lock:
            pos = next((p for p in self.positions if p["id"] == pos_id), None)
            if pos is not None:
                pos["tag"] = str(tag)[:20]
                self._save()

    def set_sig(self, pos_id, px):
        """B651: the signal premium of a waiting order placed SIG_OFF_RS under it; display only (Home: "₹98 पर ऑर्डर (संकेत ₹100)")."""
        with self.lock:
            pos = next((p for p in self.positions if p["id"] == pos_id), None)
            if pos is not None and self._num(px):
                pos["sig_px"] = round(float(px), 2)
                self._save()

    def edit_levels(self, pos_id, changes):
        """B255: edit the PROTECTION of an open position (stop, target, averaged stop/target, averaging levels).
        The trade itself (side, quantity, entry, fills) is never editable: only hold or exit."""
        allowed = {"stop", "target", "stop_if_averaged", "target_if_averaged", "levels"}
        if not isinstance(changes, dict) or not changes or set(changes) - allowed:
            raise ValueError("only stop, target, averaged stop/target and averaging levels can be edited")
        with self.lock:
            pos = next((p for p in self.open_positions() + self.pending_positions() if p["id"] == pos_id), None)
            if pos is None:
                raise KeyError("open position not found")
            buy = pos["side"] == "BUY"
            ref = (pos.get("fills") or [{"price": pos["entry"]}])[0]["price"]   # first fill price
            new = {k: changes[k] for k in changes}
            for k in ("stop", "target", "stop_if_averaged", "target_if_averaged"):
                if k in new and new[k] is not None and not self._num(new[k]):
                    raise ValueError(k + " invalid")
            if "stop" in new and new["stop"] is None:
                raise ValueError("stop-loss can be changed but not removed")
            stop = float(new["stop"]) if "stop" in new else pos.get("stop")
            target = (None if new.get("target") is None else float(new["target"])) if "target" in new else pos.get("target")
            px_now = self.last_price.get(pos["symbol"])
            locked = False
            if stop is not None and not ((stop < ref) if buy else (stop > ref)):
                # B387: a PROFIT-LOCKING stop (at cost or above) is allowed once the trade is in profit, as long as it stays on the safe side of the live price
                locked = (pos.get("status") == "OPEN" and self._num(px_now)
                          and ((ref <= stop < px_now) if buy else (px_now < stop <= ref)))
                if not locked:
                    raise ValueError("stop-loss must be on the loss side of the entry")
            if target is not None and not ((target > ref) if buy else (target < ref)):
                raise ValueError("target must be on the profit side of the entry")
            if "levels" in new:
                clean = []
                for lv in (new["levels"] or []):
                    if (not isinstance(lv, dict) or not self._num(lv.get("price"))
                            or type(lv.get("lots")) is not int or not 1 <= lv["lots"] <= MAX_TOTAL_LOTS):
                        raise ValueError("averaging level invalid")
                    price = float(lv["price"])
                    if stop is not None and not (stop < price < ref):
                        raise ValueError("averaging level must be above stop-loss and below entry")
                    clean.append({"price": price, "lots": lv["lots"]})
                if len(clean) > MAX_LEVELS or len({x["price"] for x in clean}) != len(clean):
                    raise ValueError("too many or duplicate averaging levels")
                if pos.get("lots", 0) + sum(x["lots"] for x in clean) > MAX_TOTAL_LOTS:
                    raise ValueError("total lots too high")
                clean.sort(key=lambda x: -x["price"])
                pos["levels"] = clean
            for k in ("stop_if_averaged", "target_if_averaged"):
                if k in new:
                    pos[k] = None if new[k] is None else float(new[k])
            if locked:
                pos["levels"] = []   # B387: no averaging below a profit-locked stop
                pos["stop_locked"] = True
            pos["stop"] = stop
            pos["target"] = target
            pos.setdefault("edits", []).append({"t": self.clock(), "fields": sorted(changes)})
            del pos["edits"][:-10]
            self._save()
            return dict(pos)

    def close(self, pos_id, price=None, reason="MANUAL"):
        with self.lock:
            for p in self.pending_positions():   # B303: closing a waiting entry cancels it
                if p["id"] == pos_id:
                    self._cancel(p, "MANUAL_CANCEL")
                    self._save()
                    return dict(p)
            for p in self.open_positions():
                if p["id"] == pos_id:
                    px = price if self._num(price) else self.last_price.get(p["symbol"])
                    if not self._num(px):
                        raise ValueError("no price available to close")
                    self._close(p, px, reason if isinstance(reason, str) and reason else "MANUAL")
                    self._save()
                    return dict(p)
            raise KeyError("open position not found")

    def observe(self, prices, lows=None):
        """Feed last prices; closes positions that crossed stop or target. B651: lows = lowest ticks since the last check, for waiting orders only."""
        closed = []
        with self.lock:
            for sym, px in (prices or {}).items():
                if self._num(px):
                    self.last_price[sym] = float(px)
                    self.price_at[sym] = self.clock()
            self._trigger_pending(lambda q: self.last_price.get(q["symbol"]), lows)
            window = self._square_off_window()
            square_all = window and self.get_settings()["square_off"]
            for p in self.open_positions():
                px = self.last_price.get(p["symbol"])
                if px is None:
                    continue
                # B295 + B397: 15:15 IST square-off at the last price - this trade's own choice (carry False = cut, True = keep) wins over the global setting
                if window and (p.get("carry") is False or (p.get("carry") is None and square_all)):
                    self._close(p, px, "SQUARE_OFF")
                    closed.append(dict(p))
                    continue
                buy = p["side"] == "BUY"
                stp = p["stop"]
                if p.get("averaged") and p.get("stop_if_averaged"):
                    stp = p["stop_if_averaged"]
                if stp is not None and ((px <= stp) if buy else (px >= stp)):
                    # B661 (owner 22 Dec "हाँ"): a price that jumped past the stop is booked at the real price, not at the stop
                    fill = stp if not self.STOP_FILL_LIVE else (min(stp, px) if buy else max(stp, px))
                    if buy and p.get("at_bid"):   # B667: this trade is sold where a buyer stands
                        _ba = self._ba(p)
                        if _ba and _ba[0] >= 0.8 * px:
                            fill = min(fill, _ba[0])
                    if fill != stp:
                        p["stop_slip"] = round(abs(fill - stp) * p["qty"], 2)   # rupees beyond the stop, for a fair comparison with the shadow tracks
                    self._close(p, fill, "STOP_LOSS")
                    closed.append(dict(p))
                    continue
                if p.get("levels"):
                    self._work_levels(p, px)
                self._book_partial(p, px)
                tgt = p["target"]
                if p.get("averaged") and p.get("target_if_averaged"):
                    tgt = p["target_if_averaged"]
                if tgt is not None and ((px >= tgt) if buy else (px <= tgt)):
                    if self._review_target(p, tgt, buy):   # B474: the first target is a REVIEW, not an exit: profit is locked and the winner runs one more step
                        self._level_dirty = True
                        continue
                    self._close(p, tgt, "TARGET")
                else:
                    continue
                closed.append(dict(p))
            self.last_eval_at = self.clock()
            if self._track_peak():
                self._level_dirty = True
            if closed or self._level_dirty:
                self._save()
                self._level_dirty = False
        return closed

    STOP_FILL_LIVE = True
    EXPIRY_CLOSE_MIN = 15 * 60 + 16   # one minute after the bot's own 15:15 square-off

    @staticmethod
    def _expiry_of(p):
        """The contract's expiry date from its label ("SENSEX 83300 PE 24Dec26"); None for a share or an unreadable label."""
        from datetime import datetime
        if p.get("kind") != "OPTION":
            return None
        try:
            return datetime.strptime(str(p.get("symbol")).split()[-1], "%d%b%y").date()
        except (ValueError, IndexError):
            return None

    def expire_due(self):
        """B661: an option trade ends on its expiry day at 15:16 IST at the last price (carrying to other days stays as it is).
        If the server was off then, it is closed at the last price seen. Returns the closed positions."""
        from datetime import datetime, timezone, timedelta
        t = datetime.fromtimestamp(self.clock(), timezone(timedelta(hours=5, minutes=30)))
        late = t.hour * 60 + t.minute >= self.EXPIRY_CLOSE_MIN
        closed = []
        with self.lock:
            for p in self.open_positions() + self.pending_positions():
                day = self._expiry_of(p)
                if day is None or not (t.date() > day or (t.date() == day and late)):
                    continue
                if p.get("status") == "PENDING":
                    self._cancel(p, "EXPIRED")
                    closed.append(dict(p))
                    continue
                px = self.last_price.get(p["symbol"])
                if not self._num(px):
                    if t.date() == day and t.hour * 60 + t.minute < 15 * 60 + 35:
                        continue   # just restarted: the live price comes within seconds
                    px = p.get("mark") if self._num(p.get("mark")) else p["entry"]
                    p["expiry_px"] = "old"
                self._close(p, px, "EXPIRY")
                closed.append(dict(p))
            if closed or (self.clock() - self._mark_at >= 300 and any(self._expiry_of(p) and self.last_price.get(p["symbol"]) != p.get("mark") for p in self.open_positions())):
                self._mark_at = self.clock()
                self._save()
        return closed

    _mark_at = 0.0
    _level_dirty = False
    TARGET_LOCK_PCT = 70.0   # B474: at the first target the stop jumps to lock this share of the gain

    def _review_target(self, p, tgt, buy):
        """B474 (owner 09 Dec, from the exit research): reaching the target does not sell. The stop is raised to lock 70% of the gain, the target moves one more
        equal step up, and the (flow-exit) guard keeps watching. Hitting the extended target, or the locked stop, ends the trade. True = handled (do not close now)."""
        try:
            if os.environ.get("BOTKING_TARGET_REVIEW", "1") == "0" or not buy or p.get("target_reviewed") or p.get("entry") is None or tgt <= p["entry"] or p.get("tag") in ("🔄उल्टा", "सीधा"):   # B516 (owner 11 Dec): experiment trades exit at the plain target, no lock/extend
                return False
            entry = float(p["entry"]);gain = float(tgt) - entry
            lock = round(entry + gain * self.TARGET_LOCK_PCT / 100.0, 2)
            for k in ("stop", "stop_if_averaged"):
                if p.get(k) is not None and lock > p[k]:p[k] = lock
            if p.get("stop") is None:p["stop"] = lock
            p["target"] = round(float(p["target"]) + gain, 2) if p.get("target") is not None else round(float(tgt) + gain, 2)
            if p.get("target_if_averaged"):p["target_if_averaged"] = round(float(p["target_if_averaged"]) + gain, 2)
            p["target_reviewed"] = True
            p["locked_profit"] = True
            return True
        except (TypeError, ValueError):
            return False

    def _square_off_due(self):
        return bool(self.get_settings()["square_off"]) and self._square_off_window()

    def set_carry(self, pos_id, carry):
        """B397: per-trade overnight choice. True = keep to the next day, False = square off at 15:15, None = follow the global setting."""
        if carry is not None and not isinstance(carry, bool):
            raise ValueError("carry must be true, false or null")
        with self.lock:
            pos = next((p for p in self.open_positions() + self.pending_positions() if p["id"] == pos_id), None)
            if pos is None:
                raise KeyError("open position not found")
            pos["carry"] = carry
            self._save()
            return dict(pos)

    def set_guard(self, pos_id, guard):
        """B402: per-trade switch of the money guard (manual trades: warnings then exit). False = off for this trade; True / None = on."""
        if guard is not None and not isinstance(guard, bool):
            raise ValueError("guard must be true, false or null")
        with self.lock:
            pos = next((p for p in self.open_positions() + self.pending_positions() if p["id"] == pos_id), None)
            if pos is None:
                raise KeyError("open position not found")
            pos["guard"] = guard
            self._save()
            return dict(pos)

    def _square_off_window(self):
        from datetime import datetime, timezone, timedelta
        t = datetime.fromtimestamp(self.clock(), timezone(timedelta(hours=5, minutes=30)))
        return t.weekday() < 5 and (15 * 60 + 15) <= t.hour * 60 + t.minute < (15 * 60 + 35)

    def _book_partial(self, p, px):
        """B304: once price has covered `partial_pct` of the way from the entry to the target, sell the smaller half of the lots
        (5 lots -> 2) at the current price. Stop and target price levels stay as they are; the money target of the rest is simply smaller.
        The sold lots are bought back once, at the next averaging level (see _work_levels)."""
        pc = p.get("partial_pct")
        tgt = p["target"]
        if p.get("averaged") and p.get("target_if_averaged"):
            tgt = p["target_if_averaged"]
        if not pc or p.get("booked") or tgt is None or p["side"] != "BUY" or p["lots"] < 2:
            return
        trigger = p["entry"] + (tgt - p["entry"]) * pc / 100.0
        if px < trigger or px >= tgt:
            return
        cut = p["lots"] // 2
        qty = cut * p["lot_size"]
        p.setdefault("sold", []).append({"price": float(px), "qty": qty, "lots": cut, "t": self.clock(), "why": "PARTIAL_PROFIT"})
        p["qty"] -= qty
        p["lots"] -= cut
        p["booked"] = True
        p["rebuy_lots"] = cut
        p["booked_pnl"] = round(qty * (px - p["entry"]), 2)
        self._level_dirty = True

    def _work_levels(self, p, px):
        """Fill averaging levels the premium has reached (at the level price); drop expired ones."""
        exp = p.get("level_expires_at")
        if exp is not None and self.clock() > exp:
            p["levels"] = []
            self._level_dirty = True
            return
        while p["levels"] and px <= p["levels"][0]["price"]:
            lv = p["levels"].pop(0)
            nlots = lv["lots"]
            if p.get("rebuy_lots"):   # B304: the lots sold at the partial booking come back here, once (instead of the level's own lots)
                nlots = p["rebuy_lots"]
                p["rebuy_lots"] = 0
                p["rebought"] = True
            qty = nlots * p["lot_size"]
            p["fills"].append({"price": lv["price"], "qty": qty, "lots": nlots, "t": self.clock()})
            total = p["qty"] + qty
            p["entry"] = round((p["entry"] * p["qty"] + lv["price"] * qty) / total, 4)
            p["qty"] = total
            p["lots"] = total // p["lot_size"]
            p["averaged"] = True
            self._level_dirty = True

    def price_age(self):
        """B305: seconds since the OLDEST last price among open/waiting symbols (None when none open). A big number = SL/target are blind."""
        with self.lock:
            now = self.clock()
            syms = {p["symbol"] for p in self.open_positions() + self.pending_positions()}
            if not syms:
                return None
            return round(max(now - self.price_at.get(x, self.started_at) for x in syms), 1)

    def heartbeat(self):
        with self.lock:
            now = self.clock()
            opens = self.open_positions()
            return {"mode": "PAPER", "live_orders_enabled": LIVE_ORDERS_ENABLED,
                    "features": ["limit_entry", "partial_profit"],   # B305: the phone sends a waiting price only to a server that says it understands it
                    "engine_started_at": self.started_at,
                    "uptime_seconds": round(now - self.started_at, 1),
                    "last_eval_at": self.last_eval_at,
                    "last_eval_age_seconds": (None if self.last_eval_at is None
                                              else round(now - self.last_eval_at, 1)),
                    "open_count": len(opens),
                    "pending_count": len(self.pending_positions()),
                    "closed_count": sum(1 for p in self.positions if p.get("status") == "CLOSED"),
                    "open_symbols": sorted({p["symbol"] for p in opens + self.pending_positions()}),
                    "today_net_pnl": self._today_net(), "daily_loss_limit": self.daily_loss_limit(),
                    "square_off_1515": self.get_settings()["square_off"],
                    "price_age_s": self.price_age(),
                    "last_error": self.last_error}

    def window_stats(self):
        """Measured outcomes of CLOSED paper trades by entry time-window (informational, owner's own data)."""
        out = {}
        with self.lock:
            for p in self.positions:
                if p.get("status") != "CLOSED":
                    continue
                w = p.get("window") or "OTHER"
                st = out.setdefault(w, {"n": 0, "target": 0, "stop": 0, "pnl": 0.0})
                st["n"] += 1
                st["target"] += p.get("reason") == "TARGET"
                st["stop"] += p.get("reason") == "STOP_LOSS"
                st["pnl"] = round(st["pnl"] + float(p.get("pnl") or 0), 2)
        return out

    def state(self):
        with self.lock:
            return {"heartbeat": self.heartbeat(), "window_stats": self.window_stats(),
                    "positions": [dict(p) for p in self.positions[-100:]]}

    # ---- B271: end-of-day report and close events (read-only views of the closed positions) ----
    @staticmethod
    def _bucket(ts, period):
        from datetime import datetime, timezone, timedelta
        d = datetime.fromtimestamp(ts, timezone(timedelta(hours=5, minutes=30))).date()
        if period == "week":
            y, w, _ = d.isocalendar()
            return "%d-W%02d" % (y, w)
        if period == "month":
            return "%d-%02d" % (d.year, d.month)
        return d.isoformat()

    def report(self, days=5, period="day", mode=None):
        """Per IST day / ISO week / month: trades, wins, losses, stop-loss/target counts, net P&L, best and worst trade.
        `mode` PAPER or LIVE filters (live orders are off, so LIVE stays empty). Never a forecast."""
        period = period if period in ("day", "week", "month") else "day"
        days = days if type(days) is int and 1 <= days <= 60 else 5
        out = {}
        with self.lock:
            closed = [p for p in self.positions if p.get("status") == "CLOSED" and self._num(p.get("closed_at"))
                      and (mode is None or p.get("mode", "PAPER") == mode)]
        for p in closed:
            key = self._bucket(p["closed_at"], period)
            d = out.setdefault(key, {"day": key, "period": key, "trades": 0, "wins": 0, "losses": 0, "stop": 0, "target": 0,
                                     "pnl": 0.0, "costs": 0.0, "net": 0.0, "best": None, "worst": None})
            pnl = float(p.get("pnl") or 0)
            d["costs"] = round(d["costs"] + float(p.get("costs") or 0), 2)
            d["net"] = round(d["net"] + (p["net_pnl"] if self._fin(p.get("net_pnl")) else pnl), 2)   # B583
            d["trades"] += 1
            _n = p["net_pnl"] if self._fin(p.get("net_pnl")) else pnl   # B661: won / lost after costs, like Home and the net total
            d["wins"] += _n > 0
            d["losses"] += _n < 0
            d["stop"] += p.get("reason") == "STOP_LOSS"
            d["target"] += p.get("reason") == "TARGET"
            d["pnl"] = round(d["pnl"] + pnl, 2)
            if d["best"] is None or pnl > d["best"]["pnl"]:
                d["best"] = {"symbol": p["symbol"], "pnl": round(pnl, 2)}
            if d["worst"] is None or pnl < d["worst"]["pnl"]:
                d["worst"] = {"symbol": p["symbol"], "pnl": round(pnl, 2)}
        rows = [out[k] for k in sorted(out, reverse=True)[:days]]
        return {"period": period, "mode": mode or "ALL", "days": rows, "total_pnl": round(sum(r["pnl"] for r in rows), 2),
                "total_costs": round(sum(r["costs"] for r in rows), 2), "total_net": round(sum(r["net"] for r in rows), 2)}

    def orders(self, day=None, limit=300):
        """B272: every order of one IST day (default today) plus all still-open ones, newest first, each with a plain status:
        OPEN (floating P&L, distance to stop-loss and target) or CLOSED (STOP_LOSS / TARGET / manual, exit, P&L)."""
        from datetime import datetime, timezone, timedelta
        ist = timezone(timedelta(hours=5, minutes=30))
        day = day or datetime.fromtimestamp(self.clock(), ist).date().isoformat()
        rows = []
        with self.lock:
            for p in self.positions:
                opened = datetime.fromtimestamp(p.get("opened_at") or 0, ist).date().isoformat()
                closed = (datetime.fromtimestamp(p["closed_at"], ist).date().isoformat() if self._num(p.get("closed_at")) else None)
                if not (p.get("status") in ("OPEN", "PENDING") or day in (opened, closed)):
                    continue
                row = {"id": p["id"], "symbol": p["symbol"], "side": p["side"], "qty": p.get("qty"), "mode": p.get("mode", "PAPER"),
                       "entry": p.get("entry"), "stop": p.get("stop"), "target": p.get("target"), "status": p.get("status"),
                       "opened_at": p.get("opened_at"), "entry_source": p.get("entry_source"),
                       "limit": p.get("limit"), "fill_wait_s": p.get("fill_wait_s"), "tag": p.get("tag"), "sig_px": p.get("sig_px"),
                       "src": p.get("src"), "ba": p.get("ba"), "ba_out": p.get("ba_out"), "spread_cost": p.get("spread_cost")}   # B498: "🔄उल्टा" / "सीधा" label from the bot
                if p.get("status") in ("CLOSED", "CANCELLED"):
                    row.update(reason=p.get("reason"), exit=p.get("exit"), pnl=p.get("pnl"), closed_at=p.get("closed_at"),
                               costs=p.get("costs"), net_pnl=p.get("net_pnl"))
                elif p.get("status") == "PENDING":   # B303: waiting entry
                    px = self.last_price.get(p["symbol"])
                    row.update(limit=p.get("limit"), ltp=px, lots=p.get("lots"), levels=p.get("levels"),
                               to_limit_pct=(round((px - p["limit"]) / px * 100, 2) if px else None), expires_at=p.get("pending_expires_at"))
                else:
                    px = self.last_price.get(p["symbol"])
                    row["ltp"] = px
                    row["invested"] = round(self._invested(p), 2)   # B361: money really held now (fills minus partial sells) - one number for every screen
                    row["averaged"] = bool(p.get("averaged"))
                    row["buys"] = len(p.get("fills") or []) or 1
                    if px is not None:
                        sign = 1 if p["side"] == "BUY" else -1
                        row["floating_pnl"] = round((sum((px - f["price"]) * f["qty"] for f in p["fills"])
                                                     - sum((px - sd["price"]) * sd["qty"] for sd in p.get("sold", []))) if p.get("fills")
                                                    else (px - p["entry"]) * p["qty"] * sign, 2)
                        if p.get("booked"):   # B304: part of the lots already sold at a profit
                            row.update(booked=True, booked_pnl=p.get("booked_pnl"), booked_lots=sum(sd["lots"] for sd in p.get("sold", [])),
                                       rebuy_lots=p.get("rebuy_lots"), lots=p.get("lots"))
                        row["to_stop_pct"] = round(abs(px - p["stop"]) / px * 100, 2) if p.get("stop") else None
                        row["to_target_pct"] = round(abs(p["target"] - px) / px * 100, 2) if p.get("target") else None
                rows.append(row)
        rows.sort(key=lambda r: -(r.get("opened_at") or 0))
        return {"day": day, "capital": self.capital_view(), "count": len(rows), "open": sum(1 for r in rows if r["status"] == "OPEN"), "pending": sum(1 for r in rows if r["status"] == "PENDING"), "orders": rows[:limit]}

    def events(self, since=0.0):
        """Positions closed after `since` (stop-loss / target / manual), oldest first, so the phone can show them at once."""
        since = float(since) if self._num(since) else 0.0
        with self.lock:
            rows = [p for p in self.positions if p.get("status") == "CLOSED" and self._num(p.get("closed_at")) and p["closed_at"] > since]
        rows.sort(key=lambda p: p["closed_at"])
        return [{"id": p["id"], "symbol": p["symbol"], "side": p["side"], "reason": p.get("reason"),
                 "exit": p.get("exit"), "pnl": p.get("pnl"), "closed_at": p["closed_at"]} for p in rows[-50:]]


def scenarios(entry, lots, lot_size, levels, stop, target, target_avg, stop_avg=None):
    """B250 single source of truth for the rupee view of an option BUY with averaging.

    Same inputs the engine validates in open_option. Returns {"ok":bool,"reason":str,"rows":[...]}.
    The phone shows this; its own copy of the maths is only an offline estimate.
    """
    num = PaperEngine._num
    try:
        if not (num(entry) and num(stop) and num(target) and stop < entry < target):
            return {"ok": False, "reason": "stop below entry below target required", "rows": []}
        if type(lots) is not int or not 1 <= lots <= MAX_TOTAL_LOTS or type(lot_size) is not int or lot_size < 1:
            return {"ok": False, "reason": "lots/lot size invalid", "rows": []}
        lv = []
        for x in (levels or []):
            if not (num(x.get("price")) and type(x.get("lots")) is int and x["lots"] >= 1 and stop < x["price"] < entry):
                return {"ok": False, "reason": "averaging level invalid", "rows": []}
            lv.append((float(x["price"]), x["lots"]))
        lv.sort(key=lambda t: -t[0])
        qty, cost, n = lots * lot_size, entry * lots * lot_size, lots
        ta = float(target_avg) if num(target_avg) else None
        sa = None
        if num(stop_avg):
            if not lv or not 0 < stop_avg < lv[-1][0]:
                return {"ok": False, "reason": "averaged stop below lowest level required", "rows": []}
            sa = float(stop_avg)

        def row(label, n_lots, q, c, tgt, stp):
            avg = c / q
            return {"label": label, "lots": n_lots, "qty": q, "avg": round(avg, 2), "invested": round(c, 2),
                    "stop": stp, "loss_at_stop": round((avg - stp) * q, 2), "target": tgt,
                    "profit_at_target": round((tgt - avg) * q, 2) if tgt and tgt > avg else None}
        rows = [row("no averaging", lots, qty, cost, float(target), float(stop))]
        for i, (p_, k) in enumerate(lv, 1):
            n += k; qty += k * lot_size; cost += p_ * k * lot_size
            rows.append(row("after level %d (%g)" % (i, p_), n, qty, cost, ta if ta else float(target), sa if sa else float(stop)))
        return {"ok": True, "reason": "", "rows": rows}
    except (TypeError, ValueError, AttributeError):
        return {"ok": False, "reason": "invalid input", "rows": []}


class PaperBooks:
    """B667: the paper book plus the record book, seen as one by the price loops and by the bot. The record book holds what is only written down (the old
    four-name bot while the 09:31 version trades, or the other way round); the app's money figures, limits and order list read the paper book alone."""

    def __init__(self, main, rec):
        self.main, self.rec = main, rec
        rec.get_settings = main.get_settings      # same square-off rule; the record is never cut short by the day's loss limit of the other book
        rec.daily_loss_limit = lambda: None

    def all(self):
        return (self.main, self.rec)

    def of(self, pos_id):
        """The book that holds this position (the paper book when nobody knows it)."""
        with self.rec.lock:
            if any(p.get("id") == pos_id for p in reversed(self.rec.positions)):
                return self.rec
        return self.main

    def open_instruments(self):
        out = dict(self.rec.open_instruments())
        out.update(self.main.open_instruments())
        return out

    def open_symbols(self):
        return list(dict.fromkeys(list(self.main.heartbeat()["open_symbols"]) + sorted(self.rec.open_instruments())))

    def pending_positions(self):
        return self.main.pending_positions() + self.rec.pending_positions()

    def observe(self, prices, lows=None):
        out = []
        for b in self.all():
            mine = b.open_instruments()
            px = prices if b is self.main else {k: v for k, v in (prices or {}).items() if k in mine}
            low = lows if b is self.main else {k: v for k, v in (lows or {}).items() if k in mine}
            if b is self.main or px or low:
                got = b.observe(px, low)
                out += got if b is self.main else []
        return out

    def expire_due(self):
        return self.main.expire_due() + self.rec.expire_due()

    def open_ids(self):
        ids = set()
        for b in self.all():
            with b.lock:
                ids |= {p["id"] for p in b.positions if p.get("status") in ("OPEN", "PENDING")}
        return ids
