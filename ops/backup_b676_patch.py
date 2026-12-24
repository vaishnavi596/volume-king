"""B676 (owner 24 Dec: "रिपोर्ट रहे ... ओवर राइट होके ओवर डिलीट होके वो रिपोर्ट हटता भी जाए पीछे से" - every record stays, and has a backup).

Patches the server's nightly backup script (/usr/local/bin/botking-journal-backup.py) in place, once:
  1. put(): 3 tries with a fresh sha each time (a backup_now that ran into the nightly one lost paper_state.json before);
     a file that shrank to under 40% of what the backup already holds is NOT put over the good copy - it goes to
     server-backup/held/<name> beside it; an already-gzipped file goes as it is.
  2. more records: filter-lab.json (filter votes), morning-spread.json + morning-spread-days.jsonl (bid-ask),
     keep/*.jsonl (rows cut from capped lists, last 40 days of writes), and the finished day files that were never sent
     (decision tape and scout day copies, flow-archive, older deep records, morning-ready lists): the newest two of each
     every run, older ones once (40 a run, remembered in backup-sent.json).
  3. one file at the end, backup-last.json (also sent): when, files sent / failed / held / missing, the last good run,
     free disk and free memory of the server - the report's BG line reads it.
Nothing on the server is deleted or rewritten except the backup script itself (a rollback copy is kept by the caller).
Usage: python3 backup_b676_patch.py /usr/local/bin/botking-journal-backup.py
"""
import re
import sys

MARK = "# B676"

NEW_PUT = '''RES = {"ok": 0, "same": 0, "fail": [], "held": [], "missing": []}   # B676
def put(name, raw, once=False):
    """B676: 3 tries, a fresh sha each time; a file that shrank under 40% of the backup's copy goes to held/ and the good copy stays;
    once=True sends a finished day file only when the backup lacks it; an already-gzipped file goes as it is."""
    gz = name.endswith(".gz")
    data = raw if gz else gzip.compress(raw)
    if len(data) > 60 * 1024 * 1024:
        print("SKIP too big", name); RES["fail"].append(name); return False
    path = "server-backup/%s" % name if gz else "server-backup/%s.gz" % name
    c = 0
    for n in range(3):
        c, j = api("GET", path)
        if c not in (200, 404):
            time.sleep(4 * (n + 1)); continue
        if c == 200 and once:
            RES["same"] += 1; return True
        old = int(j.get("size") or 0) if c == 200 else 0
        if old > 4096 and len(data) < 0.4 * old and not name.startswith("held/"):
            print("HELD %s %d<%d" % (name, len(data), old)); RES["held"].append(name)
            put("held/" + name, raw); return False
        body = {"message": "server backup " + time.strftime("%Y-%m-%d %H:%M"), "content": base64.b64encode(data).decode()}
        if c == 200: body["sha"] = j.get("sha")
        c, _ = api("PUT", path, body)
        if c in (200, 201):
            print("OK " + name, len(data)); RES["ok"] += 1; return True
        time.sleep(4 * (n + 1))
    print("FAIL %s %s" % (c, name)); RES["fail"].append(name); return False
'''

