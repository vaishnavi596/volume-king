"""Render prior real completed-candle votes as HIST, never as fabricated LIVE."""
import time
import unittest
from test_audit import start

class HistoricalVoteUiTests(unittest.TestCase):
    def test_option_history_is_not_a_live_directional_vote(self):
        from scanner_engine import OPTION_FILTERS, ALL_FILTERS
        self.assertEqual(ALL_FILTERS.count("Dhan Max Pain"),1)
        self.assertNotIn("Max Pain",ALL_FILTERS)
        self.assertEqual(set(OPTION_FILTERS),{"OI Support","OI Resistance","OI Profile","Dhan Max Pain"})


    def test_b199_scanner_option_context_uses_one_canonical_max_pain_label(self):
        from pathlib import Path
        from scanner_engine import OPTION_FILTERS, ALL_FILTERS
        source=Path(__file__).resolve().parents[1].joinpath("src","main.py").read_text()
        enrich=source[source.index("    def enrich_context_filter_rows("):
                      source.index("    def shared_filter_report(")]
        self.assertEqual(ALL_FILTERS.count("Dhan Max Pain"),1)
        self.assertNotIn("Max Pain",ALL_FILTERS)
        self.assertIn("Dhan Max Pain",OPTION_FILTERS)
        self.assertIn('row["detail"]="Strike "+format(data["max_pain"],",.0f")',enrich)
        self.assertNotIn('row["detail"]="Dhan Max Pain "+',enrich)
        self.assertIn('row["vote"]=None',enrich)
        self.assertIn('row["context_only"]=bool(data)',enrich)
        self.assertIn('else "CONTEXT ONLY" if v.get("context_only") else "UNAVAILABLE"',source)
        self.assertNotIn('note("OI/PCR/Dhan Max Pain not connected; unavailable filters never vote.")',source)

    def test_offline_technical_engine_keeps_last_valid_historical_vote(self):
        page,v=start({"source":"Dhan","scanner_live":False,"last_page":2,"bot_boxes":False})   # B547: legacy phone chips
        v["watch_signal_cache"]["HDFCBANK"]={
            "source":"Dhan","symbol":"HDFCBANK","timestamp":time.time()-1000,
            "historical":True,"freshness":"unverified","live_verified":False,
            "votes":[{"name":"RSI 14","vote":1},{"name":"MACD","vote":-1},
                     {"name":"EMA 9/21","vote":1}]}
        # No authenticated Dhan session. Cached historical evidence must not
        # disappear or claim LIVE when broker is disconnected.
        row=v["five_engine_chips"]("HDFCBANK")
        visible=[card.content.value for group in row.controls for card in group.controls
                 if hasattr(card.content,"value")]
        self.assertTrue(any("T HIST B67/S33" in label for label in visible),visible)
        self.assertTrue(any(("N WAIT" in label or "N OFF" in label) for label in visible),visible)
        self.assertTrue(any(("F WAIT" in label or "F OFF" in label) for label in visible),visible)
        self.assertTrue(any(("O WAIT" in label or "O OFF" in label) for label in visible),visible)

