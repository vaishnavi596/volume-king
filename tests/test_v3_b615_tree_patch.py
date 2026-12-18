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
