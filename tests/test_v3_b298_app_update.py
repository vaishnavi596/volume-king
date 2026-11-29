import unittest
import v3_app_update as u


def rel(tag, apk=True, **kw):
    d = {"tag_name": tag, "body": "बदलाव", "assets": ([{"name": "x.apk", "browser_download_url": "https://e/" + tag, "size": 52428800}] if apk else [])}
    d.update(kw)
    return d


class AppUpdate(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(u.parse_version("v2.3.271"), (2, 3, 271))
        self.assertIsNone(u.parse_version("abc"))
        self.assertGreater(u.parse_version("2.3.271"), u.parse_version("2.3.99"))

    def test_picks_newest_for_role_only(self):
        r = [rel("master-v2.3.271"), rel("clone-v2.3.272"), rel("master-v2.3.272")]
        self.assertEqual(u.pick_release(r, "master", "2.3.270")["version"], "2.3.272")
        self.assertEqual(u.pick_release(r, "clone", "2.3.270")["version"], "2.3.272")

    def test_none_when_current_or_missing_apk_or_draft(self):
        self.assertIsNone(u.pick_release([rel("master-v2.3.270")], "master", "2.3.270"))
        self.assertIsNone(u.pick_release([rel("master-v2.3.271", apk=False)], "master", "2.3.270"))
        self.assertIsNone(u.pick_release([rel("master-v2.3.271", draft=True)], "master", "2.3.270"))
        self.assertIsNone(u.pick_release([rel("master-v2.3.271", prerelease=True)], "master", "2.3.270"))

    def test_size_and_url(self):
        p = u.pick_release([rel("master-v2.3.271")], "master", "2.3.270")
        self.assertEqual(p["size_mb"], 50.0)
        self.assertTrue(p["url"].startswith("https://"))

    def test_check_never_raises(self):
        def bad(req, timeout=0):
            raise OSError("no net")
        self.assertEqual(u.check("master", "2.3.270", opener=bad)["state"], "error")

    def test_status_text(self):
        self.assertIn("नया वर्ज़न 2.3.271", u.status_text({"state": "new", "version": "2.3.271"}, "2.3.270"))
        self.assertIn("नवीनतम", u.status_text({"state": "latest"}, "2.3.270"))


if __name__ == "__main__":
    unittest.main()
