"""B621 (owner 18 Dec "हाँ, जोड़ें"): every backend module that the server code imports at load time must be fetched by the installer.

B617 added backend/wv_engine.py and auto_bot.py imports it at the top, but the installer never downloaded it, so the runtime import
smoke test failed and every server update from 20:55 IST on 18 Dec was rolled back (server stayed on B616)."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLER = os.path.join(ROOT, "ops", "install_server_away_20261127.sh")
# The modules the installer itself puts in place and the services load at start.
ENTRY = ("auto_bot.py", "clone_signal_runner.py", "server_report.py", "filter_lab.py", "server_doctor.py", "market_flow.py")


def load_time_imports(path):
    """Local module names imported at module level: lines at column 0, or 4 spaces under a column-0 try/except."""
    names, block = set(), False
    for line in open(path, encoding="utf-8").read().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            block = bool(re.match(r"(try:|except ImportError:|except ModuleNotFoundError:|except Exception:)", line))
            m = re.match(r"(?:from \. import|import|from)\s+([a-z_0-9]+)", line)
        elif block and line.startswith("    ") and not line.startswith("     "):
            m = re.match(r"\s+(?:from \. import|import|from)\s+([a-z_0-9]+)", line)
        else:
            m = None
        if m:
            names.add(m.group(1))
    return names


class InstallerModules(unittest.TestCase):
    def test_every_load_time_backend_import_is_fetched(self):
        inst = open(INSTALLER, encoding="utf-8").read()
        local = {f[:-3] for f in os.listdir(os.path.join(ROOT, "backend")) if f.endswith(".py")}
        missing = {}
        for entry in ENTRY:
            path = os.path.join(ROOT, "backend", entry)
            if not os.path.exists(path):
                continue
            gone = sorted(n for n in load_time_imports(path) & local if n + ".py" not in inst)
            if gone:
                missing[entry] = gone
        self.assertEqual(missing, {}, "installer does not fetch these modules: %r" % missing)

    def test_wv_engine_fetched_installed_and_smoke_tested(self):
        inst = open(INSTALLER, encoding="utf-8").read()
        self.assertIn('backend/wv_engine.py" -o "$WORK/wv_engine.py"', inst)
        self.assertIn('install -m 640 "$WORK/wv_engine.py" "$ROOT/wv_engine.py"', inst)
        self.assertIn("import market_flow, wv_engine; from auto_bot import AutoBot", inst)

    def test_failed_smoke_test_puts_files_back(self):
        inst = open(INSTALLER, encoding="utf-8").read()
        self.assertIn("undo_run(){", inst)
        self.assertIn('import smoke test failed"; undo_run; exit 1; }', inst)
        self.assertLess(inst.index("undo_run(){"), inst.index("undo_run; exit 1"))


if __name__ == "__main__":
    unittest.main()
