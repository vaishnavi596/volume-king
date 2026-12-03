"""B326: code updates without a new APK (stdlib only, never imported by anything that can fail).

The CI publishes a gate-verified bundle of src/*.py as release `ota-latest` (manifest.json + bundle.zip).
At start the app (1) promotes a bundle staged earlier, (2) puts it first on sys.path so patched modules win,
(3) later downloads a newer bundle in the background and stages it for the next start.
Safety: every file is checked against the manifest hash; a bundle older than the installed APK is ignored;
a start that never reached "ok" twice in a row, or an import error, switches the bundle off (bundled code is used).
Nothing here touches orders, votes or the server."""
import hashlib
import io
import json
import os
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://github.com/vaishnavi596/volume-king/releases/download/ota-latest/"
MAX_BAD_STARTS = 5   # B345 (APK-only): was 2 - quick close/reopen cycles switched the OTA code off
EXCLUDE = {"ota_boot.py", "_build_version.py", "_build_role.py"}


def data_dir():
    supplied = os.environ.get("FLET_APP_STORAGE_DATA")
    root = Path(supplied) if supplied else Path.home() / ".bot_king"
    return root / "ota"


def _vt(text):
    try:
        return tuple(int(p) for p in str(text).strip().lower().lstrip("v").split("."))
    except (ValueError, TypeError):
        return None


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _write(path, obj):
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    os.replace(tmp, path)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _bundle_ok(code_dir, meta):
    files = (meta or {}).get("files")
    if not isinstance(files, dict) or not files:
        return False
    for name, digest in files.items():
        if "/" in name or "\\" in name or not name.endswith(".py") or name in EXCLUDE:
            return False
        try:
            if _sha((Path(code_dir) / name).read_bytes()) != digest:
                return False
        except OSError:
            return False
    return True


def installed_version():
    try:
        from _build_version import BUILD_VERSION
        return BUILD_VERSION
    except Exception:
        return ""


def _promote(root):
    """A staged bundle (downloaded last run) becomes the active one."""
    nxt, cur = root / "next", root / "code"
    meta = _read(root / "next.json")
    if not nxt.is_dir() or not isinstance(meta, dict):
        return
    if _bundle_ok(nxt, meta):
        if cur.exists():
            shutil.rmtree(cur, ignore_errors=True)
        os.replace(nxt, cur)
        _write(root / "meta.json", meta)
        _write(root / "boot.json", {"bad": 0, "ok": True})
    else:
        shutil.rmtree(nxt, ignore_errors=True)
    try:
        os.remove(root / "next.json")
    except OSError:
        pass


def _quarantine(root, why):
    try:
        shutil.rmtree(root / "code", ignore_errors=True)
        for n in ("meta.json",):
            try:
                os.remove(root / n)
            except OSError:
                pass
        _write(root / "last_error.json", {"at": int(time.time()), "why": str(why)[:300]})
    except Exception:
        pass


STATE = {"active": False, "ota": 0, "sha": "", "dir": None, "why": ""}


def prepare():
    """Call first thing at start. Returns True when a bundle is active (its modules are first on sys.path)."""
    try:
        root = data_dir()
        root.mkdir(parents=True, exist_ok=True)
        _promote(root)
        meta = _read(root / "meta.json")
        code = root / "code"
        if not isinstance(meta, dict) or not code.is_dir():
            return False
        base, mine = _vt(installed_version()), _vt(meta.get("version"))
        if base and (not mine or mine < base):          # a newer APK was installed: the old bundle is obsolete
            _quarantine(root, "obsolete")
            return False
        need = _vt(meta.get("base_min"))
        if need and base and base < need:
            return False
        boot = _read(root / "boot.json") or {}
        if boot.get("bad", 0) >= MAX_BAD_STARTS:
            _quarantine(root, "start did not finish twice")
            STATE["why"] = "बंद: दो बार शुरू नहीं हुआ"
            return False
        if not _bundle_ok(code, meta):
            _quarantine(root, "hash mismatch")
            return False
        _write(root / "boot.json", {"bad": boot.get("bad", 0) + 1, "ok": False})
        sys.path.insert(0, str(code))
        STATE.update({"active": True, "ota": meta.get("ota", 0), "sha": str(meta.get("sha", ""))[:7], "dir": str(code)})
        return True
    except Exception:
        return False


def patched_main_source():
    if STATE["active"] and STATE["dir"]:
        p = Path(STATE["dir"]) / "main.py"
        if p.is_file():
            return p.read_text(encoding="utf-8")
    return None


def fail(why):
    """Patched code broke while starting: switch it off, bundled code is used from now on."""
    try:
        root = data_dir()
        if STATE["dir"] in sys.path:
            sys.path.remove(STATE["dir"])
        _quarantine(root, why)
        STATE["active"] = False
        STATE["why"] = "बंद: " + str(why)[:80]
    except Exception:
        pass


def mark_ok():
    """Called once the app has stayed up and drawn its page."""
    try:
        _write(data_dir() / "boot.json", {"bad": 0, "ok": True})
    except Exception:
        pass


def label():
    if STATE["active"]:
        return "+कोड%s" % STATE["ota"]
    return ""


def status():
    root = data_dir()
    cur = _read(root / "meta.json") or {}
    nxt = _read(root / "next.json") or {}
    if STATE["active"]:
        base = "कोड-अपडेट %s (%s) चालू" % (STATE["ota"], STATE["sha"])
    else:
        base = "कोड-अपडेट बंद • APK का अपना कोड" + ((" • " + STATE["why"]) if STATE["why"] else "")
    if nxt:
        base += " • नया कोड %s तैयार — ऐप दोबारा खोलें" % nxt.get("ota", "?")
    return base


def check_and_stage(opener=None, timeout=25):
    """Background step: fetch manifest, download + verify + stage a newer bundle. Never raises. -> short state text."""
    try:
        root = data_dir()
        root.mkdir(parents=True, exist_ok=True)
        op = opener or urllib.request.urlopen

        def get(url, limit):
            req = urllib.request.Request(url, headers={"User-Agent": "BOT-KING-ota"})
            with op(req, timeout=timeout) as r:
                return r.read(limit)
        man = json.loads(get(BASE + "manifest.json", 400_000).decode("utf-8"))
        if not isinstance(man, dict) or not isinstance(man.get("files"), dict):
            return "manifest खराब"
        base, ver = _vt(installed_version()), _vt(man.get("version"))
        if base and (not ver or ver < base):
            return "बंडल APK से पुराना"
        need = _vt(man.get("base_min"))
        if need and base and base < need:
            return "नया APK चाहिए"
        cur = _read(root / "meta.json") or {}
        nxt = _read(root / "next.json") or {}
        if man.get("sha") in (cur.get("sha"), nxt.get("sha")):
            return "कोड ताज़ा"
        raw = get(BASE + "bundle.zip", 20_000_000)
        if _sha(raw) != man.get("zip_sha256"):
            return "बंडल की जाँच फेल"
        stage = root / "next"
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            for name in man["files"]:
                if "/" in name or "\\" in name or not name.endswith(".py") or name in EXCLUDE:
                    shutil.rmtree(stage, ignore_errors=True)
                    return "बंडल में अवैध फ़ाइल"
                (stage / name).write_bytes(zf.read(name))
        if not _bundle_ok(stage, man):
            shutil.rmtree(stage, ignore_errors=True)
            return "फ़ाइल हैश मेल नहीं"
        _write(root / "next.json", man)
        return "नया कोड %s तैयार" % man.get("ota", "?")
    except Exception as exc:
        return "जाँच नहीं हो सकी (%s)" % type(exc).__name__
