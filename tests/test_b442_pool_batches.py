import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_b318_auto_bot import make, ts  # noqa: E402
import auto_bot as ab  # noqa: E402

RULE = [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}]
SHARES = ["S%02d" % i for i in range(51)]


class B442PoolBatches(unittest.TestCase):
    def bot(self, t, moves):
        bot, opened, live = make(lambda: t[0])
        bot.cfg["pool"] = {"enabled": True, "extras": 8, "trade_stocks": False}
        bot.deps["universe"] = lambda: SHARES + ["NIFTY", "BANKNIFTY", "SENSEX"]
        bot.deps["spot"] = lambda n: 100.0 * (1 + moves.get(n, 0.0))
        bot.set_config(True, 4, 2, RULE)
        return bot

    def test_43_names_in_four_batches(self):
        b = ab.AutoBot.pool_batches(SHARES + ["NIFTY"], SHARES[:8])
        self.assertEqual([len(x) for x in b], [11, 11, 11, 10])
        self.assertFalse(set(SHARES[:8]) & {n for x in b for n in x})
        self.assertNotIn("NIFTY", {n for x in b for n in x})

    def test_one_batch_per_cycle_rotation_swap_limit_and_open_lock(self):
        t = [ts(9, 21)]
        moves = {}
        bot = self.bot(t, moves)
        bot._pool_open = {n: 100.0 for n in SHARES}
        bot.step()
        pool = bot.state["pool"]
        ex = list(pool["extras"])
        self.assertEqual(len(ex), 8)
        self.assertEqual(sum(len(x) for x in pool["batches"]), 43)
        # three names of the next batch suddenly move a lot -> at most 2 come in this cycle, the third in the next
        nxt = list(pool["next"])
        for n in nxt[:3]:
            moves[n] = 0.02
        keep = ex[0]
        bot.state["taken"] = [{"id": "x", "name": keep, "side": "CE", "t": t[0]}]
        bot.deps["open_ids"] = lambda: {"x"}
        t[0] += ab.POOL_CYCLE_S + 1
        bot.step()
        pool = bot.state["pool"]
        came = [n for n in nxt[:3] if n in pool["extras"]]
        self.assertEqual(len(came), 2)
        self.assertIn(keep, pool["extras"])              # a name with an open trade never leaves
        self.assertEqual(len(pool["extras"]), 8)
        self.assertEqual(pool["cycle"]["checked"], 8 + len(nxt))
        # the batch index moves on every cycle
        bi = pool["bi"]
        t[0] += ab.POOL_CYCLE_S + 1
        bot.step()
        self.assertEqual(bot.state["pool"]["bi"], (bi + 1) % len(bot.state["pool"]["batches"]))

    def test_next_batch_is_published_for_the_runner(self):
        t = [ts(9, 21)]
        got = []
        bot = self.bot(t, {})
        bot.deps["priority"] = lambda op, pool, now, batch=None: got.append(batch)
        bot.step()
        t[0] += 61
        bot.step()
        self.assertTrue(got and got[-1])
        self.assertFalse(set(got[-1]) & set(bot.state["pool"]["extras"]))

    def test_runner_and_flow_file_carry_the_batch(self):
        import tempfile, os
        import market_flow as mf
        p = os.path.join(tempfile.mkdtemp(), "prio.json")
        mf.write_priority(p, ["A"], ["B"], 1000, ["C", "D"])
        self.assertEqual(mf.read_priority(p, 1010), (["A"], ["B"]))
        self.assertEqual(mf.read_batch(p, 1010), ["C", "D"])
        run = (Path(__file__).resolve().parents[1] / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn("set(market_flow.read_batch(PRIORITY_FILE, started))", run)
        self.assertIn("market_flow.due([x for x in _pb if x in names], _last, now, 90, 1)", run)


    def test_app_watchlist_shows_batches_and_hides_chosen(self):
        src = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("if sym in _chosen:continue", src)
        self.assertNotIn("watch_batch_card", src)   # B671: only BSE is left in the pool, so there are no batches to show
        rep = (Path(__file__).resolve().parents[1] / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('check("pool_cycle"', rep)

    def test_report_line_has_the_cycle(self):
        t = [ts(9, 21)]
        bot = self.bot(t, {})
        bot.step()
        lines = ab.pool_summary(bot.cfg, bot.state)
        self.assertTrue(any("टोली-चक्र" in x for x in lines))


if __name__ == "__main__":
    unittest.main()
