"""B309 Doctor server-action guard + audit trail (pure; no I/O, no network, never touches keys, orders or code).

The Doctor may only SUGGEST one of the already-whitelisted server actions; the owner taps to approve. This module decides
whether a suggestion is allowed right now, remembers what was run and checks afterwards whether the problem went away."""
from collections import deque

COOLDOWN_SECONDS = 600                       # the same action is not offered again within 10 minutes
MARKET_BLOCKED = ("restart_all",)            # never the big restart while the market is open
SUGGESTABLE = ("update_now", "restart_runner", "restart_gateway", "restart_all", "replay_now")
KEEP = 50
AUTO_SAFE = ("restart_runner", "restart_gateway", "update_now")   # B310: the only actions the Doctor may run BY ITSELF (owner's standing yes)
AUTO_COOLDOWN_SECONDS = 900                                       # the same action at most once per 15 minutes
AUTO_MAX_PER_HOUR = 3
SKIP_LOG_SECONDS = 600


class DoctorGuard:
    def __init__(self):
        self._last = {}
        self.log = deque(maxlen=KEEP)
        self._pending = None

    def allowed(self, action, now, market_open):
        if action not in SUGGESTABLE:
            return False, "यह काम Doctor नहीं सुझाता"
        if market_open and action in MARKET_BLOCKED:
            return False, "चालू बाज़ार में 'दोनों रीस्टार्ट' नहीं — सिर्फ़ रनर या गेटवे"
        t = self._last.get(action)
        if t is not None and 0 <= now - t < COOLDOWN_SECONDS:
            return False, "यही काम %d मिनट पहले हो चुका — कुछ रुकें" % max(1, int((COOLDOWN_SECONDS - (now - t)) // 60) + 1)
        return True, ""

    def auto_allowed(self, action, now, market_open):
        """B310: may the Doctor run this action without asking? (False, reason) otherwise."""
        if action not in AUTO_SAFE:
            return False, "यह काम स्वतः नहीं चलता (सिर्फ़ रनर/गेटवे रीस्टार्ट या अपडेट)"
        ok, why = self.allowed(action, now, market_open)
        if not ok:
            return False, why
        t = self._last.get(action)
        if t is not None and 0 <= now - t < AUTO_COOLDOWN_SECONDS:
            return False, "स्वतः-सुधार: यही काम अभी-अभी हुआ, 15 मिनट रुकेगा"
        recent = [e for e in self.log if e.get("auto") and now - e["at"] < 3600]
        if len(recent) >= AUTO_MAX_PER_HOUR:
            return False, "स्वतः-सुधार: घंटे में 3 बार हो चुका — अब आपको देखना होगा"
        return True, ""

    def skipped(self, action, now, reason):
        """B310: write 'did NOT do it, because …' to the log, at most once per SKIP_LOG_SECONDS per action+reason."""
        for e in reversed(self.log):
            if e["action"] == action and e.get("skip") and e.get("why") == str(reason)[:120] and now - e["at"] < SKIP_LOG_SECONDS:
                return
        self.log.append({"at": now, "action": action, "approved": False, "skip": True, "why": str(reason)[:120], "result": "नहीं किया"})

    def approved(self, action, now, before_keys, why="", auto=False):
        """Owner tapped yes. Remember the findings that existed before."""
        self._last[action] = now
        self._pending = {"action": action, "at": now, "before": sorted(set(before_keys or ())), "why": str(why)[:120]}
        self.log.append({"at": now, "action": action, "approved": True, "auto": bool(auto), "why": str(why)[:120],
                         "result": "चल रहा" + (" (स्वतः)" if auto else "")})

    def finished(self, after_keys):
        """Called after the action ended and a fresh scan ran. Returns one Hindi line, or '' when nothing was pending."""
        p = self._pending
        self._pending = None
        if not p:
            return ""
        after = set(after_keys or ())
        gone = [k for k in p["before"] if k not in after]
        left = [k for k in p["before"] if k in after]
        if p["before"] and not left:
            txt = "ठीक हुआ — पहले की सारी गड़बड़ियाँ चली गईं"
        elif gone:
            txt = "आंशिक सुधार — %d ठीक हुईं, %d अब भी हैं" % (len(gone), len(left))
        else:
            txt = "अब भी वही गड़बड़ी — कुछ मिनट रुककर दोबारा जाँचें; न सुधरे तो लॉग देखें"
        for e in reversed(self.log):
            if e["action"] == p["action"] and e["at"] == p["at"]:
                e["result"] = txt
                break
        return txt

    def lines(self, fmt_time):
        return ["%s • %s • %s%s" % (fmt_time(e["at"]), e["action"], e["result"], (" • " + e["why"]) if e.get("why") else "") for e in list(self.log)[-10:]]
