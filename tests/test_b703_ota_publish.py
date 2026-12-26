import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# A small GitHub: one release with files, kept in a folder. FAIL = the n-th writing call is refused with 403 (and all later ones when it ends with "+").
GH = r'''#!%s -I
import json, os, shutil, sys, fnmatch
D = os.environ["FAKE"]; P = os.path.join(D, "state.json"); s = json.load(open(P)); a = sys.argv[1:]
def write():
    s["calls"] += 1; f = os.environ.get("FAIL", "")
    json.dump(s, open(P, "w"))
    if f and (s["calls"] == int(f.rstrip("+")) or (f.endswith("+") and s["calls"] >= int(f[:-1]))):
        print("HTTP 403: Resource not accessible by integration", file=sys.stderr); sys.exit(1)
def add(path, clobber):
    n = os.path.basename(path); old = [k for k, v in s["assets"].items() if v == n]
    if old and not clobber: sys.exit(1)
    for k in old: del s["assets"][k]
    s["next"] += 1; k = str(s["next"]); s["assets"][k] = n; shutil.copy(path, os.path.join(D, k))
if a[0] == "api":
    m = a[a.index("-X") + 1] if "-X" in a else "GET"; u = [x for x in a[1:] if x.startswith("repos/")][0].split("?")[0]
    if m == "GET" and "/tags/" in u:
        if not s["release"]: sys.exit(1)
        print(1)
    elif m == "GET":
        for k, v in s["assets"].items(): print(k, v)
    else:
        write(); k = u.rsplit("/", 1)[1]
        if k not in s["assets"]: sys.exit(1)
        if m == "DELETE": del s["assets"][k]
        else:
            n = a[a.index("-f") + 1].split("=", 1)[1]
            if n in s["assets"].values(): sys.exit(1)   # GitHub refuses a second file of the same name
            s["assets"][k] = n
elif a[1] == "upload":
    write(); [add(x, True) for x in a[3:] if not x.startswith("--")]
elif a[1] == "create":
    write(); s["release"] = True; [add(x, False) for x in a[3:5]]
elif a[1] == "download":
    d = a[a.index("--dir") + 1]; pat = a[a.index("--pattern") + 1]
    for k, v in s["assets"].items():
        if fnmatch.fnmatch(v, pat): shutil.copy(os.path.join(D, k), os.path.join(d, v))
        if os.environ.get("DAMAGE") and v.startswith("new-") and v.endswith(".zip") and fnmatch.fnmatch(v, pat): open(os.path.join(d, v), "ab").write(b"x")
elif a[1] == "edit": pass
else: sys.exit("deleted a release: " + " ".join(a))
s["hist"].append(sorted(s["assets"].values())); json.dump(s, open(P, "w"))
''' % sys.executable


class OtaPublish(unittest.TestCase):
    """B703: on 26 Dec the old phone package was deleted, GitHub refused the new one and none was left."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bin = os.path.join(self.d, "bin")
        os.mkdir(self.bin)
        for name, text in (("gh", GH), ("sleep", "#!/bin/sh\nexit 0\n")):
            p = os.path.join(self.bin, name)
            open(p, "w").write(text)
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        self.fake = os.path.join(self.d, "hub")
        os.mkdir(self.fake)
        self.put("1", b"old zip", "11")
        self.put("2", self.manifest(b"old zip"), "12")
        self.state({"release": True, "assets": {"11": "bundle.zip", "12": "manifest.json"}, "next": 12, "calls": 0, "hist": []})
        open(os.path.join(self.d, "bundle.zip"), "wb").write(b"new zip")
        open(os.path.join(self.d, "manifest.json"), "wb").write(self.manifest(b"new zip"))

    def manifest(self, z):
        return json.dumps({"zip_sha256": hashlib.sha256(z).hexdigest()}).encode()

    def put(self, _n, data, k):
        open(os.path.join(self.fake, k), "wb").write(data)

    def state(self, s=None):
        p = os.path.join(self.fake, "state.json")
        if s is not None:
            json.dump(s, open(p, "w"))
        return json.load(open(p))

    def run_it(self, attempt="1", **env):
        e = dict(os.environ, PATH=self.bin + os.pathsep + os.environ["PATH"], FAKE=self.fake, GITHUB_REPOSITORY="o/r", GITHUB_SHA="c" * 40,
                 GITHUB_RUN_NUMBER="77", GITHUB_RUN_ATTEMPT=attempt, **env)
        return subprocess.run(["bash", os.path.join(ROOT, "ops", "ota_publish.sh"), "bundle.zip", "manifest.json"], cwd=self.d, env=e, capture_output=True, text=True, timeout=60)

    def phone(self):
        """What a phone gets: 'old', 'new', or '' when it takes nothing (no manifest, or the bundle does not fit it)."""
        by = {v: k for k, v in self.state()["assets"].items()}
        if "manifest.json" not in by or "bundle.zip" not in by:
            return ""
        z = open(os.path.join(self.fake, by["bundle.zip"]), "rb").read()
        m = json.load(open(os.path.join(self.fake, by["manifest.json"])))
        return z.decode()[:3] if hashlib.sha256(z).hexdigest() == m["zip_sha256"] else ""

    def test_good_run_replaces_and_cleans_up(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.phone(), "new")
        self.assertEqual(sorted(self.state()["assets"].values()), ["bundle.zip", "manifest.json"])

    def test_any_refused_call_leaves_a_whole_package(self):
        self.run_it()
        total = self.state()["calls"]
        self.assertGreaterEqual(total, 7)
        for n in range(1, total + 1):
            self.setUp()
            r = self.run_it(FAIL=str(n))   # one refusal, then well again
            self.assertIn(self.phone(), ("old", "new"), "call %d\n%s" % (n, r.stderr))
            self.assertEqual(self.phone() == "new", r.returncode == 0, n)

    def test_github_refusing_from_the_start_keeps_the_old_one_and_is_red(self):
        r = self.run_it(FAIL="1+")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.phone(), "old")

    def test_a_broken_off_swap_is_finished_by_the_next_run(self):
        for n in range(1, 8):
            self.setUp()
            self.run_it(FAIL="%d+" % n)   # GitHub stays away: even putting the names back is refused
            r = self.run_it(attempt="2")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.phone(), "new")
            self.assertEqual(sorted(self.state()["assets"].values()), ["bundle.zip", "manifest.json"])

    def test_a_damaged_upload_never_goes_live(self):
        r = self.run_it(DAMAGE="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.phone(), "old")

    def test_first_package_ever(self):
        self.state({"release": False, "assets": {}, "next": 12, "calls": 0, "hist": []})
        self.assertEqual(self.run_it().returncode, 0)
        self.assertEqual(self.phone(), "new")

    def test_the_workflow_uses_it_and_deletes_no_release(self):
        w = open(os.path.join(ROOT, ".github", "workflows", "clone-b3-full-regression.yml"), encoding="utf-8").read()
        self.assertIn("bash ops/ota_publish.sh bundle.zip manifest.json", w)
        self.assertNotIn("gh release delete", w)
        self.assertIsNone(re.search(r"release\s+delete", open(os.path.join(ROOT, "ops", "ota_publish.sh"), encoding="utf-8").read()))


if __name__ == "__main__":
    unittest.main()
