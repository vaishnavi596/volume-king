import hashlib, io, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ota_boot


def bundle(files, version="2.3.299", base_min="2.3.299", ota=5, sha="abc1234567"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for n, c in files.items():
            zf.writestr(n, c)
    raw = buf.getvalue()
    man = {"ota": ota, "sha": sha, "version": version, "base_min": base_min,
           "files": {n: hashlib.sha256(c.encode()).hexdigest() for n, c in files.items()}, "zip_sha256": hashlib.sha256(raw).hexdigest()}
    return man, raw


def opener(man, raw):
    class R:
        def __init__(s, d): s.d = d
        def read(s, n): return s.d[:n]
        def __enter__(s): return s
        def __exit__(s, *a): return False
    def op(req, timeout=0):
        return R(json.dumps(man).encode() if req.full_url.endswith("manifest.json") else raw)
    return op


class OtaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["FLET_APP_STORAGE_DATA"] = self.tmp.name
        ota_boot.STATE.update({"active": False, "ota": 0, "sha": "", "dir": None, "why": ""})
        self._iv = ota_boot.installed_version
        ota_boot.installed_version = lambda: "2.3.299"
        self._path = list(sys.path)

    def tearDown(self):
        ota_boot.installed_version = self._iv
        sys.path[:] = self._path
        os.environ.pop("FLET_APP_STORAGE_DATA", None)
        self.tmp.cleanup()

    def test_stage_promote_and_activate(self):
        man, raw = bundle({"main.py": "X=1\n", "foo.py": "Y=2\n"})
        self.assertIn("तैयार", ota_boot.check_and_stage(opener(man, raw)))
        self.assertTrue(ota_boot.prepare())
        self.assertTrue(ota_boot.STATE["active"])
        self.assertEqual(ota_boot.patched_main_source(), "X=1\n")
        self.assertEqual(ota_boot.check_and_stage(opener(man, raw)), "कोड ताज़ा")

    def test_bad_hash_rejected(self):
        man, raw = bundle({"foo.py": "Y=2\n"})
        man["zip_sha256"] = "0" * 64
        self.assertIn("फेल", ota_boot.check_and_stage(opener(man, raw)))
        self.assertFalse(ota_boot.prepare())

    def test_path_traversal_and_excluded_names(self):
        for bad in ("../x.py", "ota_boot.py", "_build_role.py", "a/b.py", "x.txt"):
            man, raw = bundle({bad: "1\n"}) if "/" not in bad or True else (None, None)
            self.assertNotIn("तैयार", ota_boot.check_and_stage(opener(man, raw)), bad)

    def test_older_than_apk_is_ignored(self):
        man, raw = bundle({"foo.py": "1\n"}, version="2.3.298")
        self.assertEqual(ota_boot.check_and_stage(opener(man, raw)), "बंडल APK से पुराना")

    def test_needs_newer_apk(self):
        man, raw = bundle({"foo.py": "1\n"}, base_min="2.3.400", version="2.3.400")
        self.assertEqual(ota_boot.check_and_stage(opener(man, raw)), "नया APK चाहिए")

    def test_two_unfinished_starts_switch_it_off(self):
        man, raw = bundle({"foo.py": "1\n"})
        ota_boot.check_and_stage(opener(man, raw))
        self.assertTrue(ota_boot.prepare())       # start 1 (unfinished)
        self.assertTrue(ota_boot.prepare())       # start 2 (unfinished)
        self.assertFalse(ota_boot.prepare())      # start 3: switched off
        self.assertFalse(ota_boot.prepare())

    def test_mark_ok_keeps_it(self):
        man, raw = bundle({"foo.py": "1\n"})
        ota_boot.check_and_stage(opener(man, raw))
        for _ in range(5):
            self.assertTrue(ota_boot.prepare())
            ota_boot.mark_ok()

    def test_fail_switches_off(self):
        man, raw = bundle({"foo.py": "1\n"})
        ota_boot.check_and_stage(opener(man, raw))
        ota_boot.prepare()
        ota_boot.fail("boom")
        self.assertFalse(ota_boot.STATE["active"])
        self.assertFalse(ota_boot.prepare())

    def test_newer_apk_drops_old_bundle(self):
        man, raw = bundle({"foo.py": "1\n"})
        ota_boot.check_and_stage(opener(man, raw))
        ota_boot.prepare()
        ota_boot.installed_version = lambda: "2.3.305"
        ota_boot.STATE["active"] = False
        self.assertFalse(ota_boot.prepare())

    def test_tampered_file_after_staging(self):
        man, raw = bundle({"foo.py": "1\n"})
        ota_boot.check_and_stage(opener(man, raw))
        ota_boot.prepare()
        ota_boot.mark_ok()
        (Path(self.tmp.name) / "ota" / "code" / "foo.py").write_text("evil\n")
        self.assertFalse(ota_boot.prepare())

    def test_network_error_never_raises(self):
        def boom(req, timeout=0): raise OSError("x")
        self.assertIn("नहीं हो सकी", ota_boot.check_and_stage(boom))


if __name__ == "__main__":
    unittest.main()
