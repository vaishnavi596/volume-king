"""B720 (owner 30 Dec 13:22 "वोट का परसेंटेज में विरोधाभास है, ऐसा क्यों?"): the words of the bot's weighted vote. "मंदी 100%" stood on two counted votes of seven;
the badge now says how many votes were counted. Words only, no rule."""


def good(vn):
    """The server's {"c": counted, "n": votes with a side, "x": against, "k": [names]} or None (an older server)."""
    if not isinstance(vn, dict):
        return None
    c, n = vn.get("c"), vn.get("n")
    if any(type(v) is not int for v in (c, n)) or not 0 < c <= n:
        return None
    return dict(vn, x=vn["x"] if type(vn.get("x")) is int else 0)


def short(vn):
    return " %d/%d वोट" % (vn["c"], vn["n"])


def thin(vn):
    """Not a strong side: fewer than half of the votes were counted, or as many votes point the other way."""
    return 2 * vn["c"] < vn["n"] or 2 * vn["x"] >= vn["n"]


def line(vn, d):
    vn = good(vn)
    if not vn or not d:
        return ""
    names = [str(k) for k in (vn.get("k") or [])][:4]
    out = "%d में %d वोट गिने" % (vn["n"], vn["c"]) + (" (%s)" % ", ".join(names) if names else "")
    if vn["n"] > vn["c"]:
        out += ", %d का भार 0" % (vn["n"] - vn["c"])
    return out + (" • %d उल्टी तरफ़" % vn["x"] if vn["x"] else "")
