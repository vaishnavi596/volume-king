"""B318 paper AUTO-BOT (server side, PAPER ONLY).

The owner sets one rule per index (confidence thresholds, lots, start/end time). Every cycle the bot checks:
  * the 6 boxes (T C M F N O): average lean of the leading side (needs >= 4 boxes with data);
  * the owner's 17 filters on the 5m frame: bullish / (bullish + bearish) votes;
  * BOTH must point the same way and be >= the rule's thresholds, on 2 cycles in a row;
  * the server option plan (trade_advisor.option_entry) must say NOW (good risk:reward) - otherwise it waits.
Then it buys the ATM CE (bullish) / PE (bearish) in the PAPER engine with the plan's stop / target (clamped to realistic
limits, reason logged). Exits are done by the existing paper engine (stop, target, partial profit, 15:15 square-off,
daily loss limit). Limits: max trades per day, max open at once, one open trade per name, cooldown after a trade.
Nothing here can place a live order: it only calls the paper-engine open function it is given.
"""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX")
BOXES = ("T", "C", "M", "F", "N", "O")
MAX_GAIN_PCT = 40.0     # target is never more than +40% of the entry premium
MAX_LOSS_PCT = 25.0     # stop is never more than -25% below the entry premium
MIN_BOXES = 4
CONFIRM_CYCLES = 2
COOLDOWN_S = 900
LOG_KEEP = 40


def _hhmm(text, default):
    try:
        h, m = str(text).split(":")
        h, m = int(h), int(m)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h * 60 + m
    except (ValueError, AttributeError):
        pass
    return default


def clean_rule(raw):
    """Validate one owner rule; raises ValueError with a Hindi reason."""
    if not isinstance(raw, dict) or raw.get("name") not in NAMES:
        raise ValueError("नाम NIFTY / BANKNIFTY / SENSEX में से हो")
    out = {"name": raw["name"]}
    for key, lo, hi, default in (("min_box", 50, 100, 70), ("min_filter", 50, 100, 70)):
        v = raw.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError("%s %d से %d के बीच हो" % (key, lo, hi))
        out[key] = float(v)
    lots = raw.get("lots", 1)
    if isinstance(lots, bool) or not isinstance(lots, int) or not 1 <= lots <= 10:
        raise ValueError("लॉट 1 से 10 के बीच हो")
    out["lots"] = lots
    start, end = _hhmm(raw.get("start"), None), _hhmm(raw.get("end"), None)
    if start is None or end is None:
        raise ValueError("शुरू / अंत का समय HH:MM में भरें")
    if not (9 * 60 + 15 <= start < end <= 15 * 60 + 15):
        raise ValueError("समय 09:15 से 15:15 के बीच और शुरू < अंत हो")
    out["start"], out["end"] = "%02d:%02d" % divmod(start, 60), "%02d:%02d" % divmod(end, 60)
    return out


def box_confidence(row):
    """(direction +1/-1/0, average % of the leading side, boxes counted) from one box-table row."""
    bulls, bears = [], []
    for box in BOXES:
        cell = (row or {}).get(box)
        if isinstance(cell, dict) and type(cell.get("b")) in (int, float) and type(cell.get("s")) in (int, float):
            bulls.append(float(cell["b"]))
            bears.append(float(cell["s"]))
    if len(bulls) < MIN_BOXES:
        return 0, 0.0, len(bulls)
    b, s = sum(bulls) / len(bulls), sum(bears) / len(bears)
    if b > s:
        return 1, round(b, 1), len(bulls)
    if s > b:
        return -1, round(s, 1), len(bulls)
    return 0, 50.0, len(bulls)


def filter_confidence(scan_row):
    """(direction, % of directional votes on the leading side, votes counted) from the 5m 17-filter frame."""
    votes = ((scan_row or {}).get("5m") or {}).get("votes") or []
    bull = sum(1 for v in votes if isinstance(v, (list, tuple)) and len(v) == 2 and v[1] == 1)
    bear = sum(1 for v in votes if isinstance(v, (list, tuple)) and len(v) == 2 and v[1] == -1)
    total = bull + bear
    if total < 5:
        return 0, 0.0, total
    if bull > bear:
        return 1, round(100.0 * bull / total, 1), total
    if bear > bull:
        return -1, round(100.0 * bear / total, 1), total
    return 0, 50.0, total


