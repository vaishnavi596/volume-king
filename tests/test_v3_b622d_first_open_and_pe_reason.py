"""B622d (owner 19 Dec "हाँ, बनाओ"): phone copy never brings back old picks, doctor's last check kept, PE wait reason says 'गिरा'."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
ADV = (ROOT / "backend" / "trade_advisor.py").read_text(encoding="utf-8")


def test_picks_age_ignores_phone_copy():
    i = MAIN.index("def picks_data():"); body = MAIN[i:MAIN.index("def pick_open_ticket", i)]
    assert "desk_old(" not in body and "_age>240" in body


def test_doctor_last_check_kept():
    assert 'prefs["doctor_last"]=_dl' in MAIN and '"पिछली जाँच: "' in MAIN


def test_pe_reason_says_fallen():
    assert 'अंडरलाइंग चढ़ा हुआ है' not in ADV
    assert ADV.count('"चढ़ा" if call else "गिरा"') == 3


def test_old_tools_folded_and_hindi_options():
    assert "पुराने टूल (SSK से जुड़ना, Dhan ब्राउज़र, जाँच)" in MAIN
    for old in ('"Find stock / index"', '"Server Paper • runs when phone is off"', '"No open server paper positions"', 'note("Closed "+'):
        assert old not in MAIN
