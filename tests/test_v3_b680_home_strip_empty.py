"""B680: the Home Doctor strip is drawn with empty, missing and wrong-typed fields too (24 Dec: a card that threw on empty data showed a grey block on the phone)."""
import sys
import textwrap
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_doctor_summary as ds  # noqa: E402

SRC = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
BODY = textwrap.dedent(SRC[SRC.index("    def doctor_home_strip():"):SRC.index("    def doctor_fix_run(fix):")])


class C:
    """Stands for any flet control: keeps what it was given."""
    def __init__(self, *a, **k):
        self.a, self.k = a, k
        self.__dict__.update(k)


class FT:
    padding = types.SimpleNamespace(symmetric=lambda **k: k)
    CrossAxisAlignment = types.SimpleNamespace(CENTER="center")
    TextOverflow = types.SimpleNamespace(ELLIPSIS="ellipsis")
    Row = Column = Container = TextButton = ButtonStyle = C
    VisualDensity = types.SimpleNamespace(COMPACT=1)


def texts(x, out):
    if isinstance(x, C):
        if x.a and isinstance(x.a[0], str):
            out.append(x)
        for y in list(x.a) + [x.k.get("content")]:
            texts(y, out)
    elif isinstance(x, (list, tuple)):
        for y in x:
            texts(y, out)
    return out


def strip(hb, cache=None, last=None):
    ran = []
    ns = {"copying": lambda: False, "ft": FT, "txt": C, "doctor_status_text": lambda: ("6 सावधानी", "G"), "doctor_cache": cache if cache is not None else {}, "prefs": {"doctor_last": last},
          "doctor_sum": ds, "paper_hb_cache": hb, "GOLD": "gold", "GREEN": "green", "RED": "red", "MUTED": "muted", "WHITE": "white", "PANEL2": "p", "one_way_on": lambda: False, "rules_on": lambda: False, "fold_mark": types.SimpleNamespace(mark=lambda ft, op, col, size: C("▴" if op else "▾")), "morning_ui": lambda: types.SimpleNamespace(no=lambda n: C(str(n))), "desk_host": lambda n, f: f(),
          "desk_hosts_refresh": lambda *a: ran.append("draw"), "doctor_scan": None, "page": types.SimpleNamespace(run_task=lambda f: ran.append("scan"))}
    exec(BODY, ns)
    box = ns["doctor_home_strip"]()
    return box, [t.a[0] for t in texts(box, [])], texts(box, []), ran


class Strip(unittest.TestCase):
    def test_empty_missing_and_wrong_fields_never_throw(self):
        for arm in (None, {}, [], "x", 5, {"cap": None}, {"home": None, "cap": ""}, {"got": True}, {"home": 7}, {"cap": 7}, {"line": "x"}):
            for age in (None, {}, [], "x", {"line": None}, {"feed": None, "line": "भाव 3 से."}):
                self.assertTrue(strip({"arm": arm, "data_age": age})[1])
        self.assertEqual(strip({})[1][:3], ["7", "डॉक्टर • ARM • डेटा", "6 सावधानी"])   # B712: one line
        self.assertTrue(strip({}, {"result": {}, "home_open": True})[1])
        for n in (None, [], [None], [["warn", "x"]], [["warn", None, None]], "abc"):
            self.assertTrue(strip({}, {"home_open": True}, {"at": "17:00", "n": n})[1])

    def test_arm_line_is_one_line_and_quiet_unless_there_is_news(self):
        long = "ARM: कोशिश चालू • आख़िरी 24 Dec 23:58 • आज 480 बार • Oracle ने रुकने को कहा"
        _, words, ctl, _ = strip({"arm": {"cap": long, "home": ""}})
        self.assertIn("डॉक्टर • ARM चालू • डेटा", words)   # B712: the state stays in sight, the whole line on a tap
        self.assertNotIn(long, words)
        self.assertIn("डॉक्टर • ARM रुकी • डेटा", strip({"arm": {"cap": "ARM: बाज़ार में रुकी • 15:30 से फिर"}})[1])
        _, words, ctl, _ = strip({"arm": {"cap": long, "home": ""}}, {"home_open": True})
        t = next(x for x in ctl if x.a[0] == long)
        self.assertEqual((t.a[1:], t.max_lines, t.overflow), ((10, "muted"), 1, "ellipsis"))
        _, words, ctl, _ = strip({"arm": {"cap": "a", "home": "ARM मशीन मिल गई", "got": True}})
        self.assertNotIn("a", words)
        self.assertEqual(next(x for x in ctl if "मिल गई" in x.a[0]).a[2], "green")

    def test_old_server_without_the_field_shows_no_line(self):
        self.assertFalse([w for w in strip({"arm": {"home": "", "line": "x"}}, {"home_open": True})[1] if "ARM" in w and "डॉक्टर" not in w])

    def test_tap_opens_the_names_and_checks_again(self):
        cache = {}
        box, _, _, ran = strip({}, cache, {"at": "17:00", "n": [["warn", "भाव: पुराना", "वजह"]]})
        box.on_click(None)
        self.assertTrue(cache["home_open"])
        self.assertEqual(ran, ["draw", "scan"])
        self.assertIn("⚠ भाव: पुराना • वजह", strip({}, cache, {"at": "17:00", "n": [["warn", "भाव: पुराना", "वजह"]]})[1])


if __name__ == "__main__":
    unittest.main()
