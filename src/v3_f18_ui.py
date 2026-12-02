"""B299: pure text for the Home '12 फ़िल्टर • 9:20' card (no flet). Display only - nothing here is a vote."""
LEAN = {"BULL": "तेज़ी", "BEAR": "मंदी", "NONE": "साफ़ नहीं"}
GRADE = {"STRONG": "मज़बूत", "MID": "मध्यम", "NONE": "कमज़ोर"}
MARK = {1: "↑", -1: "↓", 0: "·", None: "—"}


def head_line(name, r):
    if not r:
        return "%s: 9:20 लॉक अभी नहीं" % name
    side = max(r.get("bull", 0), r.get("bear", 0))
    total = int(r.get("total") or len(r.get("ind") or {}) or 12)
    return "%s • %s (%s) • %d/%d पास • %d में डेटा नहीं" % (
        name, LEAN.get(r.get("lean"), "—"), GRADE.get(r.get("grade"), "—"), side, total, total - int(r.get("computed", 0)))


def mark_line(r, labels):
    """'OI↑ PCR↓ Pivot↑ …' for the indicators that have data, then the ones without."""
    if not r:
        return ""
    ind = r.get("ind") or {}
    have = ["%s%s" % (lbl, MARK.get(ind.get(k), "—")) for k, lbl in labels if ind.get(k) is not None]
    miss = [lbl for k, lbl in labels if ind.get(k) is None]
    return " ".join(have) + ("\nडेटा नहीं: " + ", ".join(miss) if miss else "")


def week_line(snap):
    w = [x for x in (snap or {}).get("week", []) if x.get("total")]
    return ("पिछले दिन: " + " • ".join("%s %d/%d" % (x["day"][5:], x["hits"], x["total"]) for x in w)) if w else ""
