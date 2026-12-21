"""B644 (owner 21 Dec, PU 49 phone TIMEOUTs 10:49-12:09): phone reads never wait more than READ_WAIT_S for the bot's lock."""
import pathlib, sys, threading, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
import auto_bot  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


class _Bot:
    pass


def _bot():
    b = auto_bot.AutoBot.__new__(auto_bot.AutoBot)
    b.lock = threading.Lock()
    b._rc = {}
    b.cfg = {"enabled": True, "max_day": 4, "max_open": 2, "rules": []}
    b.state = {"day": "2026-12-21", "taken": [{"id": "p1"}], "status": {}, "log": []}
    return b


def test_reads_return_cached_while_locked(monkeypatch):
    monkeypatch.setattr(auto_bot, "READ_WAIT_S", 0.2)
    b = _bot()
    assert b.taken_ids() == ["p1"]
    st = b.status()
    b.lock.acquire()
    try:
        t0 = time.monotonic()
        assert b.taken_ids() == ["p1"]
        assert b.taken_ids(strict=True) is None
        assert b.status() == st
        assert b.get_config()["max_day"] == 4
        assert b.picks_payload() is None
        assert time.monotonic() - t0 < 2.0
    finally:
        b.lock.release()


def test_gateway_and_phone_use_the_non_blocking_reads():
    gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
    assert "app.state.auto_bot.lock" not in gw
    assert "_ab.lock" not in gw and "_ab2.lock" not in gw
    assert "taken_ids(strict=True)" in gw
    main = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
    assert 'for _k in ("board","picks"):' in main