def realistic_levels(premium, stop, target):
    """Clamp stop/target to realistic limits; returns (stop, target, [reasons])."""
    notes = []
    top = round(premium * (1 + MAX_GAIN_PCT / 100.0), 2)
    floor = round(premium * (1 - MAX_LOSS_PCT / 100.0), 2)
    if not (isinstance(target, (int, float)) and target > premium):
        target = round(premium * 1.2, 2)
        notes.append("टारगेट अमान्य था → +20%")
    elif target > top:
        notes.append("टारगेट %.2f अवास्तविक (+%.0f%%) → %.2f (+%.0f%% सीमा)" % (target, 100 * (target / premium - 1), top, MAX_GAIN_PCT))
        target = top
    if not (isinstance(stop, (int, float)) and 0 < stop < premium):
        stop = floor
        notes.append("स्टॉप अमान्य था → -%.0f%%" % MAX_LOSS_PCT)
    elif stop < floor:
        notes.append("स्टॉप %.2f बहुत दूर → %.2f (-%.0f%% सीमा)" % (stop, floor, MAX_LOSS_PCT))
        stop = floor
    return round(stop, 2), round(target, 2), notes


class AutoBot:
    def __init__(self, path, deps, clock=time.time):
        """deps: signals(name)->(box_row, scan_row), spot(name)->float|None, strikes(name)->(expiry_iso, [strikes]) | None,
        plan(name, expiry_iso, strike, side)->dict, open(name, expiry_iso, strike, side, lots, stop, target, partial_pct)->position dict,
        open_ids()->set of open/pending paper position ids, today_net()->float."""
        self.path, self.deps, self.clock = path, deps, clock
        self.lock = threading.Lock()
        self.cfg = {"enabled": False, "max_day": 4, "max_open": 2, "rules": []}
        self.state = {"day": "", "taken": [], "log": [], "seen": {}, "last_trade": {}, "status": {}}
        self._load()

    # ---- persistence ----
    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self.cfg.update({k: data["cfg"][k] for k in self.cfg if k in (data.get("cfg") or {})})
                if isinstance(data.get("state"), dict):
                    self.state.update(data["state"])
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def _save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"cfg": self.cfg, "state": self.state}, fh)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _log(self, text):
        stamp = datetime.fromtimestamp(self.clock(), IST).strftime("%H:%M:%S")
        self.state["log"] = (self.state["log"] + ["%s %s" % (stamp, text)])[-LOG_KEEP:]

    # ---- owner config ----
    def get_config(self):
        with self.lock:
            return json.loads(json.dumps(self.cfg))

    def set_config(self, enabled, max_day, max_open, rules):
        if not isinstance(enabled, bool):
            raise ValueError("चालू/बंद सही नहीं")
        if isinstance(max_day, bool) or not isinstance(max_day, int) or not 1 <= max_day <= 4:
            raise ValueError("दिन के अधिकतम सौदे 1 से 4")
        if isinstance(max_open, bool) or not isinstance(max_open, int) or not 1 <= max_open <= 2:
            raise ValueError("एक साथ खुले 1 से 2")
        cleaned = [clean_rule(r) for r in (rules or [])]
        if len({r["name"] for r in cleaned}) != len(cleaned):
            raise ValueError("हर नाम का एक ही नियम")
        with self.lock:
            self.cfg = {"enabled": enabled, "max_day": max_day, "max_open": max_open, "rules": cleaned}
            self._log("नियम सहेजे: %s, %d नियम" % ("चालू" if enabled else "बंद", len(cleaned)))
            self._save()
            return json.loads(json.dumps(self.cfg))

    def status(self):
        with self.lock:
            return {"enabled": self.cfg["enabled"], "day": self.state["day"], "trades_today": len(self.state["taken"]),
                    "max_day": self.cfg["max_day"], "max_open": self.cfg["max_open"], "names": dict(self.state["status"]),
                    "log": list(self.state["log"]), "paper_only": True}

    # ---- one cycle ----
    def step(self):
        now = self.clock()
        ist = datetime.fromtimestamp(now, IST)
        today = ist.date().isoformat()
        with self.lock:
            if self.state["day"] != today:
                self.state.update({"day": today, "taken": [], "seen": {}, "last_trade": {}, "status": {}})
            if not self.cfg["enabled"] or ist.weekday() >= 5:
                return
            minute = ist.hour * 60 + ist.minute
            try:
                open_ids = set(self.deps["open_ids"]())
            except Exception:
                return
            mine_open = [t for t in self.state["taken"] if t["id"] in open_ids]
            for rule in self.cfg["rules"]:
                name = rule["name"]
                st = self.state["status"].setdefault(name, {})
                try:
                    self._one(rule, name, st, now, minute, mine_open)
                except RuntimeError as exc:   # the paper engine refused (daily loss limit, closed market, ...): shown, retried next cycle
                    st["why"] = "रुका: %s" % str(exc)[:120]
                    self._log("%s: %s" % (name, st["why"]))
                except Exception as exc:    # one bad cycle never stops the loop
                    st["why"] = "त्रुटि: %s" % type(exc).__name__
            self._save()

    def _one(self, rule, name, st, now, minute, mine_open):
        if not (_hhmm(rule["start"], 0) <= minute < _hhmm(rule["end"], 0)):
            st["why"] = "समय-सीमा के बाहर (%s–%s)" % (rule["start"], rule["end"])
            self.state["seen"].pop(name, None)
            return
        if len(self.state["taken"]) >= self.cfg["max_day"]:
            st["why"] = "आज के %d सौदे पूरे" % self.cfg["max_day"]
            return
        if len(mine_open) >= self.cfg["max_open"]:
            st["why"] = "एक साथ %d सौदे खुले" % self.cfg["max_open"]
            return
        if any(t["name"] == name for t in mine_open):
            st["why"] = "इस नाम का सौदा पहले से खुला"
            return
        gap = now - self.state["last_trade"].get(name, 0)
        if gap < COOLDOWN_S:
            st["why"] = "ठहराव: %d मिनट बाकी" % ((COOLDOWN_S - gap) // 60 + 1)
            return
        box_row, scan_row = self.deps["signals"](name)
        bd, bp, bn = box_confidence(box_row)
        fd, fp, fn = filter_confidence(scan_row)
        st.update({"box": bp, "box_dir": bd, "boxes": bn, "filter": fp, "filter_dir": fd, "votes": fn, "at": int(now)})
        if not bd or not fd:
            st["why"] = "आँकड़े अधूरे / बराबर (बॉक्स %d, फ़िल्टर वोट %d)" % (bn, fn)
            self.state["seen"].pop(name, None)
            return
        if bd != fd:
            st["why"] = "बॉक्स और फ़िल्टर उल्टी दिशा में"
            self.state["seen"].pop(name, None)
            return
        if bp < rule["min_box"] or fp < rule["min_filter"]:
            st["why"] = "भरोसा कम: बॉक्स %.0f%% (चाहिए %.0f), फ़िल्टर %.0f%% (चाहिए %.0f)" % (bp, rule["min_box"], fp, rule["min_filter"])
            self.state["seen"].pop(name, None)
            return
        seen = self.state["seen"].get(name) or {"dir": bd, "n": 0}
        if seen["dir"] != bd:
            seen = {"dir": bd, "n": 0}
        seen["n"] += 1
        self.state["seen"][name] = seen
        if seen["n"] < CONFIRM_CYCLES:
            st["why"] = "शर्त पूरी, पुष्टि %d/%d" % (seen["n"], CONFIRM_CYCLES)
            return
        side = "CE" if bd > 0 else "PE"
        pick = self.deps["strikes"](name)
        spot = self.deps["spot"](name)
        if not pick or not spot:
            st["why"] = "भाव / कॉन्ट्रैक्ट सूची उपलब्ध नहीं"
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        plan = self.deps["plan"](name, expiry, strike, side)
        if not plan or not plan.get("ok"):
            st["why"] = "प्लान नहीं मिला: %s" % ((plan or {}).get("reason") or "अज्ञात")
            return
        if plan.get("plan") != "NOW":
            st["why"] = "प्लान %s: %s" % (plan.get("plan"), plan.get("text", ""))
            return
        premium = plan["premium"]
        stop, target, notes = realistic_levels(premium, plan.get("stop_premium"), plan.get("target_premium"))
        partial = 50.0 if rule["lots"] >= 2 else None
        pos = self.deps["open"](name, expiry, strike, side, rule["lots"], stop, target, partial)
        self.state["taken"].append({"id": pos["id"], "name": name, "t": int(now), "side": side, "strike": strike})
        self.state["last_trade"][name] = now
        self.state["seen"].pop(name, None)
        mine_open.append({"id": pos["id"], "name": name})
        st["why"] = "सौदा लिया"
        self._log("%s %g %s @%.2f स्टॉप %.2f टारगेट %.2f (बॉक्स %.0f%%, फ़िल्टर %.0f%%)%s" % (
            name, strike, side, premium, stop, target, bp, fp, (" | " + "; ".join(notes)) if notes else ""))
