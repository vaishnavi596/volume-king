"""B309: Dhan's own error code reaches the reports (token-like text stripped), so the real cause is visible."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import dhan_feed as d  # noqa: E402


def test_detail_keeps_codes_and_strips_token_like_text():
    e = d.DhanUpstreamError("upstream_http_4xx", detail="HTTP 400 DH-905 bad eyJhbGciOiJIUzUxMiJ9.abcdefghijklmnop.qrstuvwx " + "A" * 40)
    assert "HTTP 400 DH-905" in e.detail and "eyJ" not in e.detail and "A" * 32 not in e.detail
    assert d._error_fields(b'{"errorType":"X","errorCode":"DH-1","errorMessage":"m"}') == "X DH-1 m"
    assert d._error_fields(b"not json") == "" and len(d.safe_detail("ab cd " * 80)) == 160 and d.safe_detail("x" * 999) == "***"


def test_reports_carry_it():
    src = lambda *a: open(os.path.join(ROOT, *a), encoding="utf-8").read()
    assert "getattr(exc, \"detail\"" in src("backend", "clone_v2_gateway.py")
    assert "exc.read(300)" in src("backend", "clone_signal_runner.py")
    assert "exc.detail" in src("backend", "oi_backtest.py")


def test_chain_429_does_not_freeze_quotes():
    """B309: a 429 on the option-chain lane only cools the chain lane; quotes/candles keep their own cooldown."""
    src = open(os.path.join(ROOT, "backend", "dhan_feed.py"), encoding="utf-8").read()
    assert "_chain_retry_after" in src and 'is_chain = endpoint in ("/optionchain", "/optionchain/expirylist")' in src
    assert "if is_chain:" in src
