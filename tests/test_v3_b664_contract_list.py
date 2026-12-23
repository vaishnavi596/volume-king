"""B664: Dhan's contract list (31 MB) is read line by line from a file and never on a market day 09:00-15:45 while a usable list is there."""
import contextlib
import io
import json
import os
import sys
import tempfile
import tracemalloc
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path[:0] = ["src", "backend"]
import clone_signal_runner as r

HEAD = "SEM_EXM_EXCH_ID,SEM_SEGMENT,SEM_SMST_SECURITY_ID,SEM_INSTRUMENT_NAME,SEM_TRADING_SYMBOL,SEM_LOT_UNITS,SEM_EXPIRY_DATE,SEM_STRIKE_PRICE,SEM_OPTION_TYPE\n"


def ts(day, hm):
    return datetime.strptime("2026-12-%02d %s" % (day, hm), "%Y-%m-%d %H:%M").replace(tzinfo=r.IST).timestamp()


def body(pad=0):
    out, sid = [HEAD, "NSE,I,21,INDEX,INDIA VIX,1,,,\n"], 100
    for n in list(r.SYMBOLS) + list(r.STOCK_ROSTER):
        ex, idx = ("BSE" if n == "SENSEX" else "NSE"), n in r.SYMBOLS
        for exp in ("2026-12-15", "2026-12-29", "2027-01-27"):
            sid += 1
            out.append("%s,D,%d,%s,%s-Dec2026-FUT,65,%s 14:30:00,,\n" % (ex, sid, "FUTIDX" if idx else "FUTSTK", n, exp))
            for side in ("CE", "PE"):
                sid += 1
                out.append("%s,D,%d,%s,%s-Dec2026-100-%s,65,%s 14:30:00,100.0,%s\n" % (ex, sid, "OPTIDX" if idx else "OPTSTK", n, side, exp, side))
    out.append("NSE,E,9,EQUITY,X" + "y" * 60 + ",1,,,\n" if not pad else "")
    out.extend("NSE,E,%d,EQUITY,SOMENAME%d%s,1,,,\n" % (900000 + i, i, "z" * 80) for i in range(pad))
    return "".join(out).encode()


class Resp(io.BytesIO):
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}


class ContractList(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        b = Path(self.dir.name)
        self.calls = []
        self.data, self.length = body(), None
        r.MASTER_TRY[0] = 0.0
        self.addCleanup(lambda: r.MASTER_TRY.__setitem__(0, 0.0))

        def urlopen(url, timeout=None):
            self.calls.append(url)
            if self.data is None:
                raise OSError("down")
            return Resp(self.data, self.length)
        for k, v in (("LOT_FILE", b / "lot-sizes.json"), ("CONTRACT_FILE", b / "option-contracts.json"),
                     ("FUTURES_FILE", b / "futures-contracts.json"), ("VIX_ID_FILE", b / "vix-id.json")):
            p = mock.patch.object(r, k, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(r.urllib.request, "urlopen", urlopen)
        p.start()
        self.addCleanup(p.stop)

    def load(self, day, hm):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            lots = r.load_lot_sizes(ts(day, hm))
        self.said = out.getvalue()
        self.assertEqual([f for f in os.listdir(self.dir.name) if f.endswith(".tmp")], [])
        return lots

    def test_files_have_every_name_and_only_live_contracts(self):
        lots = self.load(23, "07:00")
        names = list(r.SYMBOLS) + list(r.STOCK_ROSTER)
        self.assertEqual(sorted(lots), sorted(names))
        futs = json.loads(r.FUTURES_FILE.read_text())["futures"]
        self.assertEqual({k: v[3] for k, v in futs.items()}, {n: "2026-12-29" for n in names})
        opts = json.loads(r.CONTRACT_FILE.read_text())["contracts"]
        text = self.data.decode()
        self.assertEqual(opts, r.parse_option_contracts(io.StringIO(text), "2026-12-23"))
        self.assertEqual(json.loads(r.VIX_ID_FILE.read_text())["id"], 21)
        self.assertIn("lots %d/%d | futures %d/%d" % ((len(names),) * 4), self.said)

    def test_never_in_the_market_with_a_usable_list(self):
        self.load(22, "22:06")
        self.load(23, "06:59")
        self.assertEqual(len(self.calls), 1)
        self.load(23, "07:00")
        self.assertEqual(len(self.calls), 2)
        for hm in ("09:00", "09:15", "10:06", "15:44"):
            self.load(23, hm)
        self.assertEqual(len(self.calls), 2)
        self.load(23, "19:00")
        self.assertEqual(len(self.calls), 3)

    def test_old_but_usable_list_waits_for_the_close(self):
        self.load(22, "20:00")
        self.assertTrue(self.load(23, "09:20"))   # server was off at 07:00
        self.assertTrue(self.load(23, "15:44"))
        self.assertEqual(len(self.calls), 1)
        self.load(23, "15:45")
        self.assertEqual(len(self.calls), 2)

    def test_no_list_or_new_roster_loads_in_the_market(self):
        self.assertTrue(self.load(23, "10:30"))
        self.assertEqual(len(self.calls), 1)
        d = json.loads(r.LOT_FILE.read_text())
        d["roster"] = d["roster"][:-1]
        r.LOT_FILE.write_text(json.dumps(d))
        self.load(23, "10:40")
        self.assertEqual(len(self.calls), 2)

    def test_expired_futures_are_read_again_once_in_the_market(self):
        self.load(29, "20:00")
        self.load(30, "10:00")   # the 29 Dec contracts are gone, the morning read was missed
        self.assertEqual(len(self.calls), 2)
        self.assertEqual({v[3] for v in json.loads(r.FUTURES_FILE.read_text())["futures"].values()}, {"2027-01-27"})
        self.load(30, "11:00")
        self.assertEqual(len(self.calls), 2)

    def test_failed_or_cut_off_download_keeps_the_old_list(self):
        old = self.load(22, "22:06")
        before = [f.read_bytes() for f in (r.LOT_FILE, r.CONTRACT_FILE, r.FUTURES_FILE)]
        self.length = len(self.data) + 10
        self.assertEqual(self.load(23, "07:00"), old)
        self.assertIn("failed", self.said)
        self.data = None
        self.assertEqual(self.load(23, "07:01"), old)
        self.assertEqual(len(self.calls), 2)   # the next try is 5 minutes later
        self.assertEqual(self.load(23, "07:05"), old)
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(before, [f.read_bytes() for f in (r.LOT_FILE, r.CONTRACT_FILE, r.FUTURES_FILE)])

    def test_memory_stays_small(self):
        self.data = body(pad=60000)   # ~6.5 MB
        tracemalloc.start()
        try:
            self.load(23, "07:00")
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 2_500_000)


if __name__ == "__main__":
    unittest.main()
