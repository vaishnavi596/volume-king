#!/usr/bin/env bash
# Server auto-updater. Runs as opc via a systemd timer EVERY MINUTE (B273). The check is a conditional GitHub request (ETag: an unchanged
# branch costs nothing). New code is applied AT ONCE while the market is closed (Mon-Fri before 09:00 or from 15:45 IST, all weekend);
# during market hours only a commit whose message contains [live-ok] is applied at once, others wait for the close. Never touches live orders.
set -uo pipefail
ARG="${1:-}"
REPO="vaishnavi596/volume-king"
BRANCH="pilot/v1-pure-original-clone-phone-20261120"
PRIV="/home/opc/botking-clone-v2-private"
STATE="$PRIV/autoupdate-applied.sha"
APPLIED_AT="$PRIV/autoupdate-applied.at"
STATUS="$PRIV/autoupdate-status.json"
mkdir -p "$PRIV"
exec 9>"$PRIV/autoupdate.lock"; flock -n 9 || exit 0
RP="$PRIV/replay-latest.json"
replay(){ [ -f /home/opc/botking-clone-v2-runtime/signals/clone_replay.py ] || return 0
  # only when missing or older than 20 hours (a check every 30 min must not re-run a 5-minute replay)
  if [ ! -f "$RP" ] || [ -n "$(find "$RP" -mmin +1200 2>/dev/null)" ] || [ "${1:-}" = "now" ]; then
    # B288: the replay (5-25 min) runs as its OWN service, so the updater is free again at once and phone buttons (server control) are answered within a minute.
    if systemctl cat botking-replay.service >/dev/null 2>&1; then sudo systemctl start --no-block botking-replay.service >/dev/null 2>&1 || true
    else (cd /home/opc/botking-clone-v2-runtime/signals && timeout 900 python3.9 clone_replay.py >/dev/null 2>&1) || true; fi
  fi; }
