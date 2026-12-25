#!/usr/bin/python3
"""B677 (owner 24 Dec): runs as root (systemd path unit) the moment the phone has sent a Delta TESTNET key.
Moves each inbox file (written 600 by the gateway) into the root-only file /etc/botking-delta-demo/keys.env (600 root:root),
deletes the inbox file at once, writes a flag file without any secret (which side has a key, when), and restarts the Demo
service so it reads the new key. Never prints or logs a key or secret."""
import json
import os
import re
import subprocess
import sys
import time

PRIV = sys.argv[1] if len(sys.argv) > 1 else "/home/opc/botking-clone-v2-private"
INBOX = os.path.join(PRIV, "delta-demo")
ETC = "/etc/botking-delta-demo"
ENV = os.path.join(ETC, "keys.env")
OK = re.compile(r"^[A-Za-z0-9_-]{8,200}$")
SIDES = ("L", "S", "A", "B", "C")   # B693: L / S = the SOL hedge's two sub-accounts; A / B / C = the rules' three (ETH LONG, ETH SHORT, BTC + gold)


def env_name(side):
    return ("DELTA_DEMO_%s" if side in ("L", "S") else "DELTA_RULES_%s") % side


def main():
    os.makedirs(ETC, mode=0o700, exist_ok=True)
    os.chmod(ETC, 0o700)
    cur = {}
    if os.path.exists(ENV):
        for line in open(ENV):
            if "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                cur[k] = v
    moved = []
    for side in SIDES:
        p = os.path.join(INBOX, "inbox-%s.json" % side)
        if not os.path.exists(p):
            continue
        try:
            d = json.load(open(p))
        except Exception:
            d = {}
        try:
            os.remove(p)
        finally:
            pass
        k, s = str(d.get("key") or ""), str(d.get("secret") or "")
        if d.get("side") == side and d.get("remove") is True:   # B685: the owner removed this side's key from the phone
            cur.pop("%s_KEY" % env_name(side), None)
            cur.pop("%s_SECRET" % env_name(side), None)
            moved.append(side + "-")
        elif d.get("side") == side and OK.match(k) and OK.match(s):
            cur["%s_KEY" % env_name(side)] = k
            cur["%s_SECRET" % env_name(side)] = s
            moved.append(side)
        del k, s, d
    if not moved:
        return 0
    tmp = ENV + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        for k in sorted(cur):
            f.write("%s=%s\n" % (k, cur[k]))
    os.chown(tmp, 0, 0)
    os.replace(tmp, ENV)
    flag = {s: bool(cur.get("%s_KEY" % env_name(s))) for s in SIDES}
    flag["at"] = int(time.time())
    fp = os.path.join(INBOX, "keys-flag.json")
    with open(fp + ".tmp", "w") as f:
        json.dump(flag, f)
    os.replace(fp + ".tmp", fp)
    try:
        st = os.stat(INBOX)
        os.chown(fp, st.st_uid, st.st_gid)
    except OSError:
        pass
    if any(m[0] in "LS" for m in moved):
        subprocess.run(["systemctl", "try-restart", "botking-delta-demo.service"], check=False)
    if any(m[0] in "ABC" for m in moved):   # B693: the rules service reads keys A / B / C
        subprocess.run(["systemctl", "try-restart", "botking-delta-rules.service"], check=False)
    print("DEMO_KEY_MOVED sides=%s" % ",".join(moved))   # "L-" = removed
    return 0


if __name__ == "__main__":
    sys.exit(main())
