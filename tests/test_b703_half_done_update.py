"""B703 (26 Dec): the real updater and the real installer run here in a folder of their own (every absolute path moved into it, sudo / systemctl /
curl replaced), and are broken off or refused at many places. Afterwards the server folder must hold ONE version, the old or the new, never both."""
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NEW = "b" * 40
IST = timezone(timedelta(hours=5, minutes=30))

STUBS = {
    # sudo: only runs plain file commands inside the box; swap, dd, chown ... do nothing
    "sudo": '#!/bin/bash\n[ "$1" = "-n" ] && shift\ncase "$(basename "$1")" in tee|test|mkdir|chmod|cp|mv|sed|systemctl|python3|python3.9|cat|grep) exec "$@";; install) shift; exec install $(echo "$*" | sed "s/-o root -g root//");; *) exit 0;; esac\n',
    "python3.9": '#!/bin/bash\nexec "%s" "$@"\n' % sys.executable,   # the box's own name for it: on GitHub Python lives under /opt
    "id": "#!/bin/bash\necho opc\n",
    "sleep": "#!/bin/bash\nexit 0\n",
    "sync": "#!/bin/bash\nexit 0\n",
    "journalctl": "#!/bin/bash\necho gone\n",
    "df": "#!/bin/bash\nprintf 'a\\nb 1 1 1 1 1\\n'\n",
    "systemctl": '#!/bin/bash\necho "$*" >> "$BOX/systemctl.log"\ncase "$*" in *is-active*) echo active;; "cat botking-replay.service") exit 0;; esac\nexit 0\n',
    "curl": '''#!/bin/bash
out=""; url=""; code=""; prev=""
for x in "$@"; do case "$prev" in -o) out="$x";; -w) code=1;; esac; case "$x" in http*) url="$x";; esac; prev="$x"; done
case "$url" in
 *127.0.0.1:8002*) [ -f "$BOX/SICK" ] && { [ -n "$code" ] && echo -n 500; exit 22; }; [ -n "$code" ] && echo -n 200; exit 0;;
 *raw.githubusercontent.com*) f="${url#*volume-king/}"; f="${f#*/}"; [ "$f" = "${CUT_FILE:-}" ] && exit 28
   [ "$f" = ops/install_server_away_20261127.sh ] && { cp "$BOX/installer.sh" "$out"; exit 0; }   # the copy whose paths are all in the box
   sed 's/OLD_OR_NEW = "old"/OLD_OR_NEW = "new"/' "$FROM/$f" > "${out:-/dev/stdout}"; case "$f" in *.py) echo 'B703_VERSION = "new"' >> "$out";; esac; exit 0;;
 *actions/runs*) echo '{"workflow_runs":[{"name":"BOT KING CLONE B3 Full Regression Gate (No APK)","created_at":"1","status":"completed","conclusion":"success"}]}';;
 *api.github.com*commits/pilot*) echo "%s" > "$out"; echo -n 200; exit 0;;
 *.atom*) echo "<id>Commit/%s</id>";;
 *) exit 22;;
esac
''' % (NEW, NEW),
}


