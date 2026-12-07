# BOT KING V3 - the rule (owner, 07 Dec 2026)

The market decides, not the clock. Entry price, stop, averaging and profit booking all follow the market's position and the money
(futures price + OI = master, option window = map). The source decides the quality of every decision, so SOURCES COME FIRST:
every filter, futures and option-chain input must be as fresh as possible, then the bot enters, stops, averages and books.

- No pause/cool-down timers. A name stopped on a CE may be bought as a PE at once when the market turns. The SAME direction again is allowed only while the money is with it (FAVOUR on fresh data).
- No clock cuts of a trade (time-stop OFF, morning window follows the money). No fixed per-trade rupee cap.
- Old/missing data is "no verdict": it never counts as FAVOUR or ADVERSE; the price rules (stop, advisor, lock) protect the trade.
- Data budget: ~57 Dhan calls/min in total. Open trade price 4 s, futures price+OI in the same call, option window/chain/candles only as often as they change.
- Remaining time-based entry checks still in code (to be replaced by market-based checks, one by one): direction stable 3 min (morning 2 min), 2 confirmations, flow exit confirmation 120 s.
