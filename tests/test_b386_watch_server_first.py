import ast
import pathlib
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def _fn(name):
    for node in ast.walk(ast.parse(SOURCE)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return textwrap.dedent(ast.get_source_segment(SOURCE, node))
    raise AssertionError(name)


class WatchServerFirst(unittest.TestCase):
    def scope(self, fresh, row):
        class Scan:
            @staticmethod
            def rows_for(table, syms, tf):
                return {syms[0]: row} if row else {}
        s = {"server_table_fresh": lambda: fresh, "v3_server_scan": Scan, "desk_cache": {"scanner": {}}}
        exec(_fn("server_watch_signal"), s)
        return s["server_watch_signal"]

    def test_fresh_table_row_is_used(self):
        self.assertEqual(self.scope(True, {"bias": "BULLISH"})("SBIN"), {"bias": "BULLISH"})

    def test_stale_table_or_missing_row_falls_back_to_local(self):
        self.assertIsNone(self.scope(False, {"bias": "BULLISH"})("SBIN"))
        self.assertIsNone(self.scope(True, None)("SBIN"))

    def test_watch_code_asks_the_server_first(self):
        self.assertIn("srv=server_watch_signal(sym)", _fn("watch_three_minute_signal"))
        self.assertIn("if server_watch_signal(sym):return", _fn("prepare_watch_three_minute_signal"))

    def test_missing_helper_never_raises(self):
        s = {"v3_server_scan": None, "desk_cache": {}}
        exec(_fn("server_watch_signal"), s)      # server_table_fresh not defined yet -> NameError inside -> None
        self.assertIsNone(s["server_watch_signal"]("SBIN"))
