"""B531 (owner 11 Dec): Dhan token keeper - the server makes its own fresh Dhan token every day.

Why: Dhan's RenewToken never worked for this account (B467: DH-906 on every attempt), so each day the token ran out
and the owner had to paste a new one. Dhan also lets an account make a token with Client ID + PIN + TOTP.

Every few minutes (systemd timer, root):
  1. ask Dhan's own /v2/profile whether the server's token works (the real check, not a saved stamp);
  2. if Dhan says it is invalid, or it ends within LOW_HOURS, make a fresh one with PIN + TOTP, verify it with the
     profile (same client id), and only then replace /etc/bot-king/dhan-token atomically (root 600);
  3. write a secret-free health file the app/Doctor reads (profile_ok, hours left, last generate result).

Safety:
  * PIN and TOTP secret come only from the root-only EnvironmentFile; they go only to auth.dhan.co and are never
    printed, logged or written anywhere else. The token itself is never printed.
  * Dhan can lock an account after wrong PINs: when Dhan refuses the PIN, the keeper HOLDs and does not try again
    until the owner re-runs the installer (the secrets file changes).
  * B616 (owner 18 Dec): a refusal that names only the TOTP code ("Invalid TOTP") is one bad code, not wrong secrets -
    on 18 Dec 09:10 one such refusal held the keeper all day and the retry at 13:00 with the same secrets worked.
    Such a refusal is tried again after COOLDOWN with a fresh code, at most TOTP_TRIES_DAY times per IST day, then HOLD.
  * Network trouble is never a reason to make a new token. At least COOLDOWN between two attempts.
  * Paper only: nothing here places or changes orders.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

if __package__:
    from .dhan_expiry_store import save_expiry_metadata
    from .dhan_token_expiry import parse_profile_expiry
else:
    from dhan_expiry_store import save_expiry_metadata
    from dhan_token_expiry import parse_profile_expiry

PROFILE_URL = "https://api.dhan.co/v2/profile"
GENERATE_URL = "https://auth.dhan.co/app/generateAccessToken"
LOW_HOURS = 2.0
COOLDOWN = 600
IST_TZ = timezone(timedelta(hours=5, minutes=30))
TOTP_TRIES_DAY = 3             # B616: TOTP-only refusals allowed per IST day before HOLD
AUTH_REFUSED = (400, 401, 403)


def totp_code(secret, at=None, step=30, digits=6):
    """RFC 6238 (SHA1, 30 s, 6 digits) from a base32 secret; spaces/lowercase tolerated."""
    s = re.sub(r"[\s-]", "", str(secret or "")).upper()
    if not s or not re.fullmatch(r"[A-Z2-7]+=*", s):
        raise ValueError("TOTP secret is not base32")
    key = base64.b32decode(s.rstrip("=") + "=" * (-len(s.rstrip("=")) % 8))
    counter = int((time.time() if at is None else at) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    off = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** digits)).zfill(digits)


def _clean(text, *secrets):
    """Short, secret-free error text: long token-like strings and the given secrets removed."""
    text = str(text or "")
    for s in secrets:
        if s:
            text = text.replace(str(s), "<hidden>")
    text = re.sub(r"[A-Za-z0-9_\-\.]{30,}", "<hidden>", text)
    return re.sub(r"\s+", " ", text)[:160]


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check_profile(token, client_id, opener=None, now=None):
    """Dhan's own answer for this token. kind: ok | invalid | wrong_account | unreachable."""
    if not token:
        return {"kind": "invalid", "http": None, "detail": "no token on server"}
    req = urllib.request.Request(PROFILE_URL, headers={"access-token": token, "Accept": "application/json"})
    try:
        with (opener or _opener()).open(req, timeout=20) as r:
            data = json.loads(r.read(100000))
    except urllib.error.HTTPError as e:
        try:
            body = e.read(400).decode("utf-8", "ignore")
        except Exception:
            body = ""
        kind = "invalid" if e.code in AUTH_REFUSED else "unreachable"
        return {"kind": kind, "http": e.code, "detail": _clean(body, token)}
    except Exception as e:
        return {"kind": "unreachable", "http": None, "detail": type(e).__name__}
    if not isinstance(data, dict):
        return {"kind": "unreachable", "http": 200, "detail": "unexpected profile reply"}
    if str(data.get("dhanClientId", "")).strip() != str(client_id).strip():
        return {"kind": "wrong_account", "http": 200, "detail": "token belongs to another Dhan account"}
    try:
        expires_at = parse_profile_expiry(data.get("tokenValidity"), now=now)
    except ValueError as e:
        return {"kind": "invalid", "http": 200, "detail": str(e)}
    return {"kind": "ok", "http": 200, "expires_at": expires_at,
            "data_plan": str(data.get("dataPlan", "")).strip().lower() or "?"}


