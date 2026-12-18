"""B611 (owner 18 Dec): restart guard (server 15-min rule, phone Doctor waits 10 min), AC line says who asked, a refresh never rebuilds a page
within 3 s of its build, Doctor report button on Home."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAIN = (ROOT / "src/main.py").read_text(encoding="utf-8")
SH = (ROOT / "ops/botking_autoupdate.sh").read_text(encoding="utf-8")


def test_updater_script_is_valid_shell_and_has_cooldown():
    r = subprocess.run(["bash", "-n", str(ROOT / "ops/botking_autoupdate.sh")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "restart_blocked(){" in SH and "time.time() - last < 900" in SH and 'MARKET" = 1' in SH
    assert '"src": src' in SH


def test_cooldown_snippet_logic(tmp_path):
    import time
    snippet = SH.split("<<'PYC'\n", 1)[1].split("\nPYC", 1)[0]
    hist = tmp_path / "h.jsonl"

    def run(rows):
        hist.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        return subprocess.run(["python3", "-", str(hist), "restart_runner"], input=snippet, capture_output=True, text=True).returncode
    now = time.time()
    assert run([{"at": now - 300, "action": "restart_runner", "ok": True}]) == 0      # 5 min ago -> refused
    assert run([{"at": now - 1000, "action": "restart_runner", "ok": True}]) == 1     # 16 min ago -> allowed
    assert run([{"at": now - 60, "action": "restart_runner", "ok": False}]) == 1      # a refused/failed try does not extend it
    assert run([{"at": now - 60, "action": "restart_gateway", "ok": True}]) == 1      # other action


def test_ac_line_names_who_asked(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("server_report", ROOT / "backend/server_report.py")
    sr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sr)
    import time
    now = time.time()
    (tmp_path / "action-history.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"at": now - 60, "action": "restart_runner", "ok": True, "src": "gh"},
        {"at": now - 30, "action": "update_now", "ok": True, "src": "fp"},
        {"at": now - 10, "action": "status", "ok": True}]) + "\n")
    line = sr._ac_line(str(tmp_path), now - 3600)
    assert "restart_runner ok GH" in line and "update_now ok फ़ोन-बटन" in line and "status ok ?" in line


def test_phone_doctor_waits_ten_minutes_before_auto_restart():
    assert "doctor_seen={}" in MAIN and "now-first_<600" in MAIN
    assert MAIN.index("first_=doctor_seen.setdefault") < MAIN.index("ok_,why_=doctor_guard.auto_allowed")


def test_refresh_waits_after_page_build():
    assert "last_page_build[0]=time.monotonic()" in MAIN
    assert MAIN.index("last_page_build[0]<3.0") < MAIN.index("target=refresh_target[0];refresh_pending[0]=False")


def test_home_has_doctor_report_button():
    assert "डॉक्टर रिपोर्ट कॉपी करें" in MAIN and "on_click=doctor_copy(True)" in MAIN


def test_b612_watch_cross_asks_and_open_all():
    assert "def ask_remove_stock" in MAIN and "हाँ, हटाएँ" in MAIN
    assert "on_click=lambda e,v=sym:remove_stock(v)" not in MAIN
    assert "def watch_open_all" in MAIN and "सब खोलें" in MAIN


def test_b613_watch_scroll_smooth():
    assert "watch_scrolled_at" in MAIN and "time.monotonic()-watch_scrolled_at[0]<1.5" in MAIN
    assert "watch_scrolled_at[0]=time.monotonic()   # B617 fix 13" in MAIN   # single page scroll marks the watch scroll


def test_b614_token_retry_is_fixed_and_guarded():
    assert "  token_retry)" in SH and "< 21600" in SH and 'pop("hold_fingerprint"' in SH
