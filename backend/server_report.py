"""B276: one-call plain-text server report for the phone's "सर्वर रिपोर्ट" button (read-only; never contains a token or key).

The owner copies the text and sends it, instead of running shell commands. Every line is a fact read from the private files;
`checks` marks what looks wrong so the reader knows where to look first."""
import gzip
import os
import re
import json
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))


def _json(path, gz=False):
    try:
        raw = Path(path).read_bytes()
        return json.loads(gzip.decompress(raw) if gz else raw)
    except (OSError, ValueError, EOFError):
        return None


def _rows_since(path, t0, step=65536):
    """B736: the rows of a big JSON list that are not older than t0, read piece by piece. The bot's decision tape holds 40,000 rows of three weeks (11 MB, 55 MB once
    loaded) and a report uses today's only. The file itself is not touched. A file that is not one whole list gives [], as a failed _json did."""
    dec, out, buf, began, ended = json.JSONDecoder(), [], "", False, False
    try:
        with open(path, encoding="utf-8") as fh:
            while not ended:
                more = fh.read(step)
                buf, i = buf + more, 0
                while True:
                    while i < len(buf) and buf[i] in " \t\r\n,":
                        i += 1
                    if i >= len(buf):
                        break
                    if not began:
                        if buf[i] != "[":
                            return []
                        began, i = True, i + 1
                        continue
                    if buf[i] == "]":
                        ended = True
                        break
                    try:
                        row, i = dec.raw_decode(buf, i)
                    except ValueError:
                        break   # the row goes on in the next piece
                    if isinstance(row, dict) and type(row.get("t")) in (int, float) and row["t"] >= t0:
                        out.append(row)
                buf = buf[i:]
                if not more and not ended:
                    return []
    except (OSError, ValueError):
        return []
    return out


def _age(path, now):
    try:
        return int(now - Path(path).stat().st_mtime)
    except OSError:
        return None


def _hm(ts):
    return datetime.fromtimestamp(ts, IST).strftime("%d %b %H:%M:%S")


