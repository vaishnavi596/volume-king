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
RESTART_ON_STALE = False   # B416 (owner 07 Dec): a restart never cured old data (Dhan 429 / slow lanes) and its first-cycle burst made it worse - old data is only LOGGED now; the RAM guard and the updater repair still act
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
                        "swap_used_mb": max(0, mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) // 1024,
                        "cache_mb": (mem.get("Buffers", 0) + mem.get("Cached", 0)) // 1024, "slab_mb": mem.get("Slab", 0) // 1024})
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
                if rss < 8:      # B385: was 20 MB - small leftovers (old servers, agents) must be visible too
                    continue
                with open(os.path.join(proc, d, "cmdline"), "rb") as fh:
                    cmd = fh.read(200).replace(b"\0", b" ").decode("utf-8", "replace").strip()
                extra = ""   # B517: parent pid + systemd unit + the END of the command (port) so duplicate gateways can be told apart from the report alone
                try:
                    with open(os.path.join(proc, d, "stat"), "r", encoding="utf-8") as fh:
                        extra += " ppid=" + fh.read().rsplit(")", 1)[1].split()[1]
                    with open(os.path.join(proc, d, "cgroup"), "r", encoding="utf-8") as fh:
                        extra += " unit=" + fh.read().strip().splitlines()[-1].rsplit("/", 1)[-1][:40]
                except (OSError, ValueError, IndexError):
                    pass
                procs.append((rss, d, (cmd[:50] + (" … " + cmd[-45:] if len(cmd) > 50 else "") + extra)))
            except (OSError, ValueError):
                continue
    except OSError:
        pass
    procs.sort(reverse=True)
    out["top"] = procs[:12]
    out["procs_total_mb"] = sum(x[0] for x in procs)
    out["procs_n"] = len(procs)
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
    if "cache_mb" in info:
        out.append("  कैश/बफ़र %s MB • स्लैब %s MB • %s प्रोसेस (≥8 MB) मिलाकर %s MB" % (info["cache_mb"], info.get("slab_mb", 0), info.get("procs_n", "?"), info.get("procs_total_mb", "?")))
    for rss, pid, cmd in info.get("top", []):
        out.append("  %s MB • pid %s • %s" % (rss, pid, cmd))
    return out


def cpu_net_raw(proc="/proc"):
    """B326: (cpu_idle_ticks, cpu_total_ticks, net_bytes_rx_tx) from /proc; None parts when unreadable."""
    idle = total = net = None
    try:
        with open(os.path.join(proc, "stat"), "r", encoding="utf-8") as fh:
            vals = [int(x) for x in fh.readline().split()[1:9]]
        idle, total = vals[3] + (vals[4] if len(vals) > 4 else 0), sum(vals)
    except (OSError, ValueError, IndexError):
        pass
    try:
        net = 0
        with open(os.path.join(proc, "net", "dev"), "r", encoding="utf-8") as fh:
            for line in list(fh)[2:]:
                name, _, rest = line.partition(":")
                if name.strip() == "lo":
                    continue
                f = rest.split()
                net += int(f[0]) + int(f[8])
    except (OSError, ValueError, IndexError):
        net = None
    return idle, total, net


def _p95(vals):
    v = sorted(vals)
    return v[min(len(v) - 1, int(0.95 * len(v)))] if v else None


SECRET_WORDS = ("token", "key", "secret", "pin", "credential", "session", "password", "auth", "cert", "backups")
BACKUP_KEEP_DAYS = 7
BACKUP_MAX_BYTES = 20_000_000


