import os, tempfile, unittest
from server_paper_positions import PaperEngine
import v3_oi_lock_ui


class PaperSettings(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.path = os.path.join(self.d, "paper.json")
        for k in ("BOTKING_PAPER_DAILY_LOSS", "BOTKING_PAPER_SQUAREOFF"):
            os.environ.pop(k, None)

    def test_default_off(self):
        e = PaperEngine(self.path)
        self.assertEqual(e.get_settings(), {"daily_loss": 0.0, "square_off": False})
        self.assertIsNone(e.daily_loss_limit())

    def test_save_and_reload(self):
        e = PaperEngine(self.path)
        out = e.set_settings(5000, True)
        self.assertEqual(out, {"daily_loss": 5000.0, "square_off": True})
        e2 = PaperEngine(self.path)
        self.assertEqual(e2.daily_loss_limit(), 5000.0)
        self.assertTrue(e2.get_settings()["square_off"])

    def test_file_wins_over_env_and_zero_turns_off(self):
        os.environ["BOTKING_PAPER_DAILY_LOSS"] = "9000"
        e = PaperEngine(self.path)
        self.assertEqual(e.daily_loss_limit(), 9000.0)
        e.set_settings(0, False)
        self.assertIsNone(e.daily_loss_limit())
        os.environ.pop("BOTKING_PAPER_DAILY_LOSS")

    def test_rejects_bad_values(self):
        e = PaperEngine(self.path)
        for bad in (-1, 10**9, True, "5"):
            with self.assertRaises(ValueError):
                e.set_settings(bad, False)
        with self.assertRaises(ValueError):
            e.set_settings(100, "yes")

    def test_limit_blocks_new_trade(self):
        e = PaperEngine(self.path)
        e.set_settings(100, False)
        e._today_net = lambda: -150.0
        with self.assertRaises(ValueError) as cm:
            e.open("SBIN", "BUY", 1, 100, 95)
        self.assertEqual(str(cm.exception), "DAILY_LOSS_LIMIT")

    def test_noise_note(self):
        self.assertIn("शोर", v3_oi_lock_ui.noise_note("0915"))
        self.assertEqual(v3_oi_lock_ui.noise_note("zzz"), "")


if __name__ == "__main__":
    unittest.main()
