"""B686 (owner 24 Dec "हाँ, तीनों भेज दो"): repair the nightly backup's count.

What went wrong: B676 replaced put() and with it the "B675" mark. A later install saw no mark and ran the B675 step again.
That step adds a 409 retry after the first line '    c, _ = api("PUT", path, body)'; in B676's put() that text sits inside the
try loop (8 spaces), so the two B675 lines landed at the wrong indent and ended the loop early: every file was sent three times,
the success line could no longer be reached, and backup-last.json showed ok 0 / fail 20+ while the files did arrive.
B676's put() already tries 3 times with a fresh sha, so the B675 lines are simply taken out again.

This only rewrites the backup script itself (the away script keeps a rollback copy); no record is touched or deleted.
It also leaves a "B675" note outside put(), so an older install script never runs the B675 step again.
Safe to run any number of times. Usage: python3 backup_b686_patch.py /usr/local/bin/botking-journal-backup.py
"""
import re
import sys

MARK = "# B686 count repair"
NOTE = MARK + " (B675's 409 retry is inside B676's put(); B675 step must not run again)\n"
BAD = re.compile(r'(\n        c, _ = api\("PUT", path, body\)\n)    if c == 409:[^\n]*B675[^\n]*\n        time\.sleep\(4\); g, j = api\("GET", path\)[^\n]*\n')


def patch(s):
    """The repaired text, or None when there is nothing to do or the shape is unknown."""
    if "# B676" not in s or "def put(name, raw, once=False):" not in s:
        return None
    new, n = BAD.subn(r"\1", s)
    if MARK not in new:
        new = new.replace("\ndef put(name, raw, once=False):", "\n" + NOTE + "def put(name, raw, once=False):", 1)
    if new == s:
        return None
    m = re.search(r"\ndef put\(name, raw, once=False\):\n((?:[ \t][^\n]*\n|\n)*)", new)
    if not m or "B675" in m.group(1) or "        if c in (200, 201):" not in m.group(1):
        return None
    return new


if __name__ == "__main__":
    p = sys.argv[1]
    old = open(p).read()
    new = patch(old)
    if new is None:
        print("BACKUP_B686 " + ("already" if MARK in old and not BAD.search(old) else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b686tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b686tmp", 0o755)
    os.replace(p + ".b686tmp", p)
    print("BACKUP_B686 ok")
