"""Phone scanner navigation queue: actual Flet bottom buttons, bounded clicks.

Mock the native worker scheduler only; all page selections run the real app's
render_page()/select(). No provider requests, tokens, orders or fake market data.
"""
import unittest
from test_audit import start,event


class ScannerNavigationRecoveryTests(unittest.TestCase):
    def test_scanner_deep_report_does_not_drop_last_bottom_tab(self):
        page,ui=start({"scanner_live":False,"source":"Dhan",})   # B601 bar: Home, Options, Watchlist, Settings
        ui["select"](3)
        scanner=ui["scan_result"]
        original=list(scanner.controls)
        class Scheduled:
            def __init__(self):self.queued=[]
            def __call__(self,fn,*a):
                self.queued.append((fn,a))
        schedule=Scheduled()
        page.run_thread=schedule
        buttons=[box.content for box in ui["navbar"].controls]
        try:
            # Simulate taps made while an expensive Scanner rebuild is still
            # queued, rather than running a blocking select() per button.
            for index in (0,1,2,3):   # B601: bar positions (Home, Options, Watchlist, Settings)
                buttons[index].on_click(event(buttons[index]))
            self.assertEqual(ui["current"][0],3)
            self.assertEqual(len(schedule.queued),1)
            self.assertEqual(ui["nav_destination"][0],2)
            while schedule.queued:
                fn,args=schedule.queued.pop(0)
                fn(*args)
            self.assertEqual(ui["current"][0],2)
            self.assertFalse(ui["nav_draining"][0])
            self.assertIsNone(ui["nav_destination"][0])
            # Bottom controls retain identity and can be tapped again.
            buttons[0].on_click(event(buttons[0]))
            self.assertEqual(len(schedule.queued),1)
            fn,args=schedule.queued.pop(0);fn(*args)
            self.assertEqual(ui["current"][0],0)
            self.assertEqual(
                [id(box.content) for box in ui["navbar"].controls],
                [id(button) for button in buttons])
        finally:
            scanner.controls=original

    def test_navigation_worker_exception_clears_busy_and_recovers_later_tap(self):
        page,ui=start({"scanner_live":False,"source":"Dhan",})   # B601 bar: Home, Options, Watchlist, Settings
        ui["select"](3)
        jobs=[]
        page.run_thread=lambda fn,*a:jobs.append((fn,a))
        old_builder=ui["pages"][1]
        ui["pages"][1]=lambda: (_ for _ in ()).throw(RuntimeError("broken destination"))
        buttons=[box.content for box in ui["navbar"].controls]
        buttons[1].on_click(event(buttons[1]))   # bar position 1 = Options (page 1)
        fn,args=jobs.pop(0);fn(*args)
        self.assertEqual(ui["current"][0],3)
        self.assertFalse(ui["nav_draining"][0])
        ui["pages"][1]=old_builder
        buttons[3].on_click(event(buttons[3]))   # B601: bar position 3 = Settings (page 2)
        fn,args=jobs.pop(0);fn(*args)
        self.assertEqual(ui["current"][0],2)

    def test_offline_harness_keeps_synchronous_navigation(self):
        _,ui=start({"scanner_live":False})
        buttons=[box.content for box in ui["navbar"].controls]
        for pos in (3,2,1,0):   # B601: four tabs
            buttons[pos].on_click(event(buttons[pos]))
            self.assertEqual(ui["current"][0],ui["NAV_ORDER"][pos])


if __name__=="__main__":unittest.main()
