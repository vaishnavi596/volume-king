import json, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_doctor_summary as ds  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text()
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
CLIENT = (ROOT / "src" / "clone_v2_gateway.py").read_text()
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text()
REAL = Path("/mnt/user-data/attachments/157f7dbb-fea7-5476-80c0-4837b61a1be1/07225a39-attachment.txt")


def master(**seg):
    base = {"GATEWAY_REFRESH": {"oracle_connected": True, "dhan_connected": False},
            "WATCHLIST_54_70": {"unique_selected_equities": 51, "verified_registry_equities": 51, "duplicate_assignments": 0},
            "CANDLE_TIMEFRAMES": {"scanner_matching_history": True, "selected_scanner_history_bars": 374},
            "SCANNER_17": {"selected_filters": 17, "calculated": 13, "oi_context_only": 4, "remaining_unavailable": 0},
            "PAPER_ADAPTER_AUDIT": {"live_order_buttons_enabled": False, "orders_sent": 0}}
    base.update(seg)
    return {"segments": base}


class Summary(unittest.TestCase):
    def test_healthy_closed_market_has_no_errors(self):
        r = ds.build(master(), {}, [{"name": "updater", "ok": True}], {"market_open": False, "server_connected": True})
        self.assertEqual(r["counts"][:2], (0, 0))
        self.assertIn("गड़बड़ी 0", r["summary"])

    def test_live_order_path_is_always_an_error(self):
        r = ds.build(master(PAPER_ADAPTER_AUDIT={"live_order_buttons_enabled": True}), {}, [], {})
        self.assertEqual(r["errors"][0]["key"], "live_orders")

    def test_server_checks_become_findings_with_fix(self):
        r = ds.build(master(), {}, [{"name": "quotes_fresh", "ok": False, "detail": "age=900"}, {"name": "token", "ok": False, "detail": "h=1"}], {"market_open": True})
        keys = {f["key"]: f for f in r["errors"]}
        self.assertEqual(keys["srv_quotes_fresh"]["fix"], "server:restart_runner")
        self.assertIsNone(keys["srv_token"]["fix"])

    def test_market_open_index_quotes_missing_is_error_but_closed_is_not(self):
        m = master(DASHBOARD_INDICES={"quotes_present": {"NIFTY": False, "BANKNIFTY": True, "SENSEX": True}})
        self.assertTrue(ds.build(m, {}, [], {"market_open": True})["errors"])
        self.assertFalse(ds.build(m, {}, [], {"market_open": False})["errors"])

    def test_errors_sorted_first_and_short_text_small(self):
        m = master(SCANNER_17={"selected_filters": 16})
        r = ds.build(m, {}, [{"name": "token", "ok": False}], {})
        self.assertEqual([f["level"] for f in r["errors"] + r["warnings"]], ["error", "warn"])
        self.assertLessEqual(len(r["text_short"]), 2000)
        self.assertIn("--- फ़ोन रिपोर्ट", r["text_full"])

    @unittest.skipUnless(REAL.exists(), "owner's real report not available")
    def test_owner_real_report_closed_market(self):
        t = REAL.read_text(encoding="utf-8")
        m = json.loads(t[t.index("{"):])
        r = ds.build(m, {}, [{"name": "updater", "ok": True}], {"market_open": False, "server_connected": True})
        self.assertEqual(len(r["errors"]), 0)              # NOT live / unverified items are normal when closed
        self.assertGreater(len(r["healthy"]), 5)


class Wiring(unittest.TestCase):
    def test_gateway_action_route_is_master_only_and_whitelisted(self):
        seg = GW[GW.index("SERVER_ACTIONS = ("):GW.index('@app.get("/clone-v2/server-report")')]
        self.assertIn("master_only(x_botking_key)", seg)
        self.assertIn("Unknown action", seg)
        for bad in ("subprocess", "os.system", "Popen"):
            self.assertNotIn(bad, seg)

    def test_updater_runs_only_a_fixed_case_list(self):
        seg = UPD[UPD.index("B279: whitelisted"):UPD.index('HT="$(mktemp)"')]
        self.assertIn("tr -cd 'a-z_'", seg)
        for a in ("status", "restart_runner", "restart_gateway", "restart_all", "log_runner", "log_gateway", "log_updater", "replay_now", "update_now"):
            self.assertIn("  %s)" % a, seg)
        self.assertIn('*) act_result 0 "unknown action"', seg)
        self.assertNotIn("eval", seg)
        self.assertIn("LIVE_ORDERS_ENABLED", UPD)

    def test_client_methods(self):
        self.assertIn('def server_action(self, action)', CLIENT)
        self.assertIn('Unsupported server action', CLIENT)
        self.assertIn('"server-action/result"', CLIENT)

    def test_app_layout(self):
        self.assertIn("pages=[dashboard,options,settings,scanner,watchlist,charts]", MAIN)
        self.assertIn("content.extend(desk_options_tiles())", MAIN)
        self.assertIn('fold("डॉक्टर • सिर्फ़ नई गड़बड़ी",[doctor_card_host()])', MAIN)   # B601
        self.assertNotIn("content.append(v3_live_building_panel())", MAIN)
        self.assertIn("filter_panel_open[0]", MAIN)
        self.assertIn("initially_expanded=filter_panel_open[0]", MAIN)
        self.assertIn("server_control_card()", MAIN)
        self.assertIn("doctor_home_strip()", MAIN)
        self.assertNotIn('delta_hosts.get("dashboard_repair")', MAIN.replace('entry=delta_hosts.get("dashboard_repair")', ""))

    def test_doctor_has_two_copy_buttons_and_never_touches_orders(self):
        seg = MAIN[MAIN.index("def doctor_collect_reports"):MAIN.index("def desk_refresh_busy") if "def desk_refresh_busy" in MAIN else MAIN.index("desk_refresh_busy=[False]")]
        self.assertIn("text_short", seg); self.assertIn("text_full", seg)
        for bad in ("paper_open(", "paper_close(", "live_orders_enabled=True"):
            self.assertNotIn(bad, seg)


if __name__ == "__main__":
    unittest.main()


class Candles(unittest.TestCase):
    def test_decode_and_seed(self):
        import gzip, v3_server_candles as vc
        bars = [[1000 + 60 * i, 100, 101, 99, 100.5, 10] for i in range(40)]
        raw = gzip.compress(json.dumps({"v": 1, "at": 5000, "interval": 1, "bars": {"SBIN": bars, "BAD": bars[:5], "ITC": [[1, 0, 0, 0, 0, 0]] * 40}}).encode())
        payload = vc.decode(raw)
        rows = vc.seed_rows(payload, 5100, True)
        self.assertEqual(list(rows), ["SBIN"])                       # short and invalid series are dropped
        self.assertEqual(vc.seed_rows(payload, 9000, True), {})      # market open: older than 10 min is not used
        self.assertIn("SBIN", vc.seed_rows(payload, 9000, False))    # closed: stored sessions are fine
        self.assertIsNone(vc.decode(b"not json"))
        self.assertIsNone(vc.decode(b""))

    def test_preload_is_fill_only_and_read_only(self):
        seg = MAIN[MAIN.index("async def server_candles_preload_poll"):MAIN.index("async def paper_server_refresh")]
        self.assertIn('if shared_history(name,"1m"):continue', seg)
        self.assertIn("page.run_task(server_candles_preload_poll)", MAIN)
        self.assertIn("def server_candles(self)", CLIENT)
        for bad in ("paper_open(", "post_market(", "live_orders_enabled=True"):
            self.assertNotIn(bad, seg)
