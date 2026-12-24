#!/usr/bin/env bash
# B491 (owner 09 Dec): nightly off-server backup of the BOT KING journal + memory to a PRIVATE GitHub repo.
#   repo: vaishnavi596/4g-ai-memory (private), folder server-backup/   (git history keeps the older nights)
#   files: paper_state.json, signals-journal.jsonl, brain-memory.sqlite3 (safe sqlite copy), doctor-log.json, mem-profile.json
#   NEVER copied: any token, key, device or secret file. Timer: every night 23:40 IST.
# Needs a SEPARATE fine-grained GitHub token (only repo 4g-ai-memory, Contents: Read and write). Typed at a hidden prompt, stored 600 root-only.
# Run:  curl -fsSL https://raw.githubusercontent.com/vaishnavi596/volume-king/pilot/v1-pure-original-clone-phone-20261120/ops/install_journal_backup_20261209.sh -o /tmp/jb.sh && sudo bash /tmp/jb.sh
set -euo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo "BLOCKED: run with sudo"; exit 1; }
PY=/usr/bin/python3.9; [ -x "$PY" ] || PY=$(command -v python3)
ETC=/etc/bot-king; mkdir -p "$ETC"; chmod 700 "$ETC"
if [ -s "$ETC/backup-token" ]; then
  TOK=$(cat "$ETC/backup-token"); echo "(saved backup token found - not asking again)"
else
  read -rsp "GitHub token (only 4g-ai-memory, Contents R/W) - nothing will show: " TOK; echo
fi
[ -n "$TOK" ] || { echo "BLOCKED: empty token"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOK" -H "User-Agent: botking-backup" https://api.github.com/repos/vaishnavi596/4g-ai-memory)
[ "$code" = 200 ] || { echo "BLOCKED: token cannot see the repo 4g-ai-memory (HTTP $code); nothing changed"; exit 1; }
printf '%s' "$TOK" > "$ETC/backup-token"; chmod 600 "$ETC/backup-token"
cat > /usr/local/bin/botking-journal-backup.py <<'PYEOF'
import base64, gzip, json, os, sqlite3, sys, tempfile, urllib.request, urllib.error, time
PRIV = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
REPO = "vaishnavi596/4g-ai-memory"
TOK = open("/etc/bot-king/backup-token").read().strip()
RUNTIME = "/home/opc/botking-clone-v2-runtime"
FILES = [("paper_state.json", RUNTIME), ("paper_state.json.auto.json", RUNTIME), ("signals-journal.jsonl", PRIV), ("doctor-log.json", PRIV), ("mem-profile.json", PRIV), ("market-flow.jsonl", PRIV), ("digest.json", PRIV), ("candles-idx.json", PRIV), ("morning-state.json", PRIV), ("morning-days.jsonl", PRIV), ("morning-card.json", PRIV), ("morning-vol16.json", PRIV), ("paper_state.json.m931.json", RUNTIME), ("top5-state.json", PRIV), ("top5-days.jsonl", PRIV), ("paper_state.json.top5.json", RUNTIME), ("duel-days.jsonl", RUNTIME), ("paper_state.json.auto.json.tape.json", RUNTIME), ("ram-hist.jsonl", PRIV), ("chain-stalls.jsonl", PRIV)]
def api(method, path, body=None):
    req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (REPO, path), method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + TOK, "User-Agent": "botking-backup", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, {}
def put(name, raw):
    data = gzip.compress(raw)
    if len(data) > 60 * 1024 * 1024: print("SKIP too big", name); return
    path = "server-backup/%s.gz" % name
    c, j = api("GET", path)
    body = {"message": "server backup " + time.strftime("%Y-%m-%d %H:%M"), "content": base64.b64encode(data).decode()}
    if c == 200: body["sha"] = j.get("sha")
    c, _ = api("PUT", path, body)
    if c == 409:   # B675: another file was saved in the same second
        time.sleep(4); g, j = api("GET", path); body.update({"sha": j["sha"]} if g == 200 else {}); c, _ = api("PUT", path, body)
    print(("OK " if c in (200, 201) else "FAIL %s " % c) + name, len(data))
import glob as _g  # B668: today's and yesterday's deep record
FILES += [(os.path.basename(_p), RUNTIME) for _p in sorted(_g.glob(os.path.join(RUNTIME, 'deep-*.jsonl')))[-2:]]
for f, d in FILES:
    p = os.path.join(d, f)
    if os.path.isfile(p): put(f, open(p, "rb").read())
    else: print("MISSING", p)
db = os.path.join(PRIV, "brain-memory.sqlite3")
if os.path.isfile(db):
    tmp = tempfile.mktemp(suffix=".sqlite3")
    src = sqlite3.connect(db, timeout=20); dst = sqlite3.connect(tmp); src.backup(dst); dst.close(); src.close()
    put("brain-memory.sqlite3", open(tmp, "rb").read()); os.remove(tmp)
PYEOF
chmod 755 /usr/local/bin/botking-journal-backup.py
cat > /etc/systemd/system/botking-journal-backup.service <<'U'
[Unit]
Description=BOT KING nightly journal backup to private GitHub repo
[Service]
Type=oneshot
Nice=19
ExecStart=/usr/bin/python3.9 /usr/local/bin/botking-journal-backup.py
U
cat > /etc/systemd/system/botking-journal-backup.timer <<'U'
[Unit]
Description=BOT KING journal backup, every night 23:40 IST
[Timer]
OnCalendar=*-*-* 18:10:00
RandomizedDelaySec=300
Persistent=true
[Install]
WantedBy=timers.target
U
[ -x /usr/bin/python3.9 ] || sed -i "s#/usr/bin/python3.9#$PY#" /etc/systemd/system/botking-journal-backup.service
systemctl daemon-reload && systemctl enable --now botking-journal-backup.timer
echo "--- first backup now ---"
systemctl start botking-journal-backup.service && journalctl -u botking-journal-backup.service -n 12 --no-pager | tail -8
echo "BACKUP_OK  (next run 23:40 IST every night; files in github.com/vaishnavi596/4g-ai-memory/server-backup/)"
