"""B721: add the separate paper line "one-way day" (its state, every trade, every day) to the nightly backup (records only). Applied once by the away
script; unknown shape = no change; the away script keeps a rollback copy."""
import sys

MARK = "# B721 one-way day"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'for _x in (("one-way-state.json", PRIV), ("one-way-trades.jsonl", PRIV), ("one-way-days.jsonl", PRIV)):\n'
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
        print("BACKUP_B721 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b721tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b721tmp", 0o755)
    os.replace(p + ".b721tmp", p)
    print("BACKUP_B721 ok")