def daily_backup(base, now, keep=BACKUP_KEEP_DAYS):
    """B326: once a day after the close, copy the learning data (*.json / *.json.gz of the private + runtime folders; never anything that looks
    like a secret) into <private>/backups/<date>/ and keep the last `keep` days. Local protection only (a bad write / bad update), not against losing the server."""
    import shutil
    day = datetime.fromtimestamp(now, IST).date().isoformat()
    dest = os.path.join(base, "backups", day)
    os.makedirs(dest, exist_ok=True)
    copied = 0
    for src in (base, os.path.join(os.path.dirname(os.path.abspath(base)), "botking-clone-v2-runtime")):
        try:
            names = sorted(os.listdir(src))
        except OSError:
            continue
        for n in names:
            low = n.lower()
            if not (low.endswith(".json") or low.endswith(".json.gz")) or any(w in low for w in SECRET_WORDS):
                continue
            f = os.path.join(src, n)
            try:
                if os.path.isfile(f) and os.path.getsize(f) <= BACKUP_MAX_BYTES:
                    shutil.copy2(f, os.path.join(dest, ("rt_" if src != base else "") + n))
                    copied += 1
            except OSError:
                continue
    root = os.path.join(base, "backups")
    try:
        for old in sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))[:-keep]:
            shutil.rmtree(os.path.join(root, old), ignore_errors=True)
    except OSError:
        pass
    return copied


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
        self.state = {"last_check": 0, "day": "", "fixes": {}, "last_fix": {}, "bad": {}, "log": [], "last_heartbeat": 0, "raw": [], "samples": [], "backup_day": "", "ram_min": {}}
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

    def step(self, market_open, rate_limited=False):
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
        _ist = datetime.fromtimestamp(now, IST)
        if market_open and _ist.hour * 60 + _ist.minute < 9 * 60 + 18:
            market_open = False   # B346: the first minutes after 09:15 the quote lane still runs its slow pre-open cadence; a restart then blanks the runner's first candle cycle (03 Dec: 09:14 restart left the bot blind ~6 min)
        if market_open:
            for key, fname, limit, first, escalate in CHECKS:
                age = _age(self.base, fname, now)
                if (age is None or age > limit) and (rate_limited or not RESTART_ON_STALE):   # B411: Dhan itself is refusing (429) - a restart cannot fix that and its first-cycle burst makes it worse
                    if not st["bad"].get("rl_" + key):
                        st["bad"]["rl_" + key] = int(now)
                        self._log(now, ("ℹ %s पुराना क्योंकि Dhan 429 दे रहा है — रीस्टार्ट से फ़ायदा नहीं, इंतज़ार" if rate_limited else "ℹ %s पुराना — रीस्टार्ट नहीं (उससे डेटा ताज़ा नहीं होता), सिर्फ़ दर्ज") % key)
                    continue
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
        try:   # B326: CPU % and network Mbit/s sampled once a minute (Oracle reclaims an Always Free VM when CPU p95 < 20% AND network < 20% for 7 days)
            idle, total, net = cpu_net_raw()
            last = st.get("raw") or []
            if idle is not None and len(last) == 4 and total > last[1] and now > last[0]:
                pct = round(100.0 * (1 - (idle - last[2]) / float(total - last[1])), 1)
                mbit = round((net - last[3]) * 8 / 1e6 / (now - last[0]), 3) if (net is not None and last[3] is not None and net >= last[3]) else None
                st["samples"] = (st.get("samples", []) + [[int(now), pct, mbit]])[-10080:]
            if idle is not None:
                st["raw"] = [now, total, idle, net]
        except Exception:
            pass
        try:   # B322: memory guard - below 6% free the runner is restarted (once per 10 min, 3 a day like every other problem)
            ri = ram_info()
            _simrun = False
            try:   # B446: the nightly simulator is running -> a RAM restart would kill it; only warn (unless almost nothing is left)
                _sr = _read(os.path.join(self.base, "sim-running.json")) or {}
                _sl = _read(os.path.join(self.base, "sim-latest.json")) or {}
                _simrun = bool(_sr.get("started")) and _sr["started"] > (_sl.get("at") or 0) and now - _sr["started"] < 3 * 3600
            except Exception:
                _simrun = False
            if ri.get("total_mb") and ri.get("avail_mb") is not None:   # B592: the day's lowest free RAM seen by the 1-minute check (the report's 5-min sample misses short dips)
                _d = time.strftime("%Y-%m-%d", time.gmtime(now + 19800))
                _rm = st.get("ram_min") if isinstance(st.get("ram_min"), dict) else {}
                if _rm.get("day") != _d or ri["avail_mb"] < (_rm.get("mb") or 10 ** 9):
                    st["ram_min"] = {"day": _d, "mb": int(ri["avail_mb"]), "t": int(now)}
            _low = bool(ri.get("total_mb") and ri["avail_pct"] < (2.5 if _simrun else 6.0))
            st["ram_low_n"] = (st.get("ram_low_n", 0) + 1) if _low else 0   # B521: a report build forks a ~200 MB child for under a minute -> a one-minute dip is not a leak; restart only when low for 3 checks in a row (or almost nothing left)
            if _low and (st["ram_low_n"] >= 3 or ri["avail_pct"] < 2.0):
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
        if not rate_limited:
            for k in [k for k in st["bad"] if k.startswith("rl_")]:
                st["bad"].pop(k, None)
        names = {p[0] for p in problems} | {"ram_warn", "disk_warn"} | {k for k in st["bad"] if k.startswith("rl_")}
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
        try:   # B326: daily local backup of the learning data after 15:50 IST
            ist = datetime.fromtimestamp(now, IST)
            if ist.hour * 60 + ist.minute >= 15 * 60 + 50 and st.get("backup_day") != today:
                st["backup_day"] = today
                self._log(now, "💾 बैकअप: %d फ़ाइलें (पिछले %d दिन रखे)" % (daily_backup(self.base, now), BACKUP_KEEP_DAYS))
        except Exception as exc:
            self._log(now, "⚠ बैकअप नहीं बना (%s)" % type(exc).__name__)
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
        out.extend(self.load_lines(now))
        return out

    def load_lines(self, now=None):
        sm = self.state.get("samples") or []
        if len(sm) < 5:
            return ["सर्वर लोड: नमूने जमा हो रहे हैं (हर मिनट एक)"]
        cpu = [x[1] for x in sm]
        net = [x[2] for x in sm if x[2] is not None]
        hrs = (sm[-1][0] - sm[0][0]) / 3600.0
        out = ["सर्वर लोड (%.1f घंटे के नमूने): CPU औसत %.1f%% • CPU 95वाँ प्रतिशतक %.1f%% (Oracle 'ख़ाली' तब मानता है जब 7 दिन यह <20%% रहे)" % (
            hrs, sum(cpu) / len(cpu), _p95(cpu))]
        if net:
            out.append("  नेटवर्क औसत %.2f Mbit/s • 95वाँ प्रतिशतक %.2f Mbit/s (NIC का 20%% ≈ 10 Mbit/s जब सीमा 50 Mbit/s हो)" % (sum(net) / len(net), _p95(net)))
        return out
