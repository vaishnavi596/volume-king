"""B667: the gateway glue of the 09:31 version - the two paper books, endpoints. Runs in its own process because the paper threads start with it."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = r'''
import json, os, sys, time
# B675: the clock of this process stands at Monday 28 Dec 2026, 08:30 IST. With the real one the test failed on market days from 15:15 to 15:35 (the books square off
# every open trade then), now and then from 09:31 on (the morning loop had already looked at the list), and for good once 29 Dec 2026, the expiry used here, is over.
_real, _start = time.time, time.time()
time.time = lambda: 1798426800 + _real() - _start
sys.path[:0] = [os.path.join(sys.argv[1], "backend"), os.path.join(sys.argv[1], "src")]
base = os.environ["BOTKING_PRIVATE_DIR"]
con = {"NIFTY|%s|25400|%s" % (e, s): ["NSE_FNO", 900 + k, 65] for k, e in enumerate(("2026-12-29", "2027-01-05", "2027-03-30")) for s in ("CE", "PE")}   # B721
con.update({"BSE|2026-12-29|%d|%s" % (2400 + 100 * i, s): ["NSE_FNO", 100 + i * 2 + (s == "PE"), 375] for i in range(5) for s in ("CE", "PE")})
json.dump({"stocks": 2, "contracts": con}, open(os.environ["BOTKING_OPTION_CONTRACTS"], "w"))
rows = {"BSE": {"ok": True, "why": [], "v16": 1000, "rng": 3.0}, "INFY": {"ok": False, "why": ["costly"], "v16": 1000}}
json.dump({"v": 1, "for": "2030-01-02", "data": "2030-01-01", "made": 1, "rows": rows, "top": ["BSE"], "n": [2, 2, 1], "whole": True}, open(os.path.join(base, "morning-ready.json"), "w"))
import clone_v2_gateway as g
from fastapi.testclient import TestClient
key = b"k" * 40
app = g.create_app(key_bytes=key, market_feed_factory=lambda: None, market_registry={"BSE": ("NSE_EQ", 1), "INFY": ("NSE_EQ", 2)})
c = TestClient(app)
h = {"X-BotKing-Key": key.decode()}
bot, paper, m9, out = app.state.morning_bot, app.state.paper_engine, app.state.paper_m9, {}
bot.load_ready()
out["chain"] = bot.deps["chain"]("BSE")
ct = bot.deps["contract"]("BSE", "2026-12-29", 2500.0, "CE")
p = bot.deps["open"]("BSE", "2026-12-29", 2500.0, "CE", ct, 100.0, 75.0, [99.5, 100.0])
paper.set_settings(100, True)
q = paper.open_option("BSE 2500 CE 29Dec26", {"seg": "NSE_FNO", "sid": 104}, 375, 1, 100, 93, 105)   # the old bot in the same option: neither sees the other
app.state.books.observe({"BSE 2500 CE 29Dec26": 92.0})
out["both"] = (len(paper.open_positions()), len(m9.open_positions()), paper.orders()["orders"][0]["reason"])
try:
    paper.open_option("BSE 2500 CE 29Dec26", {"seg": "NSE_FNO", "sid": 104}, 375, 1, 100, 93, 105)
    out["limit"] = "open"
except ValueError:
    out["limit"] = "stopped"
p2 = bot.deps["open"]("BSE", "2026-12-29", 2600.0, "CE", bot.deps["contract"]("BSE", "2026-12-29", 2600.0, "CE"), 50.0, 37.5, [49.5, 50.0])
m9.last_price["BSE 2600 CE 29Dec26"] = 55.0
out["hand"] = c.post("/clone-v2/paper/close", headers=h, json={"id": p2["id"]}).json()["position"]["status"]
out["main"] = [(x["symbol"], x["src"], x["carry"], x["target"]) for x in m9.open_positions()]
bot.deps["close"](p["id"], 110.0, "TIME_1514")
out["closed"] = (bot.deps["position"](p["id"])["status"], bot.deps["position"](p["id"])["net_pnl"])
v = c.get("/clone-v2/paper/cards", headers=h).json()
out["cards"] = (v["morning"]["both"]["m"]["n"], v["morning"]["ready"]["n"], v["live_orders_enabled"])
out["skip"] = c.post("/clone-v2/morning/skip", headers=h, json={"name": "BSE", "on": True}).json()["skip"]
out["bad"] = c.post("/clone-v2/morning/skip", headers=h, json={"name": "XX", "on": True}).status_code
out["noauth"] = c.post("/clone-v2/morning/skip", json={"name": "BSE"}).status_code
out["nomode"] = c.post("/clone-v2/morning/mode", headers=h, json={"mode": "old4"}).status_code
five, p5 = app.state.five_bot, app.state.paper_five
a = five.deps["open"]("BSE", "2026-12-29", 2700.0, "PE", ct, 60.0, 45.0, [59.5, 60.0])
b = bot.deps["open"]("BSE", "2026-12-29", 2700.0, "PE", ct, 60.0, 45.0, [59.5, 60.0])   # the same option in both versions: once in each book
out["five"] = (len(p5.open_positions()), len(m9.open_positions()), len(p5.positions), a["id"] != b["id"], p5.positions[0]["tag"])
p5.last_price["BSE 2700 PE 29Dec26"] = 66.0
out["five_hand"] = (c.post("/clone-v2/paper/close", headers=h, json={"id": a["id"]}).json()["position"]["status"], len(m9.open_positions()))
five.step(); v = c.get("/clone-v2/paper/cards", headers=h).json()["morning"]["five"]
out["five_card"] = (v["of"], v["st"], v["today"]["n"], v["check"]["paused"])
st, p6 = app.state.strict_bot, app.state.paper_strict   # B723: the 09:31 shares that pass both conditions - a book of its own, closed by hand over the same route
s0 = (len(p5.positions), len(m9.positions))
x = st.deps["open"]("BSE", "2026-12-29", 2700.0, "PE", st.deps["contract"]("BSE", "2026-12-29", 2700.0, "PE"), 100.0, 75.0, [99.6, 100.0])
p6.last_price["BSE 2700 PE 29Dec26"] = 110.0
got = c.post("/clone-v2/paper/close", headers=h, json={"id": x["id"]}).json()["position"]["status"]
st.step(); v = c.get("/clone-v2/paper/cards", headers=h).json()["morning"]["strict"]
out["strict"] = (p6.quote_fn is p5.quote_fn, st.main is app.state.morning_bot and st.main.five is five, x["tag"] if "tag" in x else next(z for z in p6.positions if z["id"] == x["id"])["tag"], got, (len(p5.positions), len(m9.positions)) == s0,
                 v["st"], v["prem"], v["over"], v["today"]["n"])
auto = app.state.auto_bot   # B709: the 1-3-6 lots - the paper word, and the switch over the phone's own route
r0 = c.get("/clone-v2/auto/config", headers=h).json()
save = lambda **k: c.post("/clone-v2/auto/config", headers=h, json=dict({"enabled": True, "rules": [{"name": "NIFTY", "start": "09:20", "end": "15:15"}]}, **k)).json()["lots136"]
out["l136"] = (auto.deps["paper_only"]() is True, r0["lots136"], save(), save(lots136=False), save(), save(lots136=True), c.get("/clone-v2/auto/status", headers=h).json()["l136"]["on"])
hold = lambda on: c.post("/clone-v2/auto/hold", headers=h, json={"on": on})   # B710: Home's stop for today; B711: the switch of the three-loss stop
book = lambda: c.get("/clone-v2/paper/book", headers=h).json()
b0, h1, b1 = book(), hold(True).json(), book()
out["hold"] = (b0["bot_day"]["held"], h1["held"]["net"] is not None, b1["bot_day"]["held"] == h1["held"], hold(False).json()["held"], c.post("/clone-v2/auto/hold", json={"on": True}).status_code,
               all("bot" in o and "step" in o and "lots" in o for o in b1["orders"]), r0["stop3"])
save3 = c.post("/clone-v2/auto/config", headers=h, json={"enabled": True, "rules": [{"name": "NIFTY", "start": "09:20", "end": "15:15"}], "stop3": False}).json()
out["stop3"] = (save3["stop3"], save3["lots136"])
ow = app.state.oneway   # B721: the separate paper line - its own switch over the same route, its block with the cards, NIFTY's near expiries only
cfg = lambda **k: c.post("/clone-v2/auto/config", headers=h, json=dict({"enabled": True, "rules": [{"name": "NIFTY", "start": "09:20", "end": "15:15"}]}, **k)).json()
n0 = json.dumps(auto.get_config(), sort_keys=True)
out["oneway"] = (r0["oneway"], cfg()["oneway"], cfg(oneway=False)["oneway"], ow.s["on"], cfg()["oneway"], cfg(oneway=True)["oneway"], "oneway" in auto.get_config(), json.dumps(auto.get_config(), sort_keys=True) == n0)
ow.step()
out["oneway_card"] = (c.get("/clone-v2/paper/cards", headers=h).json()["oneway"]["v"], ow.deps["chain"]("NIFTY"), ow.deps["regime"](time.time())["level"], ow.err)
sh = app.state.side_share   # B729: rule 18 - the bot's own nine votes, read only; nothing while the tables are old; its own switch, its block with the cards and its row in the list of rules
out["side70"] = (r0["side70"], cfg(side70=False)["side70"], sh.s["on"], cfg()["side70"], cfg(side70=True)["side70"], "side70" in auto.get_config(), json.dumps(auto.get_config(), sort_keys=True) == n0)
tab = lambda ago: [json.dump({"at": time.time() - ago, "rows": {"NIFTY": r}}, open(os.path.join(base, f), "w")) for f, r in
                   (("boxes-latest.json", {k: {"b": 3, "s": 1} for k in "TCFO"}), ("scanner-latest.json", {"5m": {"votes": []}}))]
os.environ.update(BOTKING_BOXES_FILE=os.path.join(base, "boxes-latest.json"), BOTKING_SCANNER_FILE=os.path.join(base, "scanner-latest.json"))
before = json.dumps(auto.state, sort_keys=True, default=str)
tab(10); got = sh.deps["votes"]("NIFTY", time.time()); none = sh.deps["votes"]("BSE", time.time())
tab(400); os.utime(os.path.join(base, "boxes-latest.json"), (1, 1)); os.utime(os.path.join(base, "scanner-latest.json"), (1, 1)); old = sh.deps["votes"]("NIFTY", time.time())
sh.step(); v = c.get("/clone-v2/paper/cards", headers=h).json()
r18 = next(r for r in v["rules"]["rows"] if r["no"] == 18)
out["side70_card"] = ({k: got[k] for k in "TCFO"}, none, old, before == json.dumps(auto.state, sort_keys=True, default=str), v["side70"]["v"], len(v["side70"]["rows"]), sh.deps["chain"]("NIFTY"), sh.deps["chain"]("BSE"), sh.err, r18["on"], r18["nm"])
td = app.state.today_move   # B739: rule 19 - the main bot's names, the server's own candles and daily bars; its own switch, its block with the cards and its row in the list of rules
out["today"] = (r0["today"], cfg(today=False)["today"], td.s["on"], cfg()["today"], cfg(today=True)["today"], "today" in auto.get_config(), json.dumps(auto.get_config(), sort_keys=True) == n0)
td.step(); v = c.get("/clone-v2/paper/cards", headers=h).json()
r19 = next(r for r in v["rules"]["rows"] if r["no"] == 19)
out["today_card"] = (td.deps["names"]() == auto.night_view()["names"], v["today"]["v"], td.deps["chain"]("NIFTY"), td.deps["daily"]("NIFTY") is None, td.err, r19["on"], r19["nm"])
out["files"] = sorted(f for f in os.listdir(os.path.dirname(os.environ["BOTKING_PAPER_STATE_FILE"])) if "paper" in f)
print("OUT" + json.dumps(out))
sys.stdout.flush()
os._exit(0)
'''


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"), "fastapi is not installed here")
class Gateway(unittest.TestCase):
    def test_two_books_and_routes(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, BOTKING_PRIVATE_DIR=d, BOTKING_PAPER_POLL="1", BOTKING_PAPER_STATE_FILE=os.path.join(d, "paper.json"), BOTKING_OPTION_CONTRACTS=os.path.join(d, "option-contracts.json"),
                       BOTKING_CLONE_DEVICES_FILE=os.path.join(d, "devices.json"), BOTKING_PIN_FILE=os.path.join(d, "pin.json"), BOTKING_BRAIN_FILE=os.path.join(d, "brain.sqlite3"))
            r = subprocess.run([sys.executable, "-c", SCRIPT, ROOT], env=env, capture_output=True, text=True, timeout=120)
        line = next((x for x in r.stdout.splitlines() if x.startswith("OUT")), None)
        self.assertIsNotNone(line, r.stderr[-1500:])
        o = json.loads(line[3:])
        self.assertEqual(o["chain"], {"2026-12-29": [2400.0, 2500.0, 2600.0, 2700.0, 2800.0]})
        self.assertEqual(o["main"], [["BSE 2500 CE 29Dec26", "M931", False, None]])
        self.assertEqual(o["both"], [0, 1, "STOP_LOSS"])
        self.assertEqual((o["limit"], o["hand"]), ("stopped", "CLOSED"))      # the old bot's day limit is reached, the 09:31 version still opened one
        self.assertEqual(o["closed"], ["CLOSED", 3700.0])
        self.assertEqual(o["cards"], [0, [2, 2, 1], False])
        self.assertEqual((o["skip"], o["bad"], o["nomode"]), (["BSE"], 422, 404))
        self.assertIn(o["noauth"], (401, 403))
        self.assertIn("paper.json.m931.json", o["files"])
        self.assertEqual(o["l136"], [True, True, True, False, False, True, True])
        self.assertEqual(o["hold"][:4] + o["hold"][5:], [None, True, True, None, True, True])
        self.assertIn(o["hold"][4], (401, 403))
        self.assertEqual(o["stop3"], [False, True])
        self.assertEqual(o["five"], [1, 1, 1, True, "रोज़ के 5"])
        self.assertEqual(o["five_hand"], ["CLOSED", 1])
        self.assertEqual(o["five_card"], [5, "wait", 0, False])
        self.assertIn("paper.json.top5.json", o["files"])
        self.assertEqual(o["strict"], [True, True, "09:31", "CLOSED", True, "wait", 80.0, [], 0])
        self.assertIn("paper.json.strict.json", o["files"])
        self.assertEqual(o["oneway"], [True, True, False, False, False, True, False, True])
        self.assertEqual(o["side70"], [True, False, False, False, True, False, True])
        self.assertEqual(o["today"], [True, False, False, False, True, False, True])
        self.assertEqual(o["today_card"], [True, 1, {"2027-01-05": [25400.0]}, True, None, True, "आज की चाल"])
        self.assertEqual(o["side70_card"], [{"T": 1, "C": 1, "F": 1, "O": 1}, None, None, True, 1, 4, {"2027-01-05": [25400.0]}, {}, None, True, "60-70% वाला"])
        self.assertEqual(o["oneway_card"], [1, {"2026-12-29": [25400.0], "2027-01-05": [25400.0]}, 0, None])


if __name__ == "__main__":
    unittest.main()