def generate_token(client_id, pin, secret, opener=None, at=None, sleep=time.sleep):
    """Dhan's PIN + TOTP token call. Returns (token or None, info dict without secrets)."""
    t = time.time() if at is None else at
    if 30 - (t % 30) < 5:            # do not send a code that is about to roll over
        sleep(30 - (t % 30) + 1)
        t = time.time() if at is None else t + 30 - (t % 30) + 1
    code = totp_code(secret, at=t)
    fields = {"dhanClientId": str(client_id), "pin": str(pin), "totp": code}
    # B531b: Dhan's documented form - the three values as query parameters of an empty POST. The first version also sent
    # them as a form body; a server that reads both sees each value twice ("id,id") and answers "Unauthorized Request".
    url = GENERATE_URL + "?" + urllib.parse.urlencode(fields)
    req = urllib.request.Request(url, data=b"", method="POST", headers={"Accept": "application/json"})
    try:
        with (opener or _opener()).open(req, timeout=30) as r:
            data = json.loads(r.read(100000))
    except urllib.error.HTTPError as e:
        try:
            body = e.read(400).decode("utf-8", "ignore")
        except Exception:
            body = ""
        return None, {"http": e.code, "refused": e.code in AUTH_REFUSED, "detail": _clean(body, pin, code, secret)}
    except Exception as e:
        return None, {"http": None, "refused": False, "detail": type(e).__name__}
    token = data.get("accessToken") if isinstance(data, dict) else None
    if not isinstance(token, str) or len(token) < 40:
        # whole reply (secrets and long strings removed) so the reason is visible, e.g. {"status":"error","message":...}
        reply = json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else str(data)
        return None, {"http": 200, "refused": True, "detail": _clean(reply or "no accessToken in reply", pin, code, secret)}
    return token, {"http": 200, "refused": False, "detail": "ok"}


