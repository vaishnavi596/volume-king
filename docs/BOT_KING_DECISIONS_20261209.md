# BOT KING - strategy decisions list (09 Dec 2026, owner discussion; NOTHING below is applied unless marked DONE)

Evidence (Dec 2-9 server reports, 87 trades with full detail, 115 with times): win 44%, avg win +1015, avg loss -1417 (EV about -350/trade; break-even needs 58%).
- 20 of 30 stop-loss exits had been >= +3% in profit first; the 16 losers that peaked >= 3% lost -19.6k; only 1 winner would be hurt by "stop to cost at +3%".
- Trades held 15-60 min lose (-28.7k); <= 15 min +6.2k.
- Entry 09:15-13:15: 85 trades -77k; after 13:15: 30 trades +4.6k. 11:15-12:15: 1 win in 13.
- Waiting-fill orders 5/23 won (22%) vs immediate 35/92 (38%).
- Stops themselves are right: only 5 of 28 stop-outs saw the underlying come back.
- Own EV line at entry was negative (-3.5..-3.9%) for every shown trade; EV gate is off in live.
- Stock-pick review: chosen 37% vs not chosen 32% (weak edge).

## Final-candidates (recommended for next market day, awaiting owner OK)
1. Profit protect: at +3% move stop to cost; at +4-5% book half.
2. 15-minute rule: not moving in our direction (peak < 1%) within 15 min -> exit.
3. No waiting orders: take immediately or skip (or cancel within 60 s).

## To discuss / decide
4. Time windows: strong signals only before 14:00; main window 14:00-15:00; no new entries after 15:00.
5. EV gate live (skip when bot's own expectancy is negative) - together with B483 stop cap (DONE, live since 14:57 on 09 Dec).
6. Risk-based size (similar rupee risk per trade; today capital per trade ranged 7k-19k).
7. -8% + money-flow reversed -> exit (do not wait 65 min for the -15% stop).
8. No immediate re-entry on the same name after a win.
9. ADX < 20 filter (signal right 61% vs 28% at ADX >= 25; samples 59/71) - test in shadow first.
10. Nightly job (from 23:00): rank 54 names from 8-day history -> A list (8-15 names, full attention), B list (slow lane, 5-min scan), rest out. First back-test: does day D ranking predict D+1?
11. Slow lane for 34 names (5-min scan, only very strong triggers) - also cuts API load (429s).

## Infra (do soon, no trading rules touched)
12. Report raises gateway RSS (252 -> 357 MB of 380 limit) -> fix (read-only data from a nightly file).
13. Order-book vs journal P&L mismatch (TECHM -336 vs -615, TCS -2677 vs -2837); Telegram HTTPError.
14. Dhan token expires 09 Dec 19:00 IST - check ~17:30.
15. New read-only report sections: time-of-day P&L over 8 days; per-trade verdict (wrong entry / chased / good entry weak exit / right stop / stop hunt) from journal path + 1-min candles. Runs at night, report only reads the result file.
16. Late stop fills (4-6 min): missing option prices / 429 pacing.
17. SSK rotation script; ARM machine (waiting for ~/arm-created.json).

## Journal back-test (server journal, 131 closed trades Dec 2-9, premium path ~1/min) - result of owner-run script
Journal P&L total -105.6k (daily paper report totals are smaller: Dec4 -51.4k vs -38.7k, Dec8 -12.4k vs -5.5k -> item 13, reconcile).
- Rules replayed on old paths: stop-to-cost at +3%: -94.2k (+11.4k); +half-book at +4.5%: -92.6k (+13k); 15-min no-progress exit: -89.5k (+16k); all three: -79.5k (+26k). Still strongly negative.
- Where the loss is: 40 trades never worked (peak < 1%) = -75.9k; 27 "worked a bit then lost" = -56.1k; 21 peaked >= 3% then lost = -19.0k; 43 wins = +45.5k. => ENTRY QUALITY is the main problem, exits second.
- Exit reasons: STOP_LOSS 54 = -71.9k; TARGET 13 = +27.3k; FLOW_EXIT 18 = -28.4k; ADVICE_EXIT 14 = -18.7k; TIME_STOP 15 = -15.8k; MANUAL 16 = +3.0k.
- Entry time: before 14:00 = 107 trades, 29 wins (27%), about -108k; from 14:00 = 24 trades, 14 wins (58%), +2.4k. Worst: 10:00 slot 2/12 wins -24k; 11:30 slot 0/7; 09:30 slot -18.7k.
- Hold: <=15 min 38 trades -11k; >15 min 92 trades -92.8k.
- CE 69 trades -69.3k; PE 62 trades -36.3k.
- Caveat: afternoon trades are cut short by the day end (also limits long-hold losses), 8 days only, one regime.

## Journal back-test #2 (same 131 trades)
- Fixed stop replay: -6% -> -90.4k, -8% -> -87.4k (best, +18k vs -105.6k; B483 is about this), -10% -> -90.3k, -12% -> -97.6k.
- Early cut: "5 min: down 3% -> exit" -87.5k (+18k); "8 min: down 5%" -111k (worse).
- Price 3 min after entry: below -3%: 27 trades, 2 won, -58.7k | -3..0%: 45 trades, 10 won, -55.0k | 0..+3%: 37 trades, 14 won, -11.0k | above +3%: 15 trades, 13 won, +14.1k. => red at 3 min = 83% lose.
- Entry label: all lose. "strong waiting" 29 trades -31.4k; "hand-picked board" 31 trades -29.2k; "strong" 45 trades -21.8k; "normal waiting" 5 trades -17.1k. Waiting labels together 38 trades, 12 won, -49k.
- Premium size: <10: 23 trades 5 won -13.5k | 10-30: 25 trades 6 won -24.0k | 30-80: 38 trades 10 won -52.5k | 80+: 45 trades 22 won -15.6k. => cheap options lose more (21 wins in 86).
- Capital per trade ranged 27k-106k; 5 biggest losses = -33.7k (DIVISLAB 106k capital -10.6k, TECHM 53k -8.0k, TECHM 40k -6.1k, AXISBANK 33k -4.7k, SHRIRAMFIN 27k -4.3k) = 32% of total loss.
- Before 14:00 every day is bad: wins/trades Dec3 7/14, Dec4 6/28, Dec7 4/18, Dec8 6/26, Dec9 6/21.

## New candidates
18. Premium floor / nearer-to-money strikes (80+ premium only?) - verify moneyness first.
19. Cap capital per trade (e.g. 40k).
20. 3-5 minute red check: below entry at 3-5 min -> exit (needs exact sim).
