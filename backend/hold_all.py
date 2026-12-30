"""B726 (owner 30 Dec: in the picture of Home, "सब नए सौदे रोकें"): ONE press stops every NEW paper trade (rules 1, 2, 3, 5, 6, 7, 8, 10 to 13), a second press lets them go on.

Starts OFF: nothing changes until the owner presses. Open trades keep their stop, target and time; the record-only lines go on, so no data is lost. Not in it: "शेयर रखो" (changes four times
a year), Demo (Delta's play money, own switches) and the owner's own trades by hand. One small file in the private folder; the gateway writes it, the crypto service reads it."""
import json
import os
import threading
import time

FILE = "hold-all.json"


class HoldAll:
    def __init__(self, folder, clock=time.time, every=1.0):
        self.path, self.clock, self.every = os.path.join(folder, FILE), clock, every
        self.lock, self.s, self.sig, self.looked = threading.Lock(), {"on": False, "at": None, "log": []}, None, 0.0

    def _load(self):
        """Looks at the file at most once a second and reads it only when it changed. A file that cannot be read leaves the last known word."""
        now = time.monotonic()
        if self.looked and now - self.looked < self.every:
            return
        self.looked = now
        try:
            st = os.stat(self.path)
        except OSError:
            return
        sig = (st.st_mtime_ns, st.st_size)
        if sig == self.sig:
            return
        try:
            with open(self.path, encoding="utf-8") as fh:
                got = json.load(fh)
            if isinstance(got, dict) and isinstance(got.get("on"), bool):
                self.s, self.sig = got, sig
        except (OSError, ValueError):
            pass

    def on(self):
        self._load()
        return self.s["on"]

    def view(self):
        self._load()
        return {"on": self.s["on"], "at": self.s.get("at")}

    def set(self, on):
        if not isinstance(on, bool):
            raise ValueError("रोकें / चालू सही नहीं")
        with self.lock:
            self.looked = 0.0
            self._load()
            if on != self.s["on"]:
                now = int(self.clock())
                new = {"on": on, "at": now, "log": (self.s.get("log") or [])[-199:] + [[now, int(on)]]}   # which hours were stopped, for the studies
                tmp = "%s.%d.tmp" % (self.path, os.getpid())
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(new, fh)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, self.path)
                self.s, self.looked = new, 0.0
        return self.view()