def _atomic_write(path, text, mode=0o600, owner=None):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".keeper-", dir=d)
    try:
        os.fchmod(fd, mode)
        if owner is not None:
            os.fchown(fd, owner[0], owner[1])
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            h.write(text)
            h.flush()
            os.fsync(h.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read(path):
    try:
        with open(path, encoding="utf-8") as h:
            return h.read().strip()
    except OSError:
        return ""


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as h:
            d = json.load(h)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _hours_left(expires_at, now):
    try:
        return round((datetime.fromisoformat(expires_at).timestamp() - now) / 3600.0, 2)
    except (TypeError, ValueError):
        return None


PREMARKET_FROM = (8, 0)     # B610 (owner 18 Dec "हाँ, जोड़ दें"): Mon-Fri 08:00-09:00 IST ...
PREMARKET_TO = (9, 0)
MARKET_END = (15, 45)       # ... a token that would end today before 15:45 is replaced before the market opens


def ends_in_market(expires_at, now):
    """B610: True when it is Mon-Fri 08:00-09:00 IST and the token ends today between now and 15:45 IST, so the fresh token is made
    before the open (the 2-hour rule moves the renewal ~2 h earlier each day and about every 12 days it fell inside market hours)."""
    try:
        end = datetime.fromisoformat(expires_at).timestamp()
    except (TypeError, ValueError):
        return False
    ist = timezone(timedelta(hours=5, minutes=30))
    t = datetime.fromtimestamp(now, ist)
    if t.weekday() >= 5 or not (PREMARKET_FROM <= (t.hour, t.minute) < PREMARKET_TO):
        return False
    close = t.replace(hour=MARKET_END[0], minute=MARKET_END[1], second=0, microsecond=0).timestamp()
    return now < end <= close


def totp_only_refusal(detail):
    """B616: True when Dhan's refusal names the TOTP code and not the PIN (a bad code, not wrong secrets)."""
    d = str(detail or "").lower()
    return "totp" in d and "pin" not in d


def secrets_fingerprint(path):
    """Changes whenever the owner re-runs the installer; reveals nothing about the secrets."""
    try:
        st = os.stat(path)
        return "%d-%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def run_once(cfg, opener=None, now=None, force=False, sleep=time.sleep):
    """One keeper pass. Returns (exit_code, health dict). Never returns or prints a secret."""
    now = time.time() if now is None else now
    now_dt = datetime.fromtimestamp(now, timezone.utc)
    state = _load_json(cfg["state_file"])
    health = {"protocol": "dhan-token-keeper-v1", "checked_at": int(now), "source": "totp_generated",
              "profile_ok": False, "profile_http": None, "expires_at": None, "hours_left": None,
              "data_plan": None, "action": "none", "last_generate_at": state.get("last_generate_at"),
              "last_generate_result": state.get("last_generate_result"), "hold": False, "orders_sent": 0}
    token = _read(cfg["token_file"])
    prof = check_profile(token, cfg["client_id"], opener=opener, now=now_dt)
    health["profile_http"] = prof.get("http")
    need = force
    if prof["kind"] == "ok":
        health.update(profile_ok=True, expires_at=prof["expires_at"], data_plan=prof["data_plan"],
                      hours_left=_hours_left(prof["expires_at"], now))
        if health["hours_left"] is not None and health["hours_left"] < LOW_HOURS:
            need = True
        elif ends_in_market(prof["expires_at"], now):
            need = True                 # B610: make the day's token before 09:00 instead of mid-market
            health["detail"] = "pre-market renewal: token would end in market hours"
        else:
            stamp = _load_json(cfg["expiry_file"])
            if stamp.get("expires_at") != prof["expires_at"] or stamp.get("source") != "totp_generated":
                save_expiry_metadata(cfg["expiry_file"], prof["expires_at"], source="totp_generated")
    elif prof["kind"] in ("invalid", "wrong_account"):
        need = True
        health["detail"] = prof.get("detail")
    else:
        health.update(action="unreachable", detail=prof.get("detail"))
    if not need:
        return 0, health

    fp = secrets_fingerprint(cfg["secrets_file"])
    if state.get("hold_fingerprint") and state.get("hold_fingerprint") == fp:
        health.update(action="hold", hold=True,
                      detail="Dhan refused the PIN/TOTP earlier - not trying again until the installer is re-run")
        return 3, health
    last = state.get("last_generate_at") or 0
    if not force and now - float(last) < COOLDOWN:
        health["action"] = "cooldown"
        return 0, health
    if not (cfg.get("pin") and cfg.get("totp_secret")):
        health.update(action="no_secrets", detail="PIN/TOTP not installed on the server")
        return 4, health

    new, info = generate_token(cfg["client_id"], cfg["pin"], cfg["totp_secret"], opener=opener, sleep=sleep,
                               at=None if opener is None else now)
    state["last_generate_at"] = int(now)
    result = {"at": int(now), "ok": False, "http": info.get("http"), "detail": info.get("detail")}
    if new is not None:
        check = check_profile(new, cfg["client_id"], opener=opener, now=now_dt)
        if check["kind"] == "ok":
            _atomic_write(cfg["token_file"], new + "\n")
            save_expiry_metadata(cfg["expiry_file"], check["expires_at"], source="totp_generated")
            result.update(ok=True, detail="new token verified with Dhan profile")
            state.pop("hold_fingerprint", None)
            state.pop("totp_refusals", None)
            health.update(profile_ok=True, profile_http=200, expires_at=check["expires_at"],
                          hours_left=_hours_left(check["expires_at"], now), data_plan=check["data_plan"],
                          action="generated", detail=None)
        else:
            result["detail"] = "new token failed the profile check (%s)" % check["kind"]
            health["action"] = "generate_failed"
    else:
        health["action"] = "generate_failed"
        if info.get("refused"):
            day = datetime.fromtimestamp(now, IST_TZ).strftime("%Y-%m-%d")
            tr = state.get("totp_refusals") if isinstance(state.get("totp_refusals"), dict) else {}
            n = (int(tr.get("n") or 0) if tr.get("day") == day else 0) + 1
            state["totp_refusals"] = {"day": day, "n": n}
            if totp_only_refusal(info.get("detail")) and n < TOTP_TRIES_DAY:
                result["detail"] = "%s - TOTP %d/%d today, trying again in 10 min with a fresh code" % (
                    info.get("detail"), n, TOTP_TRIES_DAY)
            else:
                state["hold_fingerprint"] = fp
                health["hold"] = True
    del new
    if not result["ok"]:
        health["detail"] = result["detail"]     # the generate answer, not the old token's profile answer
    state["last_generate_result"] = result
    health.update(last_generate_at=state["last_generate_at"], last_generate_result=result)
    _atomic_write(cfg["state_file"], json.dumps(state, sort_keys=True) + "\n")
    return (0 if result["ok"] else 1), health


def _owner(name):
    if not name:
        return None
    import pwd
    p = pwd.getpwnam(name)
    return (p.pw_uid, p.pw_gid)


def main(argv=None):
    ap = argparse.ArgumentParser(description="BOT KING Dhan token keeper (B531)")
    ap.add_argument("--token-file", default="/etc/bot-king/dhan-token")
    ap.add_argument("--expiry-file", default="/etc/bot-king/dhan-expiry.json")
    ap.add_argument("--state-file", default="/etc/bot-king/dhan-token-keeper.state")
    ap.add_argument("--secrets-file", default="/etc/bot-king/dhan-totp-keeper.env")
    ap.add_argument("--health-file", default="/home/opc/botking-clone-v2-private/dhan-token-health.json")
    ap.add_argument("--health-owner", default="opc")
    ap.add_argument("--force-generate", action="store_true")
    a = ap.parse_args(argv)
    cfg = {"token_file": a.token_file, "expiry_file": a.expiry_file, "state_file": a.state_file,
           "secrets_file": a.secrets_file, "client_id": os.environ.get("DHAN_CLIENT_ID", "").strip(),
           "pin": os.environ.get("DHAN_PIN", "").strip(), "totp_secret": os.environ.get("DHAN_TOTP_SECRET", "").strip()}
    if not re.fullmatch(r"[0-9]{5,15}", cfg["client_id"]):
        print("KEEPER_BLOCKED: Dhan client id missing")
        return 2
    try:
        code, health = run_once(cfg, force=a.force_generate)
    except (OSError, ValueError) as e:
        print("KEEPER_ERROR:", type(e).__name__, _clean(e, cfg["pin"], cfg["totp_secret"]))
        return 1
    finally:
        cfg["pin"] = cfg["totp_secret"] = ""
    try:
        if a.health_file and os.path.isdir(os.path.dirname(a.health_file)):
            _atomic_write(a.health_file, json.dumps(health, sort_keys=True, ensure_ascii=False) + "\n",
                          owner=_owner(a.health_owner))
    except (OSError, KeyError):
        pass
    gen = health.get("last_generate_result") or {}
    print("KEEPER %s • profile_ok=%s http=%s • valid till %s (%s h left) • data plan %s • last generate: %s" % (
        health["action"].upper(), health["profile_ok"], health["profile_http"], health["expires_at"] or "?",
        health["hours_left"] if health["hours_left"] is not None else "?", health["data_plan"] or "?",
        ("ok" if gen.get("ok") else "failed http=%s %s" % (gen.get("http"), gen.get("detail"))) if gen else "never"))
    if health.get("detail") and health["action"] != "generated":
        print("detail:", health["detail"])
    return code


if __name__ == "__main__":
    sys.exit(main())
