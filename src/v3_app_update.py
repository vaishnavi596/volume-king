"""B298: in-app update check against public GitHub Releases. Pure logic (no flet); display + download link only.
Release tag convention: '<role>-v<version>' (e.g. master-v2.3.271); APK asset name ends with '.apk'.
Nothing here touches orders, votes or server data."""
import json
import urllib.request

REPO = "vaishnavi596/volume-king"
API = "https://api.github.com/repos/%s/releases?per_page=30" % REPO


def parse_version(text):
    """'v2.3.271' / '2.3.271' -> (2, 3, 271); anything unreadable -> None."""
    s = str(text or "").strip().lower().lstrip("v")
    parts = s.split(".")
    if not parts or any(not p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def pick_release(releases, role, current):
    """Newest release for this app role that is newer than `current` and has an APK; else None."""
    cur = parse_version(current)
    best = None
    for rel in releases or []:
        if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
            continue
        tag = str(rel.get("tag_name") or "")
        prefix = role + "-v"
        if not tag.lower().startswith(prefix):
            continue
        ver = parse_version(tag[len(prefix):])
        if ver is None:
            continue
        apk = next((a for a in rel.get("assets") or []
                    if str(a.get("name") or "").lower().endswith(".apk") and a.get("browser_download_url")), None)
        if apk is None:
            continue
        if cur is not None and ver <= cur:
            continue
        if best is None or ver > best["ver"]:
            best = {"ver": ver, "version": ".".join(str(n) for n in ver), "url": apk["browser_download_url"],
                    "size_mb": round((apk.get("size") or 0) / 1048576, 1),
                    "notes": str(rel.get("body") or "").strip()[:600]}
    return best


def check(role, current, opener=None, timeout=10):
    """-> {'state': 'new'|'latest'|'error', ...}. Never raises."""
    try:
        req = urllib.request.Request(API, headers={"User-Agent": "BOT-KING-update-check", "Accept": "application/vnd.github+json"})
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
            data = json.loads(r.read(2_000_000).decode("utf-8", "replace"))
    except Exception as exc:
        return {"state": "error", "detail": type(exc).__name__}
    found = pick_release(data, role, current)
    return dict(found, state="new") if found else {"state": "latest"}


def status_text(res, current):
    st = (res or {}).get("state")
    if st == "new":
        return "नया वर्ज़न %s आया है (अभी v%s)" % (res.get("version"), current)
    if st == "latest":
        return "आपका ऐप नवीनतम है (v%s)" % current
    if st == "error":
        return "अपडेट जाँच नहीं हो सकी (%s) • इंटरनेट देखें" % res.get("detail", "")
    return "अपडेट जाँचा नहीं गया"
