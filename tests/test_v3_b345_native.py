import io, os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import v3_native


def _apk_bytes():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("AndroidManifest.xml", "x")
        z.writestr("pad.bin", os.urandom(1_200_000))
    return b.getvalue()


class _Resp(io.BytesIO):
    def __init__(self, data, length=True):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))} if length else {}
    def __enter__(self): return self
    def __exit__(self, *a): return False


class NativeB345(unittest.TestCase):
    def test_native_ok(self):
        self.assertFalse(v3_native.native_ok("2.3.300"))
        self.assertTrue(v3_native.native_ok("2.3.345"))
        self.assertTrue(v3_native.native_ok("2.4.0"))
        self.assertFalse(v3_native.native_ok(""))
        self.assertFalse(v3_native.native_ok("abc"))

    def test_download_ok_and_progress(self):
        data = _apk_bytes(); seen = []
        with tempfile.TemporaryDirectory() as d:
            p, sha = v3_native.download_apk("http://x/a.apk", d, lambda a, b: seen.append((a, b)),
                                            opener=lambda req, timeout: _Resp(data))
            self.assertTrue(os.path.exists(p)); self.assertEqual(len(sha), 64)
            self.assertEqual(seen[-1][0], len(data))
            self.assertFalse(os.path.exists(p + ".part"))

    def test_download_rejects_non_apk(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Exception):
                v3_native.download_apk("http://x/a.apk", d, opener=lambda req, timeout: _Resp(b"x" * 2_000_000))
            self.assertEqual(os.listdir(d), [])

    def test_download_rejects_short(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Exception):
                v3_native.download_apk("http://x/a.apk", d, opener=lambda req, timeout: _Resp(b"abc"))

    def test_wiring_and_files(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        m = open(os.path.join(root, "src", "main.py"), encoding="utf-8").read()
        for k in ("def update_install", "def app_restart", "def ota_next_staged", "v3_native.native_ok(APP_VERSION)"):
            self.assertIn(k, m)
        self.assertTrue(os.path.exists(os.path.join(root, "flutter_ext", "botking_installer", "lib", "src", "installer.dart")))
        py = open(os.path.join(root, "pyproject.toml"), encoding="utf-8").read()
        self.assertIn("REQUEST_INSTALL_PACKAGES", py); self.assertIn("botking_installer", py)
        self.assertIn('version = "2.4.0"', py)   # B550 fresh APK
        ob = open(os.path.join(root, "src", "ota_boot.py"), encoding="utf-8").read()
        self.assertIn("MAX_BAD_STARTS = 5", ob)


if __name__ == "__main__":
    unittest.main()


class PickBoardB346(unittest.TestCase):
    def test_app_wiring(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        m = open(os.path.join(root, "src", "main.py"), encoding="utf-8").read()
        for k in ("def picks_card", "def pick_dialog", "def pick_open_ticket", "clone_v2_gateway.auto_take", 'desk_host("picks",picks_card)'):
            self.assertIn(k, m)
        self.assertNotIn("picks_card(),   # B346", m)   # B619: old Home deleted; the board is on the one Home   # board sits just above the collapsed 9:20 tile
        c = open(os.path.join(root, "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"auto/take"', c); self.assertIn("def auto_take", c)
        g = open(os.path.join(root, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("/clone-v2/auto/take", g); self.assertIn("picks_refresh()", g); self.assertIn('payload["picks"]', g)