NEW_LOOP = '''# B676: records that were never in the backup, and the finished day files
for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):
    if _x not in FILES: FILES.append(_x)
for _d in (PRIV, RUNTIME):
    FILES += [(os.path.relpath(_p, _d), _d) for _p in sorted(_g.glob(os.path.join(_d, "keep", "*.jsonl"))) if time.time() - os.path.getmtime(_p) < 40 * 86400]
ONCE = []
for _d, _pat in ((RUNTIME, "paper_state.json.auto.json.tape-2*.json"), (RUNTIME, "paper_state.json.auto.json.scout-2*.json"),
                 (PRIV, "flow-archive/*.jsonl.gz"), (RUNTIME, "deep-*.jsonl.gz"), (PRIV, "morning-ready-2*.json")):
    _ps = sorted(_g.glob(os.path.join(_d, _pat)))
    FILES += [(os.path.relpath(_p, _d), _d) for _p in _ps[-2:] if not _p.endswith(".gz")]
    ONCE += [(os.path.relpath(_p, _d), _d) for _p in (_ps if _pat.endswith(".gz") else _ps[:-2])]
for f, d in FILES:
    p = os.path.join(d, f)
    try:
        if os.path.isfile(p): put(f, open(p, "rb").read())
        else: print("MISSING", p); RES["missing"].append(f)
    except Exception as e:
        print("FAIL read %s %s" % (f, type(e).__name__)); RES["fail"].append(f)
_sent_p = os.path.join(PRIV, "backup-sent.json")
try: _sent = set(json.load(open(_sent_p)))
except Exception: _sent = set()
_new = [x for x in ONCE if x[0] not in _sent]
for f, d in _new[:40]:
    try:
        if put(f, open(os.path.join(d, f), "rb").read(), once=True): _sent.add(f)
    except Exception as e:
        print("FAIL read %s %s" % (f, type(e).__name__)); RES["fail"].append(f)
try:
    with open(_sent_p + ".tmp", "w") as _fh: json.dump(sorted(_sent), _fh)
    os.replace(_sent_p + ".tmp", _sent_p); os.chmod(_sent_p, 0o644)
except Exception: pass
RES["once_left"] = max(0, len(_new) - 40)
'''

NEW_TAIL = '''
# B676: what this run did, for the report's BG line (also sent to the backup)
try:
    import shutil
    _st_p = os.path.join(PRIV, "backup-last.json")
    try: _prev = json.load(open(_st_p))
    except Exception: _prev = {}
    _now = int(time.time())
    _du = shutil.disk_usage("/")
    _mem = {}
    for _l in open("/proc/meminfo"):
        if _l.startswith(("MemAvailable:", "MemTotal:")): _mem[_l.split(":")[0]] = int(_l.split()[1]) // 1024
    _good = not RES["fail"] and not RES["held"]
    st = {"at": _now, "ok": RES["ok"], "same": RES["same"], "fail": RES["fail"][:20], "held": RES["held"][:20], "missing": RES["missing"][:20],
          "once_left": RES.get("once_left", 0), "good_at": _now if _good else _prev.get("good_at"),
          "disk_free_gb": round(_du.free / 1e9, 1), "disk_used_pct": round(100.0 * _du.used / _du.total, 1),
          "mem_avail_mb": _mem.get("MemAvailable"), "mem_total_mb": _mem.get("MemTotal")}
    with open(_st_p + ".tmp", "w") as _fh: json.dump(st, _fh)
    os.replace(_st_p + ".tmp", _st_p); os.chmod(_st_p, 0o644)
    put("backup-last.json", json.dumps(st).encode())
    print("B676 status", json.dumps(st))
except Exception as e:
    print("B676 status failed", type(e).__name__)
'''


def patch(s):
    """The patched script text, or None when it already holds B676 or its shape is not the known one (then nothing changes)."""
    if MARK in s:
        return None
    m = re.search(r"^def put\(name, raw\):\n.*?^    print\(\(\"OK \" if c in \(200, 201\) else \"FAIL %s \" % c\) \+ name, len\(data\)\)\n", s, re.M | re.S)
    loop = 'for f, d in FILES:\n    p = os.path.join(d, f)\n    if os.path.isfile(p): put(f, open(p, "rb").read())\n    else: print("MISSING", p)\n'
    if not m or s.count(loop) != 1 or "import glob as _g" not in s:
        return None
    s = s[:m.start()] + NEW_PUT + s[m.end():]
    s = s.replace(loop, NEW_LOOP, 1)
    return s.rstrip("\n") + "\n" + NEW_TAIL


if __name__ == "__main__":
    p = sys.argv[1]
    old = open(p).read()
    new = patch(old)
    if new is None:
        print("BACKUP_B676 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    with open(p + ".b676tmp", "w") as fh:
        fh.write(new)
    import os
    os.chmod(p + ".b676tmp", 0o755)
    os.replace(p + ".b676tmp", p)
    print("BACKUP_B676 ok")