def _sys_hist(base, now, day0):
    """B576: RAM / swap / process-size history (ram-hist.jsonl, one sample per 5 min written by the runner) -> today's min / max / restarts."""
    rows = []
    try:
        for ln in (Path(base) / "ram-hist.jsonl").read_text(encoding="utf-8").splitlines()[-1200:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("t", 0) >= day0:
                rows.append(r)
    except OSError:
        return [], {}
    if not rows:
        return ["S|ram|अभी नमूने नहीं (हर 5 मिनट)"], {}
    mn = min(rows, key=lambda r: r.get("av", 1e9))
    hr = {}
    for r in rows:
        h = datetime.fromtimestamp(r["t"], timezone(timedelta(hours=5, minutes=30))).hour
        hr[h] = min(hr.get(h, 1e9), r.get("av", 1e9))
    rst_g = sum(1 for a, b in zip(rows, rows[1:]) if a.get("gp") and b.get("gp") and a["gp"] != b["gp"])
    rst_r = sum(1 for a, b in zip(rows, rows[1:]) if a.get("rp") and b.get("rp") and a["rp"] != b["rp"])
    out = ["S|ram|n%d|minAv %dMB@%s|nowAv %dMB|swapMax %dMB|gwMax %dMB|gmMax %dMB|forkMax %dMB|rnMax %dMB|restart gw%d rn%d" % (
        len(rows), mn.get("av", 0), _hm(mn["t"]), rows[-1].get("av", 0), max(r.get("sw", 0) for r in rows), max(r.get("gw", 0) for r in rows), max(r.get("gm", r.get("gw", 0)) for r in rows), max(r.get("gc", 0) for r in rows), max(r.get("rn", 0) for r in rows), rst_g, rst_r),
        "S|ramH|" + " ".join("%d:%d" % (h, v) for h, v in sorted(hr.items()))]
    try:   # B592: the doctor's 1-minute lowest free RAM (the 5-minute sample above misses short dips)
        _rm = (_json(Path(base) / "doctor-log.json") or {}).get("ram_min") or {}
        if _rm.get("t", 0) >= day0 and isinstance(_rm.get("mb"), (int, float)):
            out[0] += "|docMin %dMB@%s" % (_rm["mb"], datetime.fromtimestamp(_rm["t"], IST).strftime("%H:%M"))
    except Exception:
        pass
    try:   # B594: kernel OOM kills today and each service's real RAM incl. its children (cgroup, MB)
        oks = [r["ok"] for r in rows if type(r.get("ok")) is int]
        gq = [r["gq"] for r in rows if type(r.get("gq")) is int]
        rq = [r["rq"] for r in rows if type(r.get("rq")) is int]
        if oks:
            out[0] += "|oom +%d" % (oks[-1] - oks[0])
        if gq or rq:
            out[0] += "|cgMax gw%s rn%s" % (max(gq) if gq else "-", max(rq) if rq else "-")
            out[0] += "|cgNow gw%s rn%s" % (gq[-1] if gq else "-", rq[-1] if rq else "-")   # B603 item 3: each service's RAM now
            if gq and gq[-1] > RAM_WARN_MB:
                out[0] += "|⚠gw>%d" % RAM_WARN_MB   # B603: the gateway is near its MemoryHigh (600 MB) - Linux slows it down there
    except Exception:
        pass
    try:
        rs = _rs_line(base, rows, day0)
        if rs:
            out.append(rs)
    except Exception:
        pass
    return out, {"ramMin": mn.get("av", 0), "swapMax": max(r.get("sw", 0) for r in rows)}


def _days_update(base, day_iso, ks, extra):
    """B576: bk2-days.json keeps one summary per day (tracks + RAM/bank) so the report can print the last 5 days side by side."""
    path = Path(base) / "bk2-days.json"
    d = _json(path) or {}
    if not isinstance(d, dict):
        d = {}
    d[day_iso] = {"K": ks, **extra}
    for k in sorted(d)[:-12]:
        d.pop(k, None)
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        os.replace(str(tmp), str(path))
    except OSError:
        pass
    out = ["H|दिन|AS|CI|CS|TR|WV|PB|AP|VS|LF|LI|SB|PG|TB|ramMin|bankKB"]   # B646: LF = कम सौदे track   # B595 (owner 16 Dec): VS (name-move stop) and TB (move already run) history too
    for k in sorted(d)[-5:]:
        v = d[k] or {}
        kk = v.get("K") or {}
        tb = v.get("TB")
        out.append("H|%s|" % k[5:] + "|".join(("%d/%d/%+d" % tuple(kk[x])) if x in kk else "-" for x in ("AS", "CI", "CS", "TR", "WV", "PB", "AP", "VS", "LF", "LI", "SB", "PG"))
                   + "|%s|%s|%s" % (("%d/%d/%+d" % tuple(tb)) if isinstance(tb, (list, tuple)) and len(tb) == 3 else "-", v.get("ramMin", "-"), v.get("bank", "-")))
    for k in sorted(d)[-5:]:   # B706: today's weights (BO) against equal weights (BW), count/wins/rupees, paper only
        kk = (d[k] or {}).get("K") or {}
        if "BO" in kk or "BW" in kk:
            out.append("BW|%s|पुराना भार %s|बराबर भार %s" % (k[5:], *(("%d/%d/%+d" % tuple(kk[x])) if x in kk else "-" for x in ("BO", "BW"))))
    _hx = []   # B598 (owner 16 Dec): each box's 15-min hit % per day (M measured, not voting) - for the 21 Dec filter decision
    for k in sorted(d)[-5:]:
        x = (d[k] or {}).get("X")
        if isinstance(x, dict) and x:
            _hx.append("HX|%s|" % k[5:] + "|".join(("%d/%d" % (round(100.0 * x[b][1] / x[b][0]), x[b][0])) if isinstance(x.get(b), list) and len(x[b]) == 2 and x[b][0] else "-"
                                                for b in ("T", "C", "M", "F", "O", "D")))   # B608: D = delta box (shadow)
    if _hx:
        out += ["HX|दिन|T|C|M|F|O|D (सही%/नमूने)"] + _hx
    return out


SERVICE_STALE_S = 300
SERVICE_STATES = (("crypto_fresh", "crypto", "क्रिप्टो सेवा"), ("demo_fresh", "delta-demo", "Demo SOL सेवा"), ("rules_fresh", "delta-rules", "Demo ETH / BTC / सोना सेवा"))


def build(base, now, market_open, paper_heartbeat=None, orders=None, report=None, kind="health", memory=None, guard=None, rules=None):
    base = Path(base)
    brief = kind == "brief"   # B724: the one report in short codes; made from the coded report's lines and the rules list the gateway sends along
    code = brief or kind == "code"   # B582 (owner 15 Dec): the one-button coded report = the health build, cut to its coded lines (+ server, day totals, open orders)
    if code:
        kind = "health"
    lines, checks = [], []
    _bk2 = []
    _ks = {}
    _day0 = None
    _tb = None
    _bxh = {}
    _dg = {}
    _upd = {}

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    _rp_record(base, now, "brief" if brief else "code" if code else kind)   # B595: count report builds + free RAM while building
    lines.append("BOT KING सर्वर रिपोर्ट (%s) • %s IST • बाज़ार %s" % (kind, _hm(now), "खुला" if market_open else "बंद"))
    st = _upd = _json(base / "autoupdate-status.json") or {}
    lines.append("अपडेट: %s • sha %s • लगा %s • जाँच %s" % (st.get("result", "?"), str(st.get("sha", "?"))[:7], st.get("applied_at", "?"), st.get("at", "?")))
    if str(st.get("result", "")).startswith("FAILED") and st.get("sha"):   # B438: say WHY the update failed (the installer log was only on the server)
        try:
            _lg = [x.strip() for x in (base / ("autoupdate-install-%s.log" % st["sha"])).read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
            _bad = [x for x in _lg if "BLOCKED" in x or "rror" in x or "rolled" in x.lower() or "fail" in x.lower()][-3:] or _lg[-3:]
            lines.append("  अपडेट क्यों रुका: %s" % " | ".join(x[:140] for x in _bad))
        except Exception:
            pass
    try:   # B553 (owner 13 Dec): the coded digest first (copy-friendly, few bytes), then how old each kind of data is
        try:
            from . import data_digest as _dd
        except ImportError:
            import data_digest as _dd
        _dg = _dd.read(base)
        if _dg.get("line"):
            lines.append("छोटी रिपोर्ट: %s" % _dg["line"])
        lines.append(_dd.age_line(base, now))
    except Exception as exc:
        lines.append("डेटा-उम्र पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B440: Dhan live tick feed (WebSocket)
        _ws = _json(base / "ws-status.json") or {}
        if _ws.get("at"):
            lines.append("लाइव टिक फ़ीड: %s • सदस्य %s • ताज़ा (≤5 s) %s • आख़िरी टिक %s s पहले • कनेक्ट %s बार • त्रुटि %s%s" % (
                "जुड़ा" if _ws.get("connected") else "नहीं जुड़ा", _ws.get("subs"), _ws.get("fresh5"), _ws.get("age"), _ws.get("connects"),
                _ws.get("errors"), (" • " + str(_ws.get("error"))[:90]) if _ws.get("error") else ""))
            if market_open:
                check("ws_feed", bool(_ws.get("connected")) and (99 if _ws.get("age") is None else _ws.get("age")) <= 30, "connected=%s age=%s" % (_ws.get("connected"), _ws.get("age")))
            try:   # B572: drops, options connection, 09:10 check, live O
                _fl = _dd.feed_line(base, now) if hasattr(_dd, "feed_line") else None
                if _fl:
                    lines.append(_fl)
            except Exception:
                pass
    except Exception:
        pass
    _sim_off = False
    try:   # B439: nightly simulator result (the last 25 days through the real bot + paper engine)
        _sim = _json(base / "sim-latest.json") or {}
        _sr = _json(base / "sim-running.json") or {}
        _sim_off = os.environ.get("BOTKING_SIM_ON") != "1" and not os.path.exists("/proc/%s" % (_sr.get("pid") or 0))
        if os.environ.get("BOTKING_SIM_ON") != "1" and not os.path.exists("/proc/%s" % (_sr.get("pid") or 0)) and _sr.get("started"):
            lines.append("सिम्युलेटर: बंद है (लाइव बाज़ार में ही जाँच; नीचे की सिम-लाइनें पुरानी फ़ाइल की हैं)")
            _sr = {}   # B482: a stale 'running' note must not say चल रहा है
            _sim_off = True   # B491: with the simulator off, its old files are not printed any more
        if _sr.get("started") and _sr["started"] > (_sim.get("at") or 0):   # B443: started after the last result -> still running (or was cut by a restart)
            _simage = int(time.time() - _sr["started"])
            lines.append("सिम्युलेटर: चल रहा है • %s से (%d मिनट)%s" % (time.strftime("%H:%M", time.gmtime(_sr["started"] + 19800)), _simage // 60,
                                                                   " • शायद रीस्टार्ट से रुका, अगली बारी में फिर चलेगा" if _simage > 3 * 3600 else ""))
        _pg = _json(base / "sim-progress.json") or {}
        if _sr.get("started") and _pg.get("at", 0) >= _sr["started"] and _pg.get("at", 0) > (_sim.get("at") or 0):   # B447: partial result while running
            lines.append("सिम प्रगति: दिन %s/%s (आख़िरी %s) • %s सौदे • जीते %s हारे %s • लाभ-हानि %.0f • अभी खुले %s" % (
                _pg.get("done_days"), _pg.get("total_days"), _pg.get("last_day"), _pg.get("trades", 0), _pg.get("wins", 0), _pg.get("losses", 0),
                _pg.get("pnl", 0), _pg.get("still_open", 0)))
            _pbr = _pg.get("by_reason") or {}
            if _pbr:
                lines.append("  सिम प्रगति निकास-वार: " + " • ".join("%s %d (जीते %d, %.0f)" % (k, v.get("n", 0), v.get("win", 0), v.get("pnl", 0))
                                                              for k, v in sorted(_pbr.items(), key=lambda kv: kv[1].get("pnl", 0))))
            for _d, _v in sorted((_pg.get("by_day") or {}).items())[-5:]:
                lines.append("  सिम दिन %s: %s सौदे • जीते %s • %.0f" % (_d, _v.get("n"), _v.get("win"), _v.get("pnl", 0)))
            if _pg.get("tape"):
                lines.append("  सिम प्रगति रुकावटें: " + " • ".join("%s %d" % kv for kv in sorted(_pg["tape"].items(), key=lambda kv: -kv[1])[:8]))
        _mp = _json(base / "mem-profile.json") or {}   # B458: where the gateway memory goes (biggest growing allocation sites)
        if _mp.get("at"):
            lines.append("गेटवे मेमोरी (%s): कुल %s MB • पायथन-गिनी %s MB • सबसे बढ़ते: %s" % (
                time.strftime("%H:%M", time.gmtime(_mp["at"] + 19800)), _mp.get("rss_mb"), _mp.get("traced_mb"),
                " | ".join("%s %+d KB (%d)" % (r.get("at"), r.get("grow_kb", 0), r.get("n", 0)) for r in (_mp.get("top") or []))))
        _mc = _json(base / "mem-census.json") or {}   # B579: sizes of the gateway's long-lived dicts (what grows toward the RSS guard)
        if _mc.get("at"):
            lines.append("M2|गेटवे %s MB@%s|%s" % (_mc.get("rss_mb"), time.strftime("%H:%M", time.gmtime(_mc["at"] + 19800)),
                                                 " ".join("%s%s" % kv for kv in (_mc.get("n") or {}).items())))
        _nf = _json(base / "sim-noflow.json") or {}
        if _nf.get("at") and not _nf.get("failed") and not _sim_off:   # B449: A/B with the money-flow exit switched off
            lines.append("सिम A/B (बिना पैसे-वाले निकास, %s): %d सौदे • जीते %d हारे %d • लाभ-हानि %.0f (असली सिम: %.0f)%s" % (
                time.strftime("%d %b %H:%M", time.gmtime(_nf["at"] + 19800)), _nf.get("trades", 0), _nf.get("wins", 0), _nf.get("losses", 0),
                _nf.get("pnl", 0), _sim.get("pnl", 0), " • अधूरा" if _nf.get("partial") else ""))
        _ev = _json(base / "sim-evgate.json") or {}
        if _ev.get("at") and not _ev.get("failed") and not _sim_off:   # B453: A/B - only trades with expected value >= 0
            lines.append("सिम A/B (सिर्फ़ अपेक्षित कमाई ≥0 वाले, %s): %d सौदे • जीते %d हारे %d • लाभ-हानि %.0f (असली सिम: %.0f)%s" % (
                time.strftime("%d %b %H:%M", time.gmtime(_ev["at"] + 19800)), _ev.get("trades", 0), _ev.get("wins", 0), _ev.get("losses", 0),
                _ev.get("pnl", 0), _sim.get("pnl", 0), " • अधूरा" if _ev.get("partial") else ""))
        try:   # B469: why the simulator stopped (its error text + exit lines)
            if _sim_off:
                raise OSError("sim off")
            _se = (base / "sim-stderr.log").read_bytes()[-700:].decode("utf-8", "ignore").strip().splitlines()
            if _se:
                lines.append("  सिम की आख़िरी लाइनें: " + " | ".join(x.strip()[:140] for x in _se[-4:]))
        except OSError:
            pass
        if _sim_off:
            pass
        elif _sim.get("failed"):
            lines.append("सिम्युलेटर: पिछली रात का चलना पूरा नहीं हुआ (अगली रात फिर)")
        elif _sim.get("at"):
            lines.append("सिम्युलेटर (%s, %d दिन, %d नाम, %.0f मिनट): %d सौदे • जीते %d हारे %d • लाभ-हानि %.0f" % (
                time.strftime("%d %b %H:%M", time.gmtime(_sim["at"] + 19800)), len(_sim.get("days") or []), len(_sim.get("names") or []),
                (_sim.get("took_s") or 0) / 60.0, _sim.get("trades", 0), _sim.get("wins", 0), _sim.get("losses", 0), _sim.get("pnl", 0)))
            _rd = _sim.get("real_days") or []
            lines.append("  सिम का डेटा: असली रिकॉर्ड-किए दिन %d (%s) • असली भाव %s बार, गणित वाले %s बार" % (
                len(_rd), ", ".join(x[5:] for x in _rd[-6:]) or "अभी कोई नहीं", _sim.get("real_prem", 0), _sim.get("bs_prem", 0)))
            if _sim.get("partial"):
                lines.append("  सिम अधूरा: बाज़ार खुलने से पहले रोका गया (%s/%s दिन पूरे) • अगली रात फिर" % (_sim.get("done_days"), _sim.get("total_days")))
            _br = _sim.get("by_reason") or {}
            if _br:
                lines.append("  सिम निकास-वार: " + " • ".join("%s %d (जीते %d, %.0f)" % (k, v.get("n", 0), v.get("win", 0), v.get("pnl", 0))
                                                         for k, v in sorted(_br.items(), key=lambda kv: kv[1].get("pnl", 0))))
            for _t in (_sim.get("worst") or [])[:3]:
                lines.append("  सिम सबसे बुरा: %s • %s • %s → %s • %.0f • %s" % (time.strftime("%d %b %H:%M", time.gmtime((_t.get("opened") or 0) + 19800)),
                                                                             _t.get("sym"), _t.get("entry"), _t.get("exit"), _t.get("pnl") or 0, _t.get("reason")))
            if _sim.get("tape"):
                lines.append("  सिम एंट्री-रुकावटें: " + " • ".join("%s %d" % kv for kv in sorted(_sim["tape"].items(), key=lambda kv: -kv[1])[:8]))
            if _sim.get("pool_swaps") is not None:
                lines.append("  सिम पूल: आख़िरी दिन चुनी सूची में %s बदलाव (टोली-चक्र)" % _sim.get("pool_swaps"))
            lines.append("  सिम मॉडल: " + str(_sim.get("model", ""))[:170])
    except Exception:
        pass
    check("updater", st.get("result") in ("UP_TO_DATE", "UPDATED_OK", "WAITING_FOR_MARKET_CLOSE", "NEW_CODE_WAITING_FOR_MARKET_CLOSE", "NEW_CODE_WAITING_OPEN_TRADE", "WAITING_FOR_CI_STATUS"), st.get("result", "no status"))   # B593: B586 writes WAITING_FOR_MARKET_CLOSE - it was not in this list, so every green commit pushed in market hours failed this check and the PHONE Doctor's auto-fix (B310) sent update_now = a forced install mid-market (16 Dec 10:17)   # B515: a fresh commit waiting for its CI gate (a few minutes after every push) is normal, not a failure

    try:   # B322: server memory / disk / biggest processes
        try:
            from . import server_doctor as _sdr
        except ImportError:
            import server_doctor as _sdr
        _ri = _sdr.ram_info()
        lines.extend(_sdr.ram_lines(_ri))
        check("ram_ok", not _ri.get("total_mb") or _ri["avail_pct"] >= 8.0, "avail=%s%%" % _ri.get("avail_pct"))
    except Exception as exc:
        lines.append("सर्वर RAM पढ़ नहीं सके (%s)" % type(exc).__name__)

    try:   # B385: which data files are the biggest (they are loaded into memory by the gateway / runner)
        _fs = []
        for _d in (base, base.parent / "botking-clone-v2-runtime"):
            for _f in _d.glob("*"):
                if _f.is_file():
                    _fs.append((_f.stat().st_size, _f.name))
        _fs.sort(reverse=True)
        lines.append("सबसे बड़ी डेटा-फ़ाइलें: " + " • ".join("%s %d KB" % (n, sz // 1024) for sz, n in _fs[:8]))
    except Exception as exc:
        lines.append("फ़ाइलों का आकार पढ़ नहीं सके (%s)" % type(exc).__name__)

    q = _json(base / "quotes-latest.json") or {}
    qa = int(now - q["at"]) if isinstance(q.get("at"), (int, float)) else None
    lines.append("भाव: %s नाम • %s सेकंड पुराना" % (q.get("count", "?"), qa if qa is not None else "?"))
    _dv = _dhan_verdict(base, now)   # B702: Dhan's own answer (its code), so an outage there is not read as a fault here
    if _dv:
        lines.append("Dhan का जवाब: %s • पिछला सही जवाब %s" % (_dv["text"], time.strftime("%d %b %H:%M", time.gmtime(_dv["ok"] + 19800)) if _dv.get("ok") else "पता नहीं"))
    check("quotes_fresh", qa is not None and (qa <= 20 if market_open else qa <= 900), "age=%s" % qa + (" • " + _dv["text"] if _dv else ""))
    if _dv:
        checks[-1]["dhan"] = _dv
    # B700: the crypto engine and the two Delta Demo services write their state every 5-30 s; older than 5 minutes = that service stands still.
    # Only told (page, report, Doctor): nothing restarts by itself for these
    for _nm, _dir, _hi in SERVICE_STATES:
        _ss = _json(base / _dir / "state.json")
        if isinstance(_ss, dict):   # a service that was never installed is no fault
            _sa = int(now - _ss["at"]) if isinstance(_ss.get("at"), (int, float)) else None
            lines.append("%s: %s सेकंड पुराना" % (_hi, _sa if _sa is not None else "?"))
            check(_nm, _sa is not None and _sa <= SERVICE_STALE_S, "age=%s" % _sa)

    b = _json(base / "boxes-latest.json") or {}
    miss = (b.get("missing") or {}) if isinstance(b, dict) else {}
    ba = int(now - b["at"]) if isinstance(b.get("at"), (int, float)) else None
    tones = {}
    for r in (b.get("rows") or {}).values():
        tones[r.get("news_tone", "?")] = tones.get(r.get("news_tone", "?"), 0) + 1
    lines.append("बॉक्स टेबल: %s नाम • %s सेकंड पुराना • खाली: %s • न्यूज़ रंग %s" % (
        b.get("count", "?"), ba if ba is not None else "?", {k: len(v) for k, v in miss.items()}, tones))
    check("boxes_fresh", ba is not None and (ba <= 180 if market_open else ba <= 21600), "age=%s" % ba)
    try:   # B546 (owner 12 Dec): which of the 54 names the bot can vote on, and which box is missing for the rest
        try:
            from . import auto_bot as _abv
        except ImportError:
            import auto_bot as _abv
        _rows = b.get("rows") or {}
        _no = {}
        for _n, _r in _rows.items():
            if isinstance(_r, dict) and not _abv.box_confidence(_r)[2] >= _abv.MIN_BOXES:
                _no[_n] = "".join(k for k in _abv.BOXES if not (isinstance(_r.get(k), dict) and type(_r[k].get("b")) in (int, float))) or "?"
        _counted = [k for k in _abv.BOXES if k != "M"]   # the M cell has only 30/60-minute parts, so box_confidence never counts it
        lines.append("बोट-वोट वाले नाम: %d/%d • असल में गिने बॉक्स: %s%s" % (len(_rows) - len(_no), len(_rows), ",".join(_counted),
                     (" • वोट नहीं: " + ", ".join("%s(%s खाली)" % (k, v.replace("M", "") or "?") for k, v in sorted(_no.items())[:12])) if _no else ""))
    except Exception:
        pass
    _why = {}
    for r in (b.get("rows") or {}).values():   # B317: most common reasons for an empty T/C box
        for k_, v_ in ((r.get("why") or {}) if isinstance(r, dict) else {}).items():
            _why[k_ + ": " + str(v_)] = _why.get(k_ + ": " + str(v_), 0) + 1
    if _why:
        lines.append("खाली बॉक्स के कारण: %s" % dict(sorted(_why.items(), key=lambda kv: -kv[1])[:6]))
    _m437 = (time.gmtime(now + 19800).tm_hour * 60 + time.gmtime(now + 19800).tm_min)
    _sw = [x for x in (b.get("sweep_s") or []) if isinstance(x, (int, float))]
    if _sw:
        lines.append("कैंडल-सर्वे: आख़िरी %.0f s • पिछले %d में सबसे लंबा %.0f s • 60 s से ऊपर %d" % (_sw[-1], len(_sw), max(_sw), sum(1 for x in _sw if x > 60)))
    check("boxes_complete", b.get("count") == 40 and all(len(miss.get(k, [])) <= 12 for k in ("TCM" if (market_open and _m437 < 14 * 60 + 30) else "TC")),  # B437: M (30/60 min) is empty by design after 14:30
          "T/C/M missing=%s" % {k: len(miss.get(k, [])) for k in "TCM"})
    if b.get("oi_stats"):
        lines.append("ऑप्शन चेन कॉल: %s" % b["oi_stats"])
        st_ = b["oi_stats"] if isinstance(b["oi_stats"], dict) else {}
        if market_open and isinstance(st_.get("ok"), int) and isinstance(st_.get("fail"), int):   # B309: Dhan 502/429 on every chain call since the runner started
            check("chain_calls", not (st_["ok"] == 0 and st_["fail"] >= 10), "ok=%s fail=%s" % (st_["ok"], st_["fail"]))

    try:   # B422: the newer features in one place - live futures (price+OI inside the quote call) and the fresh-first names (tier A)
        _pr = _json(base / "flow-priority.json") or {}
        _po, _pp = list(_pr.get("open") or []), list(_pr.get("pool") or [])
        _lv = (_json(base / "fut-live.json") or {}).get("names") or {}
        _fresh = sorted(n for n, v in _lv.items() if isinstance(v, dict) and isinstance(v.get("t"), (int, float)) and -120 <= now - v["t"] <= 60)   # B592: a tick newer than the report's start time gave a negative age and a false failure
        _oldest = max([max(0, int(now - v["t"])) for n, v in _lv.items() if n in _po and isinstance(v, dict) and isinstance(v.get("t"), (int, float))] or [-1])
        lines.append("नई सुविधाएँ: लाइव फ्यूचर्स %d नाम ताज़ा (≤60 s) • खुले सौदों में सबसे पुराना %s • दर्जा A (ताज़ा-पहले) %d नाम: खुले %d + शॉर्टलिस्ट %d" % (
            len(_fresh), ("%d s" % _oldest) if _oldest >= 0 else "-", len(set(_po) | set(_pp)), len(_po), len(_pp)))
        if market_open and _po:
            check("live_futures", all(n in _fresh for n in _po), "fresh=%d open=%s oldest=%ss" % (len(_fresh), ",".join(_po)[:60], _oldest))
    except Exception as exc:
        lines.append("नई सुविधाओं की स्थिति पढ़ नहीं सके (%s)" % type(exc).__name__)

    s = _json(base / "scanner-latest.json") or {}
    sa = int(now - s["at"]) if isinstance(s.get("at"), (int, float)) else None
    lines.append("Scanner: %s नाम • फ़िल्टर %s • Super Five %s • %s सेकंड पुराना" % (
        s.get("count", "?"), len(s.get("filters") or []), [x["symbol"] + ":" + str(x["horizon"]) for x in (s.get("super5") or [])], sa if sa is not None else "?"))
    check("scanner_ok", s.get("count", 0) >= 30 and len(s.get("filters") or []) >= 15, "count=%s" % s.get("count"))
    check("scanner_fresh", sa is not None and (sa <= 300 if market_open else sa <= 21600), "age=%s" % sa)

    _ab_shared = None   # B481: the big auto-bot state is read ONCE per report and shared (a second copy pushed the gateway over its RSS guard)
    try:   # B318: paper auto-bot: today's trades, why each name is waiting, its log
        ab = _json(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json") or {}
        cfg, ast = ab.get("cfg") or {}, ab.get("state") or {}
        _ab_shared = ab
        if not cfg:
            lines.append("ऑटो-बोट: नियम सेट नहीं (ऐप → Options → ऑटो-बोट)")
        else:
            try:
                from . import auto_bot as _abp
            except ImportError:
                import auto_bot as _abp
            lines.append("ऑटो-बोट: %s • नियम %s%s • आज %s/%s सौदे (एक साथ ≤%s)" % (
                "चालू" if cfg.get("enabled") else "बंद", ", ".join("%s %s%%/%s%% %s–%s %sलॉट" % (x["name"], int(x["min_box"]), int(x["min_filter"]), x["start"], x["end"], x["lots"]) for x in cfg.get("rules", [])) or "—",
                (" • नए सौदे %s से" % _abp.ENTRY_FROM) if getattr(_abp, "ENTRY_FROM", "") else "",
                len(ast.get("taken") or []), cfg.get("max_day"), (((cfg.get("max_open") if cfg.get("max_open", 0) > 2 else _abp.POOL_MAX_OPEN)) if (cfg.get("pool") or {}).get("enabled", True) else cfg.get("max_open"))))
            _rg = ast.get("regime") or {}
            if _rg:   # B394: today's NIFTY move level
                lines.append("आज की चाल (NIFTY): %s • सबसे बड़ा स्विंग %s%% • दिन की चाल %s%% • बड़े स्विंग %s • स्विंग %s" % (
                    {0: "सामान्य", 1: "सावधान (एवरेज बंद, आधे लॉट)", 2: "सुरक्षित क्षेत्र (नया सौदा नहीं)"}.get(int(_rg.get("level") or 0), "?") + (" • शांत" if _rg.get("calm") else ""),
                    _rg.get("max_swing", "—"), _rg.get("range_pct", "—"), _rg.get("n_big", "—"), "/".join(str(x) for x in (_rg.get("swings") or [])) or "—"))
            for nm, v in (ast.get("status") or {}).items():
                lines.append("  %s: बॉक्स %s%% • फ़िल्टर %s%% • वर्ग %s/4 • %s" % (nm, v.get("box", "—"), v.get("filter", "—"), v.get("cats", "—"), v.get("why", "")))
            lines.extend("  " + l for l in (ast.get("log") or [])[-8:])
            try:   # B322: 11-name pool (3 fixed + 8 picked), ranks, selection review
                _pl = _abp.pool_summary(cfg, ast)
                lines.extend(_pl)
                if market_open:   # B442: the doctor flags a stalled batch cycle
                    check("pool_cycle", not any("टोली-चक्र रुका" in x for x in _pl), "batch cycle stalled" if any("टोली-चक्र रुका" in x for x in _pl) else "ok")
            except Exception as exc:
                lines.append("पूल की स्थिति पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B320: decision tape summary (reasons for waiting + how the market moved after)
                tape = []
                try:
                    from . import auto_bot as _ab
                except ImportError:
                    import auto_bot as _ab
                day0 = datetime.fromtimestamp(now, _ab.IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
                tape = _rows_since(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json.tape.json", day0)   # B736: every line below reads today's rows only
                lines.extend(_ab.tape_summary(tape, day0))
            except Exception as exc:
                tape = []
                lines.append("ऑटो-बोट टेप पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B381: dated archive files (B379) - proof the whole day is kept for the after-market analysis
                _rt = Path(base).parent / "botking-clone-v2-runtime"
                _arch = sorted(_rt.glob("paper_state.json.auto.json.*-2*.json"))[-6:]
                lines.append("अभिलेख-फ़ाइलें (दिन भर का डेटा): " + (" • ".join("%s %d KB" % (f.name.replace("paper_state.json.auto.json.", ""), f.stat().st_size // 1024) for f in _arch) or "अभी कोई नहीं"))
            except Exception as exc:
                lines.append("अभिलेख-फ़ाइलें पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B551 (owner 12 Dec): the deep record (entry / exit / every minute / every shadow) - proof it is being written
                try:
                    from . import deep_record as _dr
                except ImportError:
                    import deep_record as _dr
                lines.append(_dr.DeepRecord(str(Path(base).parent / "botking-clone-v2-runtime")).status_line(now))
            except Exception as exc:
                lines.append("गहरा रिकॉर्ड पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B552 (owner 13 Dec): free ARM machine - latest result of the retry script only
                try:
                    from . import arm_watch as _aw
                except ImportError:
                    import arm_watch as _aw
                lines.append(_aw.cached(now)["line"])
            except Exception as exc:
                lines.append("ARM जाँच पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B320: shadow scout over all optionable names
                scout = _json(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json.scout.json") or []
                lines.extend(_ab.scout_summary(scout, day0))
            except Exception as exc:
                lines.append("ऑटो-बोट स्काउट पढ़ नहीं सके (%s)" % type(exc).__name__)
            jr = ast.get("journal") or []
            try:   # B477: stopped out, then did it come back our way?
                lines.extend(_ab.postexit_summary(jr, day0))
            except Exception as exc:
                lines.append("हार के बाद वापसी पढ़ नहीं सके (%s)" % type(exc).__name__)
            try:   # B518: every exit's premium path for 60 minutes, and what the skipped names did next
                lines.extend(_ab.postexit_premium_lines(jr, day0))
                lines.extend(_ab.missed_lines(tape, day0))
                lines.extend(_ab.twin_lines(ast.get("twins") or [], jr, day0))
                lines.extend(_ab.twin_market_lines(ast.get("twins") or [], day0))
                lines.extend(_ab.grid_lines(ast.get("twins") or [], day0))
                lines.extend(_ab.activity_lines(ast.get("night"), tape, day0, ast.get("mhist")))
                _bk2 = _ab.compact_lines(jr, ast.get("twins") or [], tape, day0, ast)   # B575: BK2 compact block (inserted near the top below)
                _bk2 = _bk2[:1] + [_ab.rules_line()] + _bk2[1:] + _ab.compact_extra(jr, tape, day0, ast.get("fstat"), vix=_json(base / "vix-latest.json") or {})   # B576; B595 BN/SX/VIX
                try:   # B617: weighted-vote lines WV / FS / TR
                    _bk2.extend(_ab.wv_report_lines(jr, tape, day0, str(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json.tape.json")))
                except Exception as exc:
                    _bk2.append("WV|पढ़ नहीं सके (%s)" % type(exc).__name__)
                try:   # B595: what the 429s cost (429 minutes x the bot's waits / trades / errors)
                    _dc = _json(base / "dhan-count.json") or {}
                    _bk2.append(_ab.q429_line(tape, day0, _dc.get("em"), sum(v for v in (_dc.get("e") or {}).values() if type(v) is int)))
                except Exception as exc:
                    _bk2.append("Q4|पढ़ नहीं सके (%s)" % type(exc).__name__)
                _ks = _ab.kind_stats(ast.get("twins") or [], jr, day0)
                _tb = _ab.tb_stats(jr, day0)
                try:   # B598: each box's hit counts today, kept per day for the 5-day HX table
                    _bxh = _ab.box_hits_day(tape, day0)
                except Exception:
                    _bxh = {}
                _day0 = day0
            except Exception as exc:
                lines.append("निकास/छोड़े-गए रिपोर्ट पढ़ नहीं सके (%s)" % type(exc).__name__)
            if jr:   # B320: per-trade review for the after-market analysis
                lines.append("ऑटो-बोट सौदा-जाँच (हर सौदे की चाल, घटनाएँ, निकास और क्यों):")
                for j in jr[-6:]:
                    lines.extend("  " + l for l in (j.get("lines") or []))
    except Exception as exc:
        lines.append("ऑटो-बोट स्थिति पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B318: server doctor log (visible auto-repair history)
        try:
            from . import server_doctor as _sd
        except ImportError:
            import server_doctor as _sd
        doc = _sd.Doctor(str(base), now_fn=lambda: now)
        lines.extend(doc.lines(now))
        if doc.state["last_check"]:   # only once the doctor has run on this server (a fresh install has no log yet)
            check("doctor_alive", (not market_open) or now - doc.state["last_check"] <= 180, "last=%s" % doc.state["last_check"])
    except Exception as exc:
        lines.append("सर्वर-डॉक्टर लॉग पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B318: shadow filter lab + India VIX (informational)
        try:
            from . import filter_lab as _fl
        except ImportError:
            import filter_lab as _fl
        lab = _fl.Lab()
        lab.rows = (_json(base / "filter-lab.json") or {}).get("rows") or []
        lines.extend(lab.summary())
        vid = _json(base / "vix-id.json") or {}
        lines.append("VIX आईडी (scrip master): %s" % (vid.get("id") if vid.get("id") else vid.get("note", "अभी तय नहीं (रनर master पढ़ेगा)")))
        vx = _json(base / "vix-latest.json") or {}
        lines.append("India VIX: %s" % (("%s (बदलाव %s%%) • %s सेकंड पुराना" % (vx.get("ltp"), "-" if vx.get("chg") is None else vx.get("chg"), int(now - vx["at"]))) if vx.get("at") else "डेटा नहीं (Dhan आईडी/सत्र जाँचें)"))
    except Exception as exc:
        lines.append("फ़िल्टर-लैब: पढ़ नहीं सके (%s)" % type(exc).__name__)

    ch = _json(base / "chains-latest.json") or {}
    lines.append("ऑप्शन चेन भंडार: %s नाम" % len(ch.get("rows") or {}))
    check("chains", len(ch.get("rows") or {}) >= 33,   # B604: 39 names now (was 45 of 54); below this the phone Doctor would restart the runner
          "n=%s" % len(ch.get("rows") or {}))
    cd = _json(base / "candles-latest.json.gz", gz=True) or {}
    bars = cd.get("bars") or {}
    lines.append("1-मिनट कैंडल: %s नाम • कुल %s बार • फ़ाइल %s सेकंड पुरानी" % (len(bars), sum(len(v) for v in bars.values()), _age(base / "candles-latest.json.gz", now)))
    check("candles", len(bars) >= 36, "names=%s" % len(bars))
    try:   # B478: stopped out earlier - did the market turn back our way? answered from the stored candles of the past days
        try:
            from . import auto_bot as _ab2
        except ImportError:
            import auto_bot as _ab2
        _st = _ab_shared if _ab_shared is not None else (_json(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json") or {})
        lines.extend(_ab2.postexit_backfill(((_st.get("state") or {}).get("journal")) or [], bars))
    except Exception as exc:
        lines.append("बीते हारे निकास (कैंडल से) पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B484: time-of-day / hold-time / premium / 3-minute / verdict statistics from the same journal (read-only)
        try:
            from . import journal_stats as _js
        except ImportError:
            import journal_stats as _js
        lines.extend(_js.lines(((_st.get("state") or {}).get("journal")) or []))
    except Exception as exc:
        lines.append("सौदा-आँकड़े नहीं बन सके (%s)" % type(exc).__name__)
    dl = _json(base / "daily-latest.json") or {}
    lines.append("दैनिक कैंडल: %s नाम" % len(dl.get("bars") or {}))
    try:   # B562 (owner 14 Dec): which names the advisor would call "इतिहास कम" (no plan) - candles < 30 / no 5-min ATR / daily history < 5 days. Records only.
        try:
            from . import trade_advisor as _ta
        except ImportError:
            import trade_advisor as _ta
        _dbars = dl.get("bars") or {}
        _thin = {}
        for _n in sorted(set(bars) | set(_dbars)):
            try:
                _c = _ta.build_context(bars.get(_n), _dbars.get(_n), None, None, None, time.time())
            except Exception:
                _c = None
            if _c is None:
                if bars.get(_n) is None:
                    _thin[_n] = "कैंडल नहीं"
                elif not _dbars.get(_n):
                    _thin[_n] = "कैंडल<30+दैनिक नहीं"
                else:
                    _thin[_n] = "कैंडल<30"
            elif not _c.get("atr5"):
                _thin[_n] = "ATR नहीं"
            elif not _c.get("profile"):
                _thin[_n] = "दैनिक<5 दिन (%d)" % len([b for b in (_dbars.get(_n) or [])])
        lines.append("इतिहास कम (प्लान नहीं बनेगा): %d नाम%s" % (len(_thin), (" • " + " | ".join("%s: %s" % kv for kv in list(_thin.items())[:30])) if _thin else " • सब नामों का इतिहास पूरा"))
    except Exception as exc:
        lines.append("इतिहास-जाँच नहीं बनी (%s)" % type(exc).__name__)
    try:   # B485: the pool engine's night ranking (kept in the auto-bot state; no separate file or module)
        try:
            from . import auto_bot as _ab3
        except ImportError:
            import auto_bot as _ab3
        lines.extend(_ab3.night_lines(((_st.get("state") or {}).get("night")) if isinstance(_st, dict) else None))
        _stt = (_st.get("state") or {}) if isinstance(_st, dict) else {}
        if _stt.get("mhist"):
            lines.extend(_ab3.move_lines(_stt["mhist"], list(((_stt.get("night") or {}).get("A")) or [])))
    except Exception as exc:
        lines.append("रात का शोध नहीं बन सका (%s)" % type(exc).__name__)
    check("daily", len(dl.get("bars") or {}) >= 30, "names=%s" % len(dl.get("bars") or {}))

    ex = _json(base / "dhan-expiry-view.json") or {}
    exp = ex.get("expires_at") or ex.get("expiry")
    left = None
    try:
        left = (datetime.fromisoformat(exp).timestamp() - now) / 3600.0
    except (TypeError, ValueError):
        pass
    # B531: the token keeper asks Dhan's own profile every 10 min - when its answer is fresh it decides, not the saved stamp
    kh = _json(base / "dhan-token-health.json") or {}
    kfresh = isinstance(kh.get("checked_at"), (int, float)) and 0 <= now - kh["checked_at"] < 45 * 60
    if kfresh and kh.get("action") != "unreachable":
        kleft = kh.get("hours_left")
        g = kh.get("last_generate_result") or {}
        lines.append("Dhan टोकन (Dhan से जाँचा %s): %s • बचे %s घंटे • आख़िरी नया टोकन: %s" % (
            _hm(kh["checked_at"]), "चालू" if kh.get("profile_ok") else "Dhan ने नहीं माना",
            "%.1f" % kleft if isinstance(kleft, (int, float)) else "?",
            ("%s %s" % (_hm(g.get("at")), "बना" if g.get("ok") else "फेल")) if g else "अभी तक नहीं"))
        if kh.get("hold"):
            lines.append("Dhan टोकन: PIN/TOTP Dhan ने नहीं माना • सर्वर पर इंस्टॉलर दोबारा चलाएँ")
        check("token", bool(kh.get("profile_ok")) and isinstance(kleft, (int, float)) and kleft > 0.5,
              "dhan_profile_ok=%s hours_left=%s keeper=%s" % (kh.get("profile_ok"), kleft, kh.get("action")))
    else:
        lines.append("Dhan टोकन: समाप्ति %s • बचे %s घंटे" % (exp or "?", "%.1f" % left if left is not None else "?"))
        check("token", left is not None and left > 2, "hours_left=%s" % left)

    try:   # B297 / B661: each year needs its own NSE list; without it the app fails closed (no LIVE analysis) - warn from December of the year before
        import v3_equity_session_calendar as _cal
        t_ = datetime.fromtimestamp(now, IST)
        _yr = t_.year if not hasattr(_cal, "EQUITY_HOLIDAYS_%d" % t_.year) else t_.year + 1
        if (_yr == t_.year or t_.month == 12) and not hasattr(_cal, "EQUITY_HOLIDAYS_%d" % _yr):
            lines.append("छुट्टी सूची: %d की NSE सूची अभी नहीं जुड़ी • 1 जनवरी %d से लाइव विश्लेषण बंद रहेगा" % (_yr, _yr))
            check("holiday_calendar", False, "%d list missing" % _yr)
    except Exception:
        pass
    if paper_heartbeat:
        lines.append("पेपर इंजन: खुले %s • बंद %s • आख़िरी जाँच %s सेकंड पहले • त्रुटि %s" % (
            paper_heartbeat.get("open_count"), paper_heartbeat.get("closed_count"), paper_heartbeat.get("last_eval_age_seconds"), paper_heartbeat.get("last_error")))
        check("paper_error", not paper_heartbeat.get("last_error"), str(paper_heartbeat.get("last_error")))
    if memory is not None:   # B286 memory bank: counts only, no trade detail
        wa = memory.get("last_write_at")
        lines.append("मेमोरी बैंक: %s सौदे (संदर्भ सहित बंद %s) • सलाह पंक्तियाँ %s • प्लान %s • %s KB • आख़िरी लिखाई %s सेकंड पहले • त्रुटि %s" % (
            memory.get("trades"), memory.get("closed_with_context"), memory.get("advice_rows"), memory.get("plans"),
            round((memory.get("bytes") or 0) / 1024), int(now - wa) if isinstance(wa, (int, float)) else "-", memory.get("last_error")))
        check("brain_memory", not memory.get("last_error"), str(memory.get("last_error")))
    try:
        tail = Path(base / "advice-journal.jsonl").read_text().splitlines()[-5:]
        if tail:
            lines.append("सलाह में हाल के बदलाव: " + " | ".join("%s %s" % (json.loads(x).get("symbol"), json.loads(x).get("action")) for x in tail))
    except (OSError, ValueError):
        pass

    if kind in ("orders", "market") and orders is not None:
        lines.append("आज की ऑर्डर बुक: कुल %s • खुले %s" % (orders.get("count"), orders.get("open")))
        for o in (orders.get("orders") or [])[:15]:
            try:   # B387: say WHO opened it and WHEN (an overnight OPEN row was ambiguous: manual order, carried trade or bot leftover)
                from datetime import datetime as _dt, timezone as _tz, timedelta as _td
                oa = o.get("opened_at")
                when = _dt.fromtimestamp(oa, _tz(_td(hours=5, minutes=30))).strftime("%d-%m %H:%M") if isinstance(oa, (int, float)) and oa > 0 else "-"
            except (OverflowError, OSError, ValueError):
                when = "-"
            if o.get("exit") is not None and o.get("pnl") is not None:   # B491: a closed order shows entry -> exit and gross / costs / net (the journal and the day report use NET: this explains the old "mismatch")
                _c = o.get("costs")
                _n = o.get("net_pnl")
                lines.append("  %s %s %s • %s • एंट्री %s → निकास %s • कुल %s • ख़र्च %s • ख़र्च के बाद %s • %s खुला %s" % (
                    o.get("symbol"), o.get("side"), o.get("qty"), o.get("reason") or o.get("status"), o.get("entry"), o.get("exit"),
                    o.get("pnl"), _c if _c is not None else "-", _n if _n is not None else "-", o.get("mode") or "PAPER", when) + (
                    (" • रुकने का भाव %s, भरा %s सेकंड बाद" % (o.get("limit"), o.get("fill_wait_s"))) if o.get("fill_wait_s") is not None else ""))
                continue
            lines.append("  %s %s %s • %s • %s • %s खुला %s • स्रोत %s • भाव %s" % (
                o.get("symbol"), o.get("side"), o.get("qty"), o.get("reason") or o.get("status"),
                o.get("pnl") if o.get("pnl") is not None else o.get("floating_pnl"), o.get("mode") or "PAPER", when,
                o.get("entry_source") or "-", o.get("ltp") if o.get("ltp") is not None else "नहीं मिला") + (
                (" • रुकने का भाव %s, भरा %s सेकंड बाद" % (o.get("limit"), o.get("fill_wait_s"))) if o.get("fill_wait_s") is not None else ""))   # B420
    if kind in ("orders", "market", "health") and guard:   # B408: the money guard, point by point (bot trades, hand-placed trades, recorder health)
        lines.append("पैसे की निगरानी (हर खुले सौदे पर):")
        lines.extend(guard)
    if kind in ("orders", "market") and report:
        for d in (report.get("days") or [])[:5]:
            lines.append("  रिपोर्ट %s: %s ट्रेड, जीते %s, हारे %s, लाभ-हानि %s (अनुमानित ख़र्च %s, ख़र्च के बाद %s)" % (
                d["day"], d["trades"], d["wins"], d["losses"], d["pnl"], d.get("costs", "-"), d.get("net", "-")))

    if kind in ("health", "market"):   # B297: history bank size
        try:
            import history_bank as _hb
            lines.extend(_hb.summary_lines(_hb.HistoryBank(str(base))))
        except Exception:
            pass
    # B595 (owner 16 Dec): Telegram was removed on 09 Dec - no Telegram line in any report any more
    if kind in ("health", "market"):   # B305: move study (pullback / swing by time of day)
        try:
            import move_study as _ms
            _doc = _ms.load(str(base / "move-study.json")) or {}   # B422: 28 names x 2 long lines were report clutter; the study itself still feeds the bot, the report shows one line
            _n = len([1 for r in (_doc.get("symbols") or {}).values() if r.get("slots")])
            lines.append("चाल-अध्ययन (बोट के स्टॉप/टारगेट के काम का): %d नाम तैयार" % _n if _n else "चाल-अध्ययन: अभी नहीं चला (रात में चलेगा)")
        except Exception:
            pass
    if kind in ("health", "market"):   # B401: where did the money go (shadow record)
        try:
            import market_flow as _mf
            lines.extend(_mf.report_lines(str(base / "market-flow.jsonl")))
        except Exception:
            pass
    if kind in ("health", "market"):   # B301: who is calling the gateway (and how many 429s) in the last 10 minutes
        try:
            import call_stats as _cs
            lines.extend(_cs.summary_lines(now))
        except Exception:
            pass
    if kind in ("health", "market"):   # B300: phone app status slips + today's 18-filter lock (display only)
        try:
            import app_status as _as
            lines.extend(_as.summary_lines(str(base / "app-status.json"), now))
        except Exception:
            pass
        try:
            if os.environ.get("BOTKING_920_LOCKS", "0") != "1":   # B543: retired 9:20 locks are not reported
                raise ImportError
            import filter18 as _f18
            _d = _f18.Filter18Lock(str(base / "filter18-lock.json")).snapshot()["cur"]
            _lk = (_d or {}).get("lock") or {}
            lines.append("12 फ़िल्टर 9:20: " + (" • ".join("%s %s %s/%s" % (n, {"BULL": "तेज़ी", "BEAR": "मंदी"}.get(r.get("lean"), "साफ़ नहीं"),
                                                                       max(r.get("bull", 0), r.get("bear", 0)), r.get("total") or len(r.get("ind") or {}) or 12) for n, r in _lk.items()) if _lk else "आज का लॉक अभी नहीं"))
        except Exception:
            pass
    if kind in ("health", "market") and os.environ.get("BOTKING_920_LOCKS", "0") == "1":   # B294: today's OI lock (display only); B543 retired by default
        try:
            import oi_lock as _ol
            _v = _ol.OiLock(str(base / "oi-lock.json"))
            lines.extend(_ol.summary_lines(_v.snapshot(), _v.history()))
        except Exception:
            pass
    if kind in ("health", "market") and os.environ.get("BOTKING_920_LOCKS", "0") == "1":   # B308: whole-day OI timeline + 25-day study of the 9:20 lean; B543 retired by default
        try:
            import oi_timeline as _ot
            lines.extend(_ot.report_lines(base))
        except Exception:
            pass
    try:   # B576: system lines (RAM history, restarts, bank, disk) + the 5-day table
        if kind == "health" and _bk2 and _day0:
            _sl, _sx = _sys_hist(base, now, _day0)
            _bank = next((f.stat().st_size // 1024 for f in Path(base).glob("brain-memory.sqlite3") if f.is_file()), None)
            if _bank is None:
                _bank = next((f.stat().st_size // 1024 for f in (Path(base).parent / "botking-clone-v2-runtime").glob("brain-memory.sqlite3") if f.is_file()), None)
            _baks = [f.stat().st_size for _d in (Path(base), Path(base).parent / "botking-clone-v2-runtime") for f in _d.glob("brain-memory.sqlite3.bak-*") if f.is_file()]
            try:
                _du = os.statvfs(str(base))
                _free = _du.f_bavail * _du.f_frsize / 1e9
            except OSError:
                _free = None
            _sl.append("D|bank %sKB|bak n%d %dMB|diskFree %s GB" % (_bank if _bank is not None else "-", len(_baks), sum(_baks) // (1 << 20), ("%.1f" % _free) if _free is not None else "-"))
            _bk2 = _bk2 + _sl
            _bk2 += _days_update(base, datetime.fromtimestamp(_day0, timezone(timedelta(hours=5, minutes=30))).date().isoformat(), _ks, {**_sx, "bank": _bank, "TB": _tb, "X": _bxh})
    except Exception:
        pass
    try:   # B575: BK2 compact block right under the first lines
        if kind == "health" and _bk2:
            _key = [l for l in _bk2 if l.startswith("कुंजी:")]
            _bk2 = [l for l in _bk2 if not l.startswith("कुंजी:")] + [(_key[0] if _key else "कुंजी:") + " • Z नियम (cut कटौती be BE pf फ़ॉलबैक ent शुरू half आधे-लॉट bench बाहर) • M NIFTY o/h/l/c, T रुझान R दायरा • P बोट नेट/ख़र्च • N नाम|कुल|टॉप-3 कोड|T लिया • G गेट-गिनती • S RAM(minAv न्यूनतम खाली, swapMax, gw/rn प्रोसेस, restart) • D बैंक/बैकअप/डिस्क • H 5 दिन AS/CI/CS/TR/WV/PB/AP/VS/LF/LI/SB n/जीते/कुल (LF = कम सौदे: 9:45-11:00, नाम-दिशा में दिन का पहला, स्टॉप 5% टारगेट 10%; LI = वही उल्टी दिशा; SB = सबसे ऊँचे % वाले एक बॉक्स की दिशा; PG = प्रीमियम-सीमा से रुका सौदा बाज़ार भाव पर), TB = चल-निकली वाले बोट-सौदे • M BN/SX इंडेक्स, VIX भाव|बदलाव • R/N ऊपर के 8, बाकी एक लाइन • DA एंट्री पर 5 मिनट से पुराना डेटा: n पुराने/कुल|नाम@समय बॉक्स-उम्र(s) • Q4 429 वाले मिनट (बार)|उन मिनटों के फ़ैसले|ताज़ा-डेटा रुके उनमें/दिन भर|उनमें सही दिशा वाले/जाँचे|सौदे|बोट-त्रुटि"]
            _at = next((i for i, l in enumerate(lines) if l.startswith("डेटा की उम्र")), 3)
            lines[_at:_at] = _bk2
    except Exception:
        pass
    bad =[c for c in checks if not c["ok"]]
    lines.append("जाँच: %d में से %d ठीक%s" % (len(checks), len(checks) - len(bad), (" • ध्यान दें: " + ", ".join("%s(%s)" % (c["name"], c["detail"]) for c in bad)) if bad else " • सब ठीक"))
    if brief:
        try:
            from . import brief_report as _br
        except ImportError:
            import brief_report as _br
        return {"text": "\n".join(safe_line(l) for l in _br.text(now, market_open, code_text(base, now, market_open, _upd, _dg, _bk2, checks, report, orders, lines, keys=False), rules, checks,
                                                                 list((((_st.get("state") or {}).get("night") or {}).get("A")) or [])).split("\n")), "checks": checks, "kind": "brief", "at": int(now)}
    if code:
        return {"text": code_text(base, now, market_open, _upd, _dg, _bk2, checks, report, orders, lines), "checks": checks, "kind": "code", "at": int(now)}
    return {"text": "\n".join(lines), "checks": checks, "kind": kind, "at": int(now)}


_SECRET_WORD = re.compile(r"(?i)passw|secret|api[_-]?key|access[_-]?token|x-botking-key|client[_-]?id|\bpin\s*[:=]|ocid1\.")
_SECRET_RUN = re.compile(r"eyJ[A-Za-z0-9_\-.]{10,}|\b[A-Fa-f0-9]{32,}\b|[A-Za-z0-9+/_\-]{40,}")
CODE_KEY = ("कुंजी2: BK0 समय/बाज़ार • SV अपडेट (नतीजा|sha|लगा|जाँच) और सर्वर (gw गेटवे rn रनर tm अपडेट-टाइमर|up चालू-समय|load|av खाली RAM 5-मिनट नमूना@समय|avR रिपोर्ट बनते समय|swap|disk भरा) • "
            "DH आज की असली Dhan कॉल q भाव/c कैंडल/ch चेन (कॉल/429), 429क्यों = Dhan का कोड, चेन के पिछले भेजने से अंतर (gap s), उस पल 1 s में कैंडल कॉल (c1s)|ws टिक से जवाब|पीक सबसे भारी मिनट|429 पहला-आख़िरी|qकौन भाव-कॉल किसने: mq रनर-बैच pp खुले-सौदे pf फ़्यूचर ho हाथ-ऑर्डर fu फ़्यूचर-भाव|cm चेन मेमोरी से|@लिखा • "
            "DL दैनिक घाटा-सीमा|आज नेट|बचा (रुका = सीमा छू गई, नए सौदे बंद) • G में refused = इंजन ने सौदा मना किया, error = बोट-चक्र त्रुटि • RF ताज़ा-डेटा इंतज़ार के बाद अगला रोक (नाम:बार) • TG रुझान-रोक: new = नाम की अपनी 30 मि चाल से रुके, old = पुराना NIFTY नियम रोकता पर अब गए (बार|सही%/जाँचे|T लिए) • G trend_nf = नाम के मिनट कम, NIFTY से रोका • "
            "UP आज के इंस्टॉल hh:mm sha कैसे (force = फ़ोन/डॉक्टर का अभी-अपडेट + कौन, live-ok = ज़रूरी, timer = सामान्य; ✗ फेल = इंस्टॉल नहीं लगा, सब फ़ाइलें वापस: gw/rn हालत, http जाँच-कोड, avMB खाली RAM) • RS रीस्टार्ट gw/rn@समय कारण (upd इंस्टॉल, doc डॉक्टर, rss गेटवे की RAM-सीमा, term/stop systemd रोका, err:X क्रैश, oom कर्नेल ने RAM के लिए मारा, ? पता नहीं) • "
            "S|ram docMin = डॉक्टर की 1-मिनट जाँच में दिन की सबसे कम खाली RAM, oom +N आज कर्नेल के RAM-किल, cgMax हर सेवा की असली RAM (बच्चों सहित) MB • CH सर्वर की इंडेक्स चेन उम्र NF/BN/SX|बाज़ार max = आज बाज़ार में सबसे पुरानी (s@समय, 5-मिनट नमूना) • HX हर बॉक्स 15 मि बाद सही%/नमूने 5 दिन (M सिर्फ़ नाप, वोट नहीं) • TK Dhan टोकन ok|बचे घंटे|जाँच|नया = आख़िरी नया टोकन कब, ok/फेल|रुका = कीपर रुका • "
            "ER|सर्वर cy/sr डेटा-चक्र त्रुटि|429 लेन-वार|doc डॉक्टर चेतावनी • ER|बोट इंजन-मना/त्रुटि के टॉप-3 कारण • RE 2+ सौदे वाले नाम n|sl15 स्टॉप के 15 मि में दोबारा|कुल • "
            "T में da = एंट्री पर हर बॉक्स के डेटा की उम्र (s, R पूरी पंक्ति) • bx = हर बॉक्स का झुकाव • sl = भराव बनाम प्लान प्रीमियम % • "
            "B603: WS|मुख्य/ऑप्शन ON/OFF subs re=दोबारा-जुड़े down=बंद-समय drop hटा=हटाए स्ट्राइक|बैंक hit miss(प्लान को भाव नहीं) rest(एक सामान्य कॉल) रोक(नई एंट्री रुकी, क्यों)|विंडो नाम+इंडेक्स±10|fbREST pp खुले-सौदे be बोट-एंट्री ho हाथ|फ़ोन-रोका = बाज़ार में फ़ोन की Dhan कॉल रोकी • "
            "TR T1 खुले सौदे टिक-उम्र|T2 11 नाम चेन-उम्र|T3 लाइव-O ठीक/कुल, बाकी चेन की बीच-उम्र/सबसे पुरानी • CS चेन रुकी (कब, कितनी देर) • EP हर एंट्री hhmm नाम भाव-उम्र (R = Dhan कॉल) टियर • KC टिक-कैंडल बनाम Dhan कैंडल (मिलीं/कुल, औसत अंतर) • PC लाइव PCR (सिर्फ़ पढ़ने को) • DH काम = कॉल किसने (runner phone srv hand bot) • L हार के कारण C1-C9 (C7 डेल्टा-उल्टा, C8 टारगेट/स्टॉप के 20 मि में उसी नाम-दिशा में दोबारा, C9 T बॉक्स उल्टा) • SH हर C नियम क्या रोकता और तब नेट, BE2.5 = +2.5% पर स्टॉप एंट्री पर तो कितना बचता (सिर्फ़ गिनती) • DF डेल्टा(D) मिला/कुल फ़ैसले|+ - = झुकाव • DU यू-टर्न चेतावनी (नया शिखर/तल पर डेल्टा उल्टा): चेतावनी/देखे|वहाँ निकास% असल%|बंद ≈₹वहाँ बनाम असल|बेहतर • X/HX में D = डेल्टा बॉक्स (शैडो) • cgNow अभी की RAM, ⚠gw>500 • "
            "NT रात की जाँच: sim सिम्युलेटर (बंद/समय|d दिन n सौदे w l नेट) • rp रीप्ले समय|d दिन|M30 सही%/नमूने|बॉक्स सही%|err • BG GitHub बैकअप आख़िरी समय|ok/fail|फ़ाइलें • AC आज की सर्वर-आदेश पर्चियाँ समय आदेश ok/fail • RP आज रिपोर्ट कितनी बार बनी (बाज़ार में)|किस तरह की|minAvR बनते समय सबसे कम खाली RAM • BK1 5 लाइनें (09:40/11/13/15/आख़िरी) • कुंजी|vXXXXXX वही = कोड नहीं बदले, पूरी कुंजी पिछली बार वाली • "
            "M9 सुबह 09:31 वाला रूप|हाल|सूची किस दिन की, डेटा किस दिन का, बनी, तैयार/साफ़/कुल|आज • M9T हर सौदा या रिकॉर्ड: नाम, x = वॉल्यूम गुना, चाल, घुसे -> निकले, भाव-फ़र्क़, नेट, दिन का निचला, हेज का नेट, 15:14 तक रुकते तो • M9S शुरू से कुल • M9R आज की किताब और असली ख़रीद-बिक्री फ़र्क़ का खर्च (पेपर नेट में शामिल नहीं, 09:31 वाले सौदों में शामिल) • L136 बोट के अपने सौदे असली लॉट (1-3-6) से, वही 1 लॉट पर, 3 और 6 लॉट वाले कितने, कितने जीते • T में L3k2 = 3 लॉट, कड़ी का दूसरा सौदा • M9D असल = पुराना बोट असली लॉट से, सीधा1लॉट = वही 1 लॉट पर (सब रिकॉर्ड इसी पर) • M9D पुराना बोट सीधा बनाम वही सौदे उल्टे (स्टॉप 5 टारगेट 5, सिर्फ़ रिकॉर्ड) और एक दिशा में 2 वाले नियम ने जो रोके • K RD = सिर्फ़ उसी नियम ने रोका, RX = आगे की जाँच भी रोकती, S15 = असली सौदा स्टॉप 15 टारगेट 5 पर दिन के अंत तक, X5 = असली सौदा स्टॉप 7, टारगेट नहीं, 5 मिनट पर ख़रीदार के भाव पर बंद (M9D में 5मिनट), S10 = असली सौदा स्टॉप 10 टारगेट 7 (10/5 उसी से, M9D में) • M5 = रोज़ के पक्के 5 (सबसे ज़्यादा वॉल्यूम, 3 गुना हो या नहीं, अलग किताब): आज, किसकी जगह अगला आया, M5T हर सौदा, M5S कुल और 3 गुना से ऊपर/नीचे अलग • "
            "K5 सुबह 09:31, दोनों शर्त (वॉल्यूम 3 गुना+, ऑप्शन ₹80+), 0 से 5 शेयर|आज|सौदे|3 गुना से ऊपर कितने|नहीं लिए और क्यों|सबसे ऊपर वाला • K5T हर सौदा • K5S शुरू से कुल, हेज जोड़ी, बराबर पैसा, उन्हीं दिनों पुराना तरीका • M5 पुराना तरीका रोज़ पक्के 5, सिर्फ़ रिकॉर्ड • "
            "OW एक तरफ़ा दिन (अलग पेपर, मुख्य हिसाब में नहीं)|चालू/बंद|दिन|कमी: time समय move चाल 0.6% edge दायरे का छोर m15 m60 पिछले मिनट data कैंडल • OWT सौदा या छूटा संकेत • OWS शुरू से कुल • "
            "HS दिन|n सौदे w जीते l हारे|कुल ख़र्च से पहले|ख़र्च|नेट • OR खुला सौदा|नाम|साइड|मात्रा|हाल|₹ (OR|0 = कोई खुला नहीं) • SD सर्वर-डॉक्टर • CK जाँच ठीक/कुल|गड़बड़")


def safe_line(line):
    """B582: nothing that looks like a key, token, PIN, password or cloud id leaves the server in the copied report."""
    line = str(line)
    if _SECRET_WORD.search(line):
        return "(एक लाइन छिपाई: चाबी/टोकन जैसी)"
    return _SECRET_RUN.sub("***", line)


def _sv_line(base):
    """B582: the Settings server slip, read directly (no GitHub round trip): services, uptime, load, free RAM, swap, disk."""
    parts = []
    try:
        import subprocess
        svc = []
        for short, unit in (("gw", "botking-clone-v2.service"), ("rn", "botking-clone-signal-runner.service"), ("tm", "botking-autoupdate.timer")):
            try:
                st = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=3).stdout.strip() or "?"
            except Exception:
                st = "?"
            svc.append("%s %s" % (short, st))
        parts.append(" ".join(svc))
    except Exception:
        parts.append("svc ?")
    try:
        up = float(open("/proc/uptime").read().split()[0])
        parts.append("up %dd%02dh" % (up // 86400, (up % 86400) // 3600))
    except Exception:
        parts.append("up ?")
    try:
        parts.append("load %s" % open("/proc/loadavg").read().split()[0])
    except Exception:
        pass
    try:   # B583: the report itself runs in a ~190 MB child, so "now" RAM is low while it builds; the runner's last 5-minute sample is the normal figure
        last = json.loads((Path(base) / "ram-hist.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        parts.append("av %dMB@%s" % (last.get("av", 0), _hm(last["t"])))
    except Exception:
        pass
    try:
        mi = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if l.split()[1:2] and l.split()[1].isdigit()}
        parts.append("avR %dMB" % (mi.get("MemAvailable", 0) // 1024))
        parts.append("swap %dMB" % ((mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)) // 1024))
    except Exception:
        parts.append("av ?")
    try:
        v = os.statvfs(str(base))
        parts.append("disk %d%%" % round(100.0 * (1 - v.f_bavail / float(v.f_blocks or 1))))
    except Exception:
        pass
    return "SV|" + "|".join(parts)


RAM_WARN_MB = 500


def _today0(now):
    return datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _jsonl_today(path, day0, keep=2000):
    rows = []
    try:
        for ln in Path(path).read_text(encoding="utf-8").splitlines()[-keep:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and type(r.get("t")) in (int, float) and r["t"] >= day0:
                rows.append(r)
    except OSError:
        pass
    return rows


def _ws2_line(base, now):
    """B603 item 18: both live-feed connections - connected, subscriptions, reconnects, down time, dropped (unsubscribed) strikes,
    the bank (plan price hits / misses), and the REST calls made because the bank had nothing (fallback)."""
    w = _json(Path(base) / "ws-status.json") or {}
    if not w.get("at"):
        return "WS|स्थिति अभी नहीं"
    o = w.get("opt") or {}
    b = w.get("bank") or {}
    d = _json(Path(base) / "dhan-count.json") or {}
    n = (d.get("n") or {}) if d.get("day") == datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d") else {}

    def one(x, tag):
        return "%s %s subs%s re%s down%s drop%s hटा%s" % (tag, "ON" if x.get("connected") else "OFF", x.get("subs", "-"), max(0, (x.get("connects") or 1) - 1),
                                                    ("%ds" % x["down_s"]) if x.get("down_s") else "0", x.get("drops_n", 0), (x.get("unsubs") or 0))
    return "WS|%s|%s|बैंक hit%s miss%s rest%s रोक%s%s|विंडो %s+%s|fbREST pp%s be%s ho%s|फ़ोन-रोका %s" % (
        one(w, "मुख्य"), one(o, "ऑप्शन") if o else "ऑप्शन -", b.get("hit", 0), b.get("miss_plan", 0), b.get("rest", 0), b.get("gate", 0),
        ("(%s)" % b["gate_why"]) if b.get("gate_why") else "", b.get("win", "-"), b.get("wide", "-"),
        n.get("qpp", 0), n.get("qbe", 0), n.get("qho", 0), n.get("blk", 0))


def _tr_line(base, now):
    """B603 item 15: freshness of each data tier - T1 open trades (tick age), T2 indices + open + shortlist (chain age, every ~40 s),
    T3 the rest (live O windows ok / all, chain age median and oldest)."""
    w = _json(Path(base) / "ws-status.json") or {}
    t1 = w.get("t1") or {}
    a1 = [v for v in t1.values() if type(v) in (int, float)]
    rows = (_json(Path(base) / "chains-latest.json") or {}).get("rows") or {}
    ages = {k: int(now - v["t"]) for k, v in rows.items() if isinstance(v, dict) and type(v.get("t")) in (int, float)}
    pr = _json(Path(base) / "flow-priority.json") or {}
    t2 = []
    for x in ["NIFTY", "BANKNIFTY", "SENSEX"] + list(pr.get("open") or []) + list(pr.get("pool") or pr.get("shortlist") or []):
        if isinstance(x, str) and x not in t2:
            t2.append(x)
    t2 = t2[:11]
    a2 = [ages[x] for x in t2 if x in ages]
    a3 = sorted(v for k, v in ages.items() if k not in t2)
    lo = w.get("lo") or {}
    return "TR|T1 n%d max %s|T2 n%d chain max %s avg %s|T3 liveO %s/%s chain med %s max %s" % (
        len(t1), ("%ds" % max(a1)) if a1 else "-", len(t2), ("%ds" % max(a2)) if a2 else "-", ("%ds" % (sum(a2) // len(a2))) if a2 else "-",
        lo.get("ok", "-"), lo.get("names", "-"), ("%dm" % (a3[len(a3) // 2] // 60)) if a3 else "-", ("%dm" % (a3[-1] // 60)) if a3 else "-")


def _cs_line(base, now):
    """B603 item 16: chain-loop stalls today (no chain saved for 90 s+ in market hours): when and how long."""
    rows = _jsonl_today(Path(base) / "chain-stalls.jsonl", _today0(now))
    ends = [r for r in rows if r.get("end")]
    opn = [r for r in rows if r.get("start") and not any(e.get("from") == r.get("from") for e in ends)]
    parts = ["%s %dm" % (datetime.fromtimestamp(r["from"], IST).strftime("%H:%M"), max(1, r.get("s", 0) // 60)) for r in ends[-6:]]
    parts += ["%s चालू" % datetime.fromtimestamp(r["from"], IST).strftime("%H:%M") for r in opn[-1:]]
    return "CS|n%d%s" % (len(ends) + len(opn[-1:]), ("|" + "|".join(parts)) if parts else "")


def _ep_line(base, now):
    """B603 item 14: every entry today - time, name, price age at entry (s) and tier (t2 = index / open / shortlist, t3 = the rest)."""
    rows = [r for r in _jsonl_today(Path(base) / "entry-px.jsonl", _today0(now)) if not r.get("wait")]
    if not rows:
        return "EP|0"
    old = sum(1 for r in rows if type(r.get("age")) in (int, float) and r["age"] > 10)
    return "EP|n%d >10s %d|" % (len(rows), old) + "|".join("%s %s %s%s %s" % (
        datetime.fromtimestamp(r["t"], IST).strftime("%H%M"), str(r.get("n"))[:10], ("%ss" % r["age"]) if r.get("age") is not None else "?",
        "" if r.get("src") == "bank" else "R", r.get("tier", "?")) for r in rows[-20:])


def _kc_line(base, now):
    """B603 item 12 (shadow): the B564 1-minute candles made from live ticks vs Dhan's REST candles of the same minutes -
    minutes compared, close within 0.05 %, mean gap. Only a check; the runner's use of the tick candles is unchanged."""
    tb = (_json(Path(base) / "tick-bars.json") or {}).get("names") or {}
    if not tb:
        return "KC|टिक-कैंडल फ़ाइल नहीं"
    try:
        import market_flow as _mf
    except ImportError:
        try:
            from . import market_flow as _mf
        except ImportError:
            return "KC|?"
    rest = (_json(Path(base) / "candles-latest.json.gz", gz=True) or {}).get("bars") or {}
    n = ok = 0
    g = 0.0
    for nm, rows in tb.items():
        a, b, c = _mf.tick_bar_compare(rows, rest.get(nm))
        n += a
        ok += b
        g += (c or 0.0) * a
    return "KC|शैडो|नाम %d|मिनट %d/%d%s" % (len(tb), ok, n, (" औसत %.3f%%" % (g / n)) if n else "")


def _pc_line(base):
    """B603 item 10: live PCR (put OI / call OI) over each index's +-10 strikes from the live feed - for reading, not a vote."""
    lo = (_json(Path(base) / "ws-status.json") or {}).get("lo") or {}
    p = lo.get("pcr") or {}
    if not p:
        return "PC|अभी नहीं"
    return "PC|" + "|".join("%s %.2f" % (k[:4], v) for k, v in sorted(p.items())) + ("|@%s" % _hm(lo["pcr_at"]) if lo.get("pcr_at") else "")


def _grp_stat(rows, i):
    """(usual, worst, at) of one column of grp-ages.json."""
    v = [(r[i], r[0]) for r in rows if isinstance(r, list) and len(r) > i and type(r[i]) in (int, float)]
    if not v:
        return "-"
    s = sorted(x for x, _h in v)
    w = max(v)
    return "%ss max %ss@%s" % (s[len(s) // 2], w[0], w[1])


def _gp_line(base, now):
    """B662: the real age of the data of both groups today - usual and worst, sampled once a minute. 4: the OLDEST of the four names;
    35: the middle share, and in how many shares O / F is there now."""
    g = _json(Path(base) / "grp-ages.json") or {}
    if g.get("day") != datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d") or not g.get("s"):
        return "GP|4 और 35 की उम्र आज अभी नहीं"
    r = g["s"]
    z = r[-1]
    return "GP|4 नाम: चेन %s|O %s|F %s|35 शेयर: O %s (%s नाम)|F %s (%s नाम)|@%s" % (
        _grp_stat(r, 1), _grp_stat(r, 2), _grp_stat(r, 3), _grp_stat(r, 4), z[5], _grp_stat(r, 6), z[7], z[0])


def _cv_line(base, now):
    """B662: the chain lane of the 4 names - pace, calls, 429s (time, name, gap to the call before), and the real gap between two answers per name."""
    day = datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d")
    p = _json(Path(base) / "chain-pace.json") or {}
    d = _json(Path(base) / "dhan-count.json") or {}
    hit = " ".join("%s %s %ss" % (x[0], x[1], x[3]) for x in (d.get("c4") or [])[-4:] if isinstance(x, list) and len(x) == 4) if d.get("day") == day else ""
    if p.get("day") != day:
        return "CV|चेन की रफ़्तार आज अभी नहीं" + ("|429 " + hit if hit else "")
    gaps = " ".join("%s %d/%d" % (k[:4], v[1] // max(1, v[0]), v[2]) for k, v in sorted((p.get("g") or {}).items()) if isinstance(v, list) and len(v) == 3)
    return "CV|हर नाम %ds%s|कॉल %s (%s-%s)|429 %s%s|असली दूरी औसत/max %s" % (
        p.get("step") or 0, " रुकी" if p.get("hold") else "", p.get("n", 0), p.get("first") or "-", p.get("last") or "-", p.get("e", 0),
        (": " + hit) if hit else "", gaps or "-")


def _w3_line(base, now):
    """B662: the 35 shares' own connection - state, contracts, reconnects, packets, live O, what is missing, free memory, switched off or not."""
    o = (_json(Path(base) / "ws-status.json") or {}).get("opt35")
    if not isinstance(o, dict):
        return "W3|35 का कनेक्शन नहीं है"
    why = o.get("why") or {}
    nm = {"poi": "कल का OI", "oi": "OI", "ltp": "भाव", "win": "विंडो", "old": "पुराना"}
    return "W3|35 का कनेक्शन %s|कॉन्ट्रैक्ट %s|O %s/%s|दोबारा जुड़ा %s|रुका %s|पैकेट %s|कमी %s|RAM %sMB|%s%s" % (
        "ON" if o.get("connected") else "OFF", o.get("subs", "-"), o.get("ok", "-"), o.get("names", "-"), max(0, (o.get("connects") or 1) - 1),
        ("%ds" % o["down_s"]) if o.get("down_s") else "0", o.get("packets", "-"),
        " ".join("%s:%s" % (nm.get(k, k), v) for k, v in sorted(why.items())) or "0", (o.get("mem") or "-"),
        ("बंद: %s" % ("हाथ से" if o["off"] == "hand" else o["off"])) if o.get("off") else "चालू",
        ("|गड़बड़ी %s" % o["err"]) if o.get("err") else "")


def _pv_line(base, now):
    """B662: yesterday's closing OI we saved - for how many names today, evening / morning, and our numbers against Dhan's previous_oi on the 4."""
    day = datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d")
    rows = ((_json(Path(base) / "prev-oi.json") or {}).get("names")) or {}
    fors = {}
    for e in rows.values():
        if isinstance(e, dict) and e.get("for"):
            fors.setdefault(e["for"], {}).setdefault(e.get("src") or "?", []).append(1)
    want = max(fors) if fors else None
    if not want:
        return "PV|कल का OI अभी सहेजा नहीं"
    use = day if day in fors else want
    c = _json(Path(base) / "prev-oi-check.json") or {}
    chk = []
    if c.get("day") == day:
        for k, v in sorted((c.get("v") or {}).items()):
            chk.append("%s %s" % (k[:4], ("%s/%s max %s%%" % (v[1], v[0], v[2])) if isinstance(v, list) and len(v) == 3 else "एक्सपायरी अलग" if v == "exp" else "नहीं"))
    return "PV|%s के लिए पिछला OI %s नाम (शाम %s, सुबह %s)|4 का Dhan से मेल %s" % (
        use[5:], sum(len(v) for v in fors[use].values()), len(fors[use].get("e", [])), len(fors[use].get("m", [])), " ".join(chk) or "अभी नहीं")


def _b603_lines(base, now):
    out = []
    for fn in (_ws2_line, _tr_line, _cs_line, _ep_line, _kc_line, _gp_line, _cv_line, _w3_line, _pv_line):
        try:
            out.append(fn(base, now))
        except Exception as exc:
            out.append("%s|पढ़ नहीं सके (%s)" % (fn.__name__[1:3].upper(), type(exc).__name__))
    try:
        out.append(_pc_line(base))
    except Exception:
        pass
    return out


def _m9_lines(base, now):
    """B667: the 09:31 version (M9, M9T, M9S) the two paper books with the measured buy / sell gap (M9R), the old bot beside "every trade reversed" (M9D)."""
    try:
        try:
            from . import morning_pick as mp
        except ImportError:
            import morning_pick as mp
        out = mp.report_lines(str(base), now) + mp.strict_lines(str(base)) + mp.five_lines(str(base))
        rt, day = Path(base).parent / "botking-clone-v2-runtime", mp.day_of(now)
        for name, f in (("पुराना", "paper_state.json"), ("09:31", "paper_state.json.m931.json"), ("रोज़-5", "paper_state.json.top5.json"), ("09:31-शर्त", "paper_state.json.strict.json")):
            rows = [p for p in ((_json(rt / f) or {}).get("positions") or []) if p.get("status") == "CLOSED" and p.get("closed_at") and mp.day_of(p["closed_at"]) == day]
            net = [p["net_pnl"] for p in rows if mp.num(p.get("net_pnl"))]
            gap = [p["spread_cost"] for p in rows if mp.num(p.get("spread_cost"))]
            out.append("M9R|%s-किताब आज n%d w%d नेट %+d|भाव-फ़र्क़ का खर्च औसत %s (%d नापे)" % (
                name, len(net), sum(1 for v in net if v > 0), round(sum(net)), ("₹%d" % round(sum(gap) / len(gap))) if gap else "-", len(gap)))
        _as = _json(rt / "paper_state.json.auto.json") or {}
        du = (_as.get("state") or {}).get("duel") or _as.get("duel")   # B724: it lives inside "state"; read from the top it was never found, so M9D never came
        if isinstance(du, dict):
            cell = []
            for name, k in ((("असल", "a"), ("सीधा1लॉट", "o")) if "a" in (du.get("tot") or {}) else (("सीधा", "o"),)) + (("उल्टा5/5", "r"), ("नियम-रोका", "b"), ("स्टॉप15/5", "w"), ("5मिनट", "x"), ("स्टॉप10/5", "p"), ("स्टॉप10/7", "q"), ("ताला3/0.5", "lk")):
                v, t = [x for x in (du.get(k) or {}).values() if mp.num(x)], (du.get("tot") or {}).get(k) or [0, 0, 0]
                cell.append("%s n%d w%d %+d कुल n%d w%d %+d" % (name, len(v), sum(1 for x in v if x > 0), round(sum(v)), t[0] + len(v), t[1] + sum(1 for x in v if x > 0), round(t[2] + sum(v))))
            out.append("M9D|%s|%s|%s से" % (str(du.get("d") or "-")[5:], "|".join(cell), str(du.get("since") or "-")[5:]))
            out.append(_lock_days(rt))   # B702
        return out
    except Exception as exc:
        return ["M9|पढ़ नहीं सके (%s)" % type(exc).__name__]


def _dhan_verdict(base, now):
    try:
        try:
            from . import dhan_feed as df
        except ImportError:
            import dhan_feed as df
        v = df.state_verdict(df.state_read(base), now)
        return dict(v, text=df.verdict_words(v, now)) if v else None
    except Exception:
        return None


def _lock_days(rt, keep=10):
    """B702: the lock record line (3% up, out 0.5 points back from the best) day by day, from duel-days.jsonl (one line per finished record, append-only).
    M9L|DD-MM nN wW नेट ±X|... (last days first). Only the file's last 4 MB are read."""
    try:
        p = Path(rt) / "duel-days.jsonl"
        with open(p, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 4 * 1024 * 1024))
            raw = fh.read().decode("utf-8", "replace").splitlines()
        days = {}
        for ln in raw:
            if '"L3"' not in ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            pnl = (r.get("x") or [None] * 4)[3]
            if r.get("kind") != "L3" or not isinstance(pnl, (int, float)):
                continue
            d = days.setdefault(r.get("d") or "-", [0, 0, 0.0, 0])
            d[0] += 1; d[1] += pnl > 0; d[2] += pnl; d[3] += (r.get("x") or [None] * 3)[2] == "LOCK"
        if not days:
            return "M9L|ताला3/0.5|अभी कोई दिन नहीं (28 दिसं से)"
        return "M9L|ताला3/0.5|" + "|".join("%s n%d w%d नेट %+d ताले%d" % (d[8:10] + "-" + d[5:7], v[0], v[1], round(v[2]), v[3]) for d, v in sorted(days.items(), reverse=True)[:keep])
    except FileNotFoundError:
        return "M9L|ताला3/0.5|अभी कोई दिन नहीं (28 दिसं से)"
    except Exception as exc:
        return "M9L|पढ़ नहीं सके (%s)" % type(exc).__name__


def _dh_line(base, now):
    """B586 S5: today's real Dhan REST calls per lane (q quote, c candles, ch chain) /their 429s, requests answered from live ticks (ws),
    the busiest minute and the first/last 429 - from the gateway's dhan-count.json."""
    try:
        d = json.loads((Path(base) / "dhan-count.json").read_text(encoding="utf-8"))
    except Exception:
        return "DH|गिनती अभी नहीं"
    if d.get("day") != datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d"):
        return "DH|आज की गिनती अभी नहीं"
    n, e = d.get("n") or {}, d.get("e") or {}
    pm = d.get("peak_min") or ["-", 0]
    _by = "|qकौन mq%s pp%s pf%s ho%s be%s fu%s|cm %s" % (n.get("qmq", 0), n.get("qpp", 0), n.get("qpf", 0), n.get("qho", 0), n.get("qbe", 0), n.get("qfu", 0), n.get("cm", 0)) \
        if any(k in n for k in ("qmq", "qpp", "qpf", "qho", "qfu", "cm")) else ""   # B596: who made the quote calls; chains answered from memory
    _jb = {}
    for k, v in n.items():   # B603 item 6: each real call by who asked (runner / phone / srv = server's own loops / hand / bot)
        if "@" in k:
            ln, jb = k.split("@", 1)
            _jb.setdefault(jb, {})[ln] = v
    if _jb:
        _by += "|काम " + " ".join("%s:%s" % (jb, "/".join("%s%s" % (ln, _jb[jb][ln]) for ln in ("q", "c", "ch") if ln in _jb[jb])) for jb in sorted(_jb))
    return "DH|q %s/%s|c %s/%s|ch %s/%s|ws %s|पीक %s@%s|429 %s-%s%s|@%s" % (
        n.get("q", 0), e.get("q", 0), n.get("c", 0), e.get("c", 0), n.get("ch", 0), e.get("ch", 0), n.get("wq", 0),
        pm[1], pm[0], d.get("first429") or "-", d.get("last429") or "-", _by, _hm(d.get("at", now))) + (
        ("|429क्यों " + " ".join("%s:%s" % (k, v) for k, v in sorted((d.get("ec") or {}).items(), key=lambda kv: -kv[1])[:8])) if d.get("ec") else "") + (   # B648
        (lambda v: "|जवाब %s %s %s से" % (v["kind"], v["code"] or "-", time.strftime("%d%b %H:%M", time.gmtime(v["since"] + 19800))) if v else "")(_dhan_verdict(base, now)))   # B702


def _up_rows(base, day0):
    """B592: today's installs from the updater's history (how = force: phone/doctor update_now, live-ok: urgent commit, timer: normal)."""
    rows = []
    try:
        for ln in (Path(base) / "autoupdate-history.jsonl").read_text(encoding="utf-8").splitlines()[-200:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and isinstance(r.get("at"), (int, float)) and r["at"] >= day0:
                rows.append(r)
    except OSError:
        pass
    return rows


def _who(r):
    rid = str(r.get("rid") or "")
    if r.get("gh"):
        return "github"
    if rid.startswith("doc"):
        return "doctor"
    return "phone" if rid else "-"


def _up_line(base, now, day0):
    rows = _up_rows(base, day0)
    if not rows:
        return "UP|आज कोई इंस्टॉल नहीं"
    def _one(r):   # B597: a failed install shows ✗ and its short reason (FAIL_WHY: service state, health code, free RAM)
        t = ("%s %s %s %s" % (datetime.fromtimestamp(r["at"], IST).strftime("%H:%M"), str(r.get("sha", ""))[:7], r.get("how", "?"),
                               _who(r) if r.get("how") == "force" else "")).strip()
        if r.get("res") == "fail":
            t += " ✗ फेल %s" % re.sub(r"[^A-Za-z0-9_=:. -]", "", str(r.get("why") or "?"))[:70]
        return t
    return "UP|" + "|".join(_one(r) for r in rows[-6:])


def _rs_line(base, rows, day0):
    """B592: WHEN the gateway / runner restarted today (pid changed between two 5-min samples) and why: upd = an install in that gap,
    doc = the server doctor asked for a restart in that gap, ? = neither (crash / RAM guard / manual)."""
    ups = [r["at"] for r in _up_rows(base, day0)]
    doc = []
    try:
        d0 = datetime.fromtimestamp(day0, IST)
        for l in (_json(Path(base) / "doctor-log.json") or {}).get("log") or []:
            m = re.match(r"(\d\d):(\d\d):(\d\d) .*(restart|update_now)", str(l))
            if m:
                doc.append(d0.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=int(m.group(3))).timestamp())
    except Exception:
        doc = []
    exits = []   # B594: the services' own stop lines (rss = gateway RAM guard, term/stop = systemd stop/restart, err:X = crash)
    try:
        with open(Path(base) / "exits.jsonl", encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(r, dict) and type(r.get("t")) in (int, float) and r["t"] >= day0 - 600:
                    exits.append(r)
    except OSError:
        pass
    ev = []
    for key, lab in (("gp", "gw"), ("rp", "rn")):
        for a, b in zip(rows, rows[1:]):
            if a.get(key) and b.get(key) and a[key] != b[key]:
                lo, hi = a["t"] - 60, b["t"] + 60
                mk = [str(x.get("why", "")) for x in exits if x.get("s") == lab and lo <= x["t"] <= hi]
                oom = type(a.get("ok")) is int and type(b.get("ok")) is int and b["ok"] > a["ok"]
                why = ("upd" if any(lo <= u <= hi for u in ups) else ("doc" if any(lo <= u <= hi for u in doc) else
                       (re.sub(r"^(rss)\d+$", r"\1", mk[-1])[:10] if mk else ("oom" if oom else "?"))))
                ev.append((b["t"], "%s@%s %s" % (lab, datetime.fromtimestamp(b["t"], IST).strftime("%H:%M"), why)))
    if not ev:
        return ""
    return "RS|" + "|".join(x[1] for x in sorted(ev)[-8:])


def _ch_line(base, now):
    """B592: age of the index option chains the server holds (NIFTY / BANKNIFTY / SENSEX) - the phone's own chain is a different copy."""
    rows = (_json(Path(base) / "chains-latest.json") or {}).get("rows") or {}
    parts = []
    for nm, short in (("NIFTY", "NF"), ("BANKNIFTY", "BN"), ("SENSEX", "SX")):
        v = rows.get(nm) if isinstance(rows, dict) else None
        parts.append("%s %s" % (short, ("%ds" % max(0, int(now - v["t"]))) if isinstance(v, dict) and type(v.get("t")) in (int, float) else "-"))
    try:   # B598 (owner 16 Dec): the oldest each index chain got during today's market (runner's 5-minute sample, "ch" = [NF, BN, SX] ages in s)
        d0 = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        mx = [None, None, None]
        for ln in (Path(base) / "ram-hist.jsonl").read_text(encoding="utf-8").splitlines()[-1200:]:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if not (isinstance(r, dict) and type(r.get("t")) in (int, float) and r["t"] >= d0 and isinstance(r.get("ch"), list) and len(r["ch"]) == 3):
                continue
            for i, a in enumerate(r["ch"]):
                if type(a) is int and (mx[i] is None or a > mx[i][0]):
                    mx[i] = (a, r["t"])
        if any(mx):
            parts.append("बाज़ार max " + " ".join("%s %s" % (sh, ("%ds@%s" % (m[0], datetime.fromtimestamp(m[1], IST).strftime("%H:%M"))) if m else "-")
                                                   for sh, m in zip(("NF", "BN", "SX"), mx)))
    except OSError:
        pass
    return "CH|" + "|".join(parts)


def _tk_line(base, now):
    """B592: the Dhan token as the B531 keeper last saw it (no token in the file or the line)."""
    kh = _json(Path(base) / "dhan-token-health.json") or {}
    if not isinstance(kh.get("checked_at"), (int, float)):
        return "TK|जाँच नहीं मिली"
    left = kh.get("hours_left")
    line = "TK|%s|बचे %s घं|जाँच %s|%s" % ("ok" if kh.get("profile_ok") else "NO", ("%.1f" % left) if isinstance(left, (int, float)) else "?",
                                       datetime.fromtimestamp(kh["checked_at"], IST).strftime("%H:%M"), str(kh.get("action") or "-")[:16])
    lg = kh.get("last_generate_result")    # B616: when the last fresh token was made and whether Dhan took it
    if isinstance(lg, dict) and isinstance(lg.get("at"), (int, float)):
        line += "|नया %s %s" % (datetime.fromtimestamp(lg["at"], IST).strftime("%d %b %H:%M"), "ok" if lg.get("ok") else "फेल")
    if kh.get("hold"):
        line += "|रुका"
    return line


def _er_line(base, now):
    """B592: server-side error kinds right now / today: data-lane errors (cy minute cycle, sr futures refresh), Dhan 429 per lane, doctor warnings."""
    parts = []
    try:
        dg = (_json(Path(base) / "boxes-latest.json") or {}).get("diag") or {}
        for k in ("cy_err", "sr_err"):
            if dg.get(k):
                parts.append("%s %s" % (k[:2], str(dg[k])[:12]))
    except Exception:
        pass
    try:
        d = _json(Path(base) / "dhan-count.json") or {}
        if d.get("day") == datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d"):
            e = {k: v for k, v in (d.get("e") or {}).items() if v}
            if e:
                parts.append("429 " + " ".join("%s%s" % kv for kv in sorted(e.items(), key=lambda kv: -kv[1])[:3]))
    except Exception:
        pass
    try:
        lg = (_json(Path(base) / "doctor-log.json") or {}).get("log") or []
        kinds = {}
        for l in lg[-60:]:
            m = re.match(r"\d\d:\d\d:\d\d (⚠|🔧) ?([^:]{1,18})", str(l))
            if m:
                kinds[m.group(2).strip()] = kinds.get(m.group(2).strip(), 0) + 1
        if kinds:
            parts.append("doc " + " ".join("%s:%d" % kv for kv in sorted(kinds.items(), key=lambda kv: -kv[1])[:3]))
    except Exception:
        pass
    return "ER|सर्वर|" + ("|".join(parts) if parts else "कोई नहीं")


def _dl_line(base, now, report):
    """B587 33e (owner 15 Dec): the paper engine's daily loss limit (app setting, else BOTKING_PAPER_DAILY_LOSS) and today's
    net against it - a bot that stops trading because of it now shows why. Counts of engine refusals are in G (refused)."""
    lim = None
    try:
        for d in (Path(base).parent / "botking-clone-v2-runtime", Path(base)):
            f = d / "paper_state.json.settings.json"
            if f.is_file():
                v = (_json(f) or {}).get("daily_loss")
                if type(v) in (int, float):
                    lim = float(v)
                break
        if lim is None:
            lim = float(os.environ.get("BOTKING_PAPER_DAILY_LOSS", "0") or 0)
    except (OSError, ValueError, TypeError):
        lim = None
    today = datetime.fromtimestamp(now, IST).date().isoformat()
    net = next((d.get("net") for d in ((report or {}).get("days") or []) if str(d.get("day")) == today), None)
    if lim is None:
        return "DL|सीमा ?"
    if lim <= 0:
        return "DL|सीमा नहीं" + ("|आज नेट %+d" % net if type(net) in (int, float) else "")
    if type(net) in (int, float):
        return "DL|सीमा %d|आज नेट %+d|बचा %d%s" % (lim, net, max(0, lim + net), "|रुका" if net <= -lim else "")
    return "DL|सीमा %d|आज नेट -" % lim


def _hm_min(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[2:])


def _bk1_pick(day_lines, skip=None):
    """B595 (owner 16 Dec): BK1 = 5 lines, not 16 - the half-hour lines nearest 09:40, 11:00, 13:00, 15:00, plus the last market line (close)."""
    rows, night = [], 0
    for x in day_lines or []:
        if not x or x == skip:
            continue
        m = re.search(r"d=\d{4}-(\d{4})", x)
        if m and not ("0900" <= m.group(1) <= "1600"):
            night += 1
            continue
        rows.append((m.group(1) if m else None, x))
    timed = [r for r in rows if r[0]]
    if len(timed) <= 5:
        return [x for _, x in rows], night, len(rows)
    pick = set()
    for t in ("0940", "1100", "1300", "1500"):
        best = min(timed, key=lambda r: abs(_hm_min(r[0]) - _hm_min(t)))
        if abs(_hm_min(best[0]) - _hm_min(t)) <= 45:
            pick.add(best[0])
    pick.add(timed[-1][0])
    return [x for hm, x in timed if hm in pick], night, len(rows)


def _nt_line(base, now):
    """B595 (owner 16 Dec): the night checks - simulator (25 days through the real bot) and replay (past candles) - when they last ran and what they found."""
    parts = []
    sim = _json(Path(base) / "sim-latest.json") or {}
    on = os.environ.get("BOTKING_SIM_ON") == "1"
    if sim.get("at"):
        _d = sim.get("days")
        _d = len(_d) if isinstance(_d, list) else (_d if _d is not None else "-")
        _t = sim.get("trades"); _t = _t if _t is not None else "-"
        _w = sim.get("wins"); _w = _w if _w is not None else "-"
        _l = sim.get("losses"); _l = _l if _l is not None else "-"
        parts.append("sim %s%s|d%s n%s w%s l%s %+.0f" % ("" if on else "बंद • आख़िरी ", datetime.fromtimestamp(sim["at"], IST).strftime("%d%b %H:%M"), _d, _t, _w, _l, float(sim.get("pnl") or 0)))
    else:
        parts.append("sim %s" % ("कभी नहीं चला" if on else "बंद"))
    rp = _json(Path(base) / "replay-latest.json") or {}
    if rp.get("at"):
        m30 = ((rp.get("m_hit") or {}).get("30m") or {})
        bx = " ".join("%s%s" % (k, int(v["30m"]["hit_rate"])) for k, v in sorted((rp.get("box_hit") or {}).items())
                      if isinstance(v, dict) and isinstance((v.get("30m") or {}).get("hit_rate"), (int, float)))
        eng = rp.get("engine") or {}
        parts.append("rp %s|d%d|M30 %s/%s|%s|err%s" % (str(rp["at"]).replace(" IST", "")[5:], len(rp.get("days") or []), m30.get("hit_rate", "-"), m30.get("n", "-"),
                                                     bx or "-", eng.get("errors", "-")))
    else:
        parts.append("rp नहीं")
    return "NT|" + "|".join(parts)


def _bg_line(base):
    """B595 (owner 16 Dec): the nightly GitHub backup (botking-journal-backup) - last run, its result, files sent (from its own log, when readable)."""
    try:
        import subprocess
        out = subprocess.run(["systemctl", "show", "botking-journal-backup.service", "-p", "ExecMainExitTimestamp,ExecMainStatus,Result,LoadState"],
                             capture_output=True, text=True, timeout=4).stdout
        kv = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        if kv.get("LoadState") == "not-found":
            return "BG|सेवा नहीं लगी"
        when = kv.get("ExecMainExitTimestamp") or ""
        res = "ok" if kv.get("ExecMainStatus") == "0" and kv.get("Result") == "success" else ("fail %s/%s" % (kv.get("ExecMainStatus"), kv.get("Result")))
        files = "-"
        try:
            lg = subprocess.run(["journalctl", "-u", "botking-journal-backup.service", "-o", "cat", "-n", "200", "--no-pager"],
                                capture_output=True, text=True, timeout=5).stdout.splitlines()
            tail = []   # the last run's "OK name size" lines (the script prints one per file sent)
            for l in reversed(lg):
                if l.startswith("OK "):
                    tail.append(l)
                elif tail:
                    break
            if tail:
                files = "%d फ़ाइल" % len(tail)
        except Exception:
            files = "?"
        if not when or when.startswith("n/a"):
            return "BG|अभी तक नहीं चला"
        w = when.split()
        try:   # "Wed 2026-12-16 18:10:15 UTC" -> IST
            dt = datetime.strptime(" ".join(w[1:3]), "%Y-%m-%d %H:%M:%S")
            if len(w) > 3 and w[3] in ("UTC", "GMT"):
                dt = dt.replace(tzinfo=timezone.utc).astimezone(IST)
            wtxt = dt.strftime("%d%b %H:%M")
        except (ValueError, IndexError):
            wtxt = when[:24]
        extra = ""
        try:   # B676: the script's own account of the run (backup-last.json): last good run, failed / held / missing, free disk and memory
            with open(os.path.join(base, "backup-last.json"), "r", encoding="utf-8") as fh:
                st = json.load(fh)
            g = st.get("good_at")
            gtxt = datetime.fromtimestamp(g, IST).strftime("%d%b %H:%M") if isinstance(g, (int, float)) else "-"
            extra = "|good=%s|ok%s|fail%d|held%d|miss%d|disk%sG|mem%sM" % (gtxt, st.get("ok"), len(st.get("fail") or []), len(st.get("held") or []),
                                                                     len(st.get("missing") or []), st.get("disk_free_gb"), st.get("mem_avail_mb"))
            if st.get("fail") or st.get("held") or st.get("missing"):   # B683: the missing ones by name too (M:), short
                extra += "|" + ",".join((st.get("fail") or []) + ["H:" + x for x in (st.get("held") or [])]
                                        + ["M:" + x.replace("paper_state.json", "ps").replace(".jsonl", "").replace(".json", "") for x in (st.get("missing") or [])])[:600]   # B728: was 160, the last names were cut
        except (OSError, ValueError, TypeError):
            pass
        return "BG|%s|%s|%s%s" % (wtxt, res, files, extra)
    except Exception as exc:
        return "BG|पढ़ नहीं सके (%s)" % type(exc).__name__


def _ac_line(base, day0):
    """B595 (owner 16 Dec): today's server-action slips (restart / update_now / logs ...) from action-history.jsonl (the updater writes one line per action)."""
    rows = []
    try:
        for l in (Path(base) / "action-history.jsonl").read_text(encoding="utf-8").splitlines()[-200:]:
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("at", 0) >= day0:
                rows.append(r)
    except OSError:
        pass
    if not rows:
        return "AC|आज 0"
    return "AC|आज %d|" % len(rows) + "|".join("%s %s %s %s" % (_hm(r["at"]), str(r.get("action"))[:16], "ok" if r.get("ok") else "fail", {"gh": "GH", "fp": "फ़ोन-बटन", "ph": "फ़ोन"}.get(r.get("src"), "?")) for r in rows[-8:])


REPORT_BUILDS = "report-builds.jsonl"


def _rp_record(base, now, kind):
    """B595: one line per report build (time, kind, free RAM while it builds) - the RP line counts them."""
    try:
        mi = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if l.split()[1:2] and l.split()[1].isdigit()}
        av = mi.get("MemAvailable", 0) // 1024
    except Exception:
        av = None
    try:
        path = Path(base) / REPORT_BUILDS
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": int(now), "k": kind, "av": av}, separators=(",", ":")) + "\n")
        if path.stat().st_size > 60000:
            keep = path.read_text(encoding="utf-8").splitlines()[-300:]
            tmp = path.with_suffix(".tmp")
            tmp.write_text("\n".join(keep) + "\n", encoding="utf-8")
            os.replace(str(tmp), str(path))
    except OSError:
        pass


def _rp_line(base, day0, market_open_hours=("0915", "1530")):
    rows = []
    try:
        for l in (Path(base) / REPORT_BUILDS).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("t", 0) >= day0:
                rows.append(r)
    except OSError:
        pass
    if not rows:
        return "RP|आज 0"
    mk = [r for r in rows if market_open_hours[0] <= datetime.fromtimestamp(r["t"], IST).strftime("%H%M") <= market_open_hours[1]]
    av = [r for r in rows if isinstance(r.get("av"), int)]
    lo = min(av, key=lambda r: r["av"]) if av else None
    kinds = {}
    for r in rows:
        kinds[r.get("k")] = kinds.get(r.get("k"), 0) + 1
    return "RP|आज %d (बाज़ार में %d)|%s|minAvR %s" % (len(rows), len(mk), ",".join("%s:%d" % kv for kv in sorted(kinds.items())),
                                                    ("%dMB@%s" % (lo["av"], _hm(lo["t"]))) if lo else "-")


KEY_SEEN = "code-key-seen.json"


def _keys_once(base, now, key_lines):
    """B595 (owner 16 Dec): the key lines (कुंजी / कुंजी2 / कोड:) only when a code changed - otherwise one short line with the key's version."""
    import hashlib
    h = hashlib.sha1("\n".join(key_lines).encode("utf-8")).hexdigest()[:6]
    path = Path(base) / KEY_SEEN
    seen = _json(path) or {}
    if seen.get("h") == h:
        return ["कुंजी|v%s|वही जो %s की रिपोर्ट में थी (कोड नहीं बदले)" % (h, datetime.fromtimestamp(seen.get("at", now), IST).strftime("%d %b %H:%M"))]
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"h": h, "at": int(now)}), encoding="utf-8")
        os.replace(str(tmp), str(path))
    except OSError:
        pass
    return ["कुंजी|v%s|नई (कोड बदले)" % h] + list(key_lines)


def code_text(base, now, market_open, st, dg, bk2, checks, report, orders, lines, keys=True):
    """B582 (owner 15 Dec): ONE coded report for the one copy button - BK1 day lines, BK2, server state, day totals, open orders,
    server-doctor log and checks. The long word tables (slowness table, night study, app state ...) stay in the Reports tab folds."""
    st = st or {}
    dg = dg or {}
    out = ["BK0|%s IST|बाज़ार %s" % (datetime.fromtimestamp(now, IST).strftime("%d %b %H:%M"), "खुला" if market_open else "बंद")]
    out.append("SV|upd %s|sha %s|लगा %s|जाँच %s" % (st.get("result", "?"), str(st.get("sha", "?"))[:7], st.get("applied_at", "?"), st.get("at", "?")))
    out.append(_sv_line(base))
    out.append(_dh_line(base, now))   # B586 S5
    out.extend(_b603_lines(base, now))   # B603 (owner 17 Dec): WS, tiers, chain stalls, entry price age, tick candles, live PCR
    out.extend(_m9_lines(base, now))   # B667
    try:   # B721: the separate paper line "एक तरफ़ा दिन"
        try:
            from . import one_way_day as _ow
        except ImportError:
            import one_way_day as _ow
        out.extend(_ow.report_lines(str(base)))
    except Exception as exc:
        out.append("OW|पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B729: rule 18, the separate paper line "60-70% जिस तरफ़"
        try:
            from . import side_share as _ss
        except ImportError:
            import side_share as _ss
        out.extend(_ss.report_lines(str(base)))
    except Exception as exc:
        out.append("SS|पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B739: rule 19, the separate paper line "आज की चाल"
        try:
            from . import today_move as _tm
        except ImportError:
            import today_move as _tm
        out.extend(_tm.report_lines(str(base)))
    except Exception as exc:
        out.append("TM|पढ़ नहीं सके (%s)" % type(exc).__name__)
    try:   # B623 (owner 19 Dec): crypto segment (Delta, paper only) - the crypto service's own coded lines CR/CX/CT/CF/CE
        _cs = _json(Path(base) / "crypto" / "state.json") or {}
        if _cs.get("lines"):
            _ca = int(now - (_cs.get("at") or now))
            _cl = [(l + "|age %ss" % _ca) if l.startswith("CR|") else l for l in _cs["lines"]]
            out.extend(_cl if len(_cl) <= 30 else _cl[:29] + _cl[-1:])   # B722: 12 was too few since the gold line - the weekend line (CW) and the error line (last) never came through
        else:
            out.append("CR|क्रिप्टो सेवा की फ़ाइल नहीं (सेवा अभी शुरू नहीं हुई)")
    except Exception as exc:
        out.append("CR|पढ़ नहीं सके (%s)" % type(exc).__name__)
    _d0 = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    try:   # B592 (owner 16 Dec): installs today, chain ages, token, server error kinds
        out.extend([_up_line(base, now, _d0), _ch_line(base, now), _tk_line(base, now), _er_line(base, now)])
    except Exception as exc:
        out.append("UP|पढ़ नहीं सके (%s)" % type(exc).__name__)
    for d in ((report or {}).get("days") or [])[:5]:
        try:
            out.append("HS|%s|n%s w%s l%s|कुल %s|ख़र्च %s|नेट %s" % (d.get("day"), d.get("trades"), d.get("wins"), d.get("losses"), d.get("pnl"), d.get("costs", "-"), d.get("net", "-")))
        except Exception:
            pass
    out.append(_dl_line(base, now, report))   # B587 33e
    try:   # B595 (owner 16 Dec): night checks, GitHub backup, server-action slips, report builds
        out.extend([_nt_line(base, now), _bg_line(base), _ac_line(base, _d0), _rp_line(base, _d0)])
    except Exception as exc:
        out.append("NT|पढ़ नहीं सके (%s)" % type(exc).__name__)
    if dg.get("line"):
        out.append(dg["line"])
    _b1, night, _n1 = _bk1_pick(dg.get("day") or [], dg.get("line"))   # B583: only market-hours lines; B595: 5 of them
    out.extend(_b1)
    if _n1 > len(_b1) or night:
        out.append("BK1|%d में से %d दिखाईं (09:40/11/13/15/आख़िरी)|बाज़ार-बंद की %d छोड़ीं" % (_n1, len(_b1), night))
    out.extend(bk2 or [])
    n_or = 0
    for o in ((orders or {}).get("orders") or []):
        if o.get("exit") is None and str(o.get("status", "")).upper() in ("OPEN", "PENDING"):
            n_or += 1
            out.append("OR|%s|%s|%s|%s|%s" % (o.get("symbol"), o.get("side"), o.get("qty"), o.get("status"),
                                             o.get("floating_pnl") if o.get("floating_pnl") is not None else o.get("pnl")))
    if not n_or:
        out.append("OR|0")
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith("सर्वर-डॉक्टर"))
        out.append("SD|" + lines[i].split(":", 1)[-1].strip())
        for l in lines[i + 1:i + 13]:
            if not l.startswith("  "):
                break
            out.append("SD|" + l.strip())
    except StopIteration:
        pass
    bad = [c for c in checks if not c["ok"]]
    out.append("CK|%d/%d%s" % (len(checks) - len(bad), len(checks), ("|" + ",".join("%s(%s)" % (c["name"], c["detail"]) for c in bad)) if bad else ""))
    _keys = [l for l in out if l.startswith("कुंजी:")] + ([dg["key"]] if dg.get("key") else []) + [CODE_KEY]
    out = [l for l in out if not l.startswith("कुंजी:")]
    if not keys:   # B724: the short report has its own one-line key, and must not mark the long one's as already shown
        return "\n".join(safe_line(l) for l in out)
    try:
        out.extend(_keys_once(base, now, _keys))
    except Exception:
        out.extend(_keys)
    return "\n".join(safe_line(l) for l in out)


_BUILD_LOCK = None


def build_isolated(*args, **kw):
    """B523: one report child at a time. Two reports pressed back to back (market + orders) forked two ~200-330 MB children at once (13:57: swap 627 MB, RAM 7% free); the second now waits (max 100 s, then runs anyway)."""
    global _BUILD_LOCK
    import threading
    if _BUILD_LOCK is None:
        _BUILD_LOCK = threading.Lock()
    got = _BUILD_LOCK.acquire(timeout=100)
    try:
        return _build_isolated(*args, **kw)
    finally:
        if got:
            _BUILD_LOCK.release()


def _child_prep():
    """B594: first thing in the new report process - if RAM runs out the kernel stops it first, and it runs at lower priority."""
    try:
        with open("/proc/self/oom_score_adj", "w") as fh:
            fh.write("1000")
        os.nice(5)
    except Exception:
        pass


def _build_spawned(args, kw):
    """B594 (owner 16 Dec, 14:19 PAPER_UNAVAILABLE): a forked child started as a copy of the ~400 MB gateway and, as Python touched the
    copied objects, grew to 440 MB of its own (13:31-14:13 free RAM 21-47 MB, phone calls timed out). Now the report runs in a FRESH small
    Python process (this file, --child): it gets only the few values below and reads the files itself. Returns None when it cannot start."""
    import pickle
    import subprocess
    import sys
    import tempfile
    try:
        data = pickle.dumps((args, kw), protocol=2)
        fd, outp = tempfile.mkstemp(prefix="botking-rep-", suffix=".pkl")
        os.close(fd)
    except Exception:
        return None
    try:
        try:   # no preexec_fn (unsafe with the gateway's threads) - the child lowers its own priority first thing
            pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--child", outp], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=os.path.dirname(os.path.abspath(__file__)),
                                  close_fds=True)
        except Exception:
            return None
        try:
            pr.communicate(data, timeout=float(os.environ.get("BOTKING_REPORT_FORK_TIMEOUT", "75")))
        except Exception:
            try:
                pr.kill()
                pr.wait(5)
            except Exception:
                pass
            return ("err", "timeout")
        try:
            with open(outp, "rb") as fh:
                return pickle.load(fh)
        except Exception:
            return ("err", "rc%s" % pr.returncode)
    finally:
        try:
            os.unlink(outp)
        except OSError:
            pass


def _child_main(outp):
    """B594: the fresh report process - read the values from stdin, build, write the result for the gateway."""
    import pickle
    import sys
    _child_prep()
    args, kw = pickle.loads(sys.stdin.buffer.read())
    try:
        res = ("ok", build(*args, **kw))
    except BaseException as exc:   # noqa: BLE001 - the parent decides
        res = ("err", repr(exc)[:200])
    with open(outp, "wb") as fh:
        pickle.dump(res, fh, protocol=2)
    return 0


def _build_isolated(*args, **kw):
    """B484: the report reads many big files and the 945 MB server's gateway grew ~50 MB per report until the RSS guard restarted it (B452 malloc_trim did not stop it).
    Build it in a short-lived child so all of that memory goes back to the OS when the child exits; any failure falls back to the in-process build.
    B594: the child is a fresh small process (spawn); the old fork child stays only as a fallback when that cannot start (BOTKING_REPORT_SPAWN=0 forces it)."""
    if os.environ.get("BOTKING_REPORT_FORK", "1") == "0":
        return build(*args, **kw)
    if os.environ.get("BOTKING_REPORT_SPAWN", "1") == "1":
        got = _build_spawned(args, kw)
        if got is not None:
            if got[0] == "ok":
                return got[1]
            if len(args) > 2 and args[2]:
                raise RuntimeError("report child stopped (%s)" % str(got[1])[:40])
            return build(*args, **kw)
    try:
        import multiprocessing as mp
        ctx = mp.get_context("fork")
        rd, wr = ctx.Pipe(duplex=False)

        def _child(conn):
            try:   # B586 S7/S8: if RAM runs out, the kernel kills this report child first - never the gateway or the runner
                with open("/proc/self/oom_score_adj", "w") as fh:
                    fh.write("1000")
                os.nice(5)
            except Exception:
                pass
            try:
                conn.send(("ok", build(*args, **kw)))
            except BaseException as exc:   # noqa: BLE001 - the parent decides
                try:
                    conn.send(("err", repr(exc)))
                except Exception:
                    pass
            finally:
                conn.close()

        pr = ctx.Process(target=_child, args=(wr,))
        pr.daemon = True
        pr.start()
        wr.close()
        try:
            if rd.poll(float(os.environ.get("BOTKING_REPORT_FORK_TIMEOUT", "75"))):
                status, val = rd.recv()
                pr.join(5)
                if status == "ok":
                    return val
            else:
                try:
                    pr.kill()
                except Exception:
                    pass
        finally:
            try:
                rd.close()
            except Exception:
                pass
            if pr.is_alive():
                try:
                    pr.kill()
                except Exception:
                    pass
            try:
                pr.join(2)
            except Exception:
                pass
    except Exception:
        pass
    if len(args) > 2 and args[2] and os.environ.get("BOTKING_REPORT_FORK", "1") != "0":
        # B586 S7: in market hours a report child that was killed (low RAM) or timed out is NOT rebuilt inside the gateway - that in-process
        # build is what pushed the 945 MB server into swap. The gateway answers with the short error text; press again in a minute.
        raise RuntimeError("report child stopped (RAM)")
    return build(*args, **kw)


if __name__ == "__main__" and len(__import__("sys").argv) > 2 and __import__("sys").argv[1] == "--child":
    raise SystemExit(_child_main(__import__("sys").argv[2]))