class Bench(unittest.TestCase):
    def setUp(self):
        self.box = os.path.realpath(tempfile.mkdtemp(prefix="b703"))
        self.addCleanup(shutil.rmtree, self.box, True)
        self.root = os.path.join(self.box, "home/opc/botking-clone-v2-runtime")
        self.sig = os.path.join(self.root, "signals")
        self.priv = os.path.join(self.box, "home/opc/botking-clone-v2-private")
        for d in (self.sig, self.priv, os.path.join(self.box, "usr/local/bin"), os.path.join(self.box, "etc/systemd/system"), os.path.join(self.box, "bin")):
            os.makedirs(d)
        for name, text in STUBS.items():
            p = os.path.join(self.box, "bin", name)
            open(p, "w").write(text)
            os.chmod(p, 0o755)
        inst = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        # the running version: every .py the installer puts into the two folders, marked old
        for d, folder in ((self.root, "ROOT"), (self.sig, "SIG")):
            names = set()
            for m in re.finditer(r"for f in ([^;]+); do[^\n]*(?:\n  )?[^\n]*\"\$%s/\$f\"" % folder, inst):
                names |= set(m.group(1).split())
            names |= set(re.findall(r'"\$%s/([a-z0-9_]+\.py)"' % folder, inst))
            for n in names:
                src = [os.path.join(ROOT, x, n) for x in ("backend", "src") if os.path.exists(os.path.join(ROOT, x, n))]
                if src:
                    shutil.copy(src[0], os.path.join(d, n))
                    open(os.path.join(d, n), "a").write('\nB703_VERSION = "old"\n')
        self.before = self.versions()
        self.assertGreater(len(self.before), 50)
        self.inst = self.moved(inst)
        open(os.path.join(self.box, "installer.sh"), "w", encoding="utf-8").write(self.inst)
        self.assertNotRegex(re.sub(r"%s\S*" % re.escape(self.box), "", self.inst), r"(?<![\w.$}])/(etc|home|opt|swapfile|usr/local)")   # nothing points outside the box

    def moved(self, text):
        text = re.sub(r"(?<![\w.$}:])/(etc/|home/opc|opt/|swapfile-botking|usr/local/)", lambda m: self.box + "/" + m.group(1), text)
        return text.replace("/usr/bin/python3.9", self.box + "/bin/python3.9").replace("/usr/bin/python3", self.box + "/bin/python3.9").replace("python3.9 clone_replay", "true clone_replay")

    def versions(self):
        out = {}
        for d in (self.root, self.sig):
            for n in os.listdir(d):
                if n.endswith(".py"):
                    m = re.findall(r'^B703_VERSION = "(\w+)"', open(os.path.join(d, n), encoding="utf-8").read(), re.M)
                    out[os.path.relpath(os.path.join(d, n), self.root)] = m[-1] if m else "none"
        return out

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith("BOTKING")}
        e.pop("PYTHONPATH", None)
        e.update(PATH=os.path.join(self.box, "bin") + os.pathsep + os.environ["PATH"], BOX=self.box, FROM=ROOT, HOME=self.box, PYTHONDONTWRITEBYTECODE="1", **kw)
        return e

    def install(self, text=None, **kw):
        p = os.path.join(self.box, "i.sh")
        open(p, "w", encoding="utf-8").write(text or self.inst)
        return subprocess.run(["bash", p, NEW], env=self.env(**kw), capture_output=True, text=True, timeout=120)

    def one_version(self, which):
        v = self.versions()
        self.assertEqual({v[k] for k in self.before}, {which}, {k: x for k, x in v.items() if x != which})
        self.assertFalse(os.path.exists(os.path.join(self.root, ".prev", "OPEN")))
        self.assertEqual([n for n in os.listdir(self.root) if n.endswith(".back")], [])

    def test_good_install_is_whole(self):
        r = self.install()
        self.assertIn("SERVER_AWAY_INSTALL_OK", r.stdout, r.stdout[-1500:] + r.stderr[-1500:])
        self.one_version("new")

    def test_download_cut_off_leaves_the_old_version(self):
        for f in ("backend/clone_v2_gateway.py", "backend/auto_bot.py", "backend/sim_bot.py", "src/v3_equity_session_calendar.py"):   # first, middle, last, and one of the phone's modules
            self.assertTrue(os.path.exists(os.path.join(ROOT, f)), f)
            r = self.install(CUT_FILE=f)
            self.assertNotIn("INSTALL_OK", r.stdout)
            self.one_version("old")

    def test_new_version_not_healthy_goes_back(self):
        open(os.path.join(self.box, "SICK"), "w").close()
        r = self.install()
        self.assertNotIn("INSTALL_OK", r.stdout)
        self.assertIn("ROLLED_BACK", r.stdout)
        self.one_version("old")
        log = open(os.path.join(self.box, "systemctl.log")).read().splitlines()
        self.assertEqual(sum(1 for x in log if x.startswith("restart botking-clone-v2.service")), 2)   # once for the new, once more for the old version

    def copy_steps(self):
        """Line numbers after the snapshot where runtime files are being replaced."""
        lines = self.inst.splitlines()
        a = next(i for i, x in enumerate(lines) if x.startswith("prev_take ||"))
        b = next(i for i, x in enumerate(lines) if x.startswith('PYTHONPATH="$ROOT"'))
        return lines, a, b

    def broken(self, at, how):
        lines, a, b = self.copy_steps()
        return "\n".join(lines[:at] + [how] + lines[at:]) + "\n"

    def test_a_failing_copy_puts_everything_back(self):
        """Full disk in the middle: before B703 the run just ended there and left new and old modules side by side."""
        lines, a, b = self.copy_steps()
        for at in (a + 2, a + 8):
            r = self.install(self.broken(at, "false   # disk full"))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("OLD_VERSION_BACK", r.stdout)
            self.one_version("old")

    def test_services_that_do_not_start_are_started_again_on_the_old_files(self):
        """The restart command itself failing ended the run before B703, without going back."""
        lines, a, b = self.copy_steps()
        at = next(i for i, x in enumerate(lines) if x == 'sudo systemctl restart "$SERVICE" "$RUNNER"')
        r = self.install("\n".join(lines[:at] + ["false   # restart refused"] + lines[at + 1:]) + "\n")
        self.assertNotEqual(r.returncode, 0)
        self.one_version("old")
        self.assertIn("restart botking-clone-v2.service botking-clone-signal-runner.service", open(os.path.join(self.box, "systemctl.log")).read())

    def test_killed_half_way_is_repaired_by_the_next_run(self):
        """kill -9 (memory, power): nothing can run at that moment, so the next minute's run puts the old files back first."""
        lines, a, b = self.copy_steps()
        r = self.install(self.broken(b, "kill -9 $$"))
        self.assertEqual(r.returncode, -signal.SIGKILL)
        self.assertEqual(set(self.versions()[k] for k in self.before), {"new", "old"} if "old" in self.versions().values() else {"new"})
        self.assertNotIn("restart botking-clone-v2.service", open(os.path.join(self.box, "systemctl.log")).read())   # the old version was still running
        open(os.path.join(self.box, "SICK"), "w").close()   # ... and even when that next try is refused
        r = self.install()
        self.assertIn("stopped half-way", r.stdout)
        self.one_version("old")
        os.remove(os.path.join(self.box, "SICK"))
        self.assertIn("SERVER_AWAY_INSTALL_OK", self.install().stdout)
        self.one_version("new")

    # ---- the updater itself ----
    def updater(self, now, **kw):
        """One run of the real updater at a chosen IST time; every action part (GitHub note, phone request) is empty."""
        up = self.moved(open(os.path.join(ROOT, "ops", "botking_autoupdate.sh"), encoding="utf-8").read())
        p = os.path.join(self.box, "u.sh")
        open(p, "w", encoding="utf-8").write(up)
        open(os.path.join(self.priv, "autoupdate-seen.sha"), "w").write(NEW + "\n")
        real = shutil.which("date")
        d = os.path.join(self.box, "bin", "date")
        stamp = int(now.timestamp())
        open(d, "w").write('#!/bin/bash\nfor x in "$@"; do case "$x" in -d|--date*) exec %s "$@";; esac; done\nexec %s -d @%d "$@"\n' % (real, real, stamp))
        os.chmod(d, 0o755)
        # the calendar must see the same clock
        cal = os.path.join(self.root, "v3_equity_session_calendar.py")
        self.assertIsNone(re.search(r"(?<![\w.$}])/home/opc", re.sub(r"%s\S*" % re.escape(self.box), "", up)))
        s = open(cal, encoding="utf-8").read()
        open(cal, "w", encoding="utf-8").write(re.sub(r"return datetime\.(now\(IST\)|fromtimestamp\(\d+, IST\))", "return datetime.fromtimestamp(%d, IST)" % stamp, s))
        return subprocess.run(["bash", p], env=self.env(**kw), capture_output=True, text=True, timeout=120)

    def result(self):
        p = os.path.join(self.priv, "autoupdate-status.json")
        return re.search(r'"result":"(\w+)"', open(p).read()).group(1) if os.path.exists(p) else None

    def test_market_day_waits_and_holiday_installs(self):
        r = self.updater(datetime(2026, 12, 28, 11, 0, tzinfo=IST))
        self.assertEqual((self.result(), r.returncode), ("WAITING_FOR_MARKET_CLOSE", 0), r.stdout + r.stderr[-800:])
        self.one_version("old")
        os.remove(os.path.join(self.priv, "autoupdate-status.json"))
        os.remove(os.path.join(self.priv, "autoupdate-gate-last"))   # else it asks the gate again only after 120 s
        r = self.updater(datetime(2026, 12, 25, 11, 0, tzinfo=IST))
        self.assertEqual((self.result(), r.returncode), ("UPDATED_OK", 0), r.stdout + r.stderr[-800:])

    def test_urgent_daytime_install_ends_with_code_0(self):
        open(os.path.join(self.priv, "autoupdate-liveok.sha"), "w").write(NEW + "\n")
        r = self.updater(datetime(2026, 12, 28, 11, 0, tzinfo=IST))
        self.assertEqual(self.result(), "UPDATED_OK", r.stdout + r.stderr[-800:])
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("start --no-block botking-replay.service", open(os.path.join(self.box, "systemctl.log")).read())   # still no replay in market hours

    def test_no_calendar_is_a_market_day(self):
        os.remove(os.path.join(self.root, "v3_equity_session_calendar.py"))
        open(os.path.join(self.root, "v3_equity_session_calendar.py"), "w").write("broken(")
        r = self.updater(datetime(2026, 12, 25, 11, 0, tzinfo=IST))
        self.assertEqual(self.result(), "WAITING_FOR_MARKET_CLOSE", r.stdout)


if __name__ == "__main__":
    unittest.main()
