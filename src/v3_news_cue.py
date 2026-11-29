"""Pure headline-cue helpers shared by the phone and the server runner (display context only, never a vote)."""
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import timezone

NEWS_QUERIES = {"NIFTY": "Nifty India markets", "BANKNIFTY": "Indian bank stocks", "SENSEX": "Sensex India markets"}
_POSITIVE = ("profit rises", "profit jumps", "profit surges", "raises guidance", "record profit", "wins contract",
             "upgrade", "beats estimates", "loss narrows", "rally", "rallies", "surges", "record high", "gains",
             # B266: wider list; a phrase must match as whole words, rumour/uncertainty words still skip the headline
             "rises", "jumps", "climbs", "soars", "all-time high", "52-week high", "outperform", "buy rating",
             "raises target", "target raised", "strong results", "strong q", "bags order", "bags contract",
             "wins order", "order win", "bullish", "positive outlook", "profit up", "profit grows", "profit climbs",
             "net profit up", "revenue up", "top gainer", "buyback", "turnaround", "stake hike",
             # B284: more common wire phrasing (singular/other forms); still whole words, still skipped when a rumour word is present
             "surge", "jump", "rise", "climb", "gain", "advances", "extends gains", "hits record", "hits high", "record revenue",
             "profit beats", "beats", "upgrades", "upgraded", "order inflow", "bags orders", "wins orders", "dividend", "bonus issue",
             "approval", "approved", "strong demand", "strong growth", "growth", "expansion", "stake buy", "buys stake", "upbeat")
_NEGATIVE = ("profit falls", "profit drops", "cuts guidance", "fraud", "downgrade", "misses estimates", "loss widens",
             "default on", "sell-off", "selloff", "slumps", "plunges", "tumbles", "crash",
             "falls", "drops", "declines", "slips", "sinks", "hits low", "52-week low", "bearish", "sell rating",
             "cuts target", "target cut", "weak results", "profit down", "net profit falls", "profit slumps",
             "revenue falls", "penalty", "probe", "raid", "lawsuit", "resigns", "top loser", "negative outlook",
             "tax demand", "stake sale", "outflow", "outflows",
             # B284
             "fall", "drop", "decline", "slip", "slide", "slides", "plunge", "tumble", "slump", "weak demand", "weak growth", "loss",
             "downgrades", "downgraded", "warning", "warns", "fined", "ban", "banned", "scam", "layoffs", "job cuts", "shutdown",
             "default", "insolvency", "misses", "profit miss", "hits 52-week low", "pressure", "sell off", "stake sold", "cuts forecast")
_POS_RE = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in _POSITIVE) + r")\b")
_NEG_RE = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in _NEGATIVE) + r")\b")


def parse_news_rss(raw, source, now):
    if len(raw) > 2_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsupported news XML")
    items, seen = [], set()
    for node in ET.fromstring(raw).findall("./channel/item"):
        title = " ".join((node.findtext("title") or "").split())[:350]
        try:
            stamp = parsedate_to_datetime(node.findtext("pubDate") or "")
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            ts = stamp.timestamp()
        except (TypeError, ValueError, OverflowError):
            continue
        if not title or not 0 <= now - ts <= 86400 or title.lower() in seen:
            continue
        seen.add(title.lower())
        items.append({"title": title, "published": ts, "source": (node.findtext("source") or source)[:100]})
    return sorted(items, key=lambda x: x["published"], reverse=True)[:20]


def headline_signal(items):
    """Cautious phrase cues; rumour/uncertainty words skip a headline. Not verified market impact."""
    pos = neg = 0
    for item in items or ():
        text = str(item.get("title", "")).lower()
        if re.search(r"\b(not|denies|denied|rumour|rumor|may|could)\b", text):
            continue
        up = bool(_POS_RE.search(text))
        down = bool(_NEG_RE.search(text))
        if up and not down:
            pos += 1
        elif down and not up:
            neg += 1
    bias = "POSITIVE" if pos >= 2 and neg == 0 else "NEGATIVE" if neg >= 2 and pos == 0 else "MIXED" if pos and neg else "UNCLASSIFIED"
    out = {"bias": bias, "positive": pos, "negative": neg, "n": len(items or ())}
    if pos + neg >= 2:
        out["bullish"] = min(90, max(10, round(100 * pos / (pos + neg))))   # B266: a few headlines are never certainty
        out["bearish"] = 100 - out["bullish"]
    return out
