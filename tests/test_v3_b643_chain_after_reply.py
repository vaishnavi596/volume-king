"""B643 (owner 21 Dec "429 अभी ठीक करो"): the next option-chain call waits until the previous one has ANSWERED plus a gap,
so two calls never arrive at Dhan closer than the gap even when an answer is slow."""
import io, json, sys, threading, time, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
import dhan_feed  # noqa: E402
from dhan_feed import DhanFeed  # noqa: E402


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_next_chain_waits_for_reply_plus_gap(monkeypatch):
    starts, ends = [], []

    def opener(req, timeout=None):
        starts.append(time.monotonic())
        time.sleep(0.4)   # a slow answer
        ends.append(time.monotonic())
        return _Resp(json.dumps({"status": "success", "data": ["2099-12-30"]}).encode())

    monkeypatch.setattr(DhanFeed, "OPTION_CHAIN_INTERVAL_SECONDS", 0.1)
    monkeypatch.setattr(DhanFeed, "OPTION_AFTER_REPLY_SECONDS", 0.3)
    monkeypatch.setattr(DhanFeed, "_option_next_allowed", 0.0)
    monkeypatch.setattr(DhanFeed, "_option_reply_ok_at", 0.0)
    monkeypatch.setattr(DhanFeed, "_option_inflight", 0)
    monkeypatch.setattr(DhanFeed, "_chain_retry_after", 0.0)
    monkeypatch.setattr(DhanFeed, "_retry_after", 0.0)
    monkeypatch.setattr(dhan_feed, "PHONE_DHAN_BLOCK", False, raising=False)
    f = DhanFeed("c", "t", opener=opener)
    th = [threading.Thread(target=lambda: f.option_expiries("IDX_I", 13)) for _ in range(3)]
    for t in th:
        t.start()
    for t in th:
        t.join(10)
    assert len(starts) == 3
    s = sorted(starts)
    e = sorted(ends)
    for i in range(1, 3):
        assert s[i] >= e[i - 1] + 0.29   # never sent while the last one was open, and only after reply + gap
    assert DhanFeed._option_inflight == 0


def test_release_on_error(monkeypatch):
    def opener(req, timeout=None):
        raise OSError("down")
    monkeypatch.setattr(DhanFeed, "OPTION_CHAIN_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(DhanFeed, "OPTION_AFTER_REPLY_SECONDS", 0.01)
    monkeypatch.setattr(DhanFeed, "_option_next_allowed", 0.0)
    monkeypatch.setattr(DhanFeed, "_option_reply_ok_at", 0.0)
    monkeypatch.setattr(DhanFeed, "_option_inflight", 0)
    monkeypatch.setattr(DhanFeed, "_chain_retry_after", 0.0)
    monkeypatch.setattr(DhanFeed, "_retry_after", 0.0)
    monkeypatch.setattr(dhan_feed, "PHONE_DHAN_BLOCK", False, raising=False)
    f = DhanFeed("c", "t", opener=opener)
    try:
        f.option_expiries("IDX_I", 13)
    except Exception:
        pass
    assert DhanFeed._option_inflight == 0
