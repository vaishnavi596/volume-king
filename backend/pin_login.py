"""B287 mobile + 6-digit PIN login (server only; pure Python + one JSON file; no network, no orders).

The owner sets a PIN once while holding the master key (SSK). Later installs sign in with mobile + PIN and receive a
revocable SESSION key (master role) - the SSK itself is never returned. Only scrypt hashes of PINs and SHA-256 hashes
of session keys are stored. Wrong PINs lock a mobile (5 tries -> 30 min, doubling each time, max 24 h) and a global
limiter slows guessing across mobiles. Unknown mobiles cost the same time as known ones."""
import hashlib
import json
import os
import secrets
import tempfile
import threading
import time

SESSION_PREFIX = "bks_"
PIN_LENGTH = 6
MAX_MOBILES = 3
MAX_SESSIONS = 8
TRIES_BEFORE_LOCK = 5
BASE_LOCK_SECONDS = 1800
MAX_LOCK_SECONDS = 86400
GLOBAL_WINDOW_SECONDS = 3600
GLOBAL_MAX_FAILS = 30
SAVE_EVERY_SECONDS = 60
_SCRYPT = dict(n=2 ** 14, r=8, p=1, dklen=32)


class PinLocked(Exception):
    def __init__(self, seconds):
        super().__init__("locked")
        self.seconds = int(seconds)


class PinInvalid(Exception):
    pass


def clean_mobile(value):
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if len(digits) == 10 else None


def clean_pin(value):
    text = str(value or "").strip()
    return text if len(text) == PIN_LENGTH and text.isdigit() and text.isascii() else None


def _skey(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _mid(mobile):
    return hashlib.sha256(("botking-pin|" + mobile).encode("utf-8")).hexdigest()[:24]


def _kdf(pin, salt):
    return hashlib.scrypt(pin.encode("utf-8"), salt=salt, **_SCRYPT).hex()


class PinVault:
    def __init__(self, path, clock=time.time):
        self.path = path
        self.clock = clock
        self.lock = threading.Lock()
        self.users = {}       # mobile-hash -> {salt, hash, fails, locked_until, locks}
        self.sessions = {}    # id -> {mobile, name, key_hash, created, last_seen, enabled}
        self.global_fails = []
        self._dirty_at = 0.0
        self._dummy = os.urandom(16)
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            self.users = {k: v for k, v in (data.get("users") or {}).items() if isinstance(v, dict) and "hash" in v and "salt" in v}
            self.sessions = {k: v for k, v in (data.get("sessions") or {}).items() if isinstance(v, dict) and "key_hash" in v}

    def _save(self):
        directory = os.path.dirname(self.path) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".pin-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"users": self.users, "sessions": self.sessions}, fh)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        self._dirty_at = self.clock()

    def set_pin(self, mobile, pin):
        """Master action: create or reset a PIN. A reset signs that mobile's sessions out."""
        m, p = clean_mobile(mobile), clean_pin(pin)
        if m is None or p is None:
            raise PinInvalid("mobile must be 10 digits and PIN exactly 6 digits")
        if len(set(p)) == 1 or p in ("123456", "654321", "012345"):
            raise PinInvalid("PIN too easy")
        with self.lock:
            mid = _mid(m)
            if mid not in self.users and len(self.users) >= MAX_MOBILES:
                raise PinInvalid("mobile limit reached")
            salt = os.urandom(16)
            self.users[mid] = {"salt": salt.hex(), "hash": _kdf(p, salt), "tail": m[-4:], "fails": 0, "locked_until": 0, "locks": 0}
            self.sessions = {i: s for i, s in self.sessions.items() if s.get("mobile") != mid}
            self._save()
        return {"mobile_tail": m[-4:]}

    def login(self, mobile, pin, name="Phone"):
        now = self.clock()
        m, p = clean_mobile(mobile), clean_pin(pin)
        with self.lock:
            self.global_fails = [t for t in self.global_fails if now - t < GLOBAL_WINDOW_SECONDS]
            if len(self.global_fails) >= GLOBAL_MAX_FAILS:
                raise PinLocked(GLOBAL_WINDOW_SECONDS - (now - self.global_fails[0]))
            mid = _mid(m) if m else None
            user = self.users.get(mid) if m else None
            if user and user.get("locked_until", 0) > now:
                raise PinLocked(user["locked_until"] - now)
            salt = bytes.fromhex(user["salt"]) if user else self._dummy
        digest = _kdf(p or "000000", salt)            # same cost for every outcome
        with self.lock:
            ok = bool(user and p and secrets.compare_digest(digest, user["hash"]))
            if not ok:
                self.global_fails.append(now)
                if user:
                    user["fails"] = user.get("fails", 0) + 1
                    if user["fails"] >= TRIES_BEFORE_LOCK:
                        user["locks"] = user.get("locks", 0) + 1
                        user["fails"] = 0
                        user["locked_until"] = now + min(MAX_LOCK_SECONDS, BASE_LOCK_SECONDS * 2 ** (user["locks"] - 1))
                    self._save()
                return None
            user["fails"] = 0
            user["locks"] = 0
            user["locked_until"] = 0
            if len(self.sessions) >= MAX_SESSIONS:
                oldest = min(self.sessions, key=lambda i: self.sessions[i].get("last_seen") or self.sessions[i].get("created") or 0)
                del self.sessions[oldest]
            sid = secrets.token_hex(4)
            key = SESSION_PREFIX + secrets.token_urlsafe(30)
            clean = " ".join(str(name or "").split())[:24] or "Phone"
            self.sessions[sid] = {"mobile": mid, "tail": m[-4:], "name": "".join(c for c in clean if c.isprintable()) or "Phone", "key_hash": _skey(key),
                                  "created": int(now), "last_seen": None, "enabled": True}
            self._save()
            return {"session_id": sid, "key": key, "role": "master"}

    def check(self, key):
        """Valid enabled session key -> its record, else None."""
        if not isinstance(key, str) or not key.startswith(SESSION_PREFIX) or len(key) > 128:
            return None
        digest = _skey(key)
        with self.lock:
            for sid, s in self.sessions.items():
                if secrets.compare_digest(s["key_hash"], digest):
                    if not s.get("enabled", True):
                        return None
                    now = self.clock()
                    s["last_seen"] = int(now)
                    if now - self._dirty_at >= SAVE_EVERY_SECONDS:
                        self._save()
                    return dict(s, id=sid)
        return None

    def listing(self):
        with self.lock:
            return {"mobiles": ["******" + u.get("tail", "") for _, u in sorted(self.users.items())],
                    "sessions": [{"id": i, "name": s.get("name"), "mobile_tail": s.get("tail", ""), "created": s.get("created"),
                                  "last_seen": s.get("last_seen")} for i, s in sorted(self.sessions.items(), key=lambda kv: kv[1].get("created") or 0)]}

    def revoke(self, session_id):
        with self.lock:
            if session_id not in self.sessions:
                raise KeyError(session_id)
            del self.sessions[session_id]
            self._save()

    def remove_mobile(self, mobile):
        m = clean_mobile(mobile)
        mid = _mid(m) if m else None
        with self.lock:
            if mid not in self.users:
                raise KeyError(mobile)
            del self.users[mid]
            self.sessions = {i: s for i, s in self.sessions.items() if s.get("mobile") != mid}
            self._save()
