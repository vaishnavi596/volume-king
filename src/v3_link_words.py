"""B717 (owner 30 Dec 09:18, Home said "सर्वर जवाब नहीं • 62s" while the server was answering). Pure words, no Flet.

The phone reads the server's state once a minute (paper_heartbeat_poll: it looks every 7 s and reads when the last answer is 60 s old), so in good
health the age runs from 0 to about 75 s. The strip called everything from 60 s on "no answer". Now "no answer" is said only when the last read
really failed; a good answer that is merely late is called late.
"""
import os

LATE_S = 90   # 60 s between reads + 7 s until the next look + the read itself


def link_ok(reachable, age):
    return bool(reachable) and age is not None and age < LATE_S


def link_trouble(connected, reachable, age):
    if not connected:
        return "सर्वर नहीं जुड़ा"
    if age is None:
        return "सर्वर से पहला जवाब बाकी"
    if reachable:
        return "सर्वर: पिछला जवाब %ss पहले" % age
    return "सर्वर जवाब नहीं • %ss" % age


def stall_frames(stack, keep=6):
    """The innermost frames of a stall. Python's copy.py calls itself for every level of the data, so a long copy filled all six places and the
    log never named the caller (30 Dec 09:18:22, page 4). One copy.py frame is kept; the rest of the places go to who asked for it."""
    out = []
    for f in reversed(list(stack)):
        copying = os.path.basename(f.filename) == "copy.py"
        if copying and out and os.path.basename(out[-1].filename) == "copy.py":
            continue
        out.append(f)
        if len(out) == keep:
            break
    return list(reversed(out))
