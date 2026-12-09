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

## CONFLICTS with owner's earlier rules (owner must decide; data vs rule)
A. 09 Dec 09:51 "do not block early-morning entries" vs data: 107 trades before 14:00 = 27% wins, about -108k; every day bad. Option: keep morning trading but as SHADOW first, or strict bar (strong-only) + smaller size; owner decides.
B. 04/07 Dec "no clock-based cuts, rules from market position/price not waiting minutes" vs 15-minute no-progress exit and 14:00 window. Option: price-based "red check" (below entry by X% at 3-5 min -> exit) instead of a clock cut; time windows only as shadow experiments until owner agrees.
C. 07 Dec 14:49 "do not block any trade, hold a loser while money supports it" vs data: stops 54 trades -71.9k; holds 15-60 min lose; post-stop return only 18%. Option: keep hold-while-supported, but exit at -8% stop (B483) and on red-check.
D. 08 Dec "money flow decides" vs report: money-flow 15/30-min accuracy 49-54%; filter-lab best only Volume 61%, ADX<20 61%; RSI/SMC 38%. Option: demote money-flow from entry decider to a risk/veto input; drop RSI/SMC (they are below coin-flip).

## New suggestions (assistant, 09 Dec)
21. Day-type gate: NIFTY quiet/range day ("careful" state, swing <0.6%) -> fewer/lower-size trades; event days (expiry, results, RBI/Fed) flagged.
22. Quote-freshness gate: no entry/exit decision on price older than N s (missing option prices caused late stop fills 4-6 min).
23. Liquidity/spread gate: skip strikes with wide bid-ask or low volume (cost 0.8-0.9% per round trip seen).
24. Breakeven-move check at entry: required underlying move to cover cost+theta vs the name's typical 15-30 min range.
25. DTE/strike choice: prefer nearer-to-money strikes (80+ premium bucket 49% wins vs 24%); check moneyness first.
26. Kill-switches: daily-loss limit (currently 0 = off), max open risk, stop new entries when RAM guard/429 storm/stale feed.
27. Honest paper fills: fill at ask+slippage; reconcile journal P&L vs report P&L (item 13).
28. Security: SSK rotation script; no secrets in repo/chat; GitHub token expiry 9 Mar 2027; live orders stay OFF with a written approval gate; nightly backup of brain-memory.sqlite3 + journal off-server (single-server risk, ARM move).
29. Time frames to study: pre-open gap, first 15 min, 09:30-11:00, lunch lull 12:00-13:30, last hour; 1m vs 5m confirmation; expiry-day behaviour.

## Nightly 54-name research (from 23:00, one name at a time, low RAM) - what it should output
Per name: ATR%/typical 15-30 min range, gap behaviour, trend of last 5-20 days, option spread/liquidity/price-availability, cost-to-move ratio, our signal hit-rate by name x time window x CE/PE (last 8+ days, with sample size), correlation with NIFTY, event calendar (results/ex-date), next-day bias with confidence. Output: A list (8-15), B list (slow lane 5-min), out; plus a nightly "what happened / what should have happened" for all 54. Back-test first: does day D ranking predict D+1?

## Older open items to carry forward (from V3_PENDING_FIXES.md, ~51 marked pending - to be sorted after this list)
- Dhan 429 crowding: open-trade option price first priority; fewer /market/* calls (candles 430 per 10 min today).
- Stale scanner/candle files stop the bot ("data incomplete").
- 18->12 filter cut by per-filter hit rate (filter-lab now has data: RSI 38%, SMC 38%, ORB 46% weak; Volume 61%).
- Advisor feedback learning from the memory bank (>= 30 trades needed; there are 160 now).
- "Can I place an order now" dashboard calc; daily-loss-limit warning/block; risk-over-limit warning.
- Memory bank deeper (index move, OI, VIX per trade); evening review of every trade.
- Hindi label leftovers in app bundle; waiting orders on Home with cancel; OTA path for BOT KING phone app (B473/B480).
- ARM server move (waiting for capacity); SSK rotation; Telegram HTTPError.

## STATUS 09 Dec 16:30 - owner said: drop any rule of mine that data contradicts; apply data-driven set; test live tomorrow
DONE in B484 (live paper, switch BOTKING_B484=0): stop-to-cost +3% (also with money flow FAVOUR), +4% lock also with FAVOUR, 5-minute red check (-3%), 15-minute no-progress exit, premium floor 80/30, capital cap 40k, waiting orders off, new report block (time/hold/premium/3-min/verdict), report memory fix (forked build).
NOT YET: 10 nightly 54-name research, 12 quote-freshness gate, 20 shadow of blocked morning trades beyond tape, RSI/SMC removal, money-flow demotion, EV gate, daily-loss limit, backups, SSK rotation, item 13 P&L mismatch.
Compare tomorrow (live paper): win %, avg loss, trades before/after 14:00, blocked-entry count and reasons, exits by reason, gateway RSS/restarts.

## B485 (09 Dec evening)
DONE: nightly research as the NIGHT MODE of the existing pool engine (auto_bot._night_step; the first separate module was removed on owner's instruction): per-name daily range / 15-min move / gaps / trend / own-trade results -> A list (12) / B list (20) / rest; cached 3 h in the auto-bot state (state['night']), feeds a +-8 point prior into the day pool rank; every new day it checks the PREVIOUS A list against what the next day really did (range + own P&L) -> "कसौटी" lines in the report. Measurement only - the bot does not trade by it until the check proves it.
Item 13 (journal vs report P&L): journal pnl = net_pnl (after costs); the report groups by CLOSE day while my back-test grouped by ENTRY day (carried trades) - report now prints the journal totals by close day to reconcile; remaining gap to be checked on the next report.
Daily-loss limit exists as an owner setting in the app (daily_loss, 0 = off) - owner to choose a value.
STILL OPEN: option-quote freshness gate, RSI/SMC vote removal (affects phone app too), money-flow demotion, EV gate, off-server backups, SSK rotation script.

## B486 (09 Dec evening) - remaining items applied
- RSI 14 + SMC Structure votes ignored by the bot (env BOTKING_VOTE_DROP, off with BOTKING_B484=0); filter-lab still shows them.
- Telegram failure now stores the HTTP code (e.g. HTTPError 401/400/429), never the URL.
- Quote freshness: entry premium is read live at plan time and spot quote max age is 10 s, so no extra gate was added.
- Not applied by owner's order: SSK rotation script, daily-loss limit (app Settings `daily_loss`, owner picks value).
- Still open: off-server backup destination, late stop fills (429 pacing), 4G AI agentic reading, ARM server.

## STATUS 09 Dec 22:55 - owner asked to apply all remaining improvements (V3 + 4G app)
Checked against code: everything data-backed is already live (B484: stop-to-cost +3%, +4% lock, 5-min red check, 15-min no-progress, premium floor 80/30, cap 40k, waiting orders off; morning entries already need box/filter >= 80; B486: RSI/SMC votes dropped; B488 per-name move history; B490 token/Telegram/doctor).
Deliberately NOT added tonight (would confound the live test of B484 tomorrow): EV gate live (every entry EV is negative -> it would stop all trading; needs the B484 result first), money-flow demotion, new time windows, day-type / spread gates (no data yet).
Decide after tomorrow's report (15:30): compare win %, avg loss, trades before/after 14:00, blocked-entry reasons, exits by reason, gateway RSS/restarts.
Needs owner: off-server backup destination; daily_loss value in app Settings (0 = off).
