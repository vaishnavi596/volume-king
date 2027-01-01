"""B739: add rule 19 (state, every trade, every day, what it saw every minute: one file a month) to the nightly backup (records only).
Applied once by the away script; unknown shape = no change; the away script keeps a rollback copy."""
import sys

MARK = "# B739 rule 19"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'import glob as _g739, os as _o739\n'
       'for _x in [("today-move-state.json", PRIV), ("today-move-trades.jsonl", PRIV), ("today-move-days.jsonl", PRIV)] + '
       '[(_o739.path.basename(_f), PRIV) for _f in sorted(_g739.glob(_o739.path.join(str(PRIV), "today-move-min-*.jsonl")))]:\n'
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
        print("BACKUP_B739 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b739tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b739tmp", 0o755)
    os.replace(p + ".b739tmp", p)
    print("BACKUP_B739 ok")
