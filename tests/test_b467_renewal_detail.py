import io, sys, unittest, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend.dhan_renewal_scheduler import _http_detail


class B467(unittest.TestCase):
    def test_http_code_and_hidden_token(self):
        e = urllib.error.HTTPError("u", 401, "x", {}, io.BytesIO(b'{"errorCode":"DH-901","t":"' + b"A" * 60 + b'"}'))
        d = _http_detail(e)
        self.assertIn("HTTP 401", d)
        self.assertIn("DH-901", d)
        self.assertNotIn("A" * 30, d)

    def test_other_errors_empty(self):
        self.assertEqual(_http_detail(ValueError("x")), "")


if __name__ == "__main__":
    unittest.main()
