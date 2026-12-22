import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_tree_patch as tp  # noqa: E402


class C:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def card(pl, trade_id, extra=False):
    kids = [C(value="NIFTY CE", color="gold", size=14), C(value="लाभ-हानि " + pl, color="green", size=20),
            C(text="Close", on_click=lambda e, i=trade_id: i)]
    if extra:
        kids.append(C(value="और"))
    return C(content=C(controls=[C(title=C(value="खुले"), controls=kids)]))


def test_same_shape_only_numbers_change_and_handlers_refresh():
    old, new = card("+100", "a"), card("+250", "b")
    caption = old.content.controls[0].controls[0]
    done, n = tp.patch(old, new)
    assert done and n == 1
    assert old.content.controls[0].controls[0] is caption            # the caption object stays mounted
    assert old.content.controls[0].controls[1].value == "लाभ-हानि +250"
    assert old.content.controls[0].controls[2].on_click(None) == "b"  # button now points at the new trade


def test_nothing_changed_means_no_update():
    done, n = tp.patch(card("+100", "a"), card("+100", "a"))
    assert done and n == 0


def test_different_shape_replaces_whole_card():
    assert tp.patch(card("+1", "a"), card("+1", "a", extra=True)) == (False, 0)
    assert tp.patch(C(content=C(value="x")), C(content=C(controls=[]))) == (False, 0)


def test_wired_into_desk_refresh():
    src = (ROOT / "src/main.py").read_text(encoding="utf-8")
    assert "v3_tree_patch.patch(host.content,_new)" in src and "import v3_tree_patch" in src


def test_many_coloured_line_moves_in_place():
    """B663: entry -> now on the Home card is one line of coloured parts; its live price must change without a rebuild."""
    class St:
        def __init__(self, c): self.color, self.size = c, 14

    class Sp:
        def __init__(self, t, c): self.text, self.style = t, St(c)

    class Line:
        def __init__(self, *p): self.spans, self.plain = [Sp(*x) for x in p], "".join(x[0] for x in p)
    a, b = Line(("60.57", "blue"), (" • 200", "grey")), Line(("61.10", "blue"), (" • 200", "grey"))
    assert tp.patch(a, b) == (True, 1) and a.plain == "61.10 • 200" and a.spans[0].text == "61.10"
    assert tp.patch(a, Line(("61.10", "blue"), (" • 200", "grey"))) == (True, 0)   # nothing changed -> nothing sent
