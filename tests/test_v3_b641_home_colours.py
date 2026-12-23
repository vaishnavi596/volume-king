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
    v = seg("def watch_box_line(sym):", "def watch_trades_line(sym):")   # B665: Home and the watchlist share this line
    assert '"▲%d  "%round(b_),CALL' in v and '"▼%d  "%round(s_),PUT' in v
    assert 'strip=strip+[watch_box_line(r["n"])]' in MAIN


def test_no_white_on_home_cards():
    for a, b in (("def pool_board_view(b):", "def market_board_card():"), ("def picks_card_build(b):", "ATM से 1–2 कदम"),
                 ("def conn_strip():", "def doctor_home_strip():"), ("def day_rows():", "if not opens:"), ("def trade_title(", "def rest_of(")):
        assert "WHITE" not in seg(a, b), a


def test_home_board_uses_the_watchlist_badge():   # B665 (owner 23 Dec): one badge and one box line for both pages, so they cannot drift apart
    assert "side_pill(d,pct,tag)" in seg("def pool_board_view(b):", "def market_board_card():")
    assert "return side_pill(" in seg("def server_badge(", "def server_bar(")
    pill = seg("def side_pill(", "def server_badge(")
    assert '"▲ तेज़ी "' in pill and '"▼ मंदी "' in pill and "none_text" in pill
    assert MAIN.count('"▲ तेज़ी " if up else "▼ मंदी "') == 1
    assert "pool_box_view" not in MAIN
