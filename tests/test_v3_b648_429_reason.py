"""B648 (owner 21 Dec, 429 not gone): each chain 429 records Dhan's code, the gap since the previous chain send and candle calls in the last 1 s."""
import io, json, pathlib, sys, urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import dhan_feed  # noqa: E402
from dhan_feed import DhanFeed  # noqa: E402


def test_429_reason_recorded(monkeypatch):
    def opener(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, io.BytesIO(json.dumps({"errorCode": "DH-904"}).encode()))
    for k, v in (("OPTION_CHAIN_INTERVAL_SECONDS", 0.0), ("OPTION_AFTER_REPLY_SECONDS", 0.0), ("_option_next_allowed", 0.0),
                 ("_option_reply_ok_at", 0.0), ("_option_inflight", 0), ("_chain_retry_after", 0.0), ("_retry_after", 0.0)):
        monkeypatch.setattr(DhanFeed, k, v)
    monkeypatch.setattr(dhan_feed, "PHONE_DHAN_BLOCK", False, raising=False)
    monkeypatch.setattr(dhan_feed, "_count_path", lambda: None)
    dhan_feed._COUNT.update(day="", n={}, e={}, ec={})
    try:
        DhanFeed("c", "t", opener=opener).option_expiries("IDX_I", 13)
    except Exception:
        pass
    ec = dhan_feed._COUNT.get("ec") or {}
    assert ec.get("code:DH-904") == 1 and any(k.startswith("gap") for k in ec) and any(k.startswith("c1s:") for k in ec)
    assert DhanFeed._option_inflight == 0
    assert "429क्यों" in (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
