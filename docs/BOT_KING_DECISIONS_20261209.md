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
