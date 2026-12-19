"""B290 server-control helper: pure text/state maths for the MASTER server buttons (no UI, no network).

One job at a time: while a request is queued or running every button is locked, the pressed one is highlighted, and the phone keeps
waiting (no give-up after 2 min). Opening the app later shows the last result or the job that is still running."""
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
POLL_SECONDS = 5
MAX_WAIT_SECONDS = 40 * 60

LABELS = {"status": "स्थिति देखें", "update_now": "अभी अपडेट", "restart_runner": "रनर रीस्टार्ट", "restart_gateway": "गेटवे रीस्टार्ट",
          "restart_all": "दोनों रीस्टार्ट", "log_runner": "रनर लॉग", "log_gateway": "गेटवे लॉग", "log_updater": "अपडेटर लॉग", "replay_now": "रीप्ले अभी"}


def label(action):
    return LABELS.get(str(action), str(action or "काम"))


def clock_text(seconds):
    s = max(0, int(seconds))
    return "%d:%02d" % (s // 60, s % 60)


def ist_hm(epoch):
    try:
        return datetime.fromtimestamp(float(epoch), IST).strftime("%d %b %H:%M IST")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def phase(got, rid):
    """'done' | 'queued' | 'running' | 'unknown' for the request we sent (got = result route answer)."""
    if not isinstance(got, dict) or not got:
        return "unknown"
    if got.get("id") == rid and got.get("ok") is not None and not got.get("pending"):
        return "done"
    if got.get("pending"):
        return "queued"
    return "running"


def waiting_text(action, ph, elapsed, got=None):
    head = "⏳ " if ph == "queued" else "⚙ "
    what = "सर्वर के उठाने का इंतज़ार (हर मिनट देखता है)" if ph == "queued" else "सर्वर पर चल रहा है"
    if ph == "unknown":
        head, what = "⏳ ", "सर्वर से संपर्क हो नहीं पा रहा — कोशिश जारी है"
    out = "%s%s • %s • %s" % (head, label(action), what, clock_text(elapsed))
    if ph == "running" and isinstance(got, dict) and got.get("running_action") and got.get("running_action") != action:
        out += "\nसर्वर अभी %s चला रहा है" % label(got.get("running_action"))
    if elapsed >= 120:
        out += "\nअपडेट/रीप्ले में 5–25 मिनट लग सकते हैं। आप ऐप बंद कर सकते हैं — दोबारा खोलने पर यहीं नतीजा दिखेगा। तब तक दूसरा बटन बंद है।"
    return out


# B622c (owner 19 Dec): the server's fixed English one-liners shown in Hindi on the phone (logs and status tables stay as they are)
HINDI = {
    "update check started - see updater status": "अपडेट की जाँच शुरू हुई • नतीजा अपडेटर स्थिति में",
    "gateway restart started (back in ~10 s)": "गेटवे रीस्टार्ट शुरू (~10 सेकंड में वापस)",
    "restarting runner and gateway (~15 s)": "रनर और गेटवे रीस्टार्ट हो रहे हैं (~15 सेकंड)",
    "replay started (takes ~5 min)": "रीप्ले शुरू (~5 मिनट)",
    "restart_runner refused: it already ran in the last 15 minutes (market hours)": "रनर रीस्टार्ट नहीं हुआ: बाज़ार में 15 मिनट में एक बार ही",
    "restart_gateway refused: it already ran in the last 15 minutes (market hours)": "गेटवे रीस्टार्ट नहीं हुआ: बाज़ार में 15 मिनट में एक बार ही",
    "token_retry refused: it already ran in the last 6 hours (a wrong PIN too often can lock the Dhan account)": "टोकन दोबारा नहीं बना: 6 घंटे में एक बार ही (बार-बार गलत PIN से Dhan खाता बंद हो सकता है)",
    "O box: chain only from now (live O off)": "O बॉक्स: अब सिर्फ़ चेन से (लाइव O बंद)",
    "O box: live O on (chain stays as backup)": "O बॉक्स: लाइव O चालू (चेन बैकअप में)",
    "could not switch": "बदल नहीं पाया",
    "full backup started - files in 4g-ai-memory/server-backup/ within ~2 min": "पूरा बैकअप शुरू • ~2 मिनट में 4g-ai-memory/server-backup/ में",
    "request older than 30 min - not run (send it again with a fresh time)": "अनुरोध 30 मिनट से पुराना था, नहीं चला • दोबारा भेजें",
    "unknown action": "अनजान काम",
}


def hindi_text(text):
    t = str(text or "")
    return HINDI.get(t.strip(), t)


def done_text(action, got):
    return ("✅ " if got.get("ok") else "❌ ") + label(action) + "\n" + hindi_text(got.get("text", ""))[:2500]


def refusal_text(res):
    """Text for a request the server did not accept; (text, server_is_busy)."""
    reason = str((res or {}).get("reason", "UNAVAILABLE"))
    detail = str((res or {}).get("detail", ""))
    if reason == "HTTP_403":
        return "यह सिर्फ़ MASTER फ़ोन से चलता है", False
    if reason == "HTTP_409":
        if detail.startswith("BUSY_RUNNING"):
            act = detail.split(":", 1)[1] if ":" in detail else ""
            return "सर्वर पर अभी %s चल रहा है — वह खत्म होने पर ही अगला बटन चलेगा" % label(act), True
        return "पिछला अनुरोध सर्वर ने अभी उठाया नहीं — उसका जवाब आने दें", True
    return "अनुरोध नहीं गया: %s %s" % (reason, detail), False


def last_text(got):
    """What to show when the Settings page is opened and nothing is running: the last result with its time."""
    if not isinstance(got, dict) or not got.get("action") or got.get("ok") is None or not got.get("id"):
        return ""
    when = ist_hm(got.get("at"))
    try:
        old = time.time() - float(got.get("at")) > 6 * 3600   # B622c: an old result says so
    except (TypeError, ValueError):
        old = False
    return "पिछला नतीजा%s%s\n%s" % (" • " + when if when else "", " • पुराना" if old else "", done_text(got.get("action"), got))


def busy_now(got):
    """True if the server says a request waits or a job runs."""
    return bool(isinstance(got, dict) and (got.get("pending") or got.get("running")))


def idle_since(started, now=None):
    return (now or time.time()) - started


PAPER_REFUSALS = {"DAILY_LOSS_LIMIT": "आज का अधिकतम घाटा पूरा हो गया • आज नया पेपर ऑर्डर बंद (कल खुलेगा)"}


def paper_refusal(res):
    """B295: plain Hindi for a server paper-order refusal; other details pass through unchanged."""
    d = str((res or {}).get("detail") or (res or {}).get("reason") or "")
    return PAPER_REFUSALS.get(d, d)
