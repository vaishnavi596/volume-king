"""Serialize preference writes without blocking Flet's event loop on native RPC."""
import asyncio
import copy
import json
import os
from pathlib import Path
from threading import RLock

def load_preferences(path,storage):
    disk={};native={}
    try:
        disk=json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(disk,dict):disk={}
    except (OSError,ValueError,TypeError):pass
    try:
        native=storage.get("bot_king_preferences")
        if not isinstance(native,dict):native={}
    except Exception:pass
    def revision(value):
        try:return max(0,int(value.get("_prefs_revision",0)))
        except (ValueError,TypeError,OverflowError):return 0
    result=dict(disk if revision(disk)>revision(native) else native or disk)
    result["_prefs_revision"]=revision(result)
    return result

class PreferenceWriter:
    DEBOUNCE_S=0.25;BACKOFF_S=2.0;BACKOFF_MAX_S=60.0;RETRY_MAX=5;LOG_EVERY_S=600.0
    def __init__(self,page,path,revision=0,on_error=None):
        self.page=page;self.path=Path(path);self.revision=revision
        self.on_error=on_error or (lambda exc:None)
        self.lock=RLock();self.pending=None;self.running=False
        self.status="Ready";self.disk_saved=False;self._last_log=-1e9
    def save(self,values):
        schedule=False
        with self.lock:
            self.revision+=1
            snapshot=copy.deepcopy(values)
            snapshot["_prefs_revision"]=self.revision
            self.disk_saved=False
            temp=self.path.with_name(self.path.name+".tmp")
            try:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                raw=json.dumps(snapshot,ensure_ascii=False,allow_nan=False)
                with temp.open("w",encoding="utf-8") as output:
                    output.write(raw);output.flush();os.fsync(output.fileno())
                os.replace(temp,self.path);self.disk_saved=True
            except (OSError,ValueError,TypeError) as exc:
                self.on_error(exc)
                try:temp.unlink(missing_ok=True)
                except OSError:pass
            if hasattr(self.page.client_storage,"set_async"):
                self.pending=snapshot;self.status="Saving native preferences..."
                if not self.running:self.running=True;schedule=True
            else:
                # Compatibility for synchronous test adapters, not the Android bridge.
                try:
                    result=self.page.client_storage.set("bot_king_preferences",snapshot)
                    if result is False:raise OSError("Native preference write rejected")
                    self.status="Preferences saved";return True
                except Exception as exc:
                    self.on_error(exc)
                    self.status="Local preferences saved" if self.disk_saved else "Preference save failed"
                    return self.disk_saved
        if schedule:
            try:self.page.run_task(self.flush)
            except Exception as exc:
                with self.lock:self.running=False
                self.on_error(exc);self.status="Local preferences saved" if self.disk_saved else "Preference save failed"
        return self.disk_saved
    async def flush(self):
        # B603 (owner 17 Dec, 'preferences TimeoutError'): a slow native bridge timed out again and again because every tap wrote at once.
        # Now: writes after the first one wait DEBOUNCE_S (taps in between are merged), a failed write is retried with a growing pause
        # (BACKOFF_S, doubled, at most BACKOFF_MAX_S, at most RETRY_MAX times - the disk copy is already saved), and the error log
        # gets one line per LOG_EVERY_S instead of one per tap.
        first=True;fails=0
        while True:
            if not first and self.DEBOUNCE_S>0:
                await asyncio.sleep(self.DEBOUNCE_S)
            first=False
            with self.lock:
                snapshot=self.pending;self.pending=None
                if snapshot is None:self.running=False;return
            try:
                result=await self.page.client_storage.set_async("bot_king_preferences",snapshot)
                if result is False:raise OSError("Native preference write rejected")
                self.status="Preferences saved";fails=0
            except Exception as exc:
                fails+=1
                self.status="Local preferences saved" if self.disk_saved else "Preference save failed"
                self._log_error(exc)
                if fails>self.RETRY_MAX:
                    continue
                with self.lock:
                    if self.pending is None:self.pending=snapshot   # retry the same values unless newer ones came
                await asyncio.sleep(min(self.BACKOFF_MAX_S,self.BACKOFF_S*(2**(fails-1))))
    def _log_error(self,exc):
        import time as _t
        now=_t.monotonic()
        if now-self._last_log>=self.LOG_EVERY_S:
            self._last_log=now
            self.on_error(exc)
