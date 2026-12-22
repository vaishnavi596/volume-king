"""B641 (owner 21 Dec): Home P&L big and bold in its own line, numbers coloured by sign, box ▲ teal ▼ violet (B663), no white text on Home cards."""
import pathlib

MAIN = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


def seg(a, b):
    return MAIN[MAIN.index(a):MAIN.index(b, MAIN.index(a))]


def test_pnl_total_is_its_own_big_line():
    d = seg("def day_rows():", "if not opens:")
    assert "out=[txt(big_,22," in d
    assert "sgn_col(_rz)" in d and '("जीते %d"' in d and '("हारे %d"' in d
    assert 'sgn_col(_tally["CE"][2])' in d and 'sgn_col(_tally["PE"][2])' in d
    assert 'return section("आज का हिसाब",ft.Column(_rows,spacing=2))' in MAIN
    assert "_head=_rows.pop(0)" not in MAIN


def test_box_line_coloured():
    v = seg("def pool_box_view(sym):", "def pool_board_view(b):")
    assert '("▲%d"%round(e["b"]),CALL)' in v and '("▼%d"%round(e["s"]),PUT)' in v   # B663: sides have their own colours
    assert "bx=pool_box_view(r[\"n\"])" in MAIN


def test_no_white_on_home_cards():
    for a, b in (("def pool_board_view(b):", "def market_board_card():"), ("def picks_card_build(b):", "ATM से 1–2 कदम"),
                 ("def conn_strip():", "def doctor_home_strip():"), ("def day_rows():", "if not opens:"), ("def trade_title(", "def rest_of(")):
        assert "WHITE" not in seg(a, b), a
