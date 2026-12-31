"""B729: add rule 18 (state, every trade, every day, the votes of every minute: one file a month) and the owner's "stop all new trades" file to the nightly backup (records only).
Applied once by the away script; unknown shape = no change; the away script keeps a rollback copy."""
import sys

MARK = "# B729 rule 18"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'import glob as _g729, os as _o729\n'
       'for _x in [("side-share-state.json", PRIV), ("side-share-trades.jsonl", PRIV), ("side-share-days.jsonl", PRIV), ("hold-all.json", PRIV)] + '
       '[(_o729.path.basename(_f), PRIV) for _f in sorted(_g729.glob(_o729.path.join(str(PRIV), "side-share-min-*.jsonl")))]:\n'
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
        print("BACKUP_B729 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b729tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b729tmp", 0o755)
    os.replace(p + ".b729tmp", p)
    print("BACKUP_B729 ok")
