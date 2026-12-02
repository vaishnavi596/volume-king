"""B318 server doctor: checks the server every minute in market hours, repairs what it safely can by itself and keeps a visible log.

Repairs go ONLY through the updater's fixed whitelist (the root-owned botking-autoupdate script reads server-action-request.json
and runs restart_runner / restart_gateway / update_now) - this module never runs a shell and never touches orders.
Limits: at most 3 repairs per problem per day and 10 minutes between repairs, so a problem it cannot fix is reported, not looped.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MAX_FIX_PER_DAY = 3
MIN_GAP_S = 600
LOG_KEEP = 120
HEARTBEAT_EVERY_S = 3600

# (problem key, file, max age in market hours, repair action tried first, escalation after the first repair did not help)
CHECKS = (
    ("quotes", "quotes-latest.json", 60, "restart_runner", "restart_all"),
    ("boxes", "boxes-latest.json", 400, "restart_runner", "restart_all"),
    ("scanner", "scanner-latest.json", 600, "restart_runner", "restart_all"),
)
INFO_ONLY = (("vix", "vix-latest.json", 400),)


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def ram_info(proc="/proc"):
    """B322: server memory / disk / biggest processes from /proc (read-only; empty dict when /proc is not available)."""
    out = {}
    try:
        mem = {}
        with open(os.path.join(proc, "meminfo"), "r", encoding="utf-8") as fh:
            for line in fh:
                k, _, v = line.partition(":")
                mem[k.strip()] = int(v.split()[0])        # kB
        total, avail = mem.get("MemTotal", 0), mem.get("MemAvailable", mem.get("MemFree", 0))
        if total:
            out.update({"total_mb": total // 1024, "avail_mb": avail // 1024, "avail_pct": round(100.0 * avail / total, 1),
                        "swap_used_mb": max(0, mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) // 1024})
    except (OSError, ValueError, IndexError):
        return out
    procs = []
    try:
        for d in os.listdir(proc):
            if not d.isdigit():
                continue
            try:
                rss = 0
                with open(os.path.join(proc, d, "status"), "r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("VmRSS:"):
                            rss = int(line.split()[1]) // 1024
                            break
                if rss < 20:
                    continue
                with open(os.path.join(proc, d, "cmdline"), "rb") as fh:
                    cmd = fh.read(200).replace(b"\0", b" ").decode("utf-8", "replace").strip()
                procs.append((rss, d, cmd[:70]))
            except (OSError, ValueError):
                continue
    except OSError:
        pass
    procs.sort(reverse=True)
    out["top"] = procs[:5]
    try:
        import shutil
        du = shutil.disk_usage("/")
        out["disk_free_gb"] = round(du.free / 1e9, 1)
        out["disk_pct"] = round(100.0 * du.used / du.total, 1)
    except OSError:
        pass
    return out


def ram_lines(info=None):
    info = ram_info() if info is None else info
    if not info.get("total_mb"):
        return ["सर्वर RAM: पढ़ नहीं सके"]
    out = ["सर्वर RAM: कुल %s MB • खाली %s MB (%s%%) • स्वैप %s MB%s" % (
        info["total_mb"], info["avail_mb"], info["avail_pct"], info.get("swap_used_mb", 0),
        (" • डिस्क %s%% भरी, %s GB खाली" % (info["disk_pct"], info["disk_free_gb"])) if "disk_pct" in info else "")]
    for rss, pid, cmd in info.get("top", []):
        out.append("  %s MB • pid %s • %s" % (rss, pid, cmd))
    return out


def _stamp(now):
    return datetime.fromtimestamp(now, IST).strftime("%H:%M:%S")


def _age(base, name, now):
    data = _read(os.path.join(base, name))
    if isinstance(data, dict) and isinstance(data.get("at"), (int, float)):
        return int(now - data["at"])
    try:
        return int(now - os.stat(os.path.join(base, name)).st_mtime)
    except OSError:
        return None


class Doctor:
    def __init__(self, base, now_fn=time.time):
        self.base, self.now_fn = base, now_fn
        self.path = os.path.join(base, "doctor-log.json")
        self.req = os.path.join(base, "server-action-request.json")
        self.state = {"last_check": 0, "day": "", "fixes": {}, "last_fix": {}, "bad": {}, "log": [], "last_heartbeat": 0}
        saved = _read(self.path)
        if isinstance(saved, dict):
            self.state.update({k: saved[k] for k in self.state if k in saved})

    def _log(self, now, text):
        self.state["log"] = (self.state["log"] + ["%s %s" % (_stamp(now), text)])[-LOG_KEEP:]

    def _save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.state, fh, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _request(self, action, now):
        if os.path.exists(self.req):          # the updater has not picked up the previous request yet
            return False
        try:
            tmp = self.req + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"action": action, "id": "doctor%d" % int(now)}, fh)
            os.replace(tmp, self.req)
            return True
        except OSError:
            return False

    def step(self, market_open):
        now = self.now_fn()
        today = datetime.fromtimestamp(now, IST).date().isoformat()
        st = self.state
        if st["day"] != today:
            st.update({"day": today, "fixes": {}, "last_fix": {}, "bad": {}})
        st["last_check"] = int(now)
        problems = []
        status = _read(os.path.join(self.base, "autoupdate-status.json")) or {}
        if str(status.get("result", "")).startswith("FAILED") and status.get("sha"):
            problems.append(("updater", "अपडेट फेल (%s)" % status.get("result"), "update_now", "update_now"))
        if market_open:
            for key, fname, limit, first, escalate in CHECKS:
                age = _age(self.base, fname, now)
                if age is None or age > limit:
                    problems.append((key, "%s %s सेकंड पुराना/ग़ायब (सीमा %s)" % (key, age if age is not None else "?", limit), first, escalate))
            for key, fname, limit in INFO_ONLY:
                age = _age(self.base, fname, now)
                if age is None or age > limit:
                    if not st["bad"].get(key):
                        st["bad"][key] = int(now)
                        self._log(now, "ℹ %s डेटा नहीं/पुराना — सिर्फ़ जानकारी (बोट बिना VIX नियम के चलेगा)" % key)
                elif st["bad"].pop(key, None):
                    self._log(now, "✅ %s ठीक हो गया" % key)
        try:   # B322: memory guard - below 6% free the runner is restarted (once per 10 min, 3 a day like every other problem)
            ri = ram_info()
            if ri.get("total_mb") and ri["avail_pct"] < 6.0:
                problems.append(("ram", "RAM लगभग भरी: खाली %s%% (%s MB)" % (ri["avail_pct"], ri["avail_mb"]), "restart_runner", "restart_all"))
            elif ri.get("total_mb") and ri["avail_pct"] < 12.0 and not st["bad"].get("ram_warn"):
                st["bad"]["ram_warn"] = int(now)
                self._log(now, "ℹ RAM कम: खाली %s%% (%s MB) — सिर्फ़ चेतावनी" % (ri["avail_pct"], ri["avail_mb"]))
            elif ri.get("total_mb") and ri["avail_pct"] >= 15.0:
                st["bad"].pop("ram_warn", None)
            if ri.get("disk_pct", 0) >= 92.0 and not st["bad"].get("disk_warn"):
                st["bad"]["disk_warn"] = int(now)
                self._log(now, "ℹ डिस्क %s%% भरी — पुराने लॉग/कैश देखें" % ri["disk_pct"])
        except Exception:
            pass
        names = {p[0] for p in problems} | {"ram_warn", "disk_warn"}
        for key in [k for k in st["bad"] if k not in names and k not in {i[0] for i in INFO_ONLY}]:
            self._log(now, "✅ %s ठीक हो गया" % key)
            st["bad"].pop(key, None)
            st["last_fix"].pop(key, None)
        for key, why, first, escalate in problems:
            if key not in st["bad"]:
                st["bad"][key] = int(now)
                self._log(now, "❌ %s" % why)
            tried = st["fixes"].get(key, 0)
            if tried >= MAX_FIX_PER_DAY:
                if tried == MAX_FIX_PER_DAY:
                    st["fixes"][key] = tried + 1
                    self._log(now, "⛔ %s: आज %d सुधार कर चुका, अब आपका ध्यान चाहिए" % (key, MAX_FIX_PER_DAY))
                continue
            if now - st["last_fix"].get(key, 0) < MIN_GAP_S:
                continue
            action = first if tried == 0 else escalate
            if self._request(action, now):
                st["fixes"][key] = tried + 1
                st["last_fix"][key] = now
                self._log(now, "🔧 %s: %s माँगा (कोशिश %d)" % (key, action, tried + 1))
        if not problems and now - st["last_heartbeat"] >= HEARTBEAT_EVERY_S:
            st["last_heartbeat"] = now
            self._log(now, "✅ सब ठीक (भाव, बॉक्स, स्कैनर ताज़ा)" if market_open else "✅ बाज़ार बंद — जाँच चालू")
        self._save()
        return problems

    def lines(self, now=None):
        """Plain Hindi lines for the server report."""
        now = now or self.now_fn()
        st = self.state
        age = int(now - st["last_check"]) if st["last_check"] else None
        out = ["सर्वर-डॉक्टर: आख़िरी जाँच %s सेकंड पहले • आज के सुधार %s • खुली समस्याएँ: %s" % (
            age if age is not None else "?", sum(v for v in st["fixes"].values()) if st["fixes"] else 0, ", ".join(st["bad"]) or "कोई नहीं")]
        out.extend("  " + line for line in st["log"][-8:])
        return out
