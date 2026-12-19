"""B622c (owner 19 Dec "हाँ, बनाओ"): own copy button for selected text, short labels, Hindi server-control replies, old result marked."""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_server_ctl as sc
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def test_copy_button_follows_selection():
    assert 'sel_copy_fab=ft.Container(content=ft.ElevatedButton("कॉपी करें"' in MAIN
    assert "header,sel_copy_fab],expand=True)" in MAIN
    assert "page.set_clipboard(t)" in MAIN and 'sel_copy["text"]=raw if picked else ""' in MAIN


def test_short_labels():
    for old in ('label="जोखिम % / ट्रेड"', 'label="अंत HH:MM (≤15:15)"', 'label="SL ₹ (बदल सकते हैं)"'):
        assert old not in MAIN
    assert 'label="जोखिम %"' in MAIN and 'label="अंत समय"' in MAIN and 'label="SL ₹",' in MAIN


def test_server_replies_in_hindi_and_old_mark():
    got = {"id": "r1", "action": "update_now", "ok": True, "text": "update check started - see updater status", "at": time.time() - 7 * 3600}
    out = sc.last_text(got)
    assert "अपडेट की जाँच शुरू हुई" in out and "पुराना" in out and "update check started" not in out
    got["at"] = time.time() - 60
    assert "पुराना" not in sc.last_text(got)
    assert sc.hindi_text("runner: active") == "runner: active"   # other text untouched
