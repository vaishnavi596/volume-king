"""B693: add the Demo rules' records (ETH 3+2 hedge, BTC 4-hour trend, gold 2x line and the record table) to the nightly backup.
Records and settings only - never a key file (keys.env, inbox-*.json). Applied once by the away script after B690; unknown shape = no
change; the away script keeps a rollback copy."""
import sys

MARK = "# B693 demo rules"
ANCHOR = 'for _x in (("filter-lab.json", PRIV), ("morning-spread.json", PRIV), ("morning-spread-days.jsonl", PRIV)):\n'
ADD = (MARK + "\n"
       'for _x in (("delta-rules/trades.jsonl", PRIV), ("delta-rules/paper-trades.jsonl", PRIV), ("delta-rules/signals.jsonl", PRIV),\n'
       '           ("delta-rules/rules.json", PRIV), ("delta-rules/settings.json", PRIV), ("delta-rules/settings-log.jsonl", PRIV),\n'
       '           ("delta-rules/eth/trades.jsonl", PRIV), ("delta-rules/eth/demo.json", PRIV), ("delta-rules/eth/settings.json", PRIV),\n'
       '           ("delta-rules/eth/settings-log.jsonl", PRIV), ("crypto/h4.json", PRIV)):\n'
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
        print("BACKUP_B693 " + ("already" if MARK in old else "NOTE: unknown shape, not changed"))
        sys.exit(0)
    compile(new, p, "exec")
    import os
    with open(p + ".b693tmp", "w") as fh:
        fh.write(new)
    os.chmod(p + ".b693tmp", 0o755)
    os.replace(p + ".b693tmp", p)
    print("BACKUP_B693 ok")