status(){ printf '{"at":"%s","applied_at":"%s","sha":"%s","result":"%s"}\n' "$(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')" "$(cat "$APPLIED_AT" 2>/dev/null)" "$1" "$2" > "$STATUS.tmp" && mv "$STATUS.tmp" "$STATUS"; }
HM="$(TZ=Asia/Kolkata date +%H%M)"; HM=$((10#$HM)); DOW="$(TZ=Asia/Kolkata date +%u)"
MARKET=0; [ "$DOW" -le 5 ] && [ "$HM" -ge 900 ] && [ "$HM" -lt 1545 ] && MARKET=1
# B703 (26 Dec): a listed NSE holiday is a closed day too - the same answer as the bot and the ARM ask (v3_equity_session_calendar.nse_day_off).
# Asked once a day (and again when the list changes); no list or any doubt = a normal market day, so nothing restarts by mistake.
if [ "$MARKET" = 1 ]; then
  CAL="/home/opc/botking-clone-v2-runtime/v3_equity_session_calendar.py"; HDAYF="$PRIV/autoupdate-holiday.txt"
  HKEY="$(TZ=Asia/Kolkata date +%F) $(stat -c %Y "$CAL" 2>/dev/null)"
  if [ "$(cut -d'|' -f1 "$HDAYF" 2>/dev/null)" != "$HKEY" ]; then
    HOFF="$(PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="${CAL%/*}" python3 -c 'from v3_equity_session_calendar import nse_day_off; print("off" if nse_day_off() is True else "open")' 2>/dev/null)"
    echo "$HKEY|${HOFF:-open}" > "$HDAYF"
  fi
  [ "$(cut -d'|' -f2 "$HDAYF" 2>/dev/null)" = "off" ] && MARKET=0
fi
ETAGF="$PRIV/autoupdate.etag"; SEENF="$PRIV/autoupdate-seen.sha"; LIVEOKF="$PRIV/autoupdate-liveok.sha"; FAILF="$PRIV/autoupdate-failed"
# B279: whitelisted remote actions asked from the phone (master only). The gateway only writes a request file; this root-owned script runs a FIXED list - never a free shell.
REQ="$PRIV/server-action-request.json"; RES="$PRIV/server-action-result.json"
ACT=""
if [ -f "$REQ" ]; then
  ACT="$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("action","") if isinstance(d.get("action"),str) else "")' "$REQ" 2>/dev/null | tr -cd 'a-z_')"
  RID="$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(str(d.get("id",""))[:40])' "$REQ" 2>/dev/null | tr -cd 'A-Za-z0-9_-')"
  rm -f "$REQ"
fi
# B529 (owner 11 Dec): GitHub command note ("कमांड पर्ची"). When the phone asked nothing, the server reads server-cmd/request.json in the
# PRIVATE repo vaishnavi596/4g-ai-memory with the token the nightly backup already uses (root-only file, read through sudo, never printed)
# and runs it through the SAME fixed list below - never a free shell. One id runs once; a request older than 30 min is not run;
# the result (tokens/keys masked) goes back to server-cmd/result.md; every run is logged in $PRIV/ghcmd-log.jsonl. No open port, no new key.
GHDONE="$PRIV/ghcmd-done.id"; GHETAG="$PRIV/ghcmd.etag"; GHLOG="$PRIV/ghcmd-log.jsonl"; GHLAST="$PRIV/ghcmd-last.txt"; GHSRC=""
ghcmd_py(){ sudo -n /usr/bin/python3 - "$@" <<'PYG'
import base64, json, re, sys, time, urllib.request, urllib.error
REPO = "vaishnavi596/4g-ai-memory"
def mask(s):
    s = re.sub(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(\.[A-Za-z0-9_-]+)?", "[masked]", s)
    s = re.sub(r"(github_pat_|gh[pousr]_)[A-Za-z0-9_]{16,}", "[masked]", s)
    s = re.sub(r"(?i)(bearer\s+)\S+", r"\1[masked]", s)
    s = re.sub(r"(?i)((?:access[_-]?token|token|secret|password|passwd|ssk|api[_-]?key|client[_-]?id|x-botking-key|pin)[\"']?\s*[:=]\s*[\"']?)[^\s\"',}]{4,}", r"\1[masked]", s)
    s = re.sub(r"\b(?![0-9a-f]{40}\b)[A-Za-z0-9+/_=-]{40,}", "[masked]", s)
    return s
def call(method, path, body=None, extra=None):
    h = {"Authorization": "Bearer " + TOK, "User-Agent": "botking-ghcmd", "Accept": "application/vnd.github+json"}
    h.update(extra or {})
    req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (REPO, path), method=method,
                                 data=json.dumps(body).encode() if body is not None else None, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, b""
    except Exception:
        return 0, {}, b""
mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode == "mask":
    print(mask(sys.stdin.read()))
    sys.exit(0)
try:
    TOK = open("/etc/bot-king/backup-token").read().strip()
except Exception:
    print("NOTOKEN")
    sys.exit(0)
if mode == "fetch":
    et = sys.argv[2] if len(sys.argv) > 2 else ""
    c, h, b = call("GET", "server-cmd/request.json", extra={"If-None-Match": et} if et else None)
    if c != 200:
        sys.exit(0)
    print("ETAG " + str(h.get("ETag") or "").replace("\n", "").replace(" ", ""))
    try:
        d = json.loads(base64.b64decode(json.loads(b.decode()).get("content", "")).decode())
    except Exception:
        sys.exit(0)
    rid = re.sub(r"[^A-Za-z0-9_-]", "", str(d.get("id", "")))[:40]
    act = re.sub(r"[^a-z_]", "", str(d.get("action", "")))[:40] or "none"
    at = d.get("at")
    age = time.time() - float(at) if isinstance(at, (int, float)) else 0
    if rid:
        print("REQ %s %s %s" % (rid, act, "stale" if age > 1800 else "fresh"))
elif mode == "push":
    try:
        d = json.load(open(sys.argv[2]))
    except Exception:
        d = {}
    try:
        text = open(sys.argv[3]).read()
    except Exception:
        text = str(d.get("text", ""))
    text = mask(text)[-15000:].replace("```", "~~~")
    ist = time.strftime("%Y-%m-%d %H:%M:%S IST", time.gmtime(time.time() + 19800))
    md = "id: %s\naction: %s\nok: %s\nat: %s\n\n```\n%s\n```\n" % (d.get("id"), d.get("action"), d.get("ok"), ist, text)
    c, h, b = call("GET", "server-cmd/result.md")
    body = {"message": "server result: %s %s" % (d.get("action"), d.get("id")), "content": base64.b64encode(md.encode()).decode()}
    if c == 200:
        try:
            body["sha"] = json.loads(b.decode()).get("sha")
        except Exception:
            pass
    c, h, b = call("PUT", "server-cmd/result.md", body)
    print("PUSH %s" % c)
PYG
}
if [ -z "$ACT" ]; then
  GHOUT="$(ghcmd_py fetch "$(cat "$GHETAG" 2>/dev/null)" 2>/dev/null)"
  GE="$(printf '%s\n' "$GHOUT" | sed -n 's/^ETAG //p' | head -1)"; [ -n "$GE" ] && printf '%s' "$GE" > "$GHETAG"
  GL="$(printf '%s\n' "$GHOUT" | grep -m1 '^REQ ')"
  GID="$(echo "$GL" | cut -d' ' -f2 | tr -cd 'A-Za-z0-9_-' | cut -c1-40)"
  if [ -n "$GID" ] && [ "$GID" != "$(cat "$GHDONE" 2>/dev/null)" ]; then
    echo "$GID" > "$GHDONE"; GHSRC=1; RID="$GID"
    ACT="$(echo "$GL" | cut -d' ' -f3 | tr -cd 'a-z_')"
    [ "$(echo "$GL" | cut -d' ' -f4)" = "stale" ] && ACT="expired_request"
  fi
fi
# B289: a marker while an action or an install runs, so the phone shows "running" and refuses a second press; removed on every exit
RUNF="$PRIV/server-action-running.json"
mark_running(){ printf '{"action":"%s","since":%s}\n' "$1" "$(date +%s)" > "$RUNF.tmp" && mv "$RUNF.tmp" "$RUNF"; }
trap 'rm -f "$RUNF"' EXIT
[ -n "$ACT" ] && mark_running "$ACT"
act_result(){ [ -n "$GHSRC" ] && printf '%s' "$2" | tail -c 15000 > "$GHLAST"
python3 - "$RES" "$RID" "$ACT" "$1" "$2" "${GHSRC:+gh}" "$ARG" <<'PYR'
import json, sys, time
path, rid, act, ok, text = sys.argv[1:6]
src = "gh" if (len(sys.argv) > 6 and sys.argv[6] == "gh") else ("fp" if (len(sys.argv) > 7 and sys.argv[7] == "--force") else "ph")   # B611: who asked - gh = GitHub note, fp = phone force/update button, ph = phone/Doctor
json.dump({"id": rid, "action": act, "ok": ok == "1", "at": time.time(), "text": text[-3000:]}, open(path + ".tmp", "w"), ensure_ascii=False)
import os; os.replace(path + ".tmp", path)
try:   # B595: keep a day history too (server-action-result.json holds only the last action) - the coded report's AC line
    hp = os.path.join(os.path.dirname(path), "action-history.jsonl")
    with open(hp, "a") as fh:
        fh.write(json.dumps({"at": int(time.time()), "action": act, "ok": ok == "1", "rid": rid[-8:], "src": src}) + "\n")
    rows = open(hp).read().splitlines()
    if len(rows) > 300:
        open(hp + ".tmp", "w").write("\n".join(rows[-200:]) + "\n"); os.replace(hp + ".tmp", hp)
except Exception:
    pass
PYR
}
# B611 (owner 18 Dec): in market hours the same restart is refused for 15 minutes, whoever asks (phone Doctor, 2nd phone, GitHub note): a restart leaves the bot blind for minutes
restart_blocked(){ [ "$MARKET" = 1 ] && python3 - "$PRIV/action-history.jsonl" "$1" <<'PYC'
import json, sys, time
try:
    rows = [json.loads(l) for l in open(sys.argv[1]).read().splitlines()[-60:] if l.strip()]
except Exception:
    rows = []
last = max([r.get("at", 0) for r in rows if r.get("action") == sys.argv[2] and r.get("ok")] or [0])
sys.exit(0 if time.time() - last < 900 else 1)
PYC
}
RUNNER=botking-clone-signal-runner.service; GATE=botking-clone-v2.service
case "$ACT" in
  "") ;;
  status) act_result 1 "$(for u in $GATE $RUNNER botking-autoupdate.timer; do echo "$u: $(systemctl is-active $u 2>&1)"; done; uptime 2>&1; df -h /home 2>&1 | tail -1; free -m 2>&1 | sed -n 2p; echo "updater: $(cat "$STATUS" 2>/dev/null)")" ;;
  restart_runner) if restart_blocked restart_runner; then act_result 0 "restart_runner refused: it already ran in the last 15 minutes (market hours)"
    else sudo systemctl restart $RUNNER >/dev/null 2>&1; sleep 3; act_result 1 "runner: $(systemctl is-active $RUNNER 2>&1)"; fi ;;
  restart_gateway) if restart_blocked restart_gateway; then act_result 0 "restart_gateway refused: it already ran in the last 15 minutes (market hours)"
    else act_result 1 "gateway restart started (back in ~10 s)"; sudo systemctl restart $GATE >/dev/null 2>&1; fi ;;
  restart_all) act_result 1 "restarting runner and gateway (~15 s)"; sudo systemctl restart $RUNNER $GATE >/dev/null 2>&1 ;;
  log_runner) act_result 1 "$(sudo journalctl -u $RUNNER -n 40 --no-pager 2>&1 | cut -c1-220)" ;;
  log_gateway) act_result 1 "$(sudo journalctl -u $GATE -n 40 --no-pager 2>&1 | cut -c1-220)" ;;
  log_updater) act_result 1 "$(sudo journalctl -u botking-autoupdate.service -n 30 --no-pager 2>&1 | cut -c1-220)" ;;
  replay_now) act_result 1 "replay started (takes ~5 min)"; replay now ;;
  update_now) ARG="--force"; rm -f "$ETAGF" "$FAILF"; act_result 1 "update check started - see updater status" ;;
  # B529: read-only extras (also usable from the phone request file)
  timers) act_result 1 "$(systemctl list-timers --all --no-pager 2>&1 | grep -i -E 'NEXT|bot|dhan|clone|renew' | cut -c1-200)" ;;
  # B671 (owner 23 Dec): read-only state of the free-ARM ask (timer on/off, last answer, tries by answer). Starts and changes nothing; no ids, keys or config.
  arm_status) act_result 1 "$( {
    U="$(sudo grep -rls oci_arm_retry /etc/systemd/system /home/opc/.config/systemd/user 2>/dev/null | grep '\.service$' | sort -u | head -3)"
    [ -z "$U" ] && echo "unit: none names oci_arm_retry"
    for f in $U; do n="$(basename "$f" .service)"; case "$f" in */user/*) S="systemctl --user"; J="journalctl --user";; *) S="systemctl"; J="sudo journalctl";; esac
      echo "timer $n: $($S is-enabled "$n.timer" 2>&1 | head -1) / $($S is-active "$n.timer" 2>&1 | head -1); last run $($S show "$n.service" -p Result -p ExecMainStatus -p ExecMainExitTimestamp 2>&1 | tr '\n' ' ')"
      $S list-timers --all --no-pager 2>&1 | grep -F "$n" | cut -c1-200
      echo "answers per day (8 days):"
      timeout 25 $J -u "$n.service" -q --no-pager -o short-iso --since "8 days ago" 2>/dev/null | awk '{d=substr($1,1,10); k=""; if(/no capacity/)k="no-capacity"; else if(/too many requests/)k="429"; else if(/- error/){k="error"; for(i=1;i<NF;i++) if($i=="error")k="error-" $(i+1)} else if(/CREATED/)k="CREATED"; else if(/Traceback/)k="crash"; if(k!="")c[d " " k]++} END{for(x in c)print x, c[x]}' | sort
      echo "last lines:"; timeout 25 $J -u "$n.service" -q --no-pager -o short-iso -n 6 2>/dev/null | cut -c1-200
    done
    for f in arm-last arm-stats; do echo "$f: $(tail -c 1500 /home/opc/$f.json 2>&1)"; done
    [ -f /home/opc/arm-created.json ] && echo "machine: CREATED $(date -r /home/opc/arm-created.json '+%d %b %H:%M')" || echo "machine: not created"
  } 2>&1 | sed -E 's/ocid1\.[A-Za-z0-9._-]+/[id]/g')" ;;
  disk_ram) act_result 1 "$(df -h / /home 2>&1; free -m 2>&1; du -sh "$PRIV" /home/opc/botking-clone-v2-runtime 2>&1; ps -eo rss,comm --sort=-rss 2>/dev/null | head -8)" ;;
  log_doctor) act_result 1 "$(tail -c 6000 "$PRIV/doctor-log.json" 2>&1)" ;;
  log_backup) act_result 1 "$(sudo journalctl -u botking-journal-backup.service -n 20 --no-pager 2>&1 | cut -c1-220)" ;;
  report_health|report_market|report_orders)
    SF="$(systemctl show $GATE -p Environment --value 2>/dev/null | tr ' ' '\n' | sed -n 's/^BOTKING_CLONE_V2_SSK_FILE=//p' | head -1)"
    T="$( { printf 'x-botking-key: '; sudo -n cat "$SF" 2>/dev/null | head -1; } | curl --noproxy '*' -s -m 25 -H @- "http://127.0.0.1:8002/clone-v2/server-report?kind=${ACT#report_}" 2>&1 | python3 -c 'import json,sys
r=sys.stdin.read()
try:
    d=json.loads(r); print(d.get("text") or ("report still building - ask again in a minute" if d.get("pending") else str(d)[:500]))
except Exception:
    print("report not available: "+r[:300])' 2>&1)"
    act_result 1 "$T" ;;
  # B530 (owner 11 Dec): read-only data exports for the GitHub note (small, masked on the way out). backup_now sends the full files to server-backup/.
  journal_tail) act_result 1 "$(tail -n 40 "$PRIV/signals-journal.jsonl" 2>&1 | cut -c1-260)" ;;
  paper_today) act_result 1 "$(python3 - /home/opc/botking-clone-v2-runtime <<'PYT' 2>&1
import json, os, sys, time
base = sys.argv[1]
day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
ist = lambda t: time.strftime("%H:%M", time.gmtime(float(t) + 19800)) if t else "-"
for f in ("paper_state.json", "paper_state.json.auto.json"):
    try:
        d = json.load(open(os.path.join(base, f)))
    except Exception as e:
        print(f, "not readable:", type(e).__name__); continue
    rows = [p for p in (d.get("positions", []) if isinstance(d, dict) else d) if isinstance(p, dict)]
    today = [p for p in rows if time.strftime("%Y-%m-%d", time.gmtime(float(p.get("opened_at") or 0) + 19800)) == day or p.get("status") in ("OPEN", "PENDING")]
    print("== %s: %d today (of %d)" % (f, len(today), len(rows)))
    by = {}
    for p in today:
        b = by.setdefault(p.get("tag") or "-", [0, 0, 0.0])
        if p.get("status") == "CLOSED":
            b[0] += 1; b[1] += 1 if (p.get("net_pnl") or 0) > 0 else 0; b[2] += float(p.get("net_pnl") or 0)
    for t, (n, w, s) in sorted(by.items()):
        print("%s: closed %d, won %d, net %.0f" % (t, n, w, s))
    for p in today[-30:]:
        print("%s %s-%s %s %s %s->%s %s net %s" % (p.get("status"), ist(p.get("opened_at")), ist(p.get("closed_at")), p.get("tag") or "", p.get("symbol"), p.get("entry"), p.get("exit"), p.get("reason") or "", p.get("net_pnl")))
PYT
)" ;;
  memory_summary) act_result 1 "$(python3 - "$PRIV/brain-memory.sqlite3" <<'PYM' 2>&1
import sqlite3, sys
c = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True, timeout=10)
for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'"):
    cols = [r[1] for r in c.execute("pragma table_info(%s)" % t)]
    n = c.execute("select count(*) from %s" % t).fetchone()[0]
    print("== %s: %d rows; columns: %s" % (t, n, ", ".join(cols)[:300]))
    for r in c.execute("select * from %s order by rowid desc limit 3" % t):
        print("  " + str(r)[:300])
PYM
)" ;;
  # B531: Dhan token keeper - its last Dhan profile answer (secret-free) + journal; token_check_now runs one keeper pass
  token_health) act_result 1 "$(cat "$PRIV/dhan-token-health.json" 2>&1; sudo journalctl -u botking-dhan-token-keeper.service -n 12 --no-pager -o short-iso 2>&1 | cut -c1-260; systemctl list-timers --all --no-pager 2>&1 | grep -E 'token-keeper|dhan-renewal' | cut -c1-200)" ;;
  token_check_now) sudo systemctl start botking-dhan-token-keeper.service >/dev/null 2>&1; act_result 1 "$(sudo journalctl -u botking-dhan-token-keeper.service -n 4 --no-pager -o cat 2>&1 | cut -c1-260)" ;;
  # B614 (owner 18 Dec): ONE retry of the Dhan token after "Invalid TOTP" (the keeper holds until the installer is re-run, and the owner has no laptop).
  # Only the keeper's hold mark is cleared, then the normal keeper runs once with the secrets it already has - nothing typed, nothing printed. Refused if it already ran in the last 6 hours.
  token_retry) if python3 - "$PRIV/action-history.jsonl" <<'PYT'
import json, sys, time
try:
    rows = [json.loads(l) for l in open(sys.argv[1]).read().splitlines()[-100:] if l.strip()]
except Exception:
    rows = []
last = max([r.get("at", 0) for r in rows if r.get("action") == "token_retry" and r.get("ok")] or [0])
sys.exit(0 if time.time() - last < 21600 else 1)
PYT
  then act_result 0 "token_retry refused: it already ran in the last 6 hours (a wrong PIN too often can lock the Dhan account)"
  else CLK="$(timedatectl 2>&1 | grep -E 'Local time|System clock|NTP' | cut -c1-120)"
    sudo -n /usr/bin/python3 - <<'PYK' >/dev/null 2>&1
import json, os
p = "/etc/bot-king/dhan-token-keeper.state"
try:
    d = json.load(open(p))
except Exception:
    d = {}
d.pop("hold_fingerprint", None)
d["last_generate_at"] = 0
open(p + ".tmp", "w").write(json.dumps(d, sort_keys=True) + "\n")
os.replace(p + ".tmp", p)
PYK
    sudo systemctl start botking-dhan-token-keeper.service >/dev/null 2>&1; sleep 12
    act_result 1 "$CLK
$(sudo journalctl -u botking-dhan-token-keeper.service -n 4 --no-pager -o cat 2>&1 | cut -c1-260)"
  fi ;;
  # B572 (owner 14 Dec): the O box back to the option chain only (live_o_off) or the live options-connection O again (live_o_on); takes effect within seconds, no restart
  live_o_off) touch "$PRIV/live-o-off" && act_result 1 "O box: chain only from now (live O off)" || act_result 0 "could not switch" ;;
  live_o_on) rm -f "$PRIV/live-o-off"; act_result 1 "O box: live O on (chain stays as backup)" ;;
  # B662 (owner 23 Dec): only the 35 other shares' own live connection off / on (seconds, no restart); the 4 traded names are never touched
  ws35_off) touch "$PRIV/ws35-off" && act_result 1 "35 shares: live connection off (the 4 names keep running)" || act_result 0 "could not switch" ;;
  ws35_on) rm -f "$PRIV/ws35-off" "$PRIV/ws35-auto-off"; act_result 1 "35 shares: live connection on" ;;
  backup_now) sudo systemctl start --no-block botking-journal-backup.service >/dev/null 2>&1; act_result 1 "full backup started - files in 4g-ai-memory/server-backup/ within ~2 min" ;;
  expired_request) act_result 0 "request older than 30 min - not run (send it again with a fresh time)" ;;
  *) act_result 0 "unknown action" ;;
esac
if [ -n "$GHSRC" ]; then   # B529: the GitHub note's answer goes back to the private repo, and every run is logged here
  printf '{"at":%s,"id":"%s","action":"%s"}\n' "$(date +%s)" "$RID" "$ACT" >> "$GHLOG"
  tail -n 500 "$GHLOG" > "$GHLOG.tmp" && mv "$GHLOG.tmp" "$GHLOG"
  echo "ghcmd: ran $ACT ($RID) - $(ghcmd_py push "$RES" "$GHLAST" 2>&1 | tail -1)"
fi
HT="$(mktemp)"; BT="$(mktemp)"
CODE="$(curl -sS -m 20 -o "$BT" -D "$HT" -w '%{http_code}' -H 'Accept: application/vnd.github.sha' $( [ -s "$ETAGF" ] && echo -H "If-None-Match: $(cat "$ETAGF")" ) "https://api.github.com/repos/$REPO/commits/$BRANCH" 2>/dev/null)"
if [ "$CODE" = "200" ]; then
  SHA="$(tr -d '[:space:]' < "$BT")"
  echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { rm -f "$HT" "$BT"; status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
  echo "$SHA" > "$SEENF"; grep -i '^etag:' "$HT" | head -1 | sed 's/^[Ee][Tt][Aa][Gg]: *//' | tr -d '\r\n' > "$ETAGF"
  MSG="$(curl -fsSL -m 20 "https://api.github.com/repos/$REPO/commits/$SHA" 2>/dev/null | grep -m1 '"message"')"
  case "$MSG" in *"[live-ok]"*) echo "$SHA" > "$LIVEOKF";; esac
elif [ "$CODE" = "304" ]; then SHA="$(cat "$SEENF" 2>/dev/null)"
else
  # B280: the unauthenticated GitHub API has an hourly limit (403); the public Atom feed has none, so use it as the fallback
  SHA="$(curl -fsSL -m 25 "https://github.com/$REPO/commits/$BRANCH.atom" 2>/dev/null | grep -o 'Commit/[0-9a-f]\{40\}' | head -1 | cut -d/ -f2)"
  echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' && echo "$SHA" > "$SEENF" || SHA=""
fi
rm -f "$HT" "$BT"
echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
[ "$SHA" = "$(cat "$STATE" 2>/dev/null)" ] && { status "$SHA" "UP_TO_DATE"; [ "$MARKET" = 0 ] && replay; exit 0; }
# (old status NEW_CODE_WAITING_FOR_MARKET_CLOSE is no longer written.)
# B305: paper mode - during market hours new code is applied too, but ONLY when no paper trade is OPEN or waiting (PENDING); otherwise it waits and retries every minute.
busy(){ python3 - "$PRIV/../botking-clone-v2-runtime/paper_state.json" <<'PYB' 2>/dev/null
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    rows = d.get("positions", d) if isinstance(d, dict) else d
    sys.exit(0 if any(isinstance(p, dict) and p.get("status") in ("OPEN", "PENDING") for p in rows) else 1)
except FileNotFoundError:
    sys.exit(1)
except Exception:
    sys.exit(0)   # unreadable state: be careful, treat as busy
PYB
}
# B351 (owner 03 Dec): paper only - fixes are FIRST priority. New code is applied at once, with or without an open/waiting paper trade
# (positions live in paper_state.json and survive the ~10 s restart). Re-enable the busy() wait below before any live mode.
# if [ "$ARG" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ]; then
#   if busy; then status "$SHA" "NEW_CODE_WAITING_OPEN_TRADE"; exit 0; fi
# fi
# B427: never deploy a server commit until its B3 regression gate has completed successfully.
# B418: the CI question is asked at most once per 120 s per commit (it used the whole 60/hour unauthenticated GitHub limit and then stuck on WAITING_FOR_CI_STATUS)
GATEF="$PRIV/autoupdate-gate-last"
if [ "$ARG" != "--force" ] && [ -f "$GATEF" ] && [ "$(cut -d' ' -f1 "$GATEF")" = "$SHA" ] && [ $(( $(date +%s) - $(cut -d' ' -f2 "$GATEF") )) -lt 120 ]; then exit 0; fi   # B574: keep the last real check's status (a docs-only head showed WAITING_FOR_CI_STATUS every other minute although the last green build was installed)
echo "$SHA $(date +%s)" > "$GATEF"
GATE_JSON="$(curl -fsSL -m 25 "https://api.github.com/repos/$REPO/actions/runs?head_sha=$SHA&event=push&per_page=100" 2>/dev/null)" || GATE_JSON=""   # B425: a failed/limited GitHub API call no longer ends here - the ci-green branch below is the limit-free second source
GATE_STATE="$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); rs=[r for r in d.get("workflow_runs",[]) if r.get("name")=="BOT KING CLONE B3 Full Regression Gate (No APK)"]; r=max(rs,key=lambda x:x.get("created_at","")) if rs else None; print("WAITING_FOR_CI" if not r or r.get("status")!="completed" else ("CI_PASS" if r.get("conclusion")=="success" else "CI_FAILED"))' <<< "$GATE_JSON" 2>/dev/null)"
if [ "$GATE_STATE" != "CI_PASS" ]; then   # B425: the B3 workflow moves branch ci-green to a commit only after the whole gate passed; the Atom feed has no rate limit
  GREEN="$(curl -fsSL -m 25 "https://github.com/$REPO/commits/ci-green.atom" 2>/dev/null | grep -o 'Commit/[0-9a-f]\{40\}' | head -1 | cut -d/ -f2)"
  [ "$GREEN" = "$SHA" ] && GATE_STATE="CI_PASS"
fi
# B532 (owner 12 Dec): never hang on the branch head. A docs/journal-only commit gets NO gate run at all (path filter), and a
# run can still be going or have failed - then the server keeps / moves to the LAST FULLY GREEN commit (branch ci-green) and retries
# every minute on its own. Before B532 the 11 Dec docs commit 85fb6e2 left the updater on WAITING_FOR_CI_STATUS for ever.
if [ "$GATE_STATE" != "CI_PASS" ] && echo "$GREEN" | grep -Eq '^[0-9a-f]{40}$' && [ "$GREEN" != "$SHA" ]; then
  echo "head ${SHA:0:7} ${GATE_STATE:-WAITING_FOR_CI}; using last green ${GREEN:0:7}"
  SHA="$GREEN"; GATE_STATE="CI_PASS"
  [ "$SHA" = "$(cat "$STATE" 2>/dev/null)" ] && { status "$SHA" "UP_TO_DATE"; exit 0; }
fi
[ "$GATE_STATE" = "CI_PASS" ] || { status "$SHA" "${GATE_STATE:-WAITING_FOR_CI_STATUS}"; exit 0; }
# B586 S1 (owner 15 Dec, "पूरा S1-S8"): restarts in market hours left the bot blind for minutes, so Mon-Fri 09:00-15:45 IST only an URGENT
# commit (message contains [live-ok]) or the phone's update_now (--force) is installed; every other green commit waits for the close
# and is installed on its own at 15:45. The status shows WAITING_FOR_MARKET_CLOSE meanwhile.
# B640 (owner 21 Dec): the [live-ok] mark was read only on the API's 200 path, so a 304 (ETag) or 403 (hourly limit -> Atom
# fallback) left B639 waiting for the close. In market, if the mark is not yet known for this SHA, read the commit's message from
# the limit-free Atom feeds (branch, then ci-green). A SHA checked once without the mark is not fetched again (NOLIVEF).
NOLIVEF="$PRIV/autoupdate-noliveok.sha"
liveok_feed(){ for F in "$BRANCH" ci-green; do
    curl -fsSL -m 25 "https://github.com/$REPO/commits/$F.atom" 2>/dev/null | python3 -c '
import sys, re, html
sha = sys.argv[1]; t = sys.stdin.read()
for e in t.split("<entry>")[1:]:
    if "Commit/" + sha in e:
        txt = html.unescape(html.unescape(" ".join(re.findall(r"<(?:title|content)[^>]*>(.*?)</(?:title|content)>", e, re.S))))
        sys.exit(0 if "[live-ok]" in txt else 2)
sys.exit(1)' "$SHA"
    RC=$?; [ "$RC" = 0 ] && return 0; [ "$RC" = 2 ] && return 2
  done; return 1; }
if [ "$ARG" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ] && [ "$(cat "$NOLIVEF" 2>/dev/null)" != "$SHA" ]; then
  liveok_feed; RC=$?
  if [ "$RC" = 0 ]; then echo "$SHA" > "$LIVEOKF"; echo "live-ok mark read from Atom feed for ${SHA:0:7}"
  elif [ "$RC" = 2 ]; then echo "$SHA" > "$NOLIVEF"; fi
fi
if [ "$ARG" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ]; then status "$SHA" "WAITING_FOR_MARKET_CLOSE"; exit 0; fi
if [ "$ARG" != "--force" ] && [ -f "$FAILF" ] && [ "$(cut -d' ' -f1 "$FAILF")" = "$SHA" ] && [ $(( $(date +%s) - $(cut -d' ' -f2 "$FAILF") )) -lt 600 ]; then status "$SHA" "FAILED_RETRY_IN_10_MIN"; exit 0; fi
# B592 (owner 16 Dec): every install is logged with HOW it came (force = phone/doctor update_now, live-ok = urgent commit, timer = normal)
# and the request id (who asked), so the report's UP line shows why the gateway/runner restarted in market hours. No secrets in it.
uphist(){ HOW=timer; [ "$ARG" = "--force" ] && HOW=force; [ "$ARG" != "--force" ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" = "$SHA" ] && HOW=live-ok
  printf '{"at":%s,"sha":"%s","how":"%s","rid":"%s","gh":"%s","act":"%s","res":"%s","why":"%s"}\n' "$(date +%s)" "$SHA" "$HOW" "${RID:-}" "${GHSRC:-}" "${ACT:-}" "${1:-ok}" "${2:-}" >> "$PRIV/autoupdate-history.jsonl"
  tail -n 200 "$PRIV/autoupdate-history.jsonl" > "$PRIV/autoupdate-history.tmp" 2>/dev/null && mv "$PRIV/autoupdate-history.tmp" "$PRIV/autoupdate-history.jsonl"; }
mark_running update
W="$(mktemp -d)"; trap 'rm -rf "$W"; rm -f "$RUNF"' EXIT
RAW="https://raw.githubusercontent.com/$REPO/$SHA"
curl -fsSL -m 40 --retry 3 "$RAW/ops/install_server_away_20261127.sh" -o "$W/i.sh" || { status "$SHA" "BLOCKED_NO_INSTALLER"; exit 0; }
curl -fsSL -m 40 --retry 3 "$RAW/backend/server_paper_positions.py" -o "$W/p.py" || { status "$SHA" "BLOCKED_DOWNLOAD"; exit 0; }
grep -q '^LIVE_ORDERS_ENABLED = False' "$W/p.py" || { status "$SHA" "BLOCKED_LIVE_ORDERS_GUARD"; exit 0; }
OUT="$(bash "$W/i.sh" "$SHA" 2>&1)"
printf "%s\\n" "$OUT" > "$PRIV/autoupdate-install-$SHA.log"
chmod 600 "$PRIV/autoupdate-install-$SHA.log"
if [[ "$OUT" == *SERVER_AWAY_INSTALL_OK* ]]; then rm -f "$FAILF"; echo "$SHA" > "$STATE"; TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST' > "$APPLIED_AT"; status "$SHA" "UPDATED_OK"; uphist; if [ "$MARKET" = 0 ]; then replay now; fi   # B703: "if", because "&&" ended the whole run with code 1 after a good daytime install (systemd called it failed)
  # B659: never the 5-25 min replay (4 weeks of candles) in market hours - one ran 12:09 on 22 Dec, free RAM 51 MB at 12:11
else echo "$SHA $(date +%s)" > "$FAILF"; status "$SHA" "FAILED_ROLLED_BACK"; echo "$OUT" | tail -5
  # B597 (16 Dec): a failed install keeps its own log (the per-SHA log is overwritten when the same SHA later installs fine) and leaves a
  # res=fail row with a short reason in the history, so the report's UP line shows failures too. Reason = the installer's FAIL_WHY /
  # BLOCKED / FAILED line, letters, digits and a few signs only, 70 chars max - never a token or path.
  cp -p "$PRIV/autoupdate-install-$SHA.log" "$PRIV/autoupdate-fail-${SHA:0:7}-$(date +%Y%m%d%H%M%S).log" 2>/dev/null
  ls -1t "$PRIV"/autoupdate-fail-*.log 2>/dev/null | tail -n +6 | xargs -r rm -f
  FWHY="$(echo "$OUT" | grep -m1 '^FAIL_WHY ' | sed 's/^FAIL_WHY //')"
  [ -n "$FWHY" ] || FWHY="$(echo "$OUT" | grep -v '^GWLOG' | grep -E 'BLOCKED|FAILED|Error' | tail -1)"
  FWHY="$(printf '%s' "$FWHY" | tr -cd 'A-Za-z0-9_=:. -' | cut -c1-70)"
  uphist fail "$FWHY"; fi
