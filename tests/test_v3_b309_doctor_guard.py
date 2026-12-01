"""B309: Doctor server-action guard, audit trail, after-action check, chain-call server check."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import v3_doctor_guard as g  # noqa: E402
import v3_doctor_summary as ds  # noqa: E402

SRC = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()


def test_limits():
    d = g.DoctorGuard()
    assert d.allowed("restart_gateway", 1000, True)[0]
    assert not d.allowed("restart_all", 1000, True)[0] and d.allowed("restart_all", 1000, False)[0]
    assert not d.allowed("log_runner", 1000, False)[0] and not d.allowed("status", 1000, False)[0]
    d.approved("restart_gateway", 1000, ["srv_chain_calls"], "चेन फेल")
    ok, why = d.allowed("restart_gateway", 1300, True)
    assert not ok and "मिनट" in why
    assert d.allowed("restart_gateway", 1000 + g.COOLDOWN_SECONDS + 1, True)[0]
    assert d.allowed("restart_runner", 1300, True)[0]          # another action is not blocked


def test_after_action_verdict_and_log():
    d = g.DoctorGuard()
    d.approved("restart_runner", 50, ["a", "b"], "x")
    assert "आंशिक" in d.finished(["b"])
    d.approved("restart_runner", 900, ["a"], "x")
    assert "ठीक हुआ" in d.finished([])
    d.approved("restart_gateway", 2000, ["a"], "x")
    assert "अब भी वही" in d.finished(["a"])
    assert d.finished([]) == ""                                  # nothing pending any more
    lines = d.lines(lambda t: str(int(t)))
    assert len(lines) == 3 and "restart_gateway" in lines[-1]
    for i in range(80):
        d.approved("update_now", 5000 + i, [], "")
    assert len(d.log) == g.KEEP


def test_chain_calls_check_and_finding():
    import server_report as sr
    assert "chain_calls" in open(os.path.join(ROOT, "backend", "server_report.py"), encoding="utf-8").read()
    area, why, todo, fix = ds.SERVER_CHECK_TEXT["chain_calls"]
    assert fix == "server:restart_gateway"
    f, ok = ds.server_findings([{"name": "chain_calls", "ok": False, "detail": "ok=0 fail=36"}], True)
    assert f and f[0]["fix"] == "server:restart_gateway" and f[0]["key"] == "srv_chain_calls"


def test_wiring():
    assert "doctor_guard.allowed(" in SRC and "doctor_guard.approved(" in SRC and "doctor_guard.finished(" in SRC
    assert "हाँ, चलाएँ" in SRC
    code = open(os.path.join(ROOT, "src", "v3_doctor_guard.py"), encoding="utf-8").read()
    for bad in ("token", "order", "subprocess", "requests", "open("):
        assert bad not in code.replace("orders", "").lower().replace("# ", ""), bad


def test_phone_lane_probes_are_normal_when_server_feeds_the_app():
    active = {"error_report": [{"point": "CONNECTION", "status": "PENDING_OR_ERROR", "reason": "Dhan live feed off"},
                               {"point": "OPTIONS_CHAIN_AGE", "status": "PENDING_OR_ERROR", "reason": "NIFTY option chain 507s old"}]}
    f, ok = ds.phone_findings({}, active, {"server_connected": True, "phone_dhan": False, "market_open": True})
    texts = " ".join(x["what"] for x in f)
    assert "OPTIONS_CHAIN_AGE" in texts and "507s" in texts and "CONNECTION" not in texts
    assert any("CONNECTION" in o and "सामान्य" in o for o in ok)
    f2, _ = ds.phone_findings({}, active, {"server_connected": False, "phone_dhan": False, "market_open": True})
    assert any("CONNECTION" in x["what"] for x in f2)       # without the server it is a real problem
