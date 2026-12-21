"""B649 (owner 21 Dec "3 इंडेक्स + BSE"): chains and bot trades only for NIFTY, BANKNIFTY, SENSEX + BSE; other shares keep prices only."""
import importlib, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def test_defaults_are_bse_only():
    src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
    assert 'os.environ.get("BOTKING_ACTIVE_STOCKS", "BSE")' in src
    rsrc = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
    assert 'os.environ.get("BOTKING_ACTIVE_STOCKS", "BSE")' in rsrc
    assert '([] if CHAIN_STOCKS else ["FINNIFTY"])' in rsrc


def test_runner_chain_names_and_bot_filter():
    import clone_signal_runner as runner
    import auto_bot as ab
    old_c, old_a = runner.CHAIN_STOCKS, ab.ACTIVE_STOCKS
    try:
        runner.CHAIN_STOCKS = ("BSE",)
        assert sorted(set(runner.oi_names())) == ["BANKNIFTY", "BSE", "NIFTY", "SENSEX"]
        ab.ACTIVE_STOCKS = ("BSE",)
        assert ab.stock_ok("NIFTY") and ab.stock_ok("BSE") and not ab.stock_ok("TCS")
        ab.ACTIVE_STOCKS = ()
        assert ab.stock_ok("TCS")
    finally:
        runner.CHAIN_STOCKS, ab.ACTIVE_STOCKS = old_c, old_a
