"""B723: add the 09:31 shares that pass both conditions (state, every day, their paper book) to the nightly backup (records only). Applied once by the away
script; unknown shape = no change; the away script keeps a rollback copy."""
import sys

MARK = "# B723 strict five"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'for _x in (("strict-state.json", PRIV), ("strict-days.jsonl", PRIV), ("paper_state.json.strict.json", RUNTIME)):\n'
       '    if _x not in FILES: FILES.append(_x)\n')


def patch(s):
    if MARK in s or s.count(ANCHOR) != 1:
        return None
    return s.replace(ANCHOR, ADD + ANCHOR, 1)


if __name__ == "__main__":
    p = sys.argv[1]
    old = open(p).read()
    new = patch(old)
    if new is None:
        print("BACKUP_B723 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b723tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b723tmp", 0o755)
    os.replace(p + ".b723tmp", p)
    print("BACKUP_B723 ok")
