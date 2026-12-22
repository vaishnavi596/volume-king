"""B660 (owner 22 Dec "ओके"): the Doctor's copy gives summary + errors only; raw JSON has its own small button."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_doctor_summary as ds  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def test_main_text_has_no_raw():
    big = {"x": "y" * 50000}
    r = ds.build(master=big, active=big, server_checks=[{"a": 1}], ctx={"market_open": False}, now_text="t")
    assert "कच्चा" not in r["text_main"] and len(r["text_main"]) < 20000
    assert r["text_main"].startswith("BOT KING डॉक्टर")
    assert "--- फ़ोन रिपोर्ट (कच्चा) ---" in r["text_full"] and r["text_full"].startswith(r["text_main"])


def test_buttons():
    assert 'on_click=doctor_copy("raw")' in MAIN and '"कच्चा डेटा"' in MAIN
    assert '"text_main" if r.get("text_main") else "text_full"' in MAIN
