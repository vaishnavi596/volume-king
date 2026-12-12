"""B345: in-app APK download (progress + size/zip check) and the tiny native helper bridge (install + clean exit).
Pure helpers except bridge_class(ft). The native control exists only in APKs built with flutter_ext/botking_installer
(version >= MIN_NATIVE); on older APKs native_ok() is False and the app keeps the browser download button."""
import hashlib
import os
import tempfile
import urllib.request
import zipfile

MIN_NATIVE = (2, 3, 345)
MIN_RESTART = (2, 4, 0)   # B550: APKs from 2.4.0 reopen themselves after "apply now" (native relaunch)


def _vt(text):
    parts = str(text or "").strip().lower().lstrip("v").split(".")
    if not parts or any(not p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def native_ok(app_version):
    v = _vt(app_version)
    return bool(v and v >= MIN_NATIVE)


def restart_ok(app_version):
    v = _vt(app_version)
    return bool(v and v >= MIN_RESTART)


def storage_dir():
    base = os.environ.get("FLET_APP_STORAGE_TEMP") or tempfile.gettempdir()
    d = os.path.join(base, "botking-update")
    os.makedirs(d, exist_ok=True)
    return d


def check_apk(path, expected_size=0):
    """Raise when the file cannot be a complete APK."""
    size = os.path.getsize(path)
    if size < 1_000_000:
        raise IOError("फ़ाइल बहुत छोटी है")
    if expected_size and size != expected_size:
        raise IOError("अधूरा डाउनलोड")
    with zipfile.ZipFile(path) as z:
        if "AndroidManifest.xml" not in z.namelist():
            raise IOError("APK नहीं है")
    return True


def download_apk(url, dest_dir=None, progress=None, expected_size=0, timeout=30, opener=None):
    """-> (path, sha256). Streams to a .part file, checks it, then renames. Raises on any problem."""
    d = dest_dir or storage_dir()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "botking-update.apk")
    tmp = path + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "BOT-KING-update"})
    h = hashlib.sha256()
    done = 0
    try:
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or expected_size or 0)
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        check_apk(tmp, total or expected_size)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return path, h.hexdigest()


_CLASS = []


def bridge_class(ft):
    """The Python half of the native helper (a non-visual control added to page.overlay)."""
    if _CLASS:
        return _CLASS[0]

    class BotKingInstaller(ft.Control):
        def _get_control_name(self):
            return "botking_installer"

        def install(self, path, wait_timeout=30):
            return str(self.invoke_method("install", {"path": path}, wait_for_result=True, wait_timeout=wait_timeout))

        def exit_app(self):
            self.invoke_method("exit")

        def restart_app(self, wait_timeout=6):
            """B550: close and reopen the app (a fresh start applies staged OTA code). -> 'ok' or a reason."""
            return str(self.invoke_method("restart", wait_for_result=True, wait_timeout=wait_timeout))

    _CLASS.append(BotKingInstaller)
    return BotKingInstaller
