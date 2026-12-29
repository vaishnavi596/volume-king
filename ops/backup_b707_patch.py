"""B707: add the weekend tool's own book (weekend-trades.jsonl, weekend.json) to the nightly backup (records only). Applied once by the away
script after B705; unknown shape = no change; the away script keeps a rollback copy."""
import sys

MARK = "# B707 weekend tool"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'for _x in (("crypto/weekend-trades.jsonl", PRIV), ("crypto/weekend.json", PRIV)):\n'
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
        print("BACKUP_B707 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b707tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b707tmp", 0o755)
    os.replace(p + ".b707tmp", p)
    print("BACKUP_B707 ok")
