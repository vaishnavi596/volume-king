"""B318 paper AUTO-BOT (server side, PAPER ONLY).

The owner sets one rule per index (confidence thresholds, lots, start/end time). Every cycle the bot checks:
  * the 6 boxes (T C M F N O): average lean of the leading side (needs >= 4 boxes with data);
  * the owner's 17 filters on the 5m frame: bullish / (bullish + bearish) votes;
  * BOTH must point the same way and be >= the rule's thresholds, on 2 cycles in a row;
  * the server option plan (trade_advisor.option_entry) must say NOW (good risk:reward) - otherwise it waits.
Then it buys the ATM CE (bullish) / PE (bearish) in the PAPER engine. Levels come from the CONTEXT (research-based, no averaging):
stop 15-20% below, target 24-32% above (half is booked at the half-way point, so the first profit is near), weaker context =
smaller stop/target and half the lots. After the half is booked the stop moves to cost (loss is covered), the rest trails
(exit when it falls 8% from its peak); a trade that has not moved in 25 minutes is closed (time decay). The paper engine
does stop, target, partial profit, 15:15 square-off and the daily loss limit.
Limits: max trades per day, max open at once, one open trade per name; after an exit the same direction needs the money with it (no clock pause, B415).
Nothing here can place a live order: it only calls the paper-engine open function it is given.
"""
import json
import os
import threading
import time

# B649 (owner 21 Dec "3 इंडेक्स + BSE"): the bot trades (and the pool / pick board shows) only the 3 indices + these shares;
# "ALL" brings the whole roster back. The other shares keep their WebSocket prices and boxes (records only), no chain, no trade.
_AS = os.environ.get("BOTKING_ACTIVE_STOCKS", "BSE").strip()
ACTIVE_STOCKS = () if _AS.upper() == "ALL" else tuple(x.strip() for x in _AS.split(",") if x.strip())


try:   # B712: the five names of the evening list
    from . import night_five
except ImportError:
    import night_five


def stock_ok(name):
    return name in NAMES or not ACTIVE_STOCKS or name in ACTIVE_STOCKS


READ_WAIT_S = float(os.environ.get("BOTKING_BOT_READ_WAIT_S", "2.0"))   # B644: a phone read waits at most this long for the bot's lock
from datetime import datetime, timedelta, timezone

try:   # B702: the same holiday list as the gateway, the updater and the ARM ask
    from v3_equity_session_calendar import nse_day_off
except ImportError:
    def nse_day_off(ist):
        return ist.weekday() >= 5

try:
    from .filter_lab import CATEGORY, category_agreement
except ImportError:
    from filter_lab import CATEGORY, category_agreement

try:
    from . import market_flow
except ImportError:
    import market_flow
try:
    from . import wv_engine
except ImportError:
    import wv_engine
try:
    from . import deep_record
except ImportError:
    import deep_record

IST = timezone(timedelta(hours=5, minutes=30))
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX")
BOXES = tuple(x.strip() for x in os.environ.get("BOTKING_BOXES", "T,C,M,F,O").split(",") if x.strip())   # B506 (owner 10 Dec): the news box N (headline keywords, no accuracy evidence) no longer counts; BOTKING_BOXES="T,C,M,F,N,O" brings it back
MAX_GAIN_PCT = 40.0     # target is never more than +40% of the entry premium
MAX_LOSS_PCT = 25.0     # stop is never more than -25% below the entry premium
MIN_BOXES = 4
MIN_VOTES = 4            # B371 (owner 03 Dec 13:28): was 5 (B346). Only ~4-6 of the 10 counted filters vote at a time; the 3-of-4-categories rule stays the real guard
MORNING_FROM = 9 * 60 + 16   # B346 (owner 03 Dec): the bot is active from 09:16
ENTRY_FROM = os.environ.get("BOTKING_ENTRY_FROM", "09:30")   # B555 (owner 14 Dec 03:52): no new trade before 09:30 IST (the 09:17-09:25 morning window takes no trade either); "" = off
PICK_EVERY_S = 60        # B346: the 11-name 'what is worth buying now' board is recomputed this often
PICK_FRESH_S = 150       # a tap on the board only trades a row at most this old
ADVICE_EXIT_S = 60       # B346: an EXIT opinion must hold this long before the bot closes on it
B484 = os.environ.get("BOTKING_B484", "1") != "0"   # B484 (owner 09 Dec): data-driven bundle from the 131-trade journal back-test; BOTKING_B484=0 restores the old behaviour (old tests)
BE_AT_PCT = 3.0 if B484 else 7.0         # B484: stop to cost already at +3% (20 of 30 stop-outs had been >= +3% first). Before: B346: once the premium is +10% the stop moves to cost (also for 1-lot trades that cannot book half)
CONFIRM_CYCLES = 2
# B553 (owner 13 Dec, "सौदा अप टू डेट रहे"): before a NEW entry the futures box F must be <= 60 s old and the chain box O <= 120 s; older ->
# the bot asks the data runner for fresh data and decides on the next check (20 s later). After FRESH_MAX_WAITS waits it goes on with what
# it has (old behaviour) so a data outage never blocks the bot. Missing F/O (no time) is not a reason to wait. BOTKING_FRESH_GATE=0 = off.
FRESH_GATE = os.environ.get("BOTKING_FRESH_GATE", "1") != "0"
FRESH_F_S = 60
FRESH_O_S = 120
FRESH_MAX_WAITS = 3
NO_DEEP_WAIT = os.environ.get("BOTKING_NO_DEEP_WAIT", "1") != "0"   # B658: the advisor's deep pull-back wait is never used (board, taps, bot); =0 = old behaviour (old tests)
DIR_RECENT_BLOCK = os.environ.get("BOTKING_DIR_RECENT", "0") == "1"   # B658 (owner 22 Dec "60% करो" list): OFF - the same name + same direction right after an exit no longer needs FAVOUR money (22 Dec: 52% of its blocks right); such trades carry rr=1 and are counted on the RR line. =1 brings the block back
HARD_STALE_S = int(float(os.environ.get("BOTKING_HARD_STALE_S", "300") or 0))   # B655 (owner 22 Dec 11:12): no NEW entry while this name's futures box F or chain box O is older than 5 minutes (22 Dec BSE PE 10:34 entered on O 1322 s old, -1254); missing F/O is not a block; 0 = off
# B570 (owner 14 Dec "अभी लगाओ"): after the bot asked for fresh data it looks at that one name again FRESH_RECHECK_S seconds later (the data comes
# in 3-10 s) instead of waiting for the next 20 s cycle; and when the asked-for box brought nothing new (its time did not move) it does not wait
# again but goes on with what it has. BOTKING_FRESH_RECHECK_S=0 = old behaviour.
FRESH_RECHECK_S = float(os.environ.get("BOTKING_FRESH_RECHECK_S", "8") or 0)
LAST_BAR_MAX_S = float(os.environ.get("BOTKING_LAST_BAR_MAX", "300") or 0)   # B554 (owner 13 Dec audit): no entry when a name's newest 1m candle is older than this (at the open the rows still held the last session's candles); 0 = off
# B394 (owner 04 Dec 10:52): "आज की चाल" - a wild NIFTY day (250-point swing, 150-point recovery, repeated) must change how the bot behaves. Levels from NIFTY's own 1-minute bars
# of today (zig-zag of closes); the limits come from the 27-day swing study (NIFTY avg swing 66 pts, 90% <=120, only 1% >205 = 0.8%).
REG_ZZ_PCT = 0.25            # a reversal of this size (percent of price) closes a swing
REG_BIG_PCT = 0.35           # swings of this size count as "big" (two of them = caution)
REG_CAUTION_SWING_PCT = 0.45 # one swing this big (~115 NIFTY points) = caution
REG_SAFE_SWING_PCT = 0.78    # one swing this big (~200 NIFTY points) = safe zone
REG_SAFE_RANGE_PCT = 1.9     # day high-low this big (~500 NIFTY points) = safe zone
REG_CALM_PCT = 0.15          # last 15 minutes narrower than this (~40 NIFTY points) = the safe zone relaxes to caution
REG_CALM_BARS = 15


TREND_GATE_W = 30            # B457: minutes of NIFTY 1m bars looked at
TREND_GATE_EFF = 0.75        # net move / range of those minutes; >= this = a clean trend (25-day study: such a trend kept going 64-71% of the time)


def _session_rows(bars):
    rows = [b for b in (bars or []) if isinstance(b, (list, tuple)) and len(b) >= 5]
    if rows:   # B554 (owner 13 Dec audit): only the last bar's own session - before 09:46 the window used to reach back into the previous day (overnight gap read as a "clean trend")
        _d = datetime.fromtimestamp(rows[-1][0], IST).date()
        rows = [b for b in rows if datetime.fromtimestamp(b[0], IST).date() == _d]
    return rows


def trend_ready(bars):
    """B588: True when there are enough of today's own 1-minute bars for the 30-minute trend check."""
    try:
        return len(_session_rows(bars)) >= TREND_GATE_W + 1
    except Exception:
        return False


def trend_gate(bars, side, label=None):
    """B457 (owner 08 Dec): never trade against a clean trend. Pure. bars = 1-minute [ts, o, h, l, c, v]. Returns a Hindi reason string when blocked, else None.
    B588 33d: label = the name whose own bars these are (None = NIFTY, the old wording)."""
    try:
        rows = _session_rows(bars)
        rows = rows[-(TREND_GATE_W + 1):]
        if len(rows) < TREND_GATE_W + 1:
            return None
        hi, lo = max(b[2] for b in rows), min(b[3] for b in rows)
        net = rows[-1][4] - rows[0][4]
        if hi <= lo or abs(net) / (hi - lo) < TREND_GATE_EFF:
            return None
        up = net > 0
        if (side == "PE" and up) or (side == "CE" and not up):
            return "%s %d मिनट से साफ़ %s चल रहा है — उलटी दिशा (%s) का सौदा नहीं" % (label or "बाज़ार", TREND_GATE_W, "ऊपर" if up else "नीचे", side)
    except Exception:
        return None
    return None


def day_regime(bars, now):
    """Pure. bars = 1-minute [ts, o, h, l, c, v]. Level 0 normal / 1 caution (no averaging, half lots, open profits locked to cost) / 2 safe zone (no new trades)."""
    out = {"level": 0, "max_swing": 0.0, "range_pct": 0.0, "n_big": 0, "calm": False, "n": 0, "swings": []}
    try:
        day = datetime.fromtimestamp(now, IST).date()
        rows = [b for b in (bars or []) if len(b) >= 5 and datetime.fromtimestamp(b[0], IST).date() == day]
    except Exception:
        return out
    out["n"] = len(rows)
    if len(rows) < 10:
        return out
    hi, lo = max(b[2] for b in rows), min(b[3] for b in rows)
    first = rows[0][1] or rows[0][4]
    if not first:
        return out
    out["range_pct"] = round((hi - lo) / first * 100.0, 2)
    out["move_pct"] = round((rows[-1][4] - first) / first * 100.0, 2)   # B522: signed NIFTY move since the open (trend-day shadow)
    pivot = ext = rows[0][4]
    direction, swings, sides = 0, [], []      # B721: sides = the way each swing went, for the record only
    for b in rows[1:]:
        c = b[4]
        if direction == 0:
            if abs(c - pivot) / pivot * 100.0 >= REG_ZZ_PCT:
                direction, ext = (1 if c > pivot else -1), c
            continue
        if direction > 0:
            if c > ext:
                ext = c
            elif (ext - c) / ext * 100.0 >= REG_ZZ_PCT:
                swings.append(abs(ext - pivot) / pivot * 100.0)
                sides.append(1)
                pivot, ext, direction = ext, c, -1
        else:
            if c < ext:
                ext = c
            elif (c - ext) / ext * 100.0 >= REG_ZZ_PCT:
                swings.append(abs(pivot - ext) / pivot * 100.0)
                sides.append(-1)
                pivot, ext, direction = ext, c, 1
    if direction:
        swings.append(abs(ext - pivot) / pivot * 100.0)      # the leg still running
        sides.append(direction)
    mx = max(swings) if swings else 0.0
    out.update(max_swing=round(mx, 2), n_big=sum(1 for s in swings if s >= REG_BIG_PCT), swings=[round(s, 2) for s in swings][-8:])
    level = 2 if (mx >= REG_SAFE_SWING_PCT or out["range_pct"] >= REG_SAFE_RANGE_PCT) else (1 if (mx >= REG_CAUTION_SWING_PCT or out["n_big"] >= 2) else 0)
    tail = rows[-REG_CALM_BARS:]
    if level == 2 and len(tail) >= REG_CALM_BARS and (max(b[2] for b in tail) - min(b[3] for b in tail)) / tail[-1][4] * 100.0 < REG_CALM_PCT:
        level, out["calm"] = 1, True
    out["level"] = level
    out["dir"] = sides[swings.index(mx)] if swings else 0    # B721 (record only): the side of the day's biggest swing, +1 up / -1 down
    return out


COOLDOWN_S = 0      # B415 (owner 07 Dec): NO clock pause - the market decides (see the same-direction re-entry rule). Was 900 (B392): (owner 04 Dec 09:52): 15-minute pause on a name after its exit (GRASIM was stopped at 09:22 and bought again at 09:41, stopped again). B376 had set 0.
AVG_ON = True              # B377 (owner 03 Dec 14:01): an open bot trade gets ONE automatic averaging level instead of a second trade on the same name
STUDY_ON = True            # B382 (owner 03 Dec 15:59): stop / target / two averaging levels come from the name's own 26-day move study when it exists
STUDY_TARGET_REACH = 0.60  # target = the swing size that 6 of 10 swings reach (haircut below, entry is mid-swing)
STUDY_TARGET_HAIRCUT = 0.8
STOP_CAP_R = float(os.environ.get("BOTKING_STOP_CAP_R", "1.25"))   # B483: stop distance <= 1.25 x target distance (0 = old behaviour)
STOP_FLOOR_PCT = 8.0   # but never tighter than 8% of the premium (option noise)
STUDY_AVG1_X, STUDY_AVG2_X, STUDY_STOP_X = 1.0, 2.0, 3.0   # B400 (owner 04 Dec 17:48): averaging FAR - level 1 at the 90% pullback, level 2 at twice it, stop at three times it (NIFTY: about 50 / 100 / 150 points); was 50% / 75% / beyond 90%
STUDY_WIDE = True
WAIT_FOLLOW_S = 2 * 60     # B573 (owner 14 Dec: wait 12 -> 5 min): was 5 min. B383: a waiting order that has not filled in 5 min moves up to the lowest premium actually seen
WAIT_CHASE_S = 4 * 60      # B573: was 10 min. B383: at 10 min it is taken at the market if the premium is still near where it was placed, else dropped
WAIT_CHASE_MAX_PCT = 2.0
COST_FIXED = 47.0          # B383: two orders + GST (rupees), and the per-rupee share of a bought-and-sold option (STT, exchange, stamp, 0.25%/side slippage guess)
COST_PER_RS = 0.0068
AVG_LOTS_X = 1.0           # lots added at the level = this x the first lots (owner: 4 lots running -> 4 more)
WAIT_MIN_PCT = 70          # B365: a waiting (pullback) order needs the same advisor agreement as an immediate one
WAIT_MAX_PENDING = 2       # B365: at most this many pullback orders waiting at once
WAIT_MAX_DIP_PCT = 1.0     # B381: today 6 of 6 pullback orders never filled (they waited for a 2%+ dip while the signal was already in the trade's favour): the limit sits at most this % under the live premium
FLOW_CE_STRONG_ONLY = True  # B450: CE trades leave on money-flow only when futures AND options are both clearly against
FLOW_CONFIRM_S = 120       # B405: the money must stay against the trade this long (recorder rows every 60 s) before the bot exits; both futures and options against (score -3) exits at once
SAME_DIR_MAX = 2          # B410: open + waiting bot trades allowed in one direction (CE = up, PE = down) at the same time
FLOW_CLEAR_S = 60         # B409: how long the money must stay non-adverse before the "against us" clock restarts
FLOW_MIN_AGE_S = 180       # B402: a trade younger than this is not judged yet
WAIT_TREND_NOW_PCT = 101    # B451: advisor agreement at/above this + money FAVOUR + underlying not too stretched -> take it now, do not wait for a pullback
WAIT_TREND_MAX_EXT = 3.0   # B451: ... "stretched" = ATRs beyond VWAP (the advisor waits from 1.5)
FLOW_CHASE_MAX_PCT = 10.0  # B402: strong money with us -> a waiting order is taken at the market if the premium is within this % of where it was placed
WAIT_PENDING_S = 5 * 60    # B573 (owner 14 Dec 'option 2'): pullback wait for 1.5-3 ATR signals 12 -> 5 min; 1.5/3 ATR limits, max 2 waits and the B519 'take now' twin unchanged. B383: was 20 min; the ladder below (5 min: follow the dip, 10 min: take it or drop it) runs inside this   # B365: a pullback order that has not filled in 20 minutes is dropped (the picture has changed)
FAV_FRESH_S = float(os.environ.get("BOTKING_FAV_FRESH_S", "120") or 120)   # B585: FAVOUR for an entry needs a futures reading at most this old (0 = off)
VS_TWIN = os.environ.get("BOTKING_VS_TWIN", "1") != "0"   # B585 idea A (shadow only): VS twin with a stop/target from the name's usual 15-minute move
VS_MAX_PCT = 15.0
POOL_MAX_OPEN = 5   # B326 (owner 02 Dec 14:49): several different names in parallel, one trade per name
TIME_STOP_S = 25 * 60   # B400 (owner 04 Dec 17:48): the time-stop is OFF by default (cfg["time_stop"]=True turns it on) - no trade is cut because of the clock; the owner cuts by hand
TIME_STOP_SHARE_S = 90 * 60   # B399 (owner 04 Dec): a share can sit flat for a long time and then move - wait 90 min (was 40, B326); the stop still protects the downside
TRAIL_PCT = 8.0
ADVICE_DRIVES_BOT = False   # B433 (owner 07 Dec): the auto-bot trades by the market position only (stop, money flow, target, trail) - the advisor's exit / stop-raise / averaging-drop opinion no longer touches its trades (True = old behaviour)
FAV_MAX_DD_PCT = 8.0     # B413: 'money is with us' stops counting once the premium is this far below the entry - the price is the proof, the old exit rules take over again
LOCK_START_PCT = 4.0     # B412 (owner 07 Dec): a trade that cannot book half (1 lot) never trailed - GRASIM went +8% and came back to cost (0). From +6% the stop now locks LOCK_SHARE of the peak gain
CAP_PER_TRADE = float(os.environ.get("BOTKING_CAP_PER_TRADE", "40000"))   # B484: money in one trade (premium x lot size x lots) never above this (5 biggest losses = 32% of all loss, capital 27k-106k); 0 = off
PREM_MIN_AM = float(os.environ.get("BOTKING_PREM_MIN_AM", "80"))   # B484: before 14:00 only premiums >= 80 (49% won) - cheaper ones won 24%
PREM_MIN_PM = float(os.environ.get("BOTKING_PREM_MIN", "30"))      # B484: from 14:00 the floor is 30 (the cheapest tail lost most)
PM_FROM_MIN = 14 * 60
INVERT_SIGNALS = os.environ.get("BOTKING_INVERT", "1") != "0"   # B493 (owner 10 Dec): 1-hour experiment - every gate/decision stays the same, only the bought side flips (call signal -> put, put signal -> call). Set BOTKING_INVERT=0 / False to undo.
ALT_FROM = os.environ.get("BOTKING_ALT_FROM", "2026-12-11")
ALT_ONLY_INV = os.environ.get("BOTKING_ALT_ONLY_INV", "1") != "0"   # B503
REAL_STRAIGHT = os.environ.get("BOTKING_REAL_STRAIGHT", "1") != "0"   # B533 (owner 12 Dec "ओके, सीधा"): real paper trades buy the SIGNAL's own side again; the simple mode stays and the inverted side is kept only as a paper twin (kind I) for comparison. BOTKING_REAL_STRAIGHT=0 goes back to inverted real trades.
EARLY_CUT_ON = os.environ.get("BOTKING_EARLY_CUT", "0") == "1"   # B559 (owner 14 Dec): the 3/5-minute -3% early cut is OFF; a trade ends only at target, stop (or the 15:15 square-off). BOTKING_EARLY_CUT=1 brings it back
PLAN_FALLBACK = os.environ.get("BOTKING_PLAN_FALLBACK", "0") == "1"   # B561: simple mode may trade on the live premium when the advisor plan lacks history. B566 (owner 14 Dec 18:39 "B561 बंद करो"): OFF; BOTKING_PLAN_FALLBACK=1 brings it back
SIMPLE_PCT = float(os.environ.get("BOTKING_SIMPLE_PCT", "5") or 5)   # B502: stop/target distance (%) of the simple experiment mode   # B496 (owner 10 Dec): from this IST date every second trade is straight, every other one inverted, in a SIMPLE mode (no advisor timing/levels, no study levels, no averaging; fixed stop/target). "" = off
NO_WAIT_ORDERS = os.environ.get("BOTKING_NO_WAIT", "1") != "0"     # B484: waiting orders won 22% vs 38% for immediate fills - take now or skip
RED_CHECK_S, RED_CHECK_WIN_S, RED_CHECK_PCT = 300, 480, float(os.environ.get("BOTKING_RED_PCT", "3"))   # B484: 5-8 min after entry, premium >= 3% below the entry -> out (72 trades red at 3 min: 17% won)
BENCH = {x.strip().upper() for x in os.environ.get("BOTKING_BENCH", "TECHM,SHRIRAMFIN").split(",") if x.strip()}   # B537: no real trade in these names until BENCH_UNTIL (IST date, not included)
BENCH_UNTIL = os.environ.get("BOTKING_BENCH_UNTIL", "2026-12-17")
POOL_NEED_VOTE = os.environ.get("BOTKING_POOL_NEED_VOTE", "1") != "0"   # B549: no new pool slot for a name with fewer than MIN_BOXES voting boxes
BENCH_POOL = os.environ.get("BOTKING_BENCH_POOL", "1") != "0"   # B549: a benched name does not take one of the pool's share slots (it could not trade anyway)


def benched(name, now):
    return name in BENCH and datetime.fromtimestamp(now, IST).date().isoformat() < BENCH_UNTIL
TREND_REAL = os.environ.get("BOTKING_TREND_REAL", "1") != "0"   # B538 (owner 12 Dec, test): in the safe zone, when NIFTY is >= TREND_PCT from its open, real paper trades WITH that direction are allowed
TREND_DIR_MAX = int(os.environ.get("BOTKING_TREND_DIR_MAX", "4") or 4)   # B538: open trades allowed in the trend direction on such a day (normal: SAME_DIR_MAX)
SHADOW_VOTE = os.environ.get("BOTKING_SHADOW_VOTE", "1") != "0"   # B539: weighted-vote paper track on/off
SIMPLE_STOP_PCT = float(os.environ.get("BOTKING_SIMPLE_STOP_PCT", "7") or 7)   # B652 (owner 22 Dec 09:42 "स्टॉप 7%, टारगेट 5%"): the simple mode's stop is 7%; its target stays SIMPLE_PCT (5%)
PLAIN_EXITS = os.environ.get("BOTKING_PLAIN_EXITS", "1") != "0"   # B652 (owner 22 Dec "बीच में निकलने वाला नियम हटा दें"): a simple-mode / board trade ends only at its stop, its target or the 15:15 square-off - no money-flow / advice / trail / time / morning exits, no half booking; BOTKING_PLAIN_EXITS=0 = old rules
TAP_RULES = os.environ.get("BOTKING_TAP_RULES", "1") != "0"   # B588 (owner 15 Dec "पूरा 27"): board taps use the live premium, +-SIMPLE_PCT, SAME_DIR_MAX per direction, WAIT_MAX_PENDING waiting orders
HALF_BEFORE = os.environ.get("BOTKING_HALF_BEFORE", "14:00")   # B536: before this IST time new trades take half the lots ("" = off)
EXT_MAX = float(os.environ.get("BOTKING_EXT_MAX", "3") or 0)   # B535: no entry when the underlying is more than EXT_MAX ATR(5m) past VWAP in the trade's direction (0 = off)
EXP_CUT5 = os.environ.get("BOTKING_EXP_CUT5", "1") != "0"   # B534: simple-mode trades: -3% any time from minute 1 to 5 -> out (replaces the single 3-minute look of B507)
EXP_BE_PCT = float(os.environ.get("BOTKING_EXP_BE_PCT", "0") or 0)   # B534: simple-mode trades: stop to the entry price at +3% (0 = off). B571 (owner 14 Dec "17 अभी हटाओ नियम"): OFF - real trades keep only +-5%; BOTKING_EXP_BE_PCT=3 brings it back
PG_EVERY_S = 1200   # B650: one PG shadow trade per name+side per 20 min
SIG_LIMIT = os.environ.get("BOTKING_SIG_LIMIT", "0") == "1"   # B653 (owner 22 Dec 09:49 "इंस्टेंट लेने वाला ही ठीक है"): OFF - a signal is bought at once at the market price; BOTKING_SIG_LIMIT=1 brings the -Rs2 order back.    # B651 (owner 21 Dec 15:25): every entry is a waiting order SIG_OFF_RS under the signal's premium (signal 100 -> order 98), placed at once with its stop and target; the advisor's deep pull-back price is no longer used. BOTKING_SIG_LIMIT=0 = old behaviour
SIG_OFF_RS = float(os.environ.get("BOTKING_SIG_OFF_RS", "2") or 2)   # B651: rupees under the signal premium
SIG_WAIT_S = int(float(os.environ.get("BOTKING_SIG_WAIT_S", "600") or 600))   # B651: an unfilled order is cancelled after this long (or earlier when the money turns against it) and recorded as missed (K|MS)
LF_FROM, LF_TO = 9 * 60 + 45, 11 * 60   # B646: LF twin entry window (IST minutes)
DAY_KEYS = ("s", "s2", "f2", "m4", "m6", "n4")   # B683: record lines beside the old bot - stop at +500 / stop at +500 or -1,000 / the day's first 2 trades / lots 1-2-4 / lots 1-3-6
LOCK_ARM, LOCK_BACK = 3.0, 0.5   # B702 (owner 26 Dec 12:24 "आप रुके नहीं, ये सबको लागू करें"): record line L3 - once the option is 3% up, out when it falls 0.5 points (of the entry) from its best; stop 7%, target 5%, 15:15 as the real trades
DUEL_KEYS = ("a", "o", "r", "b", "w", "x", "p", "q", "lk", "z") + DAY_KEYS   # B709: "a" = the bot's real net (its real lots), "o" = the same trades at 1 lot (the base of every record line)
DAY_STOP_RS = float(os.environ.get("BOTKING_DAY_STOP_RS", "500") or 500)   # B683 (owner 24 Dec "हाँ, डाल दो"): "₹500 पर रुकता तो" - the level, in one place
DAY_LOSS_RS = 1000.0       # B683: "₹500 / −₹1,000 पर रुकना" - frozen until the 1-2 Jan decision
DAY_FIRST_N = 2            # B683: "रोज़ पहले 2 सौदे"
DAY_LOTS = (1, 2, 4)       # B683: "1-2-4 लॉट" - a loss doubles the next trade's lots; the day stops at the first profit or the third straight loss
DAY_LOTS6 = (1, 3, 6)      # B683 (owner 24 Dec 16:52 "1 3 6"): the same with 1-3-6
# B709 (owner 29 Dec 09:58 "इसको आज से ही लागू करें"): the bot's own trades take 1 lot, after a loss 3, after a second loss 6; a win or a third loss puts it back to 1, the day goes on.
# PAPER ONLY (deps["paper_only"]). Switch: cfg["lots136"] (Options, auto-bot card); BOTKING_LOTS136=0 turns it off whatever the switch says.
STEP_LOTS = (1, 3, 6)
STEP_LOTS_ON = os.environ.get("BOTKING_LOTS136", "1") != "0"
STEP_CAP = float(os.environ.get("BOTKING_STEP_CAP", "200000"))   # money in one 3 / 6 lot trade; past it the lots are cut to fit. CAP_PER_TRADE still judges the trade at 1 lot, so the same trades are taken as before
TRADE_COST = 50.0          # Rs 25 per order, flat (server_paper_positions.ORDER_FEE): the paper book charges a trade, not a lot
DAY_LOT_COST = 30.0        # each extra lot costs about Rs 30 more than Rs 50 per lot already in the net (study 24 Dec)
DAY_LINES_FROM = "2026-12-28"   # B683: all four lines count from Monday 28 Dec
WIDE_STOP, WIDE_MARKS = 15.0, (-7, -10, -12, -15, 5)   # B667 (owner 23 Dec 14:38 "सीधा 15% और 5%"): the wide-stop record and the levels whose first touch is kept
FIVE_S, FIVE_FRESH_S, FIVE_NO_BID_S = 300, 5.0, 30   # B673 (owner 24 Dec 11:34 "हाँ, रिकॉर्ड में जोड़ो"): the X5 record leaves 5 minutes after the entry; a quote older than 5 s is not taken; no buyer's price for 30 s more -> the last traded price
TEN_STOP, TEN_TARGET, TEN_MARKS = 10.0, 7.0, (-7, 5, 7)   # B674 (owner 24 Dec 11:50 "दोनों रिकॉर्ड करो"): one followed record (S10) gives two lines - stop 10 / target 7, and stop 10 / target 5 from its first +5% touch
PLAIN_KINDS = ("I5", "RD", "RX", "S15", "X5", "S10", "L3", "HD", "O4")   # B667: records with nothing but stop, target and 15:15, followed every 3 s
TWIN_KEEP = int(os.environ.get("BOTKING_TWIN_KEEP", "1200"))   # B668 (owner 23 Dec): was 400 - a busy day (53 trades by 12:37 x ~8 shadows) filled it by noon and the day's K lines lost the morning


def keep_rows(base_path, kind, rows, now=None):
    """B676 (owner 24 Dec "रिपोर्ट रहे, पीछे से हटे नहीं"): rows cut from a capped list go first to an append-only month file beside it
    (keep/<kind>-YYYYMM.jsonl, sent by the nightly backup) - nothing recorded is lost. Never raises."""
    if not base_path or not rows:
        return 0
    try:
        d = os.path.join(os.path.dirname(os.path.abspath(base_path)), "keep")
        os.makedirs(d, exist_ok=True)
        fn = os.path.join(d, "%s-%s.jsonl" % (kind, datetime.fromtimestamp(now or time.time(), IST).strftime("%Y%m")))
        with open(fn, "a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
        return len(rows)
    except Exception:
        return 0
REV_PCT = 5.0   # B667 (owner 23 Dec 12:58): the reversed record has the same distance on both sides
TWIN_BE_PCT = float(os.environ.get("BOTKING_TWIN_BE_PCT", "3") or 0)   # B571: the AP twin of every real trade now records the OLD rule (stop to entry at +3%) so the two can still be compared
NOPROG_S, NOPROG_WIN_S, NOPROG_PEAK_PCT = 900, 1500, 1.0   # B484: 15 min in and the peak never reached +1% -> out (trades held 15-60 min lost 3x more)
LOCK_SHARE = 0.5         # ... but only while the money is NOT with us (FAVOUR = let it run, as before)
MIN_STOP_PCT = 10.0
LOG_KEEP = 40
STABLE_S = 180            # B320: the direction must have held this long (no flip) before an entry
MORNING_STABLE_S = 120
MAX_FLIPS_15M = 1         # more flips than this in 15 minutes = a choppy market: wait
STALE_S = 150             # B375 (was 90, B320): "stale" was the top blocker (342 of ~1800 decisions today) - a full 54-name scan with Dhan 429 back-offs can take >90 s, and 150 s is still live for 5-minute-frame signals
TAPE_EVERY_S = 60         # one tape row per name per minute (and at once when the decision changes)
TAPE_KEEP = 40000        # B379: was 4500 - the whole day (and several days) of decisions must stay for the after-market analysis
MOVE_PCT = 0.25           # a spot move of this size within 3 minutes is a "fast move" event
SCOUT_EVERY_S = 60        # shadow scout: every minute the best candidates over ALL optionable names are recorded (no trade)
SCOUT_TOP = 5
SCOUT_KEEP = 12000       # B379: was 1500 (~5 h) - the early-day scout rows were being dropped before the close
POOL_FIRST_MIN = 9 * 60 + 20   # B322: first shortlist pick
POOL_RERANK_S = 300            # re-rank every 5 minutes (in memory, no API cost)
POOL_CHANGE_S = 1800           # but the shortlist itself may change at most once per 30 minutes
POOL_REVIEW_S = 1800           # selection review (chosen vs not chosen) every 30 minutes and at the close
POOL_EXTRAS = 8
STOCK_MIN_BOX = 60.0         # B325: pool shares (not the 3 indices) need only this much box confidence ...
FLOW_EXIT_ON = False        # B456 (owner 08 Dec): money flow no longer CLOSES trades (11/11 live flow exits lost; sim 55/268 wins). It still blocks entries and stops averaging.
STOCK_MIN_FILTER = 80.0      # ... but more filter agreement
POOL_MARGIN = 10.0             # a newcomer must out-rank the weakest member by this much to replace it
POOL_BATCHES = 4               # B442 (owner 07 Dec): the shares outside the shortlist (43 of 51) are split into 4 batches (11/11/11/10) ...
POOL_CYCLE_S = 90              # ... every 90 s the shortlist and ONE batch are compared (all 43 seen every ~6 min) ...
POOL_SWAP_MAX = 2              # ... and at most 2 names change per cycle; a name with an open trade never leaves
POOL_SNAP_KEEP = 400
POOL_DEFAULT = {"enabled": True, "extras": POOL_EXTRAS, "trade_stocks": True}   # owner 02 Dec 12:02: paper only, so the chosen stocks trade too (1 lot); set False to go back to shadow
LOTS_SCALE_UP = False   # B424 (owner 07 Dec): 1 lot is the default everywhere; strength tiers no longer add lots above the owner's lots setting (set True to bring B346 back)
MORNING_DEFAULT = {"enabled": True, "start": "09:16", "last_entry": "09:25", "exit": "09:30", "min_box": 80.0, "min_filter": 80.0}


def _hhmm(text, default):
    try:
        t = str(text).strip()
        for sep in ("-", ".", " ", "：", ";"):   # B438 (owner 07 Dec): "15-15", "15.15", "15 15" were refused - the time field never saved
            t = t.replace(sep, ":")
        if ":" not in t and t.isdigit() and len(t) in (3, 4):
            t = t[:-2] + ":" + t[-2:]
        h, m = [x for x in t.split(":") if x != ""][:2]
        h, m = int(h), int(m)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h * 60 + m
    except (ValueError, AttributeError):
        pass
    return default


def clean_rule(raw):
    """Validate one owner rule; raises ValueError with a Hindi reason."""
    if not isinstance(raw, dict) or raw.get("name") not in NAMES:
        raise ValueError("नाम NIFTY / BANKNIFTY / SENSEX में से हो")
    out = {"name": raw["name"]}
    for key, lo, hi, default in (("min_box", 50, 100, 70), ("min_filter", 50, 100, 70)):
        v = raw.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError("%s %d से %d के बीच हो" % (key, lo, hi))
        out[key] = float(v)
    lots = raw.get("lots", 1)
    if isinstance(lots, bool) or not isinstance(lots, int) or not 1 <= lots <= 10:
        raise ValueError("लॉट 1 से 10 के बीच हो")
    out["lots"] = lots
    start, end = _hhmm(raw.get("start"), None), _hhmm(raw.get("end"), None)
    if start is None or end is None:
        raise ValueError("शुरू / अंत का समय HH:MM में भरें")
    start, end = max(start, 9 * 60 + 15), min(end, 15 * 60 + 15)   # B438: a time outside the session is pulled to 09:15 / 15:15 instead of refusing the whole save
    if not start < end:
        raise ValueError("शुरू का समय अंत से पहले हो (09:15 से 15:15)")
    out["start"], out["end"] = "%02d:%02d" % divmod(start, 60), "%02d:%02d" % divmod(end, 60)
    return out


def box_confidence(row):
    """(direction +1/-1/0, average % of the leading side, boxes counted) from one box-table row."""
    bulls, bears = [], []
    for box in BOXES:
        cell = (row or {}).get(box)
        if isinstance(cell, dict) and type(cell.get("b")) in (int, float) and type(cell.get("s")) in (int, float):
            bulls.append(float(cell["b"]))
            bears.append(float(cell["s"]))
    if len(bulls) < MIN_BOXES:
        return 0, 0.0, len(bulls)
    b, s = sum(bulls) / len(bulls), sum(bears) / len(bears)
    if b > s:
        return 1, round(b, 1), len(bulls)
    if s > b:
        return -1, round(s, 1), len(bulls)
    return 0, 50.0, len(bulls)


SHADOW_W = {k: float(v) for k, v in (x.split(":") for x in os.environ.get("BOTKING_SHADOW_W", "F:0.8,C:0.4,T:0.2").split(",") if ":" in x)}   # B539 (owner 12 Dec): shadow vote weights (N and O out)
SHADOW_MIN = float(os.environ.get("BOTKING_SHADOW_MIN", "70") or 70)


def weighted_vote(row, weights=None):
    """B539: (direction, weighted % of the leading side) from the boxes in `weights` only; (0, 0.0) when a box is missing."""
    w = weights or SHADOW_W
    tb = ts = tw = 0.0
    for box, k in w.items():
        cell = (row or {}).get(box)
        if not (isinstance(cell, dict) and type(cell.get("b")) in (int, float) and type(cell.get("s")) in (int, float)):
            return 0, 0.0
        tb += k * float(cell["b"]); ts += k * float(cell["s"]); tw += k
    if tw <= 0:
        return 0, 0.0
    b, s = tb / tw, ts / tw
    return (1, round(b, 1)) if b > s else (-1, round(s, 1)) if s > b else (0, 50.0)


VOTE_DROP = set(x.strip() for x in os.environ.get("BOTKING_VOTE_DROP", "RSI 14,SMC Structure,Liquidity Sweep").split(",") if x.strip()) if B484 else set()   # B486: filter-lab accuracy 38% each -> the bot ignores these votes; B505 (owner 10 Dec): Liquidity Sweep 49% joins them (the lab/report still shows them)


# B511 (owner 10 Dec): sectors of the roster shares, used ONLY to record how a name's sector peers moved (shadow, no vote). A name with fewer than 3 peers gets no sector reading.
# B604 (owner 17 Dec): roster 51 -> 36; the 6 new NIFTY 50 names placed in their sectors (BSE/JIOFIN finance, MAXHEALTH health, ETERNAL/TATACONSUM consumer, INDIGO infra).
SECTORS = {
    "बैंक": ("HDFCBANK", "ICICIBANK", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "SBIN"),
    "वित्त-बीमा": ("BAJFINANCE", "BAJAJFINSV", "SHRIRAMFIN", "HDFCLIFE", "JIOFIN", "BSE"),
    "IT": ("TCS", "INFY", "HCLTECH", "TECHM"),
    "ऑटो": ("MARUTI", "M&M", "EICHERMOT", "TMPV", "BAJAJ-AUTO"),
    "फ़ार्मा": ("DRREDDY", "DIVISLAB", "APOLLOHOSP", "MAXHEALTH"),
    "धातु-ऊर्जा": ("HINDALCO", "TATASTEEL", "RELIANCE"),
    "उपभोक्ता": ("TITAN", "ETERNAL", "TATACONSUM"),
    "इंफ्रा": ("LT", "BEL", "ADANIPORTS", "ADANIENT", "INDIGO"),
}
SECTOR_OF = {n: k for k, v in SECTORS.items() for n in v}


def sector_moves(get_bars):
    """{sector: {name: today's move % since the open}} from the 1m bars of each member."""
    out = {}
    for sec, members in SECTORS.items():
        for n in members:
            try:
                b = get_bars(n)
                if not b:
                    continue
                today = datetime.fromtimestamp(b[-1][0], IST).date()
                d = [x for x in b[-900:] if datetime.fromtimestamp(x[0], IST).date() == today]
                if d and d[0][1]:
                    out.setdefault(sec, {})[n] = 100.0 * (d[-1][4] / d[0][1] - 1.0)
            except Exception:
                continue
    return out


def move_ctx(bars, side):
    """B585 (owner 15 Dec): where the trade stands in the market at entry (records only).
    ran = underlying move of the last 15 one-minute bars in the trade's direction (%); m15 = this name's usual |15-minute move| (%, last ~900 bars);
    pos = place of the price in today's high-low (0 = day low, 1 = day high)."""
    out = {}
    try:
        bars = [b for b in list(bars or [])[-900:] if b and b[4]]
        if len(bars) < 20:
            return out
        d = 1 if side == "CE" else -1
        out["ran"] = round(d * 100.0 * (bars[-1][4] / bars[-16][4] - 1.0), 3)
        out["m5"] = round(d * 100.0 * (bars[-1][4] / bars[-6][4] - 1.0), 3)   # B659 (owner 22 Dec): the last 5 one-minute bars in the trade's direction (%)
        ch = [abs(100.0 * (bars[i][4] / bars[i - 15][4] - 1.0)) for i in range(15, len(bars), 5)]
        if ch:
            out["m15"] = round(sum(ch) / len(ch), 3)
        today = datetime.fromtimestamp(bars[-1][0], IST).date()
        day = [b for b in bars if datetime.fromtimestamp(b[0], IST).date() == today]
        if day:
            hi, lo = max(b[2] for b in day), min(b[3] for b in day)
            if hi > lo:
                out["pos"] = round((bars[-1][4] - lo) / (hi - lo), 2)
            if day[0][1]:   # B603 C3: the name's move since today's open in the trade's direction (%) - records only
                out["day"] = round(d * 100.0 * (bars[-1][4] / day[0][1] - 1.0), 3)
    except Exception:
        pass
    return out


def _mc_code(mc):
    """B585: short code for the T line: d day (T trend / R range), z place in the day's range (ऊ top fifth / नी bottom fifth / बी middle), r ran/usual 15-min move."""
    if not isinstance(mc, dict) or not mc:
        return ""
    p = mc.get("pos")
    z = "-" if p is None else ("ऊ" if p >= 0.8 else ("नी" if p <= 0.2 else "बी"))
    return "|d%s z%s r%s/%s" % (mc.get("d") or "-", z, ("%+.2f" % mc["ran"]) if mc.get("ran") is not None else "-", ("%.2f" % mc["m15"]) if mc.get("m15") is not None else "-")


def _mc_ran(mc):
    """B585 idea B: the move had already run - the last 15 minutes went at least the name's usual 15-minute move in the trade's direction."""
    return isinstance(mc, dict) and isinstance(mc.get("ran"), (int, float)) and isinstance(mc.get("m15"), (int, float)) and mc["m15"] > 0 and mc["ran"] >= mc["m15"]


def shadow_extra(bars, idx_bars=None, chain=None, vix=None):
    """B509 (owner 10 Dec): extra measurements that are only RECORDED on the tape (never vote): ADX (5m), strength vs NIFTY since the open, gap vs yesterday's close."""
    out = {}
    try:
        bars = list(bars or [])[-900:]
        if len(bars) < 20:
            return out
        today = datetime.fromtimestamp(bars[-1][0], IST).date()
        day = [b for b in bars if datetime.fromtimestamp(b[0], IST).date() == today]
        prev = [b for b in bars if datetime.fromtimestamp(b[0], IST).date() < today]
        try:
            from .filter_lab import adx as _adx, resample5 as _rs5
        except ImportError:
            from filter_lab import adx as _adx, resample5 as _rs5
        ax = _adx(_rs5(bars))
        if isinstance(ax, (int, float)):
            out["adx"] = round(ax, 1)
        if day and day[0][1]:
            mv = 100.0 * (day[-1][4] / day[0][1] - 1.0)
            out["dm"] = round(mv, 3)   # B617: the name's own move since the open (day-trend input of the weighted vote)
            if idx_bars:
                ib = [b for b in list(idx_bars)[-900:] if datetime.fromtimestamp(b[0], IST).date() == today]
                if ib and ib[0][1]:
                    out["rs"] = round(mv - 100.0 * (ib[-1][4] / ib[0][1] - 1.0), 3)
            if prev and prev[-1][4]:
                out["gap"] = round(100.0 * (day[0][1] / prev[-1][4] - 1.0), 3)
        if len(bars) > 30:   # B510: how far this name usually moves in 15 minutes (mean |15m close change| %, last ~900 bars) - does it even reach the +-5% premium levels?
            ch = [abs(100.0 * (bars[i][4] / bars[i - 15][4] - 1.0)) for i in range(15, len(bars), 5) if bars[i - 15][4]]
            if ch:
                out["mv15"] = round(sum(ch) / len(ch), 3)
        rows = (chain or {}).get("rows") if isinstance(chain, dict) else None
        if rows:   # B510: ATM IV, theta as % of the premium per day, and the OI-change lean (put OI added minus call OI added) from the stored ATM window
            mid = rows[len(rows) // 2]
            ce, pe = mid.get("ce") or {}, mid.get("pe") or {}
            if isinstance(ce.get("iv"), (int, float)):
                out["iv"] = round(ce["iv"], 1)
            if isinstance(ce.get("theta"), (int, float)) and ce.get("last_price"):
                out["th"] = round(abs(100.0 * ce["theta"] / ce["last_price"]), 1)
            dc = sum((r.get("ce") or {}).get("oi", 0) - (r.get("ce") or {}).get("previous_oi", (r.get("ce") or {}).get("oi", 0)) for r in rows)
            dp = sum((r.get("pe") or {}).get("oi", 0) - (r.get("pe") or {}).get("previous_oi", (r.get("pe") or {}).get("oi", 0)) for r in rows)
            if abs(dc) + abs(dp) > 0:
                out["oi"] = round((dp - dc) / (abs(dc) + abs(dp)), 2)
        if isinstance(vix, (int, float)):
            out["vix"] = round(vix, 1)
    except Exception:
        pass
    return out


def strongest_box(row):
    """B647: (box, +1 CE / -1 PE, %) of the single voting box with the highest leading-side %; None when no box leans."""
    best = None
    for k in BOXES:
        c = (row or {}).get(k)
        if isinstance(c, dict) and type(c.get("b")) in (int, float) and type(c.get("s")) in (int, float) and c["b"] != c["s"]:
            p, d = (float(c["b"]), 1) if c["b"] > c["s"] else (float(c["s"]), -1)
            if best is None or p > best[2]:
                best = (k, d, p)
    return best


def box_leans(row):
    """B508: the lean of every box (+1 bullish / -1 bearish / 0 equal) - stored on the tape so each box's own 15-minute hit rate can be measured (N is measured too although it no longer votes).
    B598 (owner 16 Dec "रिपोर्ट सुधार बनाओ"): the M cell keeps its lean in h30 / h60 (no top-level b/s), so its 30-minute part is measured here as M
    (measurement only - box_confidence still does not count M)."""
    out = {}
    for k in ("T", "C", "M", "F", "N", "O"):
        c = (row or {}).get(k)
        if k == "M" and isinstance(c, dict) and "b" not in c:
            c = c.get("h30")
        if isinstance(c, dict) and type(c.get("b")) in (int, float) and type(c.get("s")) in (int, float):
            out[k] = 1 if c["b"] > c["s"] else (-1 if c["b"] < c["s"] else 0)
    return out


def bot_votes(votes):
    return [v for v in (votes or []) if not (isinstance(v, (list, tuple)) and len(v) == 2 and v[0] in VOTE_DROP)]


def filter_confidence(scan_row):
    """(direction, % of directional votes on the leading side, votes counted) from the 5m frame, counting only the
    categorised filters (SMA, Order Block, FVG, Pivot are info-only after the B318 audit)."""
    votes = [v for v in (((scan_row or {}).get("5m") or {}).get("votes") or [])
             if isinstance(v, (list, tuple)) and len(v) == 2 and v[0] in CATEGORY and v[0] not in VOTE_DROP]
    bull = sum(1 for v in votes if v[1] == 1)
    bear = sum(1 for v in votes if v[1] == -1)
    total = bull + bear
    if total < MIN_VOTES:
        return 0, 0.0, total
    if bull > bear:
        return 1, round(100.0 * bull / total, 1), total
    if bear > bull:
        return -1, round(100.0 * bear / total, 1), total
    return 0, 50.0, total


def lot_tier(strength, agree, ncat, is_stock):
    """B346 (owner 03 Dec): lots follow how strong the market is. Strong = 3, good = 2, otherwise 1 (shares at most 2)."""
    if strength >= 85 and agree >= 80 and ncat >= 4:
        tier = 3
    elif strength >= 78 and agree >= 70 and ncat >= 3:
        tier = 2
    else:
        tier = 1
    return min(tier, 2) if is_stock else tier


def vix_rule(vix, direction):
    """(skip_reason or None, lots_factor, note). VIX is a risk control, never a direction vote. No data = no restriction."""
    if not isinstance(vix, dict) or not isinstance(vix.get("ltp"), (int, float)):
        return None, 1.0, "VIX डेटा नहीं"
    level, chg = vix["ltp"], vix.get("chg") if isinstance(vix.get("chg"), (int, float)) else 0.0
    if level >= 25:
        return "VIX %.1f ≥ 25: बहुत घबराहट" % level, 1.0, ""
    if direction > 0 and chg >= 3:
        return "VIX %.1f चढ़ रहा है (+%.1f%%) जबकि संकेत तेज़ी का: रुकिए" % (level, chg), 1.0, ""
    if level >= 15 or chg >= 8:
        return None, 0.5, "VIX %.1f (%+.1f%%): आधे लॉट" % (level, chg)
    return None, 1.0, "VIX %.1f" % level


def realistic_levels(premium, stop, target):
    """Clamp stop/target to realistic limits; returns (stop, target, [reasons])."""
    notes = []
    top = round(premium * (1 + MAX_GAIN_PCT / 100.0), 2)
    floor = round(premium * (1 - MAX_LOSS_PCT / 100.0), 2)
    if not (isinstance(target, (int, float)) and target > premium):
        target = round(premium * 1.2, 2)
        notes.append("टारगेट अमान्य था → +20%")
    elif target > top:
        notes.append("टारगेट %.2f अवास्तविक (+%.0f%%) → %.2f (+%.0f%% सीमा)" % (target, 100 * (target / premium - 1), top, MAX_GAIN_PCT))
        target = top
    if not (isinstance(stop, (int, float)) and 0 < stop < premium):
        stop = floor
        notes.append("स्टॉप अमान्य था → -%.0f%%" % MAX_LOSS_PCT)
    elif stop < floor:
        notes.append("स्टॉप %.2f बहुत दूर → %.2f (-%.0f%% सीमा)" % (stop, floor, MAX_LOSS_PCT))
        stop = floor
    return round(stop, 2), round(target, 2), notes


def context_levels(premium, plan, strength, agree):
    """(stop, target, lots_factor, label, notes). strength = average of box and filter %, agree = the advisor's own agreement %.
    Strong context: wider room (stop -20%, target +32%); normal: -17% / +28%; weak: -15% / +24% and half the lots."""
    if strength >= 80 and agree >= 75:
        sl, tg, factor, label = 20.0, 32.0, 1.0, "मज़बूत"
    elif strength >= 72 and agree >= 65:
        sl, tg, factor, label = 17.0, 28.0, 1.0, "सामान्य"
    else:
        sl, tg, factor, label = 15.0, 24.0, 0.5, "कमज़ोर"
    stop = premium * (1 - sl / 100.0)
    advisor_stop = plan.get("stop_premium")
    if isinstance(advisor_stop, (int, float)) and stop < advisor_stop < premium * (1 - MIN_STOP_PCT / 100.0):
        stop = advisor_stop              # the advisor's own support level is closer: use it (never tighter than -10%)
    target = premium * (1 + tg / 100.0)
    advisor_target = plan.get("target_premium")
    if isinstance(advisor_target, (int, float)) and premium * 1.12 < advisor_target < target:
        target = advisor_target          # the advisor's level is nearer: take profit there
    stop, target, notes = realistic_levels(premium, round(stop, 2), round(target, 2))
    return stop, target, factor, label, notes


def premium_strength(rows, strike, side, premium):
    """B384 (owner 03 Dec 16:16): how strong is THIS contract itself - read from the option-chain window (volume, open-interest change, IV, time decay).
    Each part scores 0 / 50 / 100; the score is their mean. Returns {"score","label","parts":[text,...]} or None when fewer than 2 parts can be read.
    (No bid / ask or premium history in the stored window yet - those parts are not invented.)"""
    try:
        key = "ce" if side == "CE" else "pe"
        legs = [(float(r["strike"]), r.get(key) or {}) for r in (rows or []) if isinstance(r, dict) and "strike" in r]
        mine = next((l for st, l in legs if abs(st - float(strike)) < 1e-6), None)
        if not mine:
            return None
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
        med = lambda xs: sorted(xs)[len(xs) // 2]
        parts = []
        vols = [l["volume"] for _, l in legs if num(l.get("volume")) and l["volume"] > 0]
        if num(mine.get("volume")) and len(vols) >= 3:
            ratio = mine["volume"] / float(med(vols))
            parts.append((100 if ratio >= 1.0 else 50 if ratio >= 0.4 else 0, "वॉल्यूम पड़ोसी स्ट्राइकों का %.1f गुना" % ratio))
        if num(mine.get("oi")) and num(mine.get("previous_oi")) and mine["previous_oi"] > 0:
            ch = 100.0 * (mine["oi"] - mine["previous_oi"]) / mine["previous_oi"]
            parts.append((100 if ch >= 2 else 50 if ch > -2 else 0, "OI %+.1f%% (%s)" % (ch, "बढ़त" if ch >= 2 else "टिका" if ch > -2 else "घट रहा")))
        ivs = [l["iv"] for _, l in legs if num(l.get("iv")) and l["iv"] > 0]
        if num(mine.get("iv")) and len(ivs) >= 3:
            ratio = mine["iv"] / float(med(ivs))
            parts.append((100 if ratio <= 1.05 else 50 if ratio <= 1.25 else 0, "IV पड़ोस का %.2f गुना (%s)" % (ratio, "सस्ता/सामान्य" if ratio <= 1.05 else "थोड़ा महँगा" if ratio <= 1.25 else "महँगा")))
        if num(mine.get("theta")) and premium and premium > 0:
            td = abs(mine["theta"]) / premium * 100.0
            parts.append((100 if td <= 2 else 50 if td <= 4 else 0, "रोज़ का समय-क्षय ≈ %.1f%%" % td))
        if len(parts) < 2:
            return None
        sc = sum(x for x, _ in parts) / float(len(parts))
        return {"score": round(sc), "label": "मज़बूत" if sc >= 67 else "सामान्य" if sc >= 40 else "कमज़ोर", "parts": [t for _, t in parts]}
    except Exception:
        return None


def trade_cost_pct(premium, lots, lot_size):
    """B383: estimated round-trip cost of one option trade as % of the premium (same rates as the paper engine's estimate)."""
    try:
        n = float(premium) * int(lots) * int(lot_size)
        return (COST_FIXED / n + COST_PER_RS) * 100.0 if n > 0 else None
    except (TypeError, ValueError):
        return None


def make_pricer(side, spot, strike, expiry_iso, iv, now):
    """B383: premium of this contract after the underlying moves by a signed % and `minutes` pass (Black-Scholes at the plan's own IV).
    Returns a function f(move_pct, minutes=0) or None when anything is missing."""
    try:
        try:
            from . import trade_advisor as _ta
        except ImportError:
            import trade_advisor as _ta
        d = datetime.fromisoformat(str(expiry_iso)[:10])
        exp_ts = datetime(d.year, d.month, d.day, 15, 30, tzinfo=IST).timestamp()
        years = max(exp_ts - now, 300) / (365 * 86400.0)
        call = side == "CE"
        iv = float(iv)
        if not (iv > 0 and spot > 0 and strike > 0):
            return None
        def f(move_pct, minutes=0):
            y = max(years - minutes * 60.0 / (365 * 86400.0), 60.0 / (365 * 86400.0))
            return _ta.bs_price(spot * (1.0 + move_pct / 100.0), strike, y, iv, call)
        return f
    except Exception:
        return None


def study_levels(slots, minute, premium, spot, delta, pricer=None, fav=1):
    """B382/B383: stop, target and two averaging levels from the move study (slot stats are in % of the underlying, 60-minute horizon).
    target = swing reached by STUDY_TARGET_REACH of the swings (x haircut); avg1 / avg2 = the usual (50%) / deeper (75%) pullback; stop = beyond the 90% pullback.
    Underlying % -> premium by re-pricing the option (IV, gamma, 30 minutes of time decay on the target) when a pricer is given, else by delta.
    fav = +1 when the underlying must rise (CE), -1 when it must fall (PE). Returns {"stop","target","levels":[p1,p2],"note"} or None (old fixed %)."""
    try:
        key = "सुबह" if minute < 630 else "दोपहर" if minute < 750 else "बाद"
        sl = next((v for k, v in (slots or {}).items() if k.startswith(key)), None)
        if not sl or not premium or not spot:
            return None
        s25, s50 = float(sl["swing25"]), float(sl["swing50"])
        sw = (s25 + (s50 - s25) * 0.6) * STUDY_TARGET_HAIRCUT   # swing25 = reached by 75% of swings, swing50 = by 50%: 60% sits 0.6 of the way from s25 to s50
        p50, p75, p90 = float(sl["pull50"]), float(sl["pull75"]), float(sl["pull90"])
        if STUDY_WIDE:   # B400: far averaging, far stop (the month's own pullbacks, scaled)
            p50, p75, p90 = p90 * STUDY_AVG1_X, p90 * STUDY_AVG2_X, p90 * STUDY_STOP_X
        how = "डेल्टा"
        p0 = pricer(0.0, 0) if pricer else None
        if pricer and p0 and p0 > 0:
            how = "असली कीमत (IV+समय-क्षय)"
            tgt = premium * (pricer(fav * sw, 30) / p0 - 1.0)
            a1, a2, sd = (premium * (1.0 - pricer(-fav * x, 0) / p0) for x in (p50, p75, p90))
        else:
            d = min(max(abs(float(delta or 0.5)), 0.25), 0.75)
            f = lambda pc: spot * float(pc) / 100.0 * d
            tgt, a1, a2, sd = f(sw), f(p50), f(p75), f(p90)
    except (TypeError, ValueError, KeyError, AttributeError, ZeroDivisionError):
        return None
    if STUDY_WIDE:   # B400: room for far levels (stop up to 40% of the premium)
        sd = min(max(sd, 0.15 * premium), 0.40 * premium)
        a2 = min(max(a2, 0.10 * premium), sd - 0.08 * premium)
        a1 = min(max(a1, 0.05 * premium), a2 - 0.05 * premium)
    else:
        sd = min(max(sd, 0.10 * premium), 0.25 * premium)             # floors: a pullback smaller than the premium's own noise / spread is not a level
        a2 = min(max(a2, 0.05 * premium), sd - 0.03 * premium)
        a1 = min(max(a1, 0.03 * premium), a2 - 0.02 * premium)
    if not (0 < a1 < a2 < sd):
        return None
    tgt = min(max(tgt, 0.05 * premium), 0.30 * premium)
    if STOP_CAP_R > 0 and sd > STOP_CAP_R * tgt:   # B483 (owner 09 Dec): the stop (3x the 90% pullback, -15..-19%) was 2.5-3x the target (+6%): at 60% reach every entry had a NEGATIVE expectancy. Cap the risk at STOP_CAP_R x the reward.
        sd = max(STOP_CAP_R * tgt, STOP_FLOOR_PCT / 100.0 * premium)
        a2 = min(a2, sd - 0.03 * premium)
        a1 = min(a1, a2 - 0.02 * premium)
        if not (0 < a1 < a2 < sd):
            a1, a2 = 0.35 * sd, 0.65 * sd
    return {"stop": round(premium - sd, 2), "target": round(premium + tgt, 2),
            "levels": [round(premium - a1, 2), round(premium - a2, 2)],
            "note": "चाल-अध्ययन (%s): टारगेट +%.0f%% (10 में 6 स्विंग यहाँ तक), एवरेज %.0f%% / %.0f%% नीचे, स्टॉप -%.0f%% (बड़े पुलबैक के पार)" % (
                how, 100 * tgt / premium, 100 * a1 / premium, 100 * a2 / premium, 100 * sd / premium)}


# ---- B485: the pool engine's NIGHT mode (same engine as the day pool; owner 09 Dec: no separate small module) ----
NIGHT_FROM_MIN = 15 * 60 + 40   # after the close the pool engine ranks all 54 names on the settled data
NIGHT_REFRESH_S = 3 * 3600
POOL_PRIOR_W = float(os.environ.get("BOTKING_POOL_PRIOR_W", "8"))   # the night score nudges the day rank by at most +-this many points (the live rank spans ~0-100)
A_SIZE = 12
B_SIZE = 20


def _n_day(ts):
    return datetime.fromtimestamp(ts, IST).strftime("%Y-%m-%d")


def _n_rank(values):
    """value -> 0..1 rank (ties share the mean rank)."""
    items = sorted(values.items(), key=lambda kv: kv[1])
    n = len(items)
    out = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        r = ((i + j) / 2.0) / max(1, n - 1)
        for k in range(i, j + 1):
            out[items[k][0]] = r
        i = j + 1
    return out


def _n_move15(bars):
    """mean absolute 15-minute close change in percent from 1-minute bars (only pairs 15 minutes apart inside a session)."""
    if not bars or len(bars) < 40:
        return None
    tot = n = 0
    for i in range(len(bars) - 15):
        dt = bars[i + 15][0] - bars[i][0]
        if 840 <= dt <= 960 and bars[i][4]:
            tot += abs(bars[i + 15][4] / bars[i][4] - 1.0)
            n += 1
    return (100.0 * tot / n) if n else None


def _n_trades_by_name(journal):
    out = {}
    for j in journal or []:
        try:
            e = j.get("exit")
            if not e or e.get("pnl") is None:
                continue
            r = out.setdefault(str(j.get("name")), [0, 0, 0.0])
            r[0] += 1
            r[1] += 1 if e["pnl"] > 0 else 0
            r[2] += float(e["pnl"])
        except Exception:
            continue
    return out


def night_scores(daily, minute, journal, now=None):
    now = now or time.time()
    jt = _n_trades_by_name(journal)
    rows = {}
    for name, d in (daily or {}).items():
        try:
            d = [b for b in d if b and len(b) >= 5 and b[4]]
            if len(d) < 6:
                continue
            last = d[-10:]
            atr = 100.0 * sum((b[2] - b[3]) / b[4] for b in last) / len(last)
            gaps = [abs(last[i][1] / last[i - 1][4] - 1.0) for i in range(1, len(last)) if last[i - 1][4]]
            gap = 100.0 * sum(gaps) / len(gaps) if gaps else 0.0
            tr5 = 100.0 * (d[-1][4] / d[-6][4] - 1.0)
            tr20 = 100.0 * (d[-1][4] / d[-21][4] - 1.0) if len(d) >= 21 else None
            m15 = _n_move15((minute or {}).get(name))
            n, w, net = jt.get(name, [0, 0, 0.0])
            shrunk = (net / n) * (n / (n + 4.0)) if n else 0.0
            rows[name] = {"atr": round(atr, 2), "gap": round(gap, 2), "tr5": round(tr5, 2), "tr20": None if tr20 is None else round(tr20, 2),
                          "m15": None if m15 is None else round(m15, 3), "n": n, "w": w, "net": round(net), "exp": round(shrunk, 1),
                          "last_day": _n_day(d[-1][0])}
        except Exception:
            continue
    if not rows:
        return {"day": _n_day(now), "rows": {}, "A": [], "B": [], "rest": []}
    rm = _n_rank({k: (v["m15"] if v["m15"] is not None else v["atr"] / 4.0) for k, v in rows.items()})
    ra = _n_rank({k: v["atr"] for k, v in rows.items()})
    re_ = _n_rank({k: v["exp"] for k, v in rows.items()})
    for k, v in rows.items():
        v["score"] = round(100.0 * (0.5 * rm[k] + 0.3 * ra[k] + 0.2 * re_[k]), 1)
    order = sorted(rows, key=lambda k: -rows[k]["score"])
    return {"day": max(v["last_day"] for v in rows.values()), "at": int(now), "rows": rows, "total": len(daily or {}), "skipped": sorted(k for k in (daily or {}) if k not in rows), "no_m15": sorted(k for k, v in rows.items() if v["m15"] is None), "A": order[:A_SIZE], "B": order[A_SIZE:A_SIZE + B_SIZE], "rest": order[A_SIZE + B_SIZE:]}


# ---- B488: per-name MOVE HISTORY (numbers only, one digest per name per day, built incrementally in the night mode) ----
MH_KEEP = max(20, int(os.environ.get("BOTKING_MH_KEEP", "60") or 60))   # B545 (owner 12 Dec): the watchlist move history keeps growing (was 20 days); about 5 KB a name per 60 days


def move_digest(bars):
    """one day's behaviour of one name from its 1-minute bars [t,o,h,l,c,...]: range / up / down / return in %, mean 1- and 5-minute move,
    direction flips of the 5-minute closes, deepest pullback after a high (pb) and deepest bounce after a low (bn), all in % of the open."""
    b = [x for x in bars if x and len(x) >= 5 and x[1] and x[4]]
    if len(b) < 30:
        return None
    o = b[0][1]
    hi = max(x[2] for x in b)
    lo = min(x[3] for x in b)
    cl = [x[4] for x in b]
    m1 = 100.0 * sum(abs(cl[i] / cl[i - 1] - 1.0) for i in range(1, len(cl))) / (len(cl) - 1)
    c5 = cl[4::5]
    d5 = [c5[i] / c5[i - 1] - 1.0 for i in range(1, len(c5))]
    m5 = 100.0 * sum(abs(v) for v in d5) / len(d5) if d5 else 0.0
    flips = sum(1 for i in range(1, len(d5)) if d5[i] * d5[i - 1] < 0)
    run_hi = run_lo = cl[0]
    pb = bn = 0.0
    for x in b:
        run_hi = max(run_hi, x[2]); run_lo = min(run_lo, x[3])
        pb = max(pb, (run_hi - x[3]) / run_hi)
        bn = max(bn, (x[2] - run_lo) / run_lo)
    # B492: the biggest rise and the biggest fall inside any 30-minute window (the owner's journal: wins came in 5-30 minutes) + when it started
    u30 = d30 = 0.0
    tu = td = None
    for i in range(len(b)):
        w = b[i:i + 30]
        lo_i = b[i][3]
        hi_i = b[i][2]
        for x in w[1:]:
            if lo_i and (x[2] - lo_i) / lo_i > u30:
                u30 = (x[2] - lo_i) / lo_i; tu = b[i][0]
            if hi_i and (hi_i - x[3]) / hi_i > d30:
                d30 = (hi_i - x[3]) / hi_i; td = b[i][0]
    big_up = u30 >= d30
    t30 = tu if big_up else td
    hhmm = datetime.fromtimestamp(t30, IST).strftime("%H%M") if t30 else None
    return {"rng": round(100.0 * (hi - lo) / o, 2), "up": round(100.0 * (hi - o) / o, 2), "dn": round(100.0 * (o - lo) / o, 2),
            "ret": round(100.0 * (cl[-1] / o - 1.0), 2), "m1": round(m1, 3), "m5": round(m5, 3), "flips": flips,
            "pb": round(100.0 * pb, 2), "bn": round(100.0 * bn, 2),
            "u30": round(100.0 * u30, 2), "d30": round(100.0 * d30, 2), "t30": hhmm, "dir30": "U" if big_up else "D", "src": "m"}


def move_hist_update(hist, minute, daily):
    """adds only the days not yet stored (minute bars first, the daily bar as a thinner fallback); keeps the last MH_KEEP days per name."""
    hist = hist if isinstance(hist, dict) else {}
    names = set(minute or {}) | set(daily or {})
    for name in names:
        h = hist.setdefault(name, {})
        by_day = {}
        for x in (minute or {}).get(name) or []:
            try:
                by_day.setdefault(_n_day(x[0]), []).append(x)
            except Exception:
                continue
        for day, bs in by_day.items():
            if len(bs) < 340:   # the rolling minute file starts mid-day: a cut-off day would store a false small range, so only full sessions count
                continue
            if day not in h or h[day].get("src") != "m" or "u30" not in h[day]:   # B492: days stored before the 30-minute fields are rebuilt while their minute bars are still on file

                dg = move_digest(bs)
                if dg:
                    h[day] = dg
        for x in (daily or {}).get(name) or []:
            try:
                day = _n_day(x[0])
                if day in h or not x[1] or not x[4]:
                    continue
                h[day] = {"rng": round(100.0 * (x[2] - x[3]) / x[1], 2), "up": round(100.0 * (x[2] - x[1]) / x[1], 2),
                          "dn": round(100.0 * (x[1] - x[3]) / x[1], 2), "ret": round(100.0 * (x[4] / x[1] - 1.0), 2), "src": "d"}
            except Exception:
                continue
        for day in sorted(h)[:-MH_KEEP]:
            del h[day]
    return hist


def move_profile(hist_name, last_n=7):
    """average behaviour over the last last_n stored days (2 / 7 / 8 ...) with the day count so thin data is visible."""
    days = sorted(hist_name or {})[-last_n:]
    if not days:
        return None
    rows = [hist_name[d] for d in days]

    def avg(k):
        v = [r[k] for r in rows if r.get(k) is not None]
        return round(sum(v) / len(v), 2) if v else None
    return {"n": len(rows), "rng": avg("rng"), "up": avg("up"), "dn": avg("dn"), "pb": avg("pb"), "bn": avg("bn"), "m5": avg("m5"), "flips": avg("flips")}


def move_lines(hist, names):
    out = ["चाल का इतिहास (हर नाम का रोज़ का सार, रात में बढ़ता है): %d नाम • दिन-संख्या: %s" % (
        len(hist or {}), ", ".join("%d दिन×%d नाम" % (n, c) for n, c in sorted(
            {n: sum(1 for k in hist if len(hist[k]) == n) for n in {len(v) for v in hist.values()}}.items())) or "अभी कुछ नहीं")]
    for k in names:
        p2, p7 = move_profile(hist.get(k), 3), move_profile(hist.get(k), 7)
        if p7:
            out.append("  %s: ताज़ा 3 दिन दायरा %s%% | %d दिन दायरा %s%% ऊपर %s%% नीचे %s%% पुलबैक %s%% पलटे %s%s" % (
                k, p2["rng"] if p2 else "—", p7["n"], p7["rng"], p7["up"], p7["dn"], p7["pb"], p7["flips"], " ⚠कम दिन" if p7["n"] < 5 else ""))
    return out


def _n_open(ts):
    """09:15 IST of that bar's day."""
    d = datetime.fromtimestamp(ts, IST)
    return d.replace(hour=9, minute=15, second=0, microsecond=0).timestamp()


def night_eval(prev, daily, journal):
    """How did the previous A list do on the day after it was made? (range of that day and the bot's own P&L that day)"""
    if not prev or not prev.get("A"):
        return None
    pday = prev.get("day")
    made = float(prev.get("at") or 0)   # B667: a day counts only when it opened AFTER the list was made. Before, the evening list still held yesterday's prices
    nxt = None                          # and was judged on the day that was already over, so it praised itself (the "+4,683" of 21 Dec).
    rng = {}
    for name, d in (daily or {}).items():
        for b in d or []:
            try:
                if _n_day(b[0]) > pday and b[4] and _n_open(b[0]) > made:
                    nd = _n_day(b[0])
                    nxt = nd if nxt is None else min(nxt, nd)
            except Exception:
                continue
    if nxt is None:
        return None
    for name, d in (daily or {}).items():
        for b in d or []:
            try:
                if _n_day(b[0]) == nxt and b[4]:
                    rng[name] = 100.0 * (b[2] - b[3]) / b[4]
            except Exception:
                continue
    A = set(prev["A"])
    ra = [v for k, v in rng.items() if k in A]
    rr = [v for k, v in rng.items() if k not in A]
    net_a = net_r = n_a = n_r = 0
    for j in journal or []:
        try:
            e = j.get("exit")
            if not e or e.get("pnl") is None or _n_day(j["t"]) != nxt:
                continue
            if j.get("name") in A:
                net_a += e["pnl"]; n_a += 1
            else:
                net_r += e["pnl"]; n_r += 1
        except Exception:
            continue
    if not ra or not rr:
        return None
    return {"v": 2, "day": nxt, "A_range": round(sum(ra) / len(ra), 2), "rest_range": round(sum(rr) / len(rr), 2),
            "A_net": round(net_a), "A_n": n_a, "rest_net": round(net_r), "rest_n": n_r}




def night_lines(doc):
    """Report lines for the night ranking kept in the pool engine's own state (state["night"])."""
    if not doc or not doc.get("rows"):
        return ["रात का शोध (पूल-इंजन का रात-रूप): अभी डेटा नहीं (दैनिक कैंडल चाहिए)"]
    r = doc["rows"]

    def fmt(k):
        v = r[k]
        return "%s(दायरा %.1f%%, 15मि चाल %s, अपने सौदे %d/%d %+d)" % (k, v["atr"], ("%.2f%%" % v["m15"]) if v["m15"] is not None else "—", v["w"], v["n"], v["net"])
    out = ["रात का शोध — पूल-इंजन का रात-रूप (डेटा %s तक, 40 नाम; सुबह का पूल-स्कोर इसी से हल्का झुकता है, सौदे सीधे इससे नहीं):" % doc.get("day")]
    out.append("  जाँच-कवरेज: %d/%d नाम जाँचे • दैनिक डेटा कम/ख़राब से छूटे: %s • 15मि-चाल का मिनट-डेटा नहीं (दायरे से काम चला): %s • जाँच के पैमाने: चाल+दायरा+अपने सौदों का नतीजा (दिन के बॉक्स/फ़िल्टर-वोट रात में नहीं गिने)" % (len(r), doc.get("total", len(r)), ", ".join(doc.get("skipped") or []) or "कोई नहीं", ", ".join(doc.get("no_m15") or []) or "कोई नहीं"))
    _bt = doc.get("at") or time.time()
    out.append("  A-सूची (पूरा ध्यान): " + " • ".join(fmt(k) + (" [बाहर %s तक, सौदा नहीं]" % BENCH_UNTIL if benched(k, _bt) else "") for k in doc["A"]))
    out.append("  B-सूची (धीमी लेन): " + ", ".join(doc["B"]))
    weak = list(reversed(doc["rest"]))[:8]
    if weak:
        out.append("  सबसे पीछे: " + ", ".join("%s(%.1f%%)" % (k, r[k]["atr"]) for k in weak))
    for h in (doc.get("history") or [])[-3:]:
        out.append("  कसौटी %s: पिछली A-सूची का दिन-दायरा %.2f%% बनाम बाकी %.2f%% • हमारे सौदे A %d (%+d) बनाम बाकी %d (%+d)" % (
            h["day"], h["A_range"], h["rest_range"], h["A_n"], h["A_net"], h["rest_n"], h["rest_net"]))
    return out



def activity_lines(doc, tape, day_start=None, hist=None):
    """B526 (owner 11 Dec): ALL names in one table, slowest first, so sluggish names can be swapped for livelier ones.
    Night data per name: average daily range, 15-minute move, own trades. Today's tape per name: average |15-minute move| of the underlying, how often it reached 0.15%
    (about +-5% on the option) either way, and how often the signal direction was right."""
    r = (doc or {}).get("rows") or {}
    if not r:
        return ["नामों की सुस्ती-तालिका: अभी रात का डेटा नहीं"]
    tp = {}
    for x in tape or []:
        if isinstance(x, dict) and x.get("k") == "d" and x.get("o15") is not None and (day_start is None or x.get("t", 0) >= day_start):
            tp.setdefault(x.get("n"), []).append(x)
    rows = []
    for k, v in r.items():
        xs = tp.get(k) or []
        mv = [abs(x["o15"]) for x in xs]
        dirs = [(x.get("bd") or x.get("fd"), x["o15"]) for x in xs if (x.get("bd") or x.get("fd"))]
        rows.append((v.get("atr") or 0.0, k, v, len(xs), (sum(mv) / len(mv)) if mv else None, (100.0 * sum(1 for m in mv if m >= 0.15) / len(mv)) if mv else None,
                     (sum(1 for d, o in dirs if (d > 0) == (o > 0) and o != 0), len(dirs))))
    rows.sort(key=lambda t: t[0])
    out = ["सभी %d नामों की सुस्ती-तालिका (सबसे सुस्त पहले; दायरा = रोज़ की औसत ऊँचाई-नीचाई; आज 15मि चाल = अंडरलाइंग |औसत|; ≥0.15%% = कितनी बार ±5%% जितनी चाल; संकेत सही = आज):" % len(rows)]
    for atr, k, v, n, am, pct, (ok, nd) in rows:
        pf = move_profile((hist or {}).get(k), 7) if isinstance(hist, dict) else None   # B528: leg shape - average pullback inside the day and number of direction flips
        out.append(("  %s: दायरा %.1f%% • रात 15मि %s • आज 15मि %s (%d नमूने) ≥0.15%% %s • संकेत सही %s • अपने सौदे %d/%d %+d" % (
            k, atr, ("%.2f%%" % v["m15"]) if v.get("m15") is not None else "—", ("%.2f%%" % am) if am is not None else "—", n,
            ("%.0f%%" % pct) if pct is not None else "—", ("%d/%d" % (ok, nd)) if nd else "—", v.get("w", 0), v.get("n", 0), v.get("net", 0)) + ((" • पुलबैक %s%% पलटे %s (%d दिन)" % (pf["pb"], pf["flips"], pf["n"])) if pf and pf.get("pb") is not None else "")))
    return out


class AutoBot:
    def __init__(self, path, deps, clock=time.time):
        """deps: signals(name)->(box_row, scan_row), spot(name)->float|None, strikes(name)->(expiry_iso, [strikes]) | None,
        plan(name, expiry_iso, strike, side)->dict, open(name, expiry_iso, strike, side, lots, stop, target, partial_pct)->position dict,
        open_ids()->set of open/pending paper position ids, today_net()->float."""
        self.path, self.deps, self.clock = path, deps, clock
        self.lock = threading.Lock()
        self._rc = {}   # B644: last good answer of each phone read (board, picks, cfg, status, ids) - used while step() holds the lock
        self._rechk = False   # B570: True while fresh_recheck() re-runs one held name (no shadow records, no tape row)
        self.cfg = {"enabled": False, "max_day": 4, "max_open": 2, "rules": [], "morning": dict(MORNING_DEFAULT), "pool": dict(POOL_DEFAULT), "carry": True, "lots136": True, "count136": True, "night5": True, "stop3": True}
        self.state = {"day": "", "taken": [], "log": [], "seen": {}, "last_trade": {}, "status": {}, "flips": {}, "journal": [], "pool": {}}
        self.pool_hist = {}
        self._pool_last = 0.0
        self._pool_open = {}
        self.scout = []
        self._scout_last = 0.0
        self._scout_saved = 0.0
        self.tape = []
        self._tape_saved = 0.0
        self._spots = {}
        self.deep = deep_record.DeepRecord(os.path.dirname(os.path.abspath(path)) if path else None, clock)   # B551: deep record (records only)
        self._load()
        self.state.setdefault("l136_from", int(clock()))   # B709: the lot chain counts losses closed from here on
        self._tape_load()
        self._scout_load()

    # ---- B320: shadow scout over every optionable name (phase 1 of "one trade, best of all 54") ----
    def _scout_path(self):
        return (self.path + ".scout.json") if self.path else None

    def _archive_day(self, path, rows, now, force=False):
        """B379: a dated copy (one file per IST day) of everything recorded today - tape / scout - rewritten every 10 minutes and after the close,
        so the after-market analysis never depends on the rolling files."""
        if not path:
            return
        key = path + ".arch"
        last = getattr(self, "_arch_at", None)
        if last is None:
            last = self._arch_at = {}
        if not force and now - last.get(key, 0) < 600:
            return
        last[key] = now
        try:
            day = datetime.fromtimestamp(now, IST).strftime("%Y%m%d")
            lo = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            todays = [r for r in rows if isinstance(r, dict) and isinstance(r.get("t"), (int, float)) and r["t"] >= lo]
            if not todays:
                return
            out = path[:-5] + "-" + day + ".json" if path.endswith(".json") else path + "-" + day
            tmp = out + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(todays, fh, separators=(",", ":"))
            os.replace(tmp, out)
        except Exception:
            pass

    def _scout_load(self):
        sp = self._scout_path()
        if not sp:
            return
        try:
            with open(sp, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                self.scout = data[-SCOUT_KEEP:]
        except (OSError, ValueError):
            pass

    def _scout_save(self, now):
        sp = self._scout_path()
        if not sp or now - self._scout_saved < 60:
            return
        self._scout_saved = now
        try:
            tmp = sp + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.scout[-SCOUT_KEEP:], fh, separators=(",", ":"))
            os.replace(tmp, sp)
            self._archive_day(sp, self.scout, now, force=(datetime.fromtimestamp(now, IST).hour * 60 + datetime.fromtimestamp(now, IST).minute) in (931, 935, 940))
        except OSError:
            pass

    def _scout_step(self, now, minute):
        """Rank every optionable name by the same dual-confidence + 4-category gate the bot uses; record the top candidates and,
        later, what the market did 5 / 15 minutes after. Never trades. Several names may qualify: the bot would pick only the best one."""
        uni = self.deps.get("universe")
        if not uni or not (9 * 60 + 15 <= minute <= 15 * 60 + 30) or now - self._scout_last < SCOUT_EVERY_S:
            return
        self._scout_last = now
        cands, total = [], 0
        for name in uni():
            try:
                box_row, scan_row = self.deps["signals"](name)
                bd, bp, bn = box_confidence(box_row)
                fd, fp, fn = filter_confidence(scan_row)
                total += 1
                if not bd or bd != fd:
                    continue
                cd, ncat, _ = category_agreement(bot_votes(((scan_row or {}).get("5m") or {}).get("votes")))
                if cd != bd:
                    continue
                spot = self.deps["spot"](name)
                if not isinstance(spot, (int, float)) or spot <= 0:
                    continue
                cands.append([name, bd, round(min(bp, fp), 1), round(bp, 1), round(fp, 1), ncat, spot])
            except Exception:
                continue
        cands.sort(key=lambda c: (-c[2], -c[5]))
        self.scout.append({"t": int(now), "n": len(cands), "total": total, "top": cands[:SCOUT_TOP]})
        del self.scout[:-SCOUT_KEEP]
        self._scout_resolve(now)
        self._scout_save(now)

    def _name_today_bad(self, name, side, now):
        """B475: (bad, resolved, right). Today's scout rows (lean checked 15 minutes later) for this name and direction; bad = at least 5 resolved and under 40% right.
        Rows of one name are minutes apart (not independent), so the bar is 5 and 40% - it only stops a name that keeps going the other way."""
        if os.environ.get("BOTKING_NAME_GATE", "1") == "0":
            return False, 0, 0
        try:
            t = datetime.fromtimestamp(now, IST)
            day0 = now - (t.hour * 3600 + t.minute * 60 + t.second)
            a = b = 0
            for r in self.scout:
                if r.get("t", 0) < day0:
                    continue
                for c in r.get("top") or []:
                    if c[0] != name or len(c) <= 7 or (c[1] > 0) != (side == "CE"):
                        continue
                    o = c[7].get("o15")
                    if o is None or abs(o) < 0.03:
                        continue
                    a += 1
                    b += 1 if (o > 0) == (c[1] > 0) else 0
            return (a >= 5 and b / float(a) < 0.40), a, b
        except Exception:
            return False, 0, 0

    def _scout_resolve(self, now):
        for row in self.scout[-60:]:
            age = now - row["t"]
            for c in row["top"]:
                if len(c) > 7 and "o15" in c[7]:
                    continue
                if age < 300 or age > 2700:
                    continue
                try:
                    px = self.deps["spot"](c[0])
                except Exception:
                    px = None
                if not isinstance(px, (int, float)) or px <= 0:
                    continue
                if len(c) <= 7:
                    c.append({})
                o = round(100.0 * (px - c[6]) / c[6], 3)
                if age >= 900:
                    c[7]["o15"] = o
                elif age >= 300 and "o5" not in c[7]:
                    c[7]["o5"] = o

    # ---- B320: decision tape (every decision, every minute, and what the market did next) ----
    def _tape_path(self):
        return (self.path + ".tape.json") if self.path else None

    def _tape_load(self):
        tp = self._tape_path()
        if not tp:
            return
        try:
            with open(tp, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                self.tape = data[-TAPE_KEEP:]
        except (OSError, ValueError):
            pass

    def _tape_save(self, now, force=False):
        tp = self._tape_path()
        if not tp or (not force and now - self._tape_saved < 60):
            return
        self._tape_saved = now
        try:
            tmp = tp + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.tape[-TAPE_KEEP:], fh, separators=(",", ":"))
            os.replace(tmp, tp)
            self._archive_day(tp, self.tape, now, force=(datetime.fromtimestamp(now, IST).hour * 60 + datetime.fromtimestamp(now, IST).minute) in (931, 935, 940))
        except OSError:
            pass

    @staticmethod
    def _code(why):
        why = str(why or "")
        for key, code in (("रुका:", "refused"), ("त्रुटि:", "error"), ("सौदा लिया", "taken"), ("झूल", "choppy"), ("दिशा अभी बनी", "unstable"), ("भरोसा कम", "low_conf"), ("वर्ग", "categories"),
                          ("उल्टी दिशा", "disagree"), ("आँकड़े पुराने", "stale"), ("आँकड़े अधूरे", "incomplete"), ("VIX", "vix"), ("प्लान", "plan"),
                          ("ठहराव", "cooldown"), ("सुरक्षित क्षेत्र", "regime"), ("पुष्टि", "confirming"), ("समय-सीमा", "time"), ("पहले से खुला", "open"), ("सौदे पूरे", "day_limit"),
                          ("एक साथ", "max_open"), ("ATR आगे", "ext"), ("कुछ दिन के लिए बाहर", "benched"), ("आज इस नाम की दिशा", "name_bad"),   # B551: every block has its own code
                          ("एक ही दिशा", "dir_limit"), ("इसी दिशा का सौदा", "dir_recent"), ("पैसा उलटी", "flow"), ("रुझान-दिन", "trend_day"),
                          ("मिनट से साफ़", "trend"), ("अपेक्षित कमाई", "ev"), ("प्रतीक्षा-ऑर्डर बंद", "no_wait"), ("ताज़ा डेटा मँगाया", "refresh"),
                          ("वोट-भार", "wv_low"), ("11 बजे", "noon11"), ("पीछा-रोक", "chase"), ("बीच-ज़ोन", "mid"), ("रुझान ख़िलाफ़", "trend5_15")):
            if key in why:
                return code
        return why[:14] or "-"

    def _post_fresh(self, st, now, taken):
        """B587 33f (owner 15 Dec): when a name got past the fresh-data gate, remember which gate decided next, so a later
        "refresh" wait in the tape shows the real reason it would meet (refresh and the next gate used to take turns)."""
        if st.pop("_pf", None) == int(now):
            c = "taken" if taken else self._code(st.get("why"))
            st["pfc"] = "prem" if str(c).startswith("प्रीमियम") else str(c)[:12]

    def _tape_row(self, name, st, now, spot, taken):
        code = "taken" if taken else self._code(st.get("why"))
        fresh = st.get("at") == int(now)
        last = next((r for r in reversed(self.tape) if r.get("n") == name and r.get("k") == "d"), None)
        if last and last["c"] == code and now - last["t"] < TAPE_EVERY_S and not taken:
            return
        _sx = {}
        try:
            _gb = self.deps.get("day_bars")
            if _gb and fresh:
                _cr, _vx = self.deps.get("chain_rows"), self.deps.get("vix")
                _vv = _vx() if _vx else None
                _sx = shadow_extra(_gb(name), _gb("NIFTY") if name not in NAMES else None, _cr(name) if _cr else None, (_vv or {}).get("ltp") if isinstance(_vv, dict) else None)
        except Exception:
            _sx = {}
        try:   # B511: the mean move of this name's sector peers since the open (refreshed once a minute)
            _gb2 = self.deps.get("day_bars")
            if _gb2 and fresh and name in SECTOR_OF:
                _c = getattr(self, "_sec_cache", None)
                if not _c or _c[0] != int(now // 60):
                    _c = (int(now // 60), sector_moves(_gb2))
                    self._sec_cache = _c
                _pm = [v for k, v in (_c[1].get(SECTOR_OF[name]) or {}).items() if k != name]
                if len(_pm) >= 3:
                    _sx = dict(_sx or {})
                    _sx["sm"] = round(sum(_pm) / len(_pm), 3)
        except Exception:
            pass
        self.tape.append({"k": "d", "t": int(now), "n": name, "s": spot, "c": code, "sx": _sx or None,
                          "bp": st.get("box") if fresh else None, "fp": st.get("filter") if fresh else None,
                          "bd": st.get("box_dir") if fresh else None, "fd": st.get("filter_dir") if fresh else None,
                          "cat": st.get("cats") if fresh else None, "bx": st.get("bx") if fresh else None,
                          **({"nx": st.get("pfc")} if code == "refresh" and st.get("pfc") else {}),
                          **({"wv": st.get("wv"), "of": st.get("of") or ""} if fresh and st.get("wv") is not None else {}),
                          **({"rd": ((getattr(self, "_reg_cache", None) or (0, {}))[1] or {}).get("dir")} if code == "regime" else {}),   # B721: the big-move block's direction, record only
                          **({"wo": 1} if fresh and st.get("wv") is not None and st.get("wv_at") != st.get("at") else {}),   # B720: "wv" of this row is from an earlier look
                          **({"tn": 1} if st.get("tgn") == int(now) else {}),
                          **({"ew": str(st.get("why") or "").split(":", 1)[-1].strip()[:24]} if code in ("error", "refused") else {})})   # B588 33d: the old NIFTY trend rule would have blocked this pass
        del self.tape[:-TAPE_KEEP]
        if not taken and fresh:
            self._blocked_prem(name, st, code, spot, now)

    def _blocked_prem(self, name, st, code, spot, now):
        """B680 (data-gaps item 4): a signal with a direction that a rule stopped - the ATM option of that side from the chain window already
        stored (no new data call), now and 15 / 30 minutes later, written to the deep record as "bp" (record only). Only the last 40 minutes stay in memory."""
        try:
            d = st.get("box_dir") or st.get("filter_dir")
            cr = self.deps.get("chain_rows")
            if not d or not cr or not isinstance(spot, (int, float)):
                return
            ch = cr(name)
            rows = (ch or {}).get("rows") if isinstance(ch, dict) else None
            if not rows:
                return
            k = float(min(rows, key=lambda r: abs(float(r.get("strike") or 0) - spot)).get("strike"))
            side = "CE" if d > 0 else "PE"
            q = deep_record.leg_quote(ch, k, side) or {}
            if not isinstance(q.get("ltp"), (int, float)):
                return
            bp = self.__dict__.setdefault("_bp", [])
            bp.append({"t0": int(now), "n": name, "c": str(code)[:16], "side": side, "k": k, "p0": q["ltp"], "b0": q.get("bid"), "a0": q.get("ask")})
            del bp[:-400]
        except Exception:
            pass

    def _bp_resolve(self, now):
        """B680: fills the 15 / 30 minute prices of the stopped signals, writes each finished one to the deep record once."""
        bp = getattr(self, "_bp", None)
        if not bp:
            return
        cr = self.deps.get("chain_rows")
        keep = []
        for r in bp:
            age = now - r["t0"]
            try:
                for key, lo in (("p15", 900), ("p30", 1800)):
                    if key not in r and age >= lo and cr:
                        q = deep_record.leg_quote(cr(r["n"]), r["k"], r["side"]) or {}
                        r[key] = q.get("ltp") if isinstance(q.get("ltp"), (int, float)) else None
            except Exception:
                pass
            if "p30" in r or age > 2400:
                try:
                    self.deep.write("bp", r, now)
                except Exception:
                    pass
            else:
                keep.append(r)
        self._bp = keep

    def _tape_resolve(self, prices, now):
        for r in self.tape:
            if r.get("k") != "d" or not r.get("s"):
                continue
            px = prices.get(r["n"])
            if px is None:
                continue
            age = now - r["t"]
            if "o5" not in r and 300 <= age <= 1200:
                r["o5"] = round(100.0 * (px - r["s"]) / r["s"], 3)
            if "o10" not in r and 600 <= age <= 1500:   # B518 (owner 11 Dec): what a skipped name did over the next 10 minutes
                r["o10"] = round(100.0 * (px - r["s"]) / r["s"], 3)
            if age <= 900:   # B518: best / worst point inside the 15 minutes after the decision (to see if a +-0.15% move was reachable)
                _pc = 100.0 * (px - r["s"]) / r["s"]
                if _pc > r.get("mx", -99.0):
                    r["mx"] = round(_pc, 3)
                if _pc < r.get("mn", 99.0):
                    r["mn"] = round(_pc, 3)
            if "o15" not in r and 900 <= age <= 2700:
                r["o15"] = round(100.0 * (px - r["s"]) / r["s"], 3)
            if "o30" not in r and 1800 <= age <= 3600:   # B551 (owner 12 Dec): what a skipped / taken name did over 30 minutes
                r["o30"] = round(100.0 * (px - r["s"]) / r["s"], 3)

    def _watch_moves(self, name, spot, now, st, mine_open):
        """A fast move (>= MOVE_PCT in 3 minutes) is recorded with what the bot knew and did at that moment."""
        hist = self._spots.setdefault(name, [])
        hist.append((now, spot))
        del hist[:-40]
        ref = next((v for t, v in hist if now - t <= 180), None)
        if ref is None or not ref:
            return
        mv = 100.0 * (spot - ref) / ref
        if abs(mv) >= MOVE_PCT and not any(r.get("k") == "m" and r["n"] == name and now - r["t"] < 300 for r in self.tape[-40:]):
            self.tape.append({"k": "m", "t": int(now), "n": name, "s": spot, "mv": round(mv, 3), "bd": st.get("box_dir"), "fd": st.get("filter_dir"),
                              "why": str(st.get("why") or "")[:60], "in_trade": any(t["name"] == name for t in mine_open)})


    # ---- B322: 11-name pool = 3 fixed indices + 8 auto-picked optionable stocks (sticky list, periodic review) ----
    def _open_mine(self):
        try:
            ids = set(self.deps["open_ids"]())
        except Exception:
            return []
        return [t for t in self.state["taken"] if t["id"] in ids]

    def _pool_cfg(self):
        pc = dict(POOL_DEFAULT)
        pc.update(self.cfg.get("pool") or {})
        return pc

    def _pool_rank(self, name, now):
        """(score, direction, spot) for one name or None. score = qualified confidence + consistency over the last ~30 min + day move."""
        box_row, scan_row = self.deps["signals"](name)
        bd, bp, _ = box_confidence(box_row)
        fd, fp, _ = filter_confidence(scan_row)
        spot = self.deps["spot"](name)
        if not isinstance(spot, (int, float)) or spot <= 0:
            return None
        self._pool_open.setdefault(name, spot)
        cd, _n, _ = category_agreement(bot_votes(((scan_row or {}).get("5m") or {}).get("votes")))
        qual = bool(bd) and bd == fd and cd == bd
        conf = min(bp, fp) if qual else 0.0
        h = self.pool_hist.setdefault(name, [])
        h.append((int(now), bd if qual else 0, conf))
        del h[:-6]
        same = sum(1 for _t, d, _c in h if d and d == (bd if qual else 0))
        consist = (same / float(len(h))) if qual else 0.0
        move = abs(100.0 * (spot - self._pool_open[name]) / self._pool_open[name])
        score = 0.5 * conf + 30.0 * consist + min(move, 2.0) * 10.0
        _ns = ((self.state.get("night") or {}).get("scores") or {}).get(name)   # B485: last night's ranking of this name nudges the live rank (+-POOL_PRIOR_W)
        if isinstance(_ns, (int, float)) and POOL_PRIOR_W:
            score += POOL_PRIOR_W * (float(_ns) - 50.0) / 50.0
        return round(score, 1), (bd if qual else 0), spot

    def _night_step(self, now, minute):
        """B485: the pool engine's night mode. After the close (and before the next open) the SAME engine ranks all 54 names on the settled data
        (typical range, 15-minute move, own-trade expectancy) and keeps the result in state["night"] (survives the day change). The next morning's
        _pool_rank adds it as a small prior; every new day the previous A list is checked against what the next day really did."""
        fn = self.deps.get("night_inputs")
        if not fn or not (minute >= NIGHT_FROM_MIN or minute < POOL_FIRST_MIN - 5):
            return
        nt = self.state.get("night") or {}
        if nt.get("scores") and now - float(nt.get("at") or 0) < NIGHT_REFRESH_S:
            return
        daily, mbars = fn()
        journal = self.state.get("journal") or []
        doc = night_scores(daily, mbars, journal, now)
        if not doc.get("rows"):
            return
        hist = [h for h in (nt.get("history") or []) if h.get("v") == 2]   # B667: the older days were judged with hindsight, they go
        if nt.get("day") and nt.get("day") != doc["day"]:
            fz = nt.get("frozen") or {}
            ev = night_eval({"day": nt.get("day"), "A": fz.get("A") or nt.get("A"), "at": fz.get("at") or nt.get("at")}, daily, journal)
            if ev and not any(h.get("day") == ev["day"] for h in hist):
                hist.append(ev)
        doc["history"] = hist[-20:]
        same = nt.get("day") == doc["day"] and nt.get("frozen")   # B667: only the first list of a night is judged, later refreshes don't replace it
        doc["frozen"] = nt["frozen"] if same else {"A": list(doc["A"]), "at": int(now)}
        try:   # B488: the per-name move history grows by the days it has not stored yet (never recomputed from scratch)
            self.state["mhist"] = move_hist_update(self.state.get("mhist"), mbars, daily)
        except Exception:
            pass
        doc["scores"] = {k: v["score"] for k, v in doc["rows"].items()}
        self.state["night"] = doc
        self._log("रात का शोध: A-सूची %s" % ", ".join(k + ("(बाहर)" if benched(k, now) else "") for k in doc["A"]))   # B549: benched names marked
        self._save()

    @staticmethod
    def pool_batches(universe, chosen, n=POOL_BATCHES):
        """B442: the shares outside the shortlist, alphabetical, cut into n nearly equal batches (43 -> 11/11/11/10)."""
        rest = sorted(x for x in universe if x not in NAMES and x not in set(chosen))
        if not rest:
            return []
        size = -(-len(rest) // n)
        return [rest[k:k + size] for k in range(0, len(rest), size)]

    def _pool_step(self, now, minute, mine_open):
        pc = self._pool_cfg()
        uni = self.deps.get("universe")
        if uni and ACTIVE_STOCKS:   # B649: the pool picks only from the active shares
            _uni0 = uni
            uni = lambda: [n for n in _uni0() if stock_ok(n)]
        _p0 = self.state.get("pool") or {}
        if _p0.get("extras") and any(not stock_ok(n) for n in _p0["extras"]):   # B649: a share that is off leaves the board at once
            _p0["extras"] = [n for n in _p0["extras"] if stock_ok(n)]
            self._save()
        if uni and _p0.get("extras"):   # B604: a share that left the roster leaves the board at once, also after hours (POWERGRID stayed on it at 22:05)
            try:
                _u = set(uni())
            except Exception:
                _u = set()
            if len(_u) >= 30 and any(n not in _u for n in _p0["extras"]):
                _p0["extras"] = [n for n in _p0["extras"] if n in _u]
                self._save()
        if not pc.get("enabled") or not uni or minute < POOL_FIRST_MIN or minute > 15 * 60 + 30 or now - self._pool_last < POOL_CYCLE_S:
            return
        _prev = self._pool_last
        self._pool_last = now
        pool = self.state.setdefault("pool", {})
        universe = [n for n in uni() if n not in NAMES]
        cur0 = [n for n in (pool.get("extras") or []) if not universe or n in universe]   # B604: a removed share never stays in the pool (an empty re-rank still keeps the list)
        batches = self.pool_batches(universe, cur0)
        first = not cur0
        if first:
            check = universe                       # the very first pick ranks every share once
        else:
            bi = int(pool.get("bi", -1) + 1) % max(1, len(batches))
            pool["bi"] = bi
            check = list(cur0) + (batches[bi] if batches else [])
        ranks = {}
        for name in check:
            try:
                r = self._pool_rank(name, now)
            except Exception:
                r = None
            if r:
                ranks[name] = r
        order = sorted(ranks, key=lambda n: -ranks[n][0])
        want = int(pc.get("extras", POOL_EXTRAS))
        keep_open = {t["name"] for t in mine_open}
        cur = list(cur0)                           # B326: sticky - a member missing from one ranking (no fresh data) is not dropped for it
        if POOL_NEED_VOTE and order:   # B549 (owner 12 Dec): a name whose boxes cannot make the bot's vote (e.g. TMCV: no F/O) never trades -> it gets no new pool slot
            _nb = {}
            for n in order:
                try:
                    _nb[n] = box_confidence(self.deps["signals"](n)[0])[2]
                except Exception:
                    _nb[n] = MIN_BOXES
            if sum(1 for v in _nb.values() if v >= MIN_BOXES) >= 10:   # only once the box table is filled (not during the morning warm-up)
                _nv = [n for n in order if _nb[n] < MIN_BOXES]
                order = [n for n in order if _nb[n] >= MIN_BOXES]
                pool["no_vote"] = _nv[:20]
        if BENCH_POOL:   # B549: benched names leave the pool (unless a trade is open) and are not picked; the free slot goes to the next best name
            order = [n for n in order if not benched(n, now)]
            _out = [c for c in cur if benched(c, now) and c not in keep_open]
            if _out:
                cur = [c for c in cur if c not in _out]
                self._log("पूल से बाहर (कुछ दिन के लिए बाहर वाले नाम): %s" % ", ".join(_out))
        if not cur:
            cur = order[:want]
            if cur:                                # B324: nothing to pick (no optionable stocks yet) -> try again, no empty "first pick" log
                pool["picked"] = int(now)
                pool["changed"] = int(now)
                self._log("पूल पहली बार चुना: %s" % ", ".join(cur))
        else:   # B442: every cycle, at most POOL_SWAP_MAX changes, a newcomer must beat the weakest member by POOL_MARGIN
            swaps = []
            for n in order:
                if len(swaps) >= POOL_SWAP_MAX:
                    break
                if len(cur) >= want:
                    weakest = min((c for c in cur if c not in keep_open), key=lambda c: ranks.get(c, (0,))[0], default=None)
                    if weakest is None or n in cur or ranks[n][0] < ranks.get(weakest, (0,))[0] + POOL_MARGIN:
                        continue
                    cur[cur.index(weakest)] = n
                    swaps.append("%s→%s" % (weakest, n))
                elif n not in cur:
                    cur.append(n)
                    swaps.append("+" + n)
            if swaps:
                pool["changed"] = int(now)
                self._log("पूल बदला (टोली %d/%d): %s" % (pool.get("bi", 0) + 1, max(1, len(batches)), ", ".join(swaps[:6])))
            pool["swaps"] = (pool.get("swaps") or [])[-30:] + ([[int(now), swaps]] if swaps else [])
        if cur and len(cur) < want:               # gaps are filled from the best-ranked names right away (no "first pick" again)
            for n in order:
                if len(cur) >= want:
                    break
                if n not in cur:
                    cur.append(n)
        pool["extras"] = cur[:want]
        _rk = dict(pool.get("ranks") or {})
        _rk.update({n: ranks[n][0] for n in order})
        pool["ranks"] = {n: _rk[n] for n in sorted(_rk, key=lambda x: -_rk[x])[:60]}
        nb = self.pool_batches(universe, pool["extras"])   # B442: batches of what is NOT chosen now (the watchlist shows these)
        pool["batches"] = nb
        pool["next"] = nb[(int(pool.get("bi", -1)) + 1) % len(nb)] if nb else []
        pool["cycle"] = {"at": int(now), "took_gap": int(now - _prev) if _prev else None, "checked": len(check), "ranked": len(ranks),
                         "bi": int(pool.get("bi", 0)), "n_batches": len(nb)}
        # selection-quality snapshots: every ranked name with a lean, flagged chosen / not chosen
        snaps = pool.setdefault("snaps", [])
        for n in order:
            sc, d, spot = ranks[n]
            if d:
                snaps.append([int(now), n, d, spot, 1 if n in pool["extras"] else 0])
        del snaps[:-POOL_SNAP_KEEP]
        self._pool_resolve(now, snaps)
        if now - pool.get("review_at", 0) >= POOL_REVIEW_S or (minute >= 15 * 60 + 25 and not pool.get("closing")):
            if minute >= 15 * 60 + 25:
                pool["closing"] = True
            pool["review_at"] = int(now)
            self._pool_review(pool, now)

    def _pool_resolve(self, now, snaps):
        for row in snaps[-200:]:
            if len(row) > 5 or now - row[0] < 900 or now - row[0] > 3600:
                continue
            try:
                px = self.deps["spot"](row[1])
            except Exception:
                px = None
            if isinstance(px, (int, float)) and px > 0:
                row.append(round(row[2] * 100.0 * (px - row[3]) / row[3], 3))   # +ve = the lean was right after 15 min

    def _pool_review(self, pool, now):
        done = [r for r in pool.get("snaps", []) if len(r) > 5]
        out = {}
        for tag, flag in (("sel", 1), ("non", 0)):
            rows = [r for r in done if r[4] == flag]
            hit = sum(1 for r in rows if r[5] > 0)
            out[tag] = {"n": len(rows), "hit": hit, "avg": round(sum(r[5] for r in rows) / len(rows), 3) if rows else 0.0}
        pool.setdefault("reviews", []).append(dict(out, t=int(now)))
        del pool["reviews"][:-12]
        s_, n_ = out["sel"], out["non"]
        if s_["n"] and n_["n"]:
            self._log("पूल-समीक्षा: चुने %d/%d सही (औसत %+.2f%%) • न चुने %d/%d सही (औसत %+.2f%%)" % (s_["hit"], s_["n"], s_["avg"], n_["hit"], n_["n"], n_["avg"]))

    def pool_lines(self):
        with self.lock:
            return pool_summary(self.cfg, self.state)

    def board(self):
        """B327: the live pool board for the phone (3 fixed indices + the chosen shares): price, lean, open-trade marker, next change time.
        Built on the server from the same box / scanner rows the bot decides on, so the phone does no analysis of its own."""
        now = self.clock()
        if not self.lock.acquire(timeout=READ_WAIT_S):   # B644: step() can hold the lock > 10 s with 39 names - the phone gets the last board
            return self._rc.get("board")
        try:
            pc = self._pool_cfg()
            pool = dict(self.state.get("pool") or {})
            five = self.five_names()
            extras = [n for n in five if n not in NAMES] + [n for n in (pool.get("extras") or [] if pc.get("enabled") else []) if n not in five]   # B712
            opened = {t["name"] for t in self._open_mine()}
            status = dict(self.state.get("status") or {})
        finally:
            self.lock.release()
        ranks = pool.get("ranks") or {}
        rows = []
        for n in list(five) + [x for x in list(NAMES) + extras if x not in five]:
            row = {"n": n, **({"five": 1} if n in five else {}), "idx": n in NAMES, "open": n in opened, "d": 0, "pct": None, "cats": None, "px": None, "why": ""}
            try:
                box_row, scan_row = self.deps["signals"](n)
                bd, bp, _bn = box_confidence(box_row)
                fd, fp, _fn = filter_confidence(scan_row)
                cd, ncat, _s = category_agreement(bot_votes(((scan_row or {}).get("5m") or {}).get("votes")))
                last = status.get(n) or {}
                if (not bd or not fd) and isinstance(last.get("at"), (int, float)) and now - last["at"] < 36 * 3600 \
                        and (last.get("box_dir") or last.get("filter_dir") or last.get("box") or last.get("filter")):
                    # B328/B329: the live table has no usable box / 5m votes right now (market closed): show the bot's own last reading side by side
                    # (same numbers it decided on, marked stale) instead of an empty 'उलझा' row; each side falls back on its own
                    if not bd:
                        bd, bp = last.get("box_dir") or 0, float(last.get("box") or 0)
                    if not fd:
                        fd, fp = last.get("filter_dir") or 0, float(last.get("filter") or 0)
                    if not ncat and isinstance(last.get("cats"), int):
                        ncat = last["cats"]
                    if bd and bd == fd and ncat >= 3:
                        cd = bd
                    row["stale"] = True
                row["cats"] = ncat
                _sh = [(bp if bd > 0 else 100.0 - bp if bd < 0 else 50.0) for bd, bp in ((bd, bp), (fd, fp)) if bd or bp]
                row["bull"] = int(round(sum(_sh) / len(_sh))) if _sh else None   # B333: bullish share (0-100) for the green/red strip under the row
                if bd and bd == fd:
                    row["d"], row["pct"] = bd, round(min(bp, fp))
                elif bd or fd:
                    row["d"], row["pct"] = 0, round(max(bp, fp))
                    arrow = lambda d: "▲" if d > 0 else "▼" if d < 0 else "="
                    _ftxt = ("बराबर (%d ऊपर, %d नीचे)" % (_fn // 2, _fn // 2) if not fd and _fn >= MIN_VOTES else   # B684: 2-2 is a tie, not "too few votes"
                             "%s%d%%%s" % (arrow(fd), round(fp), "" if fd else " (बराबर)" if fp else " (सिर्फ़ %d वोट, चाहिए %d)" % (_fn, MIN_VOTES)))   # B370: say WHY the filter side is empty
                    row["why"] = "बॉक्स %s%d%% • फ़िल्टर %s" % (arrow(bd), round(bp), _ftxt)
                if wv_engine.on(now) and isinstance(last.get("wv"), (int, float)) and isinstance(last.get("at"), (int, float)) and now - last["at"] < 600 and last.get("wv_at") == last["at"]:
                    # B720: only the vote of the bot's newest look - with the boxes and the filter on opposite sides it weighs nothing, and an earlier vote stood here as today's (30 Dec 13:21, BANKNIFTY)
                    # B617 (owner 18 Dec, fix 15): from 21 Dec the board shows the weighted score (share of the leading side) and the name's day trend
                    row["d"], row["pct"], row["tl"] = int(last.get("wvd") or 0), round(last["wv"]), last.get("tl") or "-"
                    if isinstance(last.get("wvn"), dict):
                        row["vn"] = dict(last["wvn"])
                    if not row["d"]:
                        row["why"] = "स्कोर %d%% (चाहिए %g)" % (round(last["wv"]), wv_engine.WV_SHARE)
            except Exception:
                pass
            try:
                spot = self.deps["spot"](n)
                if not (isinstance(spot, (int, float)) and not isinstance(spot, bool) and spot > 0):
                    spot = None
                    for tf in ("5m", "1m", "15m"):     # market closed / quote lane quiet: the last price in the server scanner table
                        v = (((self.deps["signals"](n) or (None, None))[1] or {}).get(tf) or {}).get("price")
                        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                            spot = v
                            row["stale"] = True
                            break
                    if spot is None and self.deps.get("last_px"):   # B328: still nothing (the index rows of the scanner table carry no price): last quote / last 1-minute close
                        v = self.deps["last_px"](n)
                        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                            spot = v
                            row["stale"] = True
                if spot:
                    row["px"] = round(float(spot), 2)
            except Exception:
                pass
            why = str((status.get(n) or {}).get("why") or "")
            if why and not row["why"]:
                row["why"] = why[:40]
            if n in ranks:
                row["rank"] = ranks[n]
            rows.append(row)
        nxt = None
        _cy = pool.get("cycle") or {}
        if _cy.get("at"):   # B442: the next comparison of the shortlist with one batch (every POOL_CYCLE_S)
            nxt = int(_cy["at"] + POOL_CYCLE_S)
            if nxt < now:
                nxt = int(now) + 30 if datetime.fromtimestamp(now, IST).hour * 60 + datetime.fromtimestamp(now, IST).minute < 15 * 60 + 30 else None
        ist = lambda ts: datetime.fromtimestamp(ts, IST).strftime("%H:%M") if ts else ""
        out_ = {"at": int(now), "enabled": bool(pc.get("enabled")), "trade_stocks": bool(pc.get("trade_stocks")), "rows": rows,
                "open_n": len(opened), "next_change": ist(nxt), "picked": ist(pool.get("picked")),
                "batches": [list(b) for b in (pool.get("batches") or [])], "bi": _cy.get("bi"),   # B442: the other shares in their batches (phone watchlist)
                "next_batch": list(pool.get("next") or []), "cycle_at": ist(_cy.get("at"))}
        self._rc["board"] = out_
        return out_

    def _active_rules(self):
        """Owner rules + (B322) inheritance: one saved rule drives every pool name; best-ranked first."""
        rules = list(self.cfg["rules"])
        five = self.five_names()
        if five and rules:   # B712: only the evening's five are traded; the old four go on as a record (rec), never as an order
            own = {r["name"]: r for r in rules}
            mk = lambda n: dict(own.get(n) or dict(rules[0], name=n), **({} if n in NAMES else {"lots": 1}))
            return [mk(n) for n in five] + [dict(mk(n), rec=True) for n in night_five.OLD4 if n not in five]
        pc = self._pool_cfg()
        if not pc.get("enabled") or not rules:
            return [r for r in rules if stock_ok(r["name"])]   # B649
        base = rules[0]
        have = {r["name"] for r in rules}
        out = list(rules) + [dict(base, name=n) for n in NAMES if n not in have]
        if pc.get("trade_stocks"):
            pool = self.state.get("pool") or {}
            ranks = pool.get("ranks") or {}
            for n in pool.get("extras") or []:
                out.append(dict(base, name=n, lots=1))
            out.sort(key=lambda r: -ranks.get(r["name"], 100.0 if r["name"] in NAMES else 0.0))
        return [r for r in out if stock_ok(r["name"])]   # B649

    # ---- B712: the evening's five names ----
    def night_step(self, now):
        """Today's names, read before the open and then kept for the whole day (state["n5"]), whatever happens to the file. Called every cycle, under the lock."""
        day, minute = datetime.fromtimestamp(now, IST).date().isoformat(), datetime.fromtimestamp(now, IST).hour * 60 + datetime.fromtimestamp(now, IST).minute
        cur = self.state.get("n5")
        if isinstance(cur, dict) and cur.get("d") == day and cur.get("fz"):
            return cur
        get = self.deps.get("night5")
        try:
            doc = get() if get else None
        except Exception:
            doc = None
        names, why = night_five.names_for(doc, day)
        cur = {"d": day, "names": names, "why": why, "made": (doc or {}).get("made") if names else None}
        if minute >= (9 * 60 if names else 9 * 60 + 15):
            cur["fz"] = 1
            if get:
                self._log("आज के नाम: %s" % (", ".join(names) if names else "पुराने 4 (%s)" % night_five.FALL_WHY[why]))
        self.state["n5"] = cur
        return cur

    def five_names(self):
        """The names the bot trades today when the rule is on and the list is there, else () = the old four."""
        cur = self.state.get("n5")
        if not self.cfg.get("night5", True) or not isinstance(cur, dict) or cur.get("d") != datetime.fromtimestamp(self.clock(), IST).date().isoformat():
            return ()
        return tuple(cur.get("names") or ())

    def live_names(self):
        """Whose live data is needed: today's five, the old four, and every name with an open trade. Read without the lock."""
        out = list(self.five_names()) + list(night_five.OLD4)
        try:
            op = set(self.deps["open_ids"]())
            out += [t["name"] for t in list(self.state.get("taken") or []) if t.get("id") in op]
        except Exception:
            pass
        return list(dict.fromkeys(out))

    def night_view(self):
        """For the phone, without the lock: which names the bot trades today and why, how each of them did, and the list for the next day."""
        now = self.clock()
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        five, cur = self.five_names(), self.state.get("n5") or {}
        why = None if five else "off" if not self.cfg.get("night5", True) else (cur.get("why") or "none") if cur.get("d") == day else "none"
        res = {}
        for j in list(self.state.get("journal") or [])[-250:]:
            if datetime.fromtimestamp(j.get("t") or 0, IST).date().isoformat() == day and not _is_tap(j):
                r = res.setdefault(j["name"], [0, 0, 0.0])   # trades, still open, net of the closed ones with their real lots
                r[0] += 1
                if j.get("exit") is None:
                    r[1] += 1
                elif isinstance(j["exit"].get("pnl"), (int, float)):
                    r[2] = round(r[2] + real_pnl(j["exit"]), 2)
        names = list(five or night_five.OLD4)
        out = {"on": bool(self.cfg.get("night5", True)), "five": bool(five), "d": day, "names": names, "why": night_five.FALL_WHY.get(why) if why else None,
               "res": {n: res[n] for n in res}, "other": [n for n in res if n not in names]}
        try:
            doc = self.deps["night5"]() or {}
            if str(doc.get("for") or "") > day:
                out["next"] = {"for": doc["for"], "names": list(doc.get("names") or []), "why": None if doc.get("names") else night_five.FALL_WHY["empty"],
                               "rows": {n: {k: (doc.get("rows") or {}).get(n, {}).get(k) for k in ("prem", "cost", "gap", "exp")} for n in doc.get("names") or []}}
        except Exception:
            pass
        return out

    def loss_run(self, now=None):
        """B738 (owner 1 Jan 12:02), for the eye only: the days in a row, up to now, on which this bot's closed trades came to a loss after costs: {"n", "net", "days": [[day, net], ..]}
        or None. A day without a closed trade is no day at all; today counts once its trades are all closed after 15:20. Changes no trade and no lot."""
        now = self.clock() if now is None else now
        c = getattr(self, "_lr_cache", None)
        if c and c[0] == int(now // 60):
            return c[1]
        ist = datetime.fromtimestamp(now, IST)
        today, by, busy = ist.date().isoformat(), {}, False
        for j in list(self.state.get("journal") or []):
            if _is_tap(j):
                continue
            x = j.get("exit")
            if x is None:
                busy = busy or datetime.fromtimestamp(j.get("t") or 0, IST).date().isoformat() == today
                continue
            v = real_pnl(x)
            if isinstance(v, (int, float)) and x.get("t"):
                d = datetime.fromtimestamp(x["t"], IST).date().isoformat()
                by[d] = by.get(d, 0.0) + v
        if busy or ist.hour * 60 + ist.minute < 15 * 60 + 20:
            by.pop(today, None)
        run = []
        for d in sorted(by, reverse=True):
            if by[d] >= 0:
                break
            run.append([d, int(round(by[d]))])
        out = {"n": len(run), "net": int(round(sum(by[d] for d, _v in run))), "days": run[:5][::-1]} if run else None
        self._lr_cache = (int(now // 60), out)
        return out

    def _old4_open(self, mine_open):
        """What the old four-name bot would hold now: its record trades that still run and the real trades in its names."""
        ids = {m.get("id"): m for m in mine_open}
        out = [{"id": w["id"], "name": w["name"], "side": w["side"]} for w in self.state.get("twins") or [] if w.get("kind") == "O4" and w.get("exit") is None]
        return out + [{"id": t["id"], "name": t["name"], "side": t.get("side")} for t in self.state["taken"] if t.get("id") in ids and t["name"] in night_five.OLD4]

    def _old4_record(self, name, expiry, strike, side, plan, now):
        """The trade the old four-name bot would have taken in a name that is not among today's five: 1 lot, market price, the real stop / target, Rs 50. Never an order."""
        last = next((w for w in reversed(self.state.get("twins") or []) if w.get("kind") == "O4" and w.get("name") == name and w.get("exit") is not None), None)
        if last and now - last["exit"]["t"] < 60:
            return
        c = self.deps["contract"](name, expiry, strike, side)
        wid = "o4-%s-%s-%d" % (name, side, int(now))
        self.deps["watch_raw"]("twin:%s" % wid, c["seg"], c["sid"], 8 * 3600)
        self._twin_add({"id": wid, "kind": "O4", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now), "qty": int(plan.get("lot_size") or c.get("lot") or 1),
                        "seg": str(c["seg"]), "sid": str(c["sid"]), "sigp": plan.get("premium"), **({"held": 1} if self.held(now) else {})})
        self.state["seen"].pop(name, None)

    def _max_open(self):
        if self._pool_cfg().get("enabled"):   # pool mode: the app value counts from 3 up; the old 1-2 (legacy default) means POOL_MAX_OPEN
            return self.cfg["max_open"] if self.cfg["max_open"] > 2 else POOL_MAX_OPEN
        return self.cfg["max_open"]

    # ---- persistence ----
    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self.cfg.update({k: data["cfg"][k] for k in self.cfg if k in (data.get("cfg") or {})})
                if isinstance(data.get("state"), dict):
                    self.state.update(data["state"])
            if not self.state.get("md200"):   # B380: one-time - the day limit becomes 200 now (paper only); a later hand-set value is kept
                self.cfg["max_day"] = max(int(self.cfg.get("max_day") or 0), 200)
                self.state["md200"] = True
                self._save()
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def _save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"cfg": self.cfg, "state": self.state}, fh)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _log(self, text):
        stamp = datetime.fromtimestamp(self.clock(), IST).strftime("%H:%M:%S")
        self.state["log"] = (self.state["log"] + ["%s %s" % (stamp, text)])[-LOG_KEEP:]

    # ---- owner config ----
    def get_config(self):
        if not self.lock.acquire(timeout=READ_WAIT_S):   # B644: cfg is only replaced whole (set_config), so an unlocked copy is safe
            return json.loads(json.dumps(self.cfg))
        try:
            return json.loads(json.dumps(self.cfg))
        finally:
            self.lock.release()

    def set_config(self, enabled, max_day, max_open, rules, carry=None, lots136=None, count136=None, night5=None, stop3=None):
        if not isinstance(enabled, bool):
            raise ValueError("चालू/बंद सही नहीं")
        if isinstance(max_day, bool) or not isinstance(max_day, int) or not 1 <= max_day <= 200:   # B380 (owner 03 Dec 14:50): paper only - up to 200 a day so the whole day can be analysed
            raise ValueError("दिन के अधिकतम सौदे 1 से 200")
        if isinstance(max_open, bool) or not isinstance(max_open, int) or not 1 <= max_open <= 10:
            raise ValueError("एक साथ खुले 1 से 10")
        cleaned = [clean_rule(r) for r in (rules or [])]
        if len({r["name"] for r in cleaned}) != len(cleaned):
            raise ValueError("हर नाम का एक ही नियम")
        with self.lock:
            _was136, _wasall, _was5, _was3 = self.cfg.get("lots136", True), self.cfg.get("count136", True), self.cfg.get("night5", True), self.cfg.get("stop3", True)
            self.cfg = {"enabled": enabled, "max_day": max_day, "max_open": max_open, "rules": cleaned,
                        "morning": dict(self.cfg.get("morning") or MORNING_DEFAULT), "pool": dict(self.cfg.get("pool") or POOL_DEFAULT),
                        "carry": (carry if isinstance(carry, bool) else self.cfg.get("carry", True)),
                        "lots136": (lots136 if isinstance(lots136, bool) else self.cfg.get("lots136", True)),
                        "count136": count136 if isinstance(count136, bool) else _wasall, "night5": night5 if isinstance(night5, bool) else _was5,
                        "stop3": (stop3 if isinstance(stop3, bool) else self.cfg.get("stop3", True))}
            if (self.held() or {}).get("why") == "3L" and not (self.cfg["lots136"] and self.cfg["stop3"]):
                self._free(int(self.clock()))   # B711: the rule that stopped the day was switched off
            if self.cfg["stop3"] and not _was3:
                self.state["hold_free"] = int(self.clock())   # B711: switched on again = only losses from here on can stop the day
            if self.cfg["lots136"] and (not _was136 or self.cfg["count136"] != _wasall):
                self.state["l136_from"] = int(self.clock())   # B709: switched on again (B712: or counted by the other rule) = a fresh count
            if self.cfg["count136"] != _wasall:
                self._log("1-3-6 की गिनती: %s, नए सिरे से" % ("हर कटी हार" if self.cfg["count136"] else "एक समय एक ही बड़ा सौदा"))
            if self.cfg["night5"] != _was5:
                self._log("रात के 5 नाम: %s" % ("चालू" if self.cfg["night5"] else "बंद, पुराने 4 नाम"))
            if self.cfg["lots136"] != _was136:
                self._log("1-3-6 लॉट: %s" % ("चालू, गिनती नई" if self.cfg["lots136"] else "बंद, नए सौदे 1 लॉट"))
            self._log("नियम सहेजे: %s, %d नियम" % ("चालू" if enabled else "बंद", len(cleaned)))
            self._save()
            return json.loads(json.dumps(self.cfg))

    def status(self):
        if not self.lock.acquire(timeout=READ_WAIT_S):   # B644: the last status while step() runs
            if self._rc.get("status") is not None:
                return self._rc["status"]
            self.lock.acquire()
        try:
            out_ = {"enabled": self.cfg["enabled"], "day": self.state["day"], "trades_today": len(self.state["taken"]),
                    "max_day": self.cfg["max_day"], "max_open": self.cfg["max_open"], "names": json.loads(json.dumps(self.state["status"], default=str)),
                    "log": list(self.state["log"]), "paper_only": True, "l136": self._step_view(self.clock()), "hold": self.hold_view()}
            self._rc["status"] = out_
            return out_
        finally:
            self.lock.release()

    def taken_ids(self, strict=False):
        """B644: ids of the bot's trades for the phone's book/cards (marks bot vs hand); the last list while step() holds the lock.
        strict=True (protect / guard actions): None when the lock is busy, so nothing is done on an old list."""
        if not self.lock.acquire(timeout=READ_WAIT_S):
            return None if strict else list(self._rc.get("ids") or [])
        try:
            out_ = [t.get("id") for t in self.state.get("taken", [])]
            self._rc["ids"] = out_
            return out_
        finally:
            self.lock.release()

    def step_ids(self):
        """B710: {trade id: 2 or 3} of the raised 1-3-6 trades (2 = after one loss, 3 = after two) for the card's badge; the last answer while step() holds the lock."""
        if not self.lock.acquire(timeout=READ_WAIT_S):
            return dict(self._rc.get("steps") or {})
        try:
            out_ = {j["id"]: j["st"]["k"] for j in self.state.get("journal", [])[-200:] if (j.get("st") or {}).get("k", 1) > 1}
            self._rc["steps"] = out_
            return out_
        finally:
            self.lock.release()

    def switches(self):
        """B724: rule 1's own switches for the report."""
        return {k: bool(self.cfg.get(k, True)) for k in ("lots136", "count136", "night5", "stop3")}

    def tap_ids(self):
        """B724: the trades the owner's own tap on the board opened (rule 1's "हाथ" part); a plain read, no lock, never raises."""
        try:
            return [j["id"] for j in list(self.state.get("journal") or [])[-200:] if _is_tap(j)]
        except Exception:
            return []

    # ---- B320: trade journal (for the after-market review: path, peak, trough, every decision and why it did / did not act) ----
    def _jfind(self, pid):
        for j in reversed(self.state.setdefault("journal", [])):
            if j["id"] == pid:
                return j
        return None

    def _jev(self, pid, text, now=None):
        j = self._jfind(pid)
        if j is not None:
            j["events"].append([int(now or self.clock()), text])
            del j["events"][:-25]

    def _dview(self, name):
        """B608 (owner 17 Dec, shadow only): the D (delta) box of the name's future, or None. Never votes."""
        fn = self.deps.get("delta")
        if not fn:
            return None
        try:
            v = fn(name)
        except Exception:
            return None
        return v if isinstance(v, dict) and v.get("lean") in (1, -1, 0) else None

    # ---- B617 (owner 18 Dec "15 सुधार"): accuracy-weighted vote ----
    def _wv_weights(self, now):
        """Each input's CE/PE weight from the last WV_DAYS dated tape archives (computed once per IST day)."""
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        c = getattr(self, "_wv_cache", None)
        if c and c[0] == day:
            return c[1]
        w = wv_engine.apply_holds(wv_engine.flat_if_empty(wv_engine.weights_from(wv_engine.tally(wv_engine.archive_rows(self._tape_path(), day))))[0], day)   # B639: D held until 24 Dec
        self._wv_cache = (day, w)
        self.state["wvz"] = {"d": day, "CE": sum(1 for e in w.values() if (e or {}).get("CE")), "PE": sum(1 for e in w.values() if (e or {}).get("PE"))}   # B729: how many votes count on each side today, for Home
        return w

    def side_shut(self, now):
        """B729 (owner 31 Dec 09:19), for the eye only: "CE" / "PE" when every vote of that side weighs nothing today, so that decide() can never come out on it and this bot takes no
        such trade all day; else None. Known from the bot's first look of the day; with the old way of voting (weights off) there is nothing to say."""
        z = self.state.get("wvz")
        if not isinstance(z, dict) or z.get("d") != datetime.fromtimestamp(now, IST).date().isoformat() or not wv_engine.on(now) or not self.cfg.get("enabled"):
            return None
        return "CE" if not z.get("CE") and z.get("PE") else "PE" if not z.get("PE") and z.get("CE") else None

    def votes_now(self, name, box_row, scan_row, now):
        """B729: the nine votes of a name from its rows, exactly as the bot reads them, for the paper line that counts them with equal weight. Changes nothing."""
        return wv_engine.row_votes(self._bx_with_d(box_leans(box_row), name), filter_confidence(scan_row)[0], self._wv_sx(name, now))

    def _wv_sx(self, name, now):
        """sm (sector peers' mean move) and dm (own move since the open) for the live vote."""
        out = {}
        _gb = self.deps.get("day_bars")
        if not _gb:
            return out
        try:
            b = [x for x in list(_gb(name) or [])[-900:] if x and x[4]]
            if b:
                today = datetime.fromtimestamp(b[-1][0], IST).date()
                d = [x for x in b if datetime.fromtimestamp(x[0], IST).date() == today]
                if d and d[0][1]:
                    out["dm"] = round(100.0 * (d[-1][4] / d[0][1] - 1.0), 3)
            if name in SECTOR_OF:
                _c = getattr(self, "_sec_cache", None)
                if not _c or _c[0] != int(now // 60):
                    _c = (int(now // 60), sector_moves(_gb))
                    self._sec_cache = _c
                _pm = [v for k, v in (_c[1].get(SECTOR_OF[name]) or {}).items() if k != name]
                if len(_pm) >= 3:
                    out["sm"] = round(sum(_pm) / len(_pm), 3)
        except Exception:
            pass
        return out

    def _wv_gate(self, name, st, now, minute, rule, box_row, scan_row, bd, bp, fd, fp, in_morning):
        """The new decision. Returns the trade direction (+1/-1) or None (st["why"] set). Also records which old filters
        (incomplete / categories / low confidence) would have blocked it (FS line) and keeps the old 3-of-4 twin."""
        cd, ncat, _sg = category_agreement(bot_votes(((scan_row or {}).get("5m") or {}).get("votes")))
        st["cats"] = ncat
        need_box, need_flt = rule["min_box"], rule["min_filter"]
        if in_morning:
            morn = self.cfg.get("morning") or {}
            need_box, need_flt = max(need_box, float(morn.get("min_box", 80))), max(need_flt, float(morn.get("min_filter", 80)))
        elif name not in NAMES:
            need_box, need_flt = STOCK_MIN_BOX, STOCK_MIN_FILTER
        old = []
        if not bd or not fd:
            old.append("inc")
        elif cd != bd:
            old.append("cat")
        if bd and fd and (bp < need_box or fp < need_flt):
            old.append("low")
        st["of"] = ",".join(old)
        try:   # the old method stays as the twin: its instant shadows record whenever its own gates pass
            if not old and bd == fd and _alt_on_now(now) and not self._rechk:
                self._shadow_instant(name, bd, now)
                self._shadow_trend(name, bd, now)
                self._shadow_pullback(name, bd, now)
        except Exception:
            pass
        if bd and fd and bd != fd:
            st["why"] = "बॉक्स और फ़िल्टर उल्टी दिशा में"
            return None
        sx = self._wv_sx(name, now)
        st["dm"] = sx.get("dm")
        votes = wv_engine.row_votes(st.get("bx"), fd, sx)
        _w = self._wv_weights(now)
        d, share, nin, up, dn = wv_engine.decide(votes, _w)
        st["wv"], st["wvd"], st["tl"] = share, d, wv_engine.trend_label(sx)
        st["wvn"], st["wv_at"] = wv_engine.tell(votes, _w, d), int(now)   # B720: how many votes the percent stands on, and when it was reckoned (display and record only)
        try:   # B706 (owner 28 Dec "ओके"): paper only - what equal weights would have done while one side has almost no weighted input
            if wv_engine.lopsided(_w) and _alt_on_now(now) and not self._rechk:
                self._shadow_balanced(name, now, minute, scan_row, d, wv_engine.decide(votes, wv_engine.balanced())[0])
        except Exception:
            pass
        if not d:
            st["why"] = "वोट-भार कम: %.0f%% (चाहिए %g), %d इनपुट (चाहिए %d)" % (share, wv_engine.WV_SHARE, nin, wv_engine.WV_MIN_INPUTS)
            return None
        side = "CE" if d > 0 else "PE"
        _gb = self.deps.get("day_bars")
        mc = move_ctx(_gb(name), side) if _gb else {}
        g = wv_engine.gates(minute, mc.get("pos"), side, scan_row)
        if g:
            st["why"] = g
            return None
        return d

    def _bx_with_d(self, bx, name):
        """B608: the box leans plus D (measured only - box_confidence never reads this dict)."""
        v = self._dview(name)
        if v is not None:
            bx = dict(bx or {})
            bx["D"] = v["lean"]
        return bx

    def _du_tick(self, j, prem, now):
        """B608 U-turn watch (shadow only): while a trade is open, the first time its future makes a new high (CE) / new low (PE)
        since entry while the last 5 minutes' delta leans the other way, note the time and the premium then (what an exit there gave)."""
        v = self._dview(j.get("name"))
        px = (v or {}).get("px")
        if not isinstance(px, (int, float)) or px <= 0:
            return
        du = j.get("du")
        if not isinstance(du, dict):
            j["du"] = {"hi": px, "lo": px}
            return
        up = j.get("side") == "CE"
        newx = px > du["hi"] if up else px < du["lo"]
        du["hi"], du["lo"] = max(du["hi"], px), min(du["lo"], px)
        if newx and "w" not in du and v.get("lean") == (-1 if up else 1) and isinstance(prem, (int, float)):
            du["w"] = [int(now), prem]

    def _jopen(self, pos, name, side, strike, lots, premium, stop, target, partial, label, why, now, st=None):
        self.state.setdefault("journal", []).append({
            "id": pos["id"], "name": name, "side": side, "strike": strike, "lots": lots, "t": int(now), "entry": premium,
            "stop": stop, "target": target, "partial": partial, "label": label, "why": why,
            "path": [[int(now), premium]], "peak": premium, "peak_t": int(now), "trough": premium, "trough_t": int(now),
            "events": [], "exit": None, "lines": [], **({"st": st} if st else {})})
        try:   # B592 (owner 16 Dec): what the bot saw at entry - age (s) of each box's data, each box's lean, and the paper fill vs the plan premium
            j = self.state["journal"][-1]
            if isinstance(pos.get("entry"), (int, float)):
                j["fill"] = pos["entry"]
            if isinstance(pos.get("qty"), (int, float)) and pos["qty"] > 0:
                j["qty"] = pos["qty"]   # B608: to put the U-turn shadow exit in rupees
                if st and lots > 1:   # B709: "qty" and exit["pnl"] stay on 1 lot (every record line, statistic and name ranking reads them); the real size and money are beside them
                    j["qty"], j["qty_all"] = pos["qty"] // lots, pos["qty"]
            br = (self.deps["signals"](name) or (None, None))[0] if self.deps.get("signals") else None
            if isinstance(br, dict):
                j["bx"] = self._bx_with_d(box_leans(br), name)
                j["da"] = {k: int(now - br[k]["t"]) for k in ("T", "C", "M", "F", "O")
                           if isinstance(br.get(k), dict) and type(br[k].get("t")) in (int, float) and br[k]["t"] > 0}
                if type(br.get("t")) in (int, float) and br["t"] > 0:   # R = the whole box row (T/C/M come with it)
                    j["da"]["R"] = int(now - br["t"])
        except Exception:
            pass
        keep_rows(self.path, "journal", self.state["journal"][:-600], now)   # B676: the cut trades go to keep/journal-YYYYMM.jsonl first
        del self.state["journal"][:-600]   # B379: was 40 - every bot trade of many days keeps its path/events

    def _jtick(self, open_ids, now):
        """Every cycle: sample the price of each open journal trade (peak / trough / path) and note booked-half / stop moves;
        a trade that is no longer open is closed in the journal with the reason and a plain explanation."""
        get_pos = self.deps.get("position")
        try:
            self._twin_tick(now)
        except Exception:
            pass
        for j in self.state.setdefault("journal", []):
            if j.get("exit") is not None:
                if j.get("post2") and self.deps.get("post_px"):
                    self._post2_update(j, now)
                if j.get("post") and len(j["post"].get("r", {})) < 3:
                    self._post_exit_update(j, now)   # B477: what the underlying did AFTER a losing exit (did it turn back our way?)
                continue
            if j["id"] in open_ids:
                if not get_pos:
                    continue
                try:
                    p, px = get_pos(j["id"])
                except Exception:
                    continue
                if not p or not isinstance(px, (int, float)):
                    continue
                if not j["path"] or now - j["path"][-1][0] >= 55:
                    j["path"].append([int(now), px])
                    if len(j["path"]) > 160:
                        j["path"] = j["path"][::2]
                    try:   # B551: once a minute while open - premium, and the contract's OI / IV / bid / ask from the stored chain (records only)
                        _mrow = {"name": j.get("name"), "px": px, "q": self._deep_quote(j)}
                        _ps = self.deps.get("px_src")
                        _src = _ps(j["id"]) if _ps else None   # B553: where this price came from (live tick / REST quote) and how old it was
                        if _src:
                            _mrow["src"], _mrow["sa"] = _src[0], _src[1]
                        self.deep.minute(j["id"], _mrow, now)
                    except Exception:
                        pass
                j["lp"] = px   # B667
                if px > j["peak"]:
                    j["peak"], j["peak_t"] = px, int(now)
                if px < j["trough"]:
                    j["trough"], j["trough_t"] = px, int(now)
                try:
                    self._du_tick(j, px, now)
                except Exception:
                    pass
                if p.get("booked") and not j.get("booked_seen"):
                    j["booked_seen"] = True
                    self._jev(j["id"], "आधा मुनाफ़ा बुक हुआ @ %.2f (%+.1f%%)" % (px, 100.0 * (px - j["entry"]) / j["entry"]), now)
                stp = p.get("stop")
                if stp is not None and stp != j.get("last_stop"):
                    if j.get("last_stop") is not None:
                        self._jev(j["id"], "स्टॉप बदला %.2f → %.2f" % (j["last_stop"], stp), now)
                    j["last_stop"] = stp
                j["lines"] = self._jlines(j, None)
            else:
                info = None
                if self.deps.get("closed_info"):
                    try:
                        info = self.deps["closed_info"](j["id"])
                    except Exception:
                        info = None
                info = info or {}
                j["exit"] = {"t": int(info.get("closed_at") or now), "px": info.get("exit"), "reason": info.get("reason") or "?", "pnl": info.get("pnl")}
                if j.get("qty_all") and isinstance(info.get("pnl"), (int, float)):   # B709
                    j["exit"]["all"], j["exit"]["pnl"] = info["pnl"], pnl_one_lot(info["pnl"], j["lots"])
                try:   # B551: deep record of the exit (records only)
                    self.deep.write("exit", {"id": j["id"], "name": j.get("name"), "side": j.get("side"), "strike": j.get("strike"), "entry": j.get("entry"),
                                             "exit": j["exit"], "peak": j.get("peak"), "peak_t": j.get("peak_t"), "trough": j.get("trough"),
                                             "trough_t": j.get("trough_t"), "q": self._deep_quote(j)}, now)
                except Exception:
                    pass
                try:   # B477: a losing exit starts a watch on the underlying (15 / 30 / 60 minutes) to measure "stopped out, then it came back"
                    if isinstance(j["exit"]["pnl"], (int, float)) and j["exit"]["pnl"] < 0 and self.deps.get("spot"):
                        _s0 = self.deps["spot"](j["name"])
                        if isinstance(_s0, (int, float)) and _s0 > 0:
                            j["post"] = {"s0": float(_s0), "t": j["exit"]["t"], "r": {}}
                except Exception:
                    pass
                try:   # B518 (owner 11 Dec): EVERY exit (stop, target, cut) - follow the same option's premium for 60 minutes: how high / low after the exit, when
                    _px0 = j["exit"].get("px")
                    if isinstance(_px0, (int, float)) and _px0 > 0 and self.deps.get("post_watch"):
                        self.deps["post_watch"](j["id"])
                        j["post2"] = {"p0": float(_px0), "t": j["exit"]["t"], "hi": float(_px0), "hi_t": j["exit"]["t"], "lo": float(_px0), "lo_t": j["exit"]["t"], "end": None}
                except Exception:
                    pass
                j["lines"] = self._jlines(j, j["exit"])
        self._duel_tick(now)

    # ---- B667: the old bot beside "what if every trade had been the other way round" (stop 5%, target 5%); numbers only ----
    def _duel_day(self, now):
        """Today's page of the comparison: {"o": {trade id: net after costs or None while open}, "r": the same for the other side, "b": trades only the
        two-in-one-direction rule stopped, "w": the bot's own trades with a 15% stop, "x": the same trades sold 5 minutes after the entry, "p" / "q": with stop 10% and target 5% / 7%}; past days are added up in "tot"."""
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        du = self.state.get("duel")
        if not isinstance(du, dict) or not isinstance(du.get("tot"), dict):
            du = self.state["duel"] = {"since": day, "d": day, "o": {}, "r": {}, "tot": {}}
        if "a" not in du["tot"]:   # B709: until today the bot's real net and its 1-lot net were the same thing
            du["a"], du["tot"]["a"] = dict(du.get("o") or {}), list(du["tot"].get("o") or [0, 0, 0.0])
        for k in DUEL_KEYS:
            du.setdefault(k, {})
            du["tot"].setdefault(k, [0, 0, 0.0])
        if du["d"] != day:
            for k in DAY_KEYS:   # B683: the worst day of each record line
                v = [x for x in du[k].values() if isinstance(x, (int, float))]
                if v:
                    w = du.setdefault("worst", {})
                    w[k] = round(min(w.get(k, 0.0), sum(v)), 2) if k in w else round(sum(v), 2)
            for k in DUEL_KEYS:
                v = [x for x in du[k].values() if isinstance(x, (int, float))]
                t = du["tot"][k]
                du["tot"][k] = [t[0] + len(v), t[1] + sum(1 for x in v if x > 0), round(t[2] + sum(v), 2)]
                du[k] = {}
            du["d"] = day
        return du

    def _day_stop(self, du, run):
        """B683: today's four record lines from today's own trades (du["o"]) - record only, the bot itself trades on all day. They count from DAY_LINES_FROM."""
        if du.get("d", "") < DAY_LINES_FROM:
            return
        js = {j.get("id"): j for j in self.state.get("journal") or [] if j.get("id") in du["o"]}
        tr = []
        for i, v in du["o"].items():
            j = js.get(i)
            if j is not None:
                tr.append((float(j.get("t") or 0), (j.get("exit") or {}).get("t") if isinstance(v, (int, float)) else None, v, i))
        tr.sort(key=lambda x: x[0])

        def running(i):
            j = js[i]
            if j.get("exit") is None and isinstance(j.get("lp"), (int, float)):
                return (j["lp"] - (j.get("fill") or j["entry"])) * (j.get("qty") or 0) - 50.0
            return 0.0
        keep, stop = day_stop_pick(tr)
        keep2, stop2 = day_stop_pick(tr, DAY_STOP_RS, DAY_LOSS_RS)
        lots = day_lots_pick(tr)
        du["s"], du["s2"], du["f2"] = {x[3]: x[2] for x in keep}, {x[3]: x[2] for x in keep2}, {x[3]: x[2] for x in tr[:DAY_FIRST_N]}
        lots6 = day_lots_pick(tr, DAY_LOTS6)
        for k, ll in (("m4", lots), ("m6", lots6)):
            du[k] = {x[3]: (x[2] * n - DAY_LOT_COST * (n - 1) if isinstance(x[2], (int, float)) else None) for x, n in ll}
            run[k] += sum(running(x[3]) * n for x, n in ll if x[2] is None)
        n4 = day_lots_count(tr, DAY_LOTS)   # B712: 1-2-4 the way the owner means it: every closed loss counts, a win clears, the day goes on; cost Rs 50 a trade like the bot's own
        du["n4"] = {x[3]: ((x[2] + TRADE_COST) * n - TRADE_COST if isinstance(x[2], (int, float)) else None) for x, n in n4}
        run["n4"] += sum(running(x[3]) * n for x, n in n4 if x[2] is None)
        du["s_at"], du["s2_at"] = (int(stop) if stop else None), (int(stop2) if stop2 else None)
        for k, rows in (("s", keep), ("s2", keep2), ("f2", tr[:DAY_FIRST_N])):
            run[k] += sum(running(x[3]) for x in rows if x[2] is None)
        du.setdefault("from", {}).update({k: DAY_LINES_FROM for k in DAY_KEYS if k != "n4"})
        du["from"].setdefault("n4", du["d"])

    def _duel_tick(self, now):
        """Fills in the results and publishes the two lines for the phone (read without the bot's lock)."""
        try:
            du = self._duel_day(now)
            run = dict.fromkeys(DUEL_KEYS, 0.0)
            if any(v is None for v in du["o"].values()):
                for j in self.state.get("journal") or []:
                    if du["o"].get(j["id"], 0) is None:
                        pnl = (j.get("exit") or {}).get("pnl")
                        if isinstance(pnl, (int, float)):
                            du["o"][j["id"]] = pnl
                        elif j.get("exit") is not None:   # an order that never filled is no trade
                            du["o"].pop(j["id"])
                        elif isinstance(j.get("lp"), (int, float)):
                            run["o"] += (j["lp"] - (j.get("fill") or j["entry"])) * (j.get("qty") or 0) - 50.0
            if any(v is None for v in du["a"].values()):   # B709: the same trades with the lots the bot really took
                for j in self.state.get("journal") or []:
                    if du["a"].get(j["id"], 0) is None:
                        ex = j.get("exit") or {}
                        if isinstance(ex.get("pnl"), (int, float)):
                            du["a"][j["id"]] = real_pnl(ex)
                        elif j.get("exit") is not None:
                            du["a"].pop(j["id"])
                        elif isinstance(j.get("lp"), (int, float)):
                            run["a"] += (j["lp"] - (j.get("fill") or j["entry"])) * (j.get("qty_all") or j.get("qty") or 0) - TRADE_COST
            self._day_stop(du, run)   # B680
            five = self.five_names()
            if five or (du.get("from") or {}).get("z"):   # B712: "पुराने 4 नाम" = the record trades of the old names + the bot's own trades in them
                du.setdefault("from", {}).setdefault("z", du["d"])
                for j in self.state.get("journal") or []:
                    if j["id"] in du["o"] and j.get("name") in night_five.OLD4:
                        du["z"][j["id"]] = du["o"][j["id"]]
                        if du["o"][j["id"]] is None and isinstance(j.get("lp"), (int, float)):
                            run["z"] += (j["lp"] - (j.get("fill") or j["entry"])) * (j.get("qty") or 0) - 50.0
                for i in [i for i in du["z"] if not str(i).startswith("o4-") and i not in du["o"]]:   # an order that never filled
                    du["z"].pop(i)
            self._era_tick(du, five, now)
            for w in self.state.get("twins") or []:
                if w.get("kind") in PLAIN_KINDS and w.get("entry") and w.get("exit") is not None and not w.get("kept"):
                    w["kept"] = 1
                    self._keep_record(w)
                if w.get("kind") == "I5" and w.get("entry") and w.get("rid") in du["o"] and not isinstance(du["r"].get(w["rid"]), (int, float)):
                    pnl = (w.get("exit") or {}).get("pnl")
                    du["r"][w["rid"]] = pnl if isinstance(pnl, (int, float)) else None
                    if du["r"][w["rid"]] is None:
                        run["r"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                elif w.get("kind") == "RD" and w.get("entry") and datetime.fromtimestamp(w["t"], IST).date().isoformat() == du["d"] and not isinstance(du["b"].get(w["id"]), (int, float)):
                    pnl = (w.get("exit") or {}).get("pnl")
                    du["b"][w["id"]] = pnl if isinstance(pnl, (int, float)) else None
                    if du["b"][w["id"]] is None:
                        run["b"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                elif w.get("kind") == "O4" and w.get("entry") and not w.get("held") and datetime.fromtimestamp(w["t"], IST).date().isoformat() == du["d"] and not isinstance(du["z"].get(w["id"]), (int, float)):   # B712
                    pnl = (w.get("exit") or {}).get("pnl")
                    du["z"][w["id"]] = pnl if isinstance(pnl, (int, float)) else None
                    if du["z"][w["id"]] is None:
                        run["z"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                elif w.get("kind") == "S15" and w.get("entry") and w.get("rid") in du["o"] and not isinstance(du["w"].get(w["rid"]), (int, float)):
                    ex = w.get("exit") or {}
                    du["w"][w["rid"]] = ex["pnl"] if isinstance(ex.get("pnl"), (int, float)) else None
                    if du["w"][w["rid"]] is None:
                        run["w"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                    else:   # kept with the trade itself (600 trades, in the nightly backup): first touches and the end, enough to work out 7/5, 10/5, 12/5 and 15/5 later
                        j = self._jfind(w["rid"])
                        if j is not None:
                            j["s15"] = {"e": w["entry"], "hit": w.get("hit") or {}, "x": [ex.get("t"), ex.get("px"), ex.get("reason")], "pnl": ex["pnl"], "lo": w.get("lo"), "hi": w.get("hi")}
                elif w.get("kind") == "X5" and w.get("entry") and w.get("rid") in du["o"] and not isinstance(du["x"].get(w["rid"]), (int, float)):   # B673
                    ex = w.get("exit") or {}
                    du.setdefault("from", {}).setdefault("x", du["d"])   # younger than the other lines: the phone says since when it counts
                    du["x"][w["rid"]] = ex["pnl"] if isinstance(ex.get("pnl"), (int, float)) else None
                    if du["x"][w["rid"]] is None:
                        run["x"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                    else:
                        j = self._jfind(w["rid"])
                        if j is not None:
                            j["x5"] = dict({k: w[k] for k in ("late", "src", "ltp") if w.get(k) is not None}, e=w["entry"], x=[ex.get("t"), ex.get("px"), ex.get("reason")], pnl=ex["pnl"])
                elif w.get("kind") == "L3" and w.get("entry") and w.get("rid") in du["o"] and not isinstance(du["lk"].get(w["rid"]), (int, float)):   # B702
                    ex = w.get("exit") or {}
                    du.setdefault("from", {})["lk"] = DAY_LINES_FROM
                    du["lk"][w["rid"]] = ex["pnl"] if isinstance(ex.get("pnl"), (int, float)) else None
                    if du["lk"][w["rid"]] is None:
                        run["lk"] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                    else:
                        j = self._jfind(w["rid"])
                        if j is not None:
                            j["l3"] = {"e": w["entry"], "arm": w.get("arm"), "x": [ex.get("t"), ex.get("px"), ex.get("reason")], "pnl": ex["pnl"], "hi": w.get("hi")}
                elif w.get("kind") == "S10" and w.get("entry") and w.get("rid") in du["o"] and not isinstance(du["q"].get(w["rid"]), (int, float)):   # B674: until +5% is touched both pairs are the same trade
                    ex, t5, rid = w.get("exit") or {}, w.get("t5") or {}, w["rid"]
                    for k, v in (("p", t5.get("pnl", ex.get("pnl"))), ("q", ex.get("pnl"))):
                        du.setdefault("from", {}).setdefault(k, du["d"])
                        du[k][rid] = v if isinstance(v, (int, float)) else None
                        if du[k][rid] is None:
                            run[k] += ((w.get("lp") or w["entry"]) - w["entry"]) * (w.get("qty") or 1) - 50.0
                    if du["q"][rid] is not None:
                        j = self._jfind(rid)
                        if j is not None:
                            j["s10"] = {"e": w["entry"], "hit": w.get("hit") or {}, "x": [ex.get("t"), ex.get("px"), ex.get("reason")], "pnl": ex["pnl"], "bid": w.get("bid"), "t5": w.get("t5"), "lo": w.get("lo"), "hi": w.get("hi")}
            self.duel_pub = dict(duel_view(du, run), l136=self._step_view(now))   # B709
        except Exception:
            pass

    # ---- B712: totals that never mix two rules ----
    def _era_tick(self, du, five, now):
        """Home's totals: every line counts from ONE day - DAY_LINES_FROM - and starts again, all together, on the day the bot's rule changes. Nothing is thrown away: du["tot"]
        goes on as before and a finished stretch is kept in du["eras"]. A day on which the five were missing belongs to the running stretch."""
        era = du.get("era")
        if not isinstance(era, dict):
            era = du["era"] = {"from": max(DAY_LINES_FROM, str(du.get("since") or "")), "m": "4o", "pre": self._before(du, DAY_LINES_FROM)}
        if du["o"]:   # a trade of today is already counted: a change starts on the next day
            return
        m = ("5" if five or (self.cfg.get("night5", True) and str(era.get("m")).startswith("5")) else "4") + (
            "-" if not self.cfg.get("lots136", True) else "a" if self.cfg.get("count136", True) else "o")
        if m == era.get("m"):
            return
        got = {k: [t[0] - p[0], t[1] - p[1], round(t[2] - p[2], 2)] for k, t in du["tot"].items() for p in [era["pre"].get(k) or [0, 0, 0.0]] if t[0] - p[0] > 0}
        if got:
            du.setdefault("eras", []).append({"from": era["from"], "to": du["d"], "m": era["m"], "v": got})
        du["era"] = {"from": du["d"], "m": m, "pre": {k: list(t) for k, t in du["tot"].items()}}

    def _before(self, du, day):
        """{line: [trades, won, net] before `day`} of what du["tot"] holds, worked out once from the journal and duel-days.jsonl. A line that cannot be worked out is left out."""
        out, since = {}, str(du.get("since") or "")
        if not since or since >= day:
            return {k: [0, 0, 0.0] for k in DUEL_KEYS}
        iso = lambda t: datetime.fromtimestamp(t or 0, IST).date().isoformat()

        def put(k, v):
            r = out.setdefault(k, [0, 0, 0.0])
            r[0], r[1], r[2] = r[0] + 1, r[1] + (1 if v > 0 else 0), round(r[2] + v, 2)
        try:
            ids = set()   # the comparison began in the middle of its first day: only trades that have their other side beside them were in it
            with open(os.path.join(self.deep.folder, "duel-days.jsonl"), encoding="utf-8") as fh:
                for line in fh:
                    r = json.loads(line)
                    if not since <= str(r.get("d")) < day or not isinstance((r.get("x") or [None] * 4)[3], (int, float)):
                        continue
                    k = {"I5": "r", "RD": "b", "S15": "w", "X5": "x", "S10": "q", "L3": "lk"}.get(r.get("kind"))
                    if k:
                        put(k, r["x"][3])
                    if k == "r":
                        ids.add(r.get("rid"))
                    if r.get("kind") == "S10":
                        put("p", (r.get("t5") or {}).get("pnl", r["x"][3]))
            for j in self.state.get("journal") or []:
                v = (j.get("exit") or {}).get("pnl")
                if j.get("id") in ids and iso(j.get("t")) < day and isinstance(v, (int, float)):
                    put("o", v)
                    put("a", real_pnl(j["exit"]))
            for k in DUEL_KEYS:
                out.setdefault(k, [0, 0, 0.0])
        except Exception:
            pass
        for k in DAY_KEYS + ("z",):
            out[k] = [0, 0, 0.0]   # these began on `day` or later
        return {k: v if v[0] <= du["tot"].get(k, [0])[0] else [0, 0, 0.0] for k, v in out.items()}

    def _keep_record(self, w):
        """B667: the twin list holds 400 and a busy day fills it by noon, so each finished record of ours goes to a file of its own at once (duel-days.jsonl, nightly
        backup), one line each. The totals never come from the list: they are in state["duel"]."""
        try:
            row = {"d": datetime.fromtimestamp(w["t"], IST).date().isoformat()}
            row.update({k: w.get(k) for k in ("id", "kind", "rid", "name", "side", "strike", "t", "qty", "entry", "hi", "hi_t", "lo", "lo_t", "hit", "also", "sigp", "mv", "late", "src", "ltp", "bid", "t5", "arm") if w.get(k) is not None})
            row["x"] = [w["exit"].get(k) for k in ("t", "px", "reason", "pnl")]
            with open(os.path.join(self.deep.folder, "duel-days.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
        except Exception:
            pass

    def _dir_record(self, name, expiry, strike, side, gside, plan, minute, now):
        """B667 (owner 23 Dec 13:28 "नियम रोक लगा के हम लोग बैठे रहें और मार्केट निकल जाएगा"): a trade the two-in-one-direction rule stopped is written down as if it had been
        taken - same contract, the price of that moment, the real stop / target, Rs 50. One record per name and side until it ends, the next one after the usual
        STABLE_S wait. RD = only this rule stopped it; RX = the money check or the premium limit behind it would have stopped it anyway. Record only."""
        try:
            for w in reversed(self.state.get("twins") or []):
                if w.get("kind") in ("RD", "RX") and w.get("name") == name and w.get("side") == side:
                    if w.get("exit") is None or now - w["exit"]["t"] < STABLE_S:
                        return
                    break
            if not (self.deps.get("contract") and self.deps.get("px_raw") and self.deps.get("watch_raw")):
                return
            c = self.deps["contract"](name, expiry, strike, side)
            if not (isinstance(c, dict) and c.get("seg") is not None and c.get("sid") is not None):
                return
            lot = int(plan.get("lot_size") or c.get("lot") or 1)
            qty = next((j["qty"] for j in reversed(self.state.get("journal") or []) if j.get("name") == name and j.get("qty")), lot)   # the size of this name's last real trade
            fv = self._flow({"name": name, "side": gside}, now)
            also = "flow" if fv is not None and fv.get("state") == "ADVERSE" else "gate" if B484 and self._entry_gate(plan.get("premium"), lot, max(1, qty // lot), minute) else None
            wid = "rd-%s-%s-%d" % (name, side, int(now))
            self.deps["watch_raw"]("twin:%s" % wid, c["seg"], c["sid"], 8 * 3600)
            self._twin_add({"id": wid, "kind": "RX" if also else "RD", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now), "qty": qty,
                            "seg": str(c["seg"]), "sid": str(c["sid"]), "sigp": plan.get("premium"), **({"also": also} if also else {})})
        except Exception:
            pass

    def duel(self):
        """The comparison for the phone, without waiting for the bot's lock; before today's first trade the day counts are zero and the totals stay."""
        pub = getattr(self, "duel_pub", None)
        if pub is None and isinstance(self.state.get("duel"), dict):
            pub = duel_view(self.state["duel"])
        if not pub:
            return None
        if pub.get("d") != datetime.fromtimestamp(self.clock(), IST).date().isoformat():
            pub = dict(pub, **{k: dict(pub[k], n=0, open=0, w=0, l=0, net=0) for k in DUEL_KEYS if k in pub})
        return pub

    def _deep_quote(self, j):
        """B551: OI / IV / bid / ask of a journal trade's own contract from the stored chain window (None when not stored)."""
        cr = self.deps.get("chain_rows")
        ch = cr(j.get("name")) if cr else None
        return deep_record.leg_quote(ch, j.get("strike"), j.get("side")) if ch else None

    def _twin_add(self, w):
        w.update({"entry": None, "exit": None})
        try:   # B525: market direction at the moment of entry (NIFTY % since open) for every track
            if w.get("mv") is None:
                w["mv"] = (self._regime(w.get("t") or time.time()) or {}).get("move_pct")
        except Exception:
            pass
        tw = self.state.setdefault("twins", [])
        tw.append(w)
        if len(tw) > TWIN_KEEP:   # B667: a reversed or rule-stopped record that still runs is never pushed out by newer tracks (a busy day adds more than 400)
            old = tw[:-TWIN_KEEP]
            for x in old:   # B668 (owner 23 Dec "हाँ, इसको लगा दे"): a shadow pushed out of the list is written to the day's deep record first, so no result is lost
                if not x.get("dr") and not (x.get("kind") in PLAIN_KINDS and x.get("exit") is None):
                    x["dr"] = 1
                    try:
                        self.deep.write("twin", dict({k: v for k, v in x.items() if k not in ("seg", "sid", "dr")}, cut=1))
                    except Exception:
                        pass
            tw[:-TWIN_KEEP] = [x for x in old if x.get("kind") in PLAIN_KINDS and x.get("exit") is None]

    def _odr_tick(self, now, minute):
        """B654 (owner 22 Dec "रोज़ कितने का मूवमेंट रहता है"): for every traded name, the ATM CE and PE contract fixed at the first look of the day (from 09:15)
        and the underlying: first / high / low / last and when, sampled at most once a minute. Kept 15 days in state["odr"]. Records only, never an order."""
        try:
            if not (9 * 60 + 15 <= minute <= 15 * 60 + 30):
                return
            if now - getattr(self, "_odr_last", 0.0) < 55:
                return
            self._odr_last = now
            day = datetime.fromtimestamp(now, IST).date().isoformat()
            od = self.state.setdefault("odr", {})
            for k in sorted(od)[:-15]:
                od.pop(k, None)
            dd = od.setdefault(day, {})
            names = list(dict.fromkeys(list(NAMES) + list(ACTIVE_STOCKS) + list(self.five_names())))
            for name in names:
                spot = self.deps["spot"](name) if self.deps.get("spot") else None
                if not (isinstance(spot, (int, float)) and spot > 0):
                    continue
                nd = dd.setdefault(name, {})
                self._odr_put(nd, "U", float(spot), now)
                if "k" not in nd and self.deps.get("strikes"):
                    pk = self.deps["strikes"](name)
                    if pk:
                        nd["e"], nd["k"] = pk[0], min(pk[1], key=lambda x: abs(x - spot))
                if "k" not in nd or not (self.deps.get("contract") and self.deps.get("px_raw") and self.deps.get("watch_raw")):
                    continue
                for side in ("CE", "PE"):
                    c = self.deps["contract"](name, nd["e"], nd["k"], side)
                    if not (isinstance(c, dict) and c.get("seg") is not None and c.get("sid") is not None):
                        continue
                    self.deps["watch_raw"]("odr:%s:%s" % (name, side), c["seg"], c["sid"], 900)
                    px = self.deps["px_raw"](c["seg"], c["sid"])
                    if isinstance(px, (int, float)) and px > 0:
                        self._odr_put(nd, side, float(px), now)
        except Exception:
            pass

    @staticmethod
    def _odr_put(nd, key, px, now):
        r = nd.get(key)
        if not r:
            nd[key] = {"f": round(px, 2), "h": round(px, 2), "l": round(px, 2), "c": round(px, 2), "ht": int(now), "lt": int(now), "n": 1}
            return
        if px > r["h"]:
            r["h"], r["ht"] = round(px, 2), int(now)
        if px < r["l"]:
            r["l"], r["lt"] = round(px, 2), int(now)
        r["c"], r["n"] = round(px, 2), r.get("n", 0) + 1

    def _ms_add(self, pos, name, expiry, strike, side, sig_px, now):
        try:
            if self.deps.get("sig_px"):
                self.deps["sig_px"](pos["id"], sig_px)   # Home shows the signal premium beside the order price
        except Exception:
            pass
        self._ms_twin(pos, name, expiry, strike, side, sig_px, now)

    def _ms_twin(self, pos, name, expiry, strike, side, sig_px, now):
        """B651: the MISSED twin of a signal order - the same contract bought at the signal moment (first live tick), same +-SIMPLE_PCT levels and costs.
        Dropped when the real order fills; what is left in K|MS is the trades the -Rs2 order missed and what they would have made."""
        try:
            if not (self.deps.get("contract") and self.deps.get("watch_raw")):
                return
            _c = self.deps["contract"](name, expiry, strike, side)
            if isinstance(_c, dict) and _c.get("seg") is not None and _c.get("sid") is not None:
                self.deps["watch_raw"]("twin:ms-%s" % pos["id"], _c["seg"], _c["sid"], 8 * 3600)
                self._twin_add({"id": "ms-%s" % pos["id"], "kind": "MS", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                "qty": pos.get("qty"), "seg": str(_c["seg"]), "sid": str(_c["sid"]), "sigp": round(float(sig_px), 2)})
        except Exception:
            pass

    def _ms_drop(self, pos_id):
        tw = self.state.get("twins") or []
        tw[:] = [w for w in tw if w.get("id") != "ms-%s" % pos_id]

    def _shadow_instant(self, name, bd, now):
        """B519 (owner 11 Dec): the moment the boxes / filters / categories / confidence all agree (BEFORE the 3-minute stability wait and the confirmation cycles) open two paper
        shadows - INVERTED and STRAIGHT - at the first live tick, to see what waiting costs. Paper records only; capped so the 945 MB server keeps its memory."""
        if not (self.deps.get("contract") and self.deps.get("watch_raw") and self.deps.get("px_raw") and self.deps.get("strikes") and self.deps.get("spot")):
            return
        key = "%s|%s" % (name, bd)
        last = self.state.setdefault("sh_last", {})
        if now - last.get(key, 0) < 600:   # B527: 10 min (was 20) for more samples
            return
        tw = self.state.get("twins") or []
        if sum(1 for w in tw if w.get("exit") is None) >= 14 or sum(1 for w in tw if w.get("kind") in ("CI", "CS") and datetime.fromtimestamp(w["t"], IST).date() == datetime.fromtimestamp(now, IST).date()) >= 70:
            return
        pick, spot = self.deps["strikes"](name), self.deps["spot"](name)
        if not pick or not spot:
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        gside = "CE" if bd > 0 else "PE"
        for kind, side in (("CS", gside), ("CI", "PE" if gside == "CE" else "CE")):
            tc = self.deps["contract"](name, expiry, strike, side)
            if not (isinstance(tc, dict) and tc.get("seg") is not None and tc.get("sid") is not None):
                continue
            wid = "%s-%s-%d" % (name, kind, int(now))
            self.deps["watch_raw"]("twin:%s" % wid, tc["seg"], tc["sid"], 8 * 3600)
            self._twin_add({"id": wid, "kind": kind, "name": name, "side": side, "real_side": None, "strike": strike, "t": int(now),
                            "qty": tc.get("lot") or 1, "seg": str(tc["seg"]), "sid": str(tc["sid"])})
        last[key] = int(now)

    def _shadow_vote(self, name, now):
        """B539 (owner 12 Dec): own paper track (kind WV) - the weighted box vote F 0.8 / C 0.4 / T 0.2 at >= SHADOW_MIN opens a STRAIGHT shadow at once.
        The 9:20 filters do not gate it (their % is only written on the record). Same +-SIMPLE_PCT / early cut / Rs25 costs as the other tracks."""
        if not (self.deps.get("contract") and self.deps.get("watch_raw") and self.deps.get("px_raw") and self.deps.get("strikes") and self.deps.get("spot") and self.deps.get("signals")):
            return
        br, sr = self.deps["signals"](name)
        wd, wp = weighted_vote(br)
        if not wd or wp < SHADOW_MIN:
            return
        key = "WV|%s|%s" % (name, wd)
        last = self.state.setdefault("sh_last", {})
        if now - last.get(key, 0) < 1200:
            return
        tw = self.state.get("twins") or []
        today = datetime.fromtimestamp(now, IST).date()
        if sum(1 for w in tw if w.get("kind") == "WV" and w.get("exit") is None) >= 6 or sum(1 for w in tw if w.get("kind") == "WV" and datetime.fromtimestamp(w["t"], IST).date() == today) >= 40:
            return
        pick, spot = self.deps["strikes"](name), self.deps["spot"](name)
        if not pick or not spot:
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        side = "CE" if wd > 0 else "PE"
        tc = self.deps["contract"](name, expiry, strike, side)
        if not (isinstance(tc, dict) and tc.get("seg") is not None and tc.get("sid") is not None):
            return
        fd, fp, _ = filter_confidence(sr)
        wid = "%s-WV-%d" % (name, int(now))
        self.deps["watch_raw"]("twin:%s" % wid, tc["seg"], tc["sid"], 8 * 3600)
        self._twin_add({"id": wid, "kind": "WV", "name": name, "side": side, "real_side": None, "strike": strike, "t": int(now), "wv": wp, "flt": [fd, fp],
                        "mv": (self._regime(now) or {}).get("move_pct"), "qty": tc.get("lot") or 1, "seg": str(tc["seg"]), "sid": str(tc["sid"])})
        last[key] = int(now)

    def _shadow_balanced(self, name, now, minute, scan_row, d_old, d_bal):
        """B706: two paper tracks under the same rules while the vote weights are lopsided - BO = today's weights, BW = equal weights.
        Each passes the same range / trend gates as the vote; same stop / target as the other instant tracks. Records only, never an order."""
        if not (self.deps.get("contract") and self.deps.get("watch_raw") and self.deps.get("px_raw") and self.deps.get("strikes") and self.deps.get("spot")):
            return
        today = datetime.fromtimestamp(now, IST).date()
        gb = self.deps.get("day_bars")
        for kind, d in (("BO", d_old), ("BW", d_bal)):
            if not d:
                continue
            side = "CE" if d > 0 else "PE"
            key = "%s|%s|%s" % (kind, name, d)
            last = self.state.setdefault("sh_last", {})
            if now - last.get(key, 0) < 1200:
                continue
            mine = [w for w in self.state.get("twins") or [] if w.get("kind") == kind]
            if sum(1 for w in mine if w.get("exit") is None) >= 6 or sum(1 for w in mine if datetime.fromtimestamp(w["t"], IST).date() == today) >= 40:
                continue
            bars = gb(name) if gb else None
            if wv_engine.gates(minute, move_ctx(bars, side).get("pos") if gb else None, side, scan_row) or (bars and trend_gate(bars, side, label=name)):
                continue
            pick, spot = self.deps["strikes"](name), self.deps["spot"](name)
            if not pick or not spot:
                continue
            expiry, strikes = pick
            strike = min(strikes, key=lambda k: abs(k - spot))
            tc = self.deps["contract"](name, expiry, strike, side)
            if not (isinstance(tc, dict) and tc.get("seg") is not None and tc.get("sid") is not None):
                continue
            wid = "%s-%s-%d" % (name, kind, int(now))
            self.deps["watch_raw"]("twin:%s" % wid, tc["seg"], tc["sid"], 8 * 3600)
            self._twin_add({"id": wid, "kind": kind, "name": name, "side": side, "real_side": None, "strike": strike, "t": int(now),
                            "qty": tc.get("lot") or 1, "seg": str(tc["seg"]), "sid": str(tc["sid"])})
            last[key] = int(now)

    def _shadow_trend(self, name, bd, now):
        """B522 (owner 11 Dec): TREND-DAY track. When NIFTY is >= TREND_PCT away from the open and this name's signal points the SAME way, open a STRAIGHT paper shadow
        at once, ignoring the VIX / wait rules, to measure whether riding a one-sided market pays. Paper records only (kind TR); same +-SIMPLE_PCT / 3-min cut / Rs25 costs."""
        if not (self.deps.get("contract") and self.deps.get("watch_raw") and self.deps.get("px_raw") and self.deps.get("strikes") and self.deps.get("spot")):
            return
        mv = (self._regime(now) or {}).get("move_pct")
        if not isinstance(mv, (int, float)) or abs(mv) < TREND_PCT or (bd > 0) != (mv > 0):
            return
        key = "TR|%s|%s" % (name, bd)
        last = self.state.setdefault("sh_last", {})
        if now - last.get(key, 0) < 1800:
            return
        tw = self.state.get("twins") or []
        today = datetime.fromtimestamp(now, IST).date()
        if sum(1 for w in tw if w.get("exit") is None) >= 12 or sum(1 for w in tw if w.get("kind") == "TR" and datetime.fromtimestamp(w["t"], IST).date() == today) >= 25:
            return
        pick, spot = self.deps["strikes"](name), self.deps["spot"](name)
        if not pick or not spot:
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        side = "CE" if bd > 0 else "PE"
        tc = self.deps["contract"](name, expiry, strike, side)
        if not (isinstance(tc, dict) and tc.get("seg") is not None and tc.get("sid") is not None):
            return
        wid = "%s-TR-%d" % (name, int(now))
        self.deps["watch_raw"]("twin:%s" % wid, tc["seg"], tc["sid"], 8 * 3600)
        self._twin_add({"id": wid, "kind": "TR", "name": name, "side": side, "real_side": None, "strike": strike, "t": int(now), "mv": mv,
                        "qty": tc.get("lot") or 1, "seg": str(tc["seg"]), "sid": str(tc["sid"])})
        last[key] = int(now)

    PB_DIP = float(os.environ.get("BOTKING_PB_DIP", "0.10") or 0.10)   # B558: pullback depth (underlying %% against the signal) before the bounce entry
    PB_BOUNCE = float(os.environ.get("BOTKING_PB_BOUNCE", "0.04") or 0.04)   # B558: bounce back (underlying %% in the signal direction from the dip low) that triggers the entry

    def _shadow_pullback(self, name, bd, now):
        """B558 (owner 14 Dec, "ok"): PULLBACK-THEN-ENTRY track (kind PB). Money comes after a small correction, not on the chase. When a signal exists we note the underlying
        price; we wait until it dips PB_DIP%% AGAINST the signal and then bounces PB_BOUNCE%% back in the signal direction, and only then open a STRAIGHT paper shadow
        (same +-SIMPLE_PCT / 3-min cut / Rs25 costs). Pending ideas expire after 20 minutes; max 1 per name per 30 min, 25/day. Records only, never a real order."""
        if not (self.deps.get("contract") and self.deps.get("watch_raw") and self.deps.get("strikes") and self.deps.get("spot")):
            return
        spot = self.deps["spot"](name)
        if not isinstance(spot, (int, float)) or spot <= 0:
            return
        pend = self.state.setdefault("pb_pend", {})
        last = self.state.setdefault("sh_last", {})
        key = "PB|%s|%s" % (name, bd)
        if now - last.get(key, 0) < 1800:
            return
        pb = pend.get(name)
        if not pb or pb.get("bd") != bd or now - pb.get("t", 0) > 1200:
            pend[name] = {"bd": bd, "t": int(now), "p0": float(spot), "low": float(spot), "dip": False}
            return
        sgn = 1.0 if bd > 0 else -1.0
        adv = sgn * (float(spot) - pb["p0"]) / pb["p0"] * 100.0     # + = moving our way
        if not pb["dip"]:
            if adv < pb.get("worst", 0.0):
                pb["worst"] = adv
                pb["low"] = float(spot)
            if pb.get("worst", 0.0) <= -self.PB_DIP:
                pb["dip"] = True
            return
        if sgn * (float(spot) - pb["low"]) / pb["low"] * 100.0 < self.PB_BOUNCE:
            if sgn * (float(spot) - pb["low"]) < 0:
                pb["low"] = float(spot)
            return
        tw = self.state.get("twins") or []
        today = datetime.fromtimestamp(now, IST).date()
        if sum(1 for w in tw if w.get("exit") is None) >= 12 or sum(1 for w in tw if w.get("kind") == "PB" and datetime.fromtimestamp(w["t"], IST).date() == today) >= 25:
            return
        pick = self.deps["strikes"](name)
        if not pick:
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        side = "CE" if bd > 0 else "PE"
        tc = self.deps["contract"](name, expiry, strike, side)
        if not (isinstance(tc, dict) and tc.get("seg") is not None and tc.get("sid") is not None):
            return
        wid = "%s-PB-%d" % (name, int(now))
        self.deps["watch_raw"]("twin:%s" % wid, tc["seg"], tc["sid"], 8 * 3600)
        mv = (self._regime(now) or {}).get("move_pct")
        self._twin_add({"id": wid, "kind": "PB", "name": name, "side": side, "real_side": None, "strike": strike, "t": int(now), "mv": mv,
                        "qty": tc.get("lot") or 1, "seg": str(tc["seg"]), "sid": str(tc["sid"])})
        last[key] = int(now)
        pend.pop(name, None)

    GRID_S = (3, 4, 5)
    GRID_T = (3, 4, 5, 6)

    def _grid_step(self, w, px, now):
        """B527 (owner 11 Dec): every paper track is also graded under many stop/target pairs at once (stop 3/4/5%% x target 3/4/5/6%%, plain first-touch on the premium,
        no early cut), each resolved independently until hit / 60 minutes / 15:15, so the best pair can be read from the same trades."""
        if not w.get("entry") or w.get("gd") or not isinstance(px, (int, float)) or px <= 0:
            return
        g = w.setdefault("g", {})
        e = w["entry"]
        late = (now - w.get("t0", w["t"]) >= 3600) or (datetime.fromtimestamp(now, IST).hour, datetime.fromtimestamp(now, IST).minute) >= (15, 15)
        for sp in self.GRID_S:
            for tp in self.GRID_T:
                k = "%d/%d" % (sp, tp)
                if k in g:
                    continue
                if px <= e * (1 - sp / 100.0):
                    g[k] = [round(e * (1 - sp / 100.0), 2), "S"]
                elif px >= e * (1 + tp / 100.0):
                    g[k] = [round(e * (1 + tp / 100.0), 2), "T"]
                elif late:
                    g[k] = [round(float(px), 2), "E"]
        if len(g) >= len(self.GRID_S) * len(self.GRID_T):
            w["gd"] = True

    def _fresh_bid(self, w, now):
        """B673: (buyer's price, last traded price) of a record's contract from a quote not older than FIVE_FRESH_S, or (None, None)."""
        try:
            q = self.deps["quote_raw"](w["seg"], w["sid"]) if self.deps.get("quote_raw") else None
        except Exception:
            q = None
        ok = lambda v: type(v) in (int, float) and v > 0
        if q and ok(q.get("t")) and now - q["t"] <= FIVE_FRESH_S:
            b, l = q.get("bid"), q.get("ltp")
            if ok(b) and (not ok(l) or b >= 0.8 * l):   # a far-away bid is no price (same test as the 09:31 version)
                return float(b), l
        return None, None

    def _five_out(self, w, px, now):
        """B673: (price, "bid" | "ltp", last traded price) the X5 record is sold at once its 5 minutes are over, or None while there is no fresh price - the next
        fresh one is taken then and "late" says how many seconds after the 5 minutes that was."""
        b, l = self._fresh_bid(w, now)
        if b is not None:
            return b, "bid", l
        if type(px) in (int, float) and px > 0 and (not self.deps.get("quote_raw") or now - w["t0"] - FIVE_S >= FIVE_NO_BID_S):
            return float(px), "ltp", px
        return None

    def _twin_tick(self, now):
        """B519: advance every open paper shadow (stop / target at +-SIMPLE_PCT, 3-minute early cut, 15:15 square-off, flat Rs25 per order)."""
        px_get = self.deps.get("px_raw")
        if not px_get:
            return
        hm = datetime.fromtimestamp(now, IST)
        for w in self.state.get("twins") or []:
            try:
                if w.get("entry") and not w.get("gd"):
                    self._grid_step(w, px_get(w["seg"], w["sid"]), now)   # B527
            except Exception:
                pass
            if w.get("exit") is not None:
                if not w.get("dr") and now - (w["exit"].get("t") or now) >= 1800:   # B551: every closed shadow goes to the deep record once (after its 30-minute after-watch), kept for ever
                    w["dr"] = 1
                    try:
                        self.deep.write("twin", {k: v for k, v in w.items() if k not in ("seg", "sid", "dr")}, now)
                    except Exception:
                        pass
                try:   # B525: keep watching 30 minutes after the exit - how far it went afterwards (high / low vs the exit price)
                    ex0 = w["exit"]
                    if ex0.get("px") and now - ex0["t"] <= 1800:
                        q = px_get(w["seg"], w["sid"])
                        if isinstance(q, (int, float)) and q > 0:
                            pp = w.setdefault("pp", {"hi": ex0["px"], "lo": ex0["px"]})
                            pp["hi"], pp["lo"] = max(pp["hi"], float(q)), min(pp["lo"], float(q))
                except Exception:
                    pass
                continue
            px = px_get(w["seg"], w["sid"])
            if w.get("kind") in PLAIN_KINDS and not isinstance(px, (int, float)) and self.deps.get("watch_raw") and now - w.get("rw", 0) >= 60:   # B667: asks for its price again (a server restart forgets the list)
                w["rw"] = int(now)
                self.deps["watch_raw"]("twin:%s" % w["id"], w["seg"], w["sid"], 8 * 3600)
            if w.get("entry") is not None and (not isinstance(px, (int, float)) or px <= 0) and ((hm.hour, hm.minute) >= (15, 15) or datetime.fromtimestamp(w["t"], IST).date() < hm.date()):
                ex = w.get("lp") or w["entry"]   # B540 (owner 12 Dec): no tick at 15:15 (or a shadow left from an earlier day) -> close at the last price seen, never left "चल रहा"
                w["exit"] = {"t": int(now), "px": round(float(ex), 2), "reason": "BOT_SQUARE_OFF", "pnl": round((float(ex) - w["entry"]) * (w.get("qty") or 1) - 50.0, 2), "no_tick": True}
                continue
            if w.get("entry") is None:   # the first live tick is the entry; no tick for 3 minutes -> dropped
                if isinstance(px, (int, float)) and px > 0:
                    w["entry"], w["t0"] = round(float(px), 2), int(now)
                    _sp = w.get("spct") or SIMPLE_STOP_PCT   # B585: the VS twin carries its own distance (the name's usual move). B652: default stop 7% like the real trades
                    _tp = w.get("tpct") or (_sp if w.get("spct") else SIMPLE_PCT)   # B646: the LF twin's target is 2x its stop. B652: default target 5%
                    w["stop"], w["target"] = round(px * (1.0 - _sp / 100.0), 2), None if w.get("kind") == "X5" else round(px * (1.0 + _tp / 100.0), 2)
                elif now - w["t"] > 180:
                    w["exit"] = {"t": int(now), "px": None, "reason": "NO_TICK", "pnl": None}
                continue
            age = now - w.get("t0", w["t"])
            if w.get("kind") == "X5" and age >= FIVE_S and (hm.hour, hm.minute) < (15, 15):   # B673: the 5 minutes are over - nothing else decides any more, not even the stop
                got = self._five_out(w, px, now)
                if got:
                    w["late"], w["src"], w["ltp"] = int(age - FIVE_S), got[1], got[2]
                    w["exit"] = {"t": int(now), "px": round(got[0], 2), "reason": "TIME_5M", "pnl": round((got[0] - w["entry"]) * (w.get("qty") or 1) - 50.0, 2)}
                continue
            if not isinstance(px, (int, float)) or px <= 0:
                continue
            w["lp"] = round(float(px), 2)
            _bep = 0 if w.get("kind") in PLAIN_KINDS else TWIN_BE_PCT if w.get("kind") == "AP" else EXP_BE_PCT   # B571: AP twin = old +3% rule, the others follow the real trades
            if _bep > 0 and not w.get("be") and px >= w["entry"] * (1 + _bep / 100.0):   # B540: same +3% stop-to-entry rule as the real trades (B534)
                w["be"], w["stop"] = True, max(w["stop"], w["entry"])
            if px > w.get("hi", 0):   # B525: best / worst premium and when (for profit-booking research)
                w["hi"], w["hi_t"] = round(float(px), 2), int(now)
            if px < w.get("lo", 1e18):
                w["lo"], w["lo_t"] = round(float(px), 2), int(now)
            if w.get("kind") in ("S15", "S10"):   # B667: when each level was touched first, with the price seen then
                for m in WIDE_MARKS if w["kind"] == "S15" else TEN_MARKS:
                    if str(m) not in w.setdefault("hit", {}) and ((px <= w["entry"] * (1 + m / 100.0)) if m < 0 else (px >= w["entry"] * (1 + m / 100.0))):
                        w["hit"][str(m)] = [int(now), round(float(px), 2)]
            if w.get("kind") == "S10" and not w.get("t5") and px >= w["entry"] * (1 + SIMPLE_PCT / 100.0):   # B674: the 5% pair ends here, booked at its target like the real trades; the record runs on for the 7% one
                _t5 = round(w["entry"] * (1 + SIMPLE_PCT / 100.0), 2)
                w["t5"] = {"t": int(now), "px": _t5, "pnl": round((_t5 - w["entry"]) * (w.get("qty") or 1) - 50.0, 2), "bid": self._fresh_bid(w, now)[0]}
            if w.get("kind") == "L3" and not w.get("arm") and px >= w["entry"] * (1 + LOCK_ARM / 100.0):   # B702: when the 3% was first seen
                w["arm"] = [int(now), round(float(px), 2)]
            reason = ex = None
            if px <= w["stop"]:
                reason, ex = "STOP_LOSS", (min(px, w["stop"]) if w.get("kind") in PLAIN_KINDS else w["stop"])   # B667: a jump past the stop counts in full, as in the real trades
            elif w["target"] is not None and px >= w["target"]:
                reason, ex = "TARGET", w["target"]
            elif w.get("kind") == "L3" and w.get("arm") and px <= w["hi"] - w["entry"] * LOCK_BACK / 100.0:
                reason, ex = "LOCK", px   # B702: booked at the price seen, never at the level (a jump past it counts in full)
            elif w.get("kind") in PLAIN_KINDS and (hm.hour, hm.minute) < (15, 15):
                pass   # B667: stop, target or 15:15, nothing in between
            elif EARLY_CUT_ON and EXP_CUT5 and 60 <= age <= 300 and px <= w["entry"] * 0.97:   # B540: same 5-minute -3% cut as the real trades (B534)
                reason, ex = "BOT_EARLY_CUT5", px
            elif EARLY_CUT_ON and not EXP_CUT5 and 180 <= age <= 420 and not w.get("ec"):
                w["ec"] = True
                if px <= w["entry"] * 0.97:
                    reason, ex = "BOT_EARLY_CUT", px
            if reason is None and (hm.hour, hm.minute) >= (15, 15):
                reason, ex = "BOT_SQUARE_OFF", px
            if reason:
                q = w.get("qty") or 1
                if w.get("kind") in ("S15", "S10"):   # B674: what a buyer really paid at that moment, kept beside the booked price (the real trades keep their gap the same way)
                    w["bid"] = self._fresh_bid(w, now)[0]
                w["exit"] = {"t": int(now), "px": round(float(ex), 2), "reason": reason, "pnl": round((float(ex) - w["entry"]) * q - 50.0, 2)}

    def _post2_update(self, j, now):
        """B518: sample the premium of an exited option (high / low / value at 60 minutes). Never touches an order."""
        try:
            po = j["post2"]
            age = now - po["t"]
            if age > 3700 or po.get("end") is not None:
                return
            px = self.deps["post_px"](j["id"])
            if not isinstance(px, (int, float)) or px <= 0:
                return
            if px > po["hi"]:
                po["hi"], po["hi_t"] = float(px), int(now)
            if px < po["lo"]:
                po["lo"], po["lo_t"] = float(px), int(now)
            pp = po.setdefault("path", [])   # B654 (owner 22 Dec): the minute path after the exit too - where it turned after the stop / target, not only its high and low
            if (not pp or now - pp[-1][0] >= 55) and len(pp) < 70:
                pp.append([int(now), round(float(px), 2)])
            if age >= 3600:
                po["end"] = float(px)
        except Exception:
            pass

    def _post_exit_update(self, j, now):
        """B477: fill o15 / o30 / o60 = underlying move in OUR direction (CE up, PE down) since a losing exit, in %."""
        try:
            po = j["post"]
            age = now - po["t"]
            sp = self.deps["spot"](j["name"])
            if not isinstance(sp, (int, float)) or sp <= 0:
                return
            sign = 1.0 if j["side"] == "CE" else -1.0
            for key, sec in (("15", 900), ("30", 1800), ("60", 3600)):
                if key not in po["r"] and age >= sec and age < sec + 600:
                    po["r"][key] = round(sign * 100.0 * (sp - po["s0"]) / po["s0"], 3)
        except Exception:
            pass

    @staticmethod
    def _pct(a, b):
        return 100.0 * (a - b) / b if b else 0.0

    def _verdict(self, j, ex):
        """B384: one plain reason WHY the trade ended as it did, from its own path (direction / giving back / no move / never filled)."""
        try:
            e, tg, st = j["entry"], j["target"], j["stop"]
            mfe, mae = self._pct(j["peak"], e), self._pct(j["trough"], e)
            tgt_pct = self._pct(tg, e)
            pnl, rs = ex.get("pnl"), str(ex.get("reason") or "")
            if not isinstance(pnl, (int, float)):
                return ("NOFILL", "भरा ही नहीं: भाव प्रतीक्षा-दाम तक नहीं आया, कोई नुकसान नहीं (देखें: बाद में चाल सही दिशा में गई या नहीं)")
            if pnl > 0:
                return ("WIN_TARGET" if rs == "TARGET" else "WIN", "जीत: शिखर %+.1f%% तक गया, %s" % (mfe, "टारगेट लगा" if rs == "TARGET" else "समय पर निकास/बुकिंग से मुनाफ़ा बचा"))
            if rs == "BOT_ADVICE_EXIT":
                return ("WRONG_DIR", "दिशा ग़लत निकली: एंट्री के बाद बाज़ार उलटा, सलाहकार ने निकाला (शिखर सिर्फ़ %+.1f%%)" % mfe)
            if rs == "BOT_TIME_STOP":
                return ("NO_MOVE", "समय में चाल नहीं आई: शिखर सिर्फ़ %+.1f%%, नीचे %+.1f%% — समय-क्षय ने खाया" % (mfe, mae))
            if tgt_pct > 0 and mfe >= 0.5 * tgt_pct:
                return ("GAVE_BACK", "दिशा सही थी पर मुनाफ़ा बचा नहीं: शिखर %+.1f%% (टारगेट %+.0f%% का आधा पार) फिर पलटा — बुकिंग/ट्रेल जल्दी चाहिए?" % (mfe, tgt_pct))
            if rs == "STOP_LOSS":
                return ("WRONG_DIR", "शुरू से उलटा गया: शिखर सिर्फ़ %+.1f%%, स्टॉप (-%.0f%%) लगा — दिशा ग़लत" % (mfe, 100.0 * (e - st) / e if st and e else 0))
            return ("LOSS", "नुकसान: शिखर %+.1f%%, नीचे %+.1f%%, निकास %s" % (mfe, mae, rs))
        except Exception:
            return None

    def _jlines(self, j, ex):
        """Plain Hindi lines: what happened and why the bot did / did not book or exit."""
        hm = lambda t: datetime.fromtimestamp(t, IST).strftime("%H:%M")
        e = j["entry"]
        out = ["%s %g %s %dलॉट • एंट्री %s ₹%.2f • स्टॉप %.2f • टारगेट %.2f%s" % (
            j["name"], j["strike"], j["side"], j["lots"], hm(j["t"]), e, j["stop"], j["target"], (" • सुबह-खिड़की" if "सुबह" in str(j.get("label", "")) or j.get("morning") else "") + (" • 🔄उल्टा" if "उल्टा" in str(j.get("label", "")) else (" • सीधा" if "सीधा" in str(j.get("label", "")) else "")))]
        mfe, mae = self._pct(j["peak"], e), self._pct(j["trough"], e)
        out.append("चाल: शिखर %+.1f%% (%s) • सबसे नीचे %+.1f%% (%s)" % (mfe, hm(j["peak_t"]), mae, hm(j["trough_t"])))
        for t, text in j["events"][-6:]:
            out.append("  %s %s" % (hm(t), text))
        if ex is None:
            out.append("चल रहा है")
            return out
        _v = self._verdict(j, ex)
        if _v:
            j["verdict"] = _v[0]
            out.append("फ़ैसला: " + _v[1])
        _wn = [n for n in ((j.get("why") or {}).get("notes") or []) if "प्रीमियम-ताक़त" in str(n) or "चाल-अध्ययन" in str(n) or "अपेक्षित कमाई" in str(n)]
        if _wn:
            out.append("  एंट्री के समय: " + " | ".join(_wn))
        reason = {"STOP_LOSS": "स्टॉप लगा", "TARGET": "टारगेट लगा", "MANUAL": "हाथ से बंद", "SQUARE_OFF": "15:15 का स्क्वायर-ऑफ़", "EXPIRY": "एक्सपायरी पर बंद",
                  "BOT_TIME_STOP": "बोट: समय-स्टॉप", "BOT_EARLY_CUT": "बोट: 3 मिनट बाद -3%", "BOT_EARLY_CUT5": "बोट: 5 मिनट में -3%", "BOT_RED_CHECK": "बोट: शुरू में लाल", "BOT_NO_PROGRESS": "बोट: 15 मिनट चाल नहीं", "BOT_TRAIL": "बोट: ट्रेल", "BOT_MORNING_EXIT": "बोट: सुबह-खिड़की निकास", "BOT_SQUARE_OFF": "बोट: 15:15 स्क्वायर-ऑफ़", "BOT_STALE_EXIT": "बोट: पिछले दिन का सौदा निकाला"}.get(ex["reason"], str(ex["reason"]))
        if ex["reason"] == "STOP_LOSS" and isinstance(ex.get("pnl"), (int, float)) and ex["pnl"] >= 0:   # B540 (owner 12 Dec, TITAN): a stop raised above the entry and hit = profit kept, not a stop-loss
            reason = "ऊपर उठा स्टॉप लगा (मुनाफ़ा बचा)"
        xpx = ex.get("px")
        out.append("निकास %s • %s%s • नतीजा %s" % (hm(ex["t"]), reason, (" @ %.2f" % xpx) if isinstance(xpx, (int, float)) else "",
                                                    ("%+.0f" % real_pnl(ex)) if isinstance(ex.get("pnl"), (int, float)) else "—"))
        if ex.get("all") is not None:   # B709
            _s = j.get("st") or {}
            out.append("  %d लॉट, %s • 1 लॉट पर होता तो %+.0f" % (j["lots"], "लगातार %d हार के बाद" % (_s.get("n") or 0) if _s.get("all") else "कड़ी %s का सौदा %d" % (_s.get("c"), _s.get("k") or 1), ex["pnl"]))
        # why not booked at the top / why not out earlier (rule-based explanation, no guessing)
        trig = j.get("partial")
        half_px = e + (j["target"] - e) * (trig / 100.0) if trig else None
        if isinstance(xpx, (int, float)):
            if mfe >= 5 and self._pct(xpx, j["peak"]) <= -5:
                why = "शिखर %+.1f%% पर था, निकास %+.1f%% पर: " % (mfe, self._pct(xpx, e))
                if half_px is None:
                    why += "1 लॉट बँटता नहीं, इसलिए आधा बुक नहीं हुआ; टारगेट +%.0f%% तक कभी नहीं पहुँचा" % self._pct(j["target"], e)
                elif j["peak"] < half_px:
                    why += "आधा बुक करने का भाव %.2f (टारगेट का %d%% रास्ता) तक शिखर नहीं पहुँचा (%.2f)" % (half_px, trig, j["peak"])
                else:
                    why += "आधा बुक हुआ; बाक़ी हिस्सा शिखर से 8%% गिरने पर ट्रेल से निकला"
                out.append("  क्यों: " + why)
            if mae <= -8 and self._pct(xpx, e) < 0:
                out.append("  क्यों नुकसान में रहा: बोट घड़ी से नहीं काटता; वह स्टॉप (%.2f), सलाहकार की 'निकल जाइए' या पैसे की उलटी चाल से निकलता है (समय-स्टॉप सिर्फ़ तब, जब आपने उसे चालू किया हो)" % j["stop"])
        return out

    def journal_lines(self, limit=4):
        with self.lock:
            out = []
            for j in self.state.get("journal", [])[-limit:]:
                out.extend(j.get("lines") or [])
            return out

    def _wait_orders(self, mine_open, now):
        """B365: pullback orders - when one fills, the hold clock restarts from the FILL; one that has not filled in WAIT_PENDING_S is cancelled."""
        get_pos = self.deps.get("position")
        cancel = self.deps.get("cancel_pending")
        for t in list(mine_open):
            if not t.get("wait") or t.get("filled"):
                continue
            try:
                p, _px = get_pos(t["id"]) if get_pos else (None, None)
                if p:
                    t["filled"] = True
                    t["t"] = int(now)
                    self._log("%s: प्रतीक्षा-ऑर्डर भरा @%.2f" % (t["name"], p.get("entry") or 0))
                    if t.get("sig"):   # B651: filled -> it is a real trade, not a missed one
                        self._fstat("sig_fill")
                        self._ms_drop(t["id"])
                    continue
                if self._wait_flow(t, now, cancel):   # B402: the money decides: against us -> drop the order, strongly with us -> take it now
                    continue
                if not t.get("sig"):   # B651: a signal order never moves up and is never taken above its price
                    self._wait_ladder(t, now)
                _ws = SIG_WAIT_S if t.get("sig") else WAIT_PENDING_S
                if cancel and now - t["t"] > _ws and not t.get("closed_by_bot"):
                    if cancel(t["id"], "BOT_WAIT_EXPIRED"):
                        t["closed_by_bot"] = True
                        self.state["last_trade"][t["name"]] = now
                        if t.get("sig"):
                            self._fstat("sig_miss")
                        self._log("%s: प्रतीक्षा-ऑर्डर %d मिनट में नहीं भरा → रद्द%s" % (t["name"], _ws // 60, " • छूटा (K|MS में दर्ज)" if t.get("sig") else ""))
            except Exception:
                pass

    def _publish_priority(self, mine_open, now):
        """B406: tell the data runner which names matter (open / waiting trades first, then the chosen shortlist) so their futures and chains are refreshed first.
        Written when the list changes or every 60 s."""
        pub = self.deps.get("priority")
        if not pub:
            return
        try:
            op = sorted({t["name"] for t in mine_open})
            pool = [n for n in dict.fromkeys(list(self.five_names()) + list((self.state.get("pool") or {}).get("extras") or []) + list(NAMES)) if n not in op]
            batch = [n for n in ((self.state.get("pool") or {}).get("next") or []) if n not in op and n not in pool]   # B442: fetched before the bot ranks it
            key = (tuple(op), tuple(pool), tuple(batch))
            if key != getattr(self, "_prio_key", None) or now - getattr(self, "_prio_at", 0) >= 60:
                self._prio_key, self._prio_at = key, now
                try:
                    pub(op, pool, now, batch)
                except TypeError:
                    pub(op, pool, now)
        except Exception:
            pass

    def _wait_flow(self, t, now, cancel):
        """B402 (owner 4 Dec): 'waiting for 125 -> 100, it went to 200'. When the money is strongly on our side (score 3) the waiting order is taken at the market
        (premium still within FLOW_CHASE_MAX_PCT of where it was placed); when the money is against us it is cancelled at once."""
        fv = self._flow(t, now)
        if fv is None:
            return False
        if fv["state"] == "ADVERSE" and cancel and not t.get("closed_by_bot"):
            if cancel(t["id"], "BOT_WAIT_FLOW"):
                self._fstat("wait_cancel")
                t["closed_by_bot"] = True
                self.state["last_trade"][t["name"]] = now
                if t.get("sig"):
                    self._fstat("sig_miss")
                self._log("%s: पैसा उलटा चला → प्रतीक्षा-ऑर्डर रद्द" % t["name"])
                return True
        if fv["s"] >= 3 and not t.get("fchase") and not t.get("sig"):   # B651: a signal order is never chased
            q_fn, rp = self.deps.get("pending"), self.deps.get("reprice")
            q = q_fn(t["id"]) if q_fn else None
            ref = t.get("ref")
            if rp and q and isinstance(q.get("ltp"), (int, float)) and isinstance(q.get("limit"), (int, float)) and ref:
                t["fchase"] = True
                ltp = float(q["ltp"])
                if ltp > q["limit"] and ltp <= ref * (1 + FLOW_CHASE_MAX_PCT / 100.0) and rp(t["id"], round(ltp * 1.003, 2)):
                    self._fstat("wait_chase")
                    self._log("%s: पैसा मज़बूती से साथ है → इंतज़ार छोड़कर बाज़ार-भाव %.2f पर लिया" % (t["name"], ltp))
        return False

    def _wait_ladder(self, t, now):
        """B383 (owner 03 Dec 16:09): a waiting order does not sit at one price. It records the lowest premium seen; after 5 minutes it moves up to that level
        (the market showed it will not go lower); after 10 minutes it is taken at the market if the premium is still within 2% of where it was placed, otherwise it is dropped."""
        q_fn, rp = self.deps.get("pending"), self.deps.get("reprice")
        if not (q_fn and rp):
            return
        q = q_fn(t["id"])
        if not q or not isinstance(q.get("ltp"), (int, float)) or not isinstance(q.get("limit"), (int, float)):
            return
        ltp, lim, ref = float(q["ltp"]), float(q["limit"]), t.get("ref")
        t["low"] = min(t.get("low", ltp), ltp)
        age = now - t["t"]
        if age >= WAIT_CHASE_S and not t.get("ch2"):
            t["ch2"] = True
            if ref and ltp <= ref * (1 + WAIT_CHASE_MAX_PCT / 100.0) and ltp > lim:
                if rp(t["id"], round(ltp * 1.003, 2)):
                    self._log("%s: %d मिनट में नहीं भरा, भाव %.2f अब भी पास है → बाज़ार-भाव पर ले लिया" % (t["name"], WAIT_CHASE_S // 60, ltp))
                    return
            self._log("%s: %d मिनट में नहीं भरा और भाव दूर है (%.2f) → रद्द होगा" % (t["name"], WAIT_CHASE_S // 60, ltp))
        elif age >= WAIT_FOLLOW_S and not t.get("ch1"):
            t["ch1"] = True
            new = round(t["low"] * 1.004, 2)
            if ref and t["low"] < ref and new > lim and rp(t["id"], new):
                self._log("%s: %d मिनट में भाव %.2f तक ही गिरा, ऑर्डर %.2f से बढ़ाकर %.2f किया" % (t["name"], WAIT_FOLLOW_S // 60, t["low"], lim, new))

    def _regime(self, now):
        """B394: today's NIFTY move level (0 normal / 1 caution / 2 safe zone), recomputed at most every 20 s; level changes are logged."""
        c = getattr(self, "_reg_cache", None)
        if c is not None and 0 <= now - c[0] < 20:
            return c[1]
        r = {"level": 0}
        get = self.deps.get("day_bars")
        if get:
            try:
                r = day_regime(get("NIFTY"), now)
            except Exception:
                r = {"level": 0}
        prev = int((self.state.get("regime") or {}).get("level") or 0)
        self._reg_cache = (now, r)
        self.state["regime"] = dict(r, at=int(now))
        if int(r.get("level") or 0) != prev:
            lab = {0: "सामान्य", 1: "सावधान", 2: "सुरक्षित क्षेत्र"}
            self._log("आज की चाल: %s → %s (सबसे बड़ा स्विंग %.2f%%, दिन की चाल %.1f%%%s)" % (lab.get(prev, "?"), lab.get(int(r.get("level") or 0), "?"), r.get("max_swing", 0), r.get("range_pct", 0), ", शांत" if r.get("calm") else ""))
        return r

    def _regime_guard(self, t, p, px, first):
        """B394: on a wild day (level >= 1) an open trade gets no more lots (unfilled averaging levels dropped) and a profit is locked: stop to cost."""
        if p.get("levels") and not p.get("averaged") and self.deps.get("drop_levels") and not t.get("rg_drop"):
            self.deps["drop_levels"](t["id"])
            t["rg_drop"] = True
            self._log("%s: बड़ी चाल का दिन → औसत-स्तर हटाया" % t["name"])
            self._jev(t["id"], "बोट ने औसत-स्तर हटाया: आज NIFTY की बड़ी चाल")
        cost = round(first * 0.99, 2)
        cur = p.get("stop")
        if not INVERT_SIGNALS and not t.get("rg_be") and px >= first * 1.02 and isinstance(cur, (int, float)) and cur < cost < px:   # B500 (owner 10 Dec): during the experiment the stop and target stay exactly as set at entry - no stop is raised
            self.deps["edit_stop"](t["id"], cost)
            t["rg_be"] = True
            self._log("%s: बड़ी चाल का दिन → मुनाफ़े में है, स्टॉप खरीद-भाव पर (%.2f)" % (t["name"], cost))
            self._jev(t["id"], "बोट ने बड़ी चाल के दिन स्टॉप खरीद-भाव पर किया (%.2f)" % cost)

    @staticmethod
    def _entry_gate(premium, lot_size, lots, minute):
        """B484: None = ok, else the plain reason the entry is skipped (it stays in the tape/scout as data)."""
        try:
            prem = float(premium)
        except (TypeError, ValueError):
            return None
        floor = PREM_MIN_PM if minute >= PM_FROM_MIN else PREM_MIN_AM
        if floor > 0 and prem < floor:
            return "प्रीमियम ₹%.2f < ₹%g (%s) - सस्ते ऑप्शन ज़्यादा हारे (B484)" % (prem, floor, "14:00 के बाद" if minute >= PM_FROM_MIN else "14:00 से पहले")
        try:
            money = prem * int(lot_size) * max(1, int(lots))
        except (TypeError, ValueError):
            return None
        if CAP_PER_TRADE > 0 and money > CAP_PER_TRADE:
            return "रकम ₹%d > सीमा ₹%d (B484)" % (money, CAP_PER_TRADE)
        return None

    def _fstat(self, key, name=None):
        """B408: today's money-guard counters for the report (distinct names for the blocks, plain counts for the rest); reset with the day."""
        st = self.state.setdefault("fstat", {})
        if st.get("day") != self.state.get("day"):
            st.clear(); st["day"] = self.state.get("day")
        if name is None:
            st[key] = st.get(key, 0) + 1
        else:
            lst = st.setdefault(key, [])
            if name not in lst:
                lst.append(name)

    def guard_lines(self, now=None):
        """B408: report lines - every open / waiting bot trade with its money state, and today's guard counters."""
        now = now or self.clock()
        out = []
        with self.lock:
            try:
                live = set(self.deps["open_ids"]())
            except Exception:
                live = set()
            for t in self.state.get("taken", []):
                if t.get("id") not in live:
                    continue
                f = t.get("flow")
                rows = []
                try:
                    rows = self.deps["flow"](t["name"]) if self.deps.get("flow") else []
                except Exception:
                    rows = []
                last = rows[-1] if rows else None
                age = ("%d सेकंड" % (now - last["t"])) if last else "रिकॉर्ड नहीं"
                fut = ("फ्यूचर्स %s %d सेकंड पुराना" % (last.get("bu") or "-", now - last["ft"])) if last and last.get("ft") else ("फ्यूचर्स %s" % ((last or {}).get("bu") or "-"))
                out.append("  बोट %s %s %s • %s • पैसा: %s • रिकॉर्ड %s पुराना • %s" % (
                    t["name"], t.get("side"), "इंतज़ार" if t.get("wait") and not t.get("filled") else "खुला",
                    "उलटे पैसे की गिनती %s" % t.get("fadv_n", 0) if t.get("fadv_n") else "सब ठीक",
                    ("%s (स्कोर %+d)" % (f["state"], f["s"])) if f else "डेटा नहीं (पुराने नियम)", age, fut))
            fs = self.state.get("fstat") or {}
            if fs.get("day") != self.state.get("day"):
                fs = {}
            if True:
                out.append("  आज: एवरेज रोका %s • पैसे से निकास %s • इंतज़ार-ऑर्डर रद्द %s • इंतज़ार छोड़कर तुरंत लिया %s • सुबह वाला सौदा रखा %s • पैसा उलटा, सौदा नहीं लिया (नाम) %s • एक दिशा की सीमा से रुके (नाम) %s" % (
                    fs.get("avg_stop", 0), fs.get("exit", 0), fs.get("wait_cancel", 0), fs.get("wait_chase", 0) + fs.get("entry_now", 0), fs.get("morning_kept", 0),
                    ",".join(fs.get("entry_block") or []) or "-", ",".join(fs.get("dir_block") or []) or "-"))
                if fs.get("fresh_recheck") or fs.get("fresh_nonew"):   # B570
                    out.append("  ताज़ा डेटा: %g s बाद दोबारा जाँच %d • मँगाने पर नया डेटा नहीं आया, बिना रुके आगे %d" % (FRESH_RECHECK_S, fs.get("fresh_recheck", 0), fs.get("fresh_nonew", 0)))
        return out

    def _flow(self, t, now):
        """B402 (owner 4 Dec): where is the money going? Futures price+OI are the master, the option window (who buys / who writes) is the map.
        Returns the verdict seen from this trade (FAVOUR / NEUTRAL / ADVERSE), or None when there is no fresh data (then the old rules apply)."""
        get = self.deps.get("flow")
        if not get:
            return None
        try:
            ev = market_flow.flow(get(t["name"]), now)
            return market_flow.trade_view(ev, 1 if t.get("side") == "CE" else -1)
        except Exception:
            return None

    def _fav_fresh(self, fv, now):
        """B585 (owner 15 Dec, BAJAJ-AUTO 3 stops): 'money with us' (FAVOUR) counts for an ENTRY only when the futures reading behind it is at most
        FAV_FRESH_S old (it used to accept up to 5 min, or any age when the time was missing). An older one is treated as NEUTRAL: no re-entry on it,
        no 'take now instead of waiting' on it. ADVERSE and the exit side are unchanged."""
        if fv is None or fv.get("state") != "FAVOUR" or FAV_FRESH_S <= 0:
            return fv
        ft = (fv.get("ev") or {}).get("ft")
        if isinstance(ft, (int, float)) and now - ft <= FAV_FRESH_S:
            return fv
        self._fstat("fav_stale")
        return dict(fv, state="NEUTRAL", s=min(fv.get("s", 0), 1), stale=True)

    def _flow_step(self, t, p, px, now, fv):
        """True when the bot closed the trade. Money against the trade: the first sight stops averaging, the same picture on a second recorder row
        (>= 3 minutes later) closes it - at a small loss or with the profit kept. Money back on our side clears the count."""
        if fv is None:
            return False
        if fv["state"] != "ADVERSE":
            # B409: one calm row in a flickering market does not wipe the count - the picture must stay non-adverse for FLOW_CLEAR_S (two recorder rows) first
            t.setdefault("fadv_clear", fv["t"])
            if fv["t"] - t["fadv_clear"] >= FLOW_CLEAR_S:
                t["fadv_n"] = 0
                t.pop("fadv_t0", None)
                t.pop("fadv_clear", None)
            return False
        t.pop("fadv_clear", None)
        ev = fv["ev"]
        why = "फ्यूचर्स %s • कॉल %s • पुट %s" % (ev.get("fut_state") or "-", ev.get("cl") or "-", ev.get("pl") or "-")
        if not t.get("fadv_t0"):
            t["fadv_t0"] = fv["t"]
            t["fadv_n"] = 1
            if p.get("levels") and not p.get("averaged") and self.deps.get("drop_levels"):
                try:
                    self.deps["drop_levels"](t["id"])
                    self._fstat("avg_stop")
                    self._log("%s: पैसा उलटा चला (%s) → औसत बंद" % (t["name"], why))
                    self._jev(t["id"], "बोट ने औसत बंद किया: पैसा उलटा चला (%s)" % why)
                except Exception:
                    pass
        strong = fv["s"] <= -3                       # futures AND options both against: no second look needed
        held = fv["t"] - t["fadv_t0"]                # how long (by recorder rows) the picture has stayed against us
        if FLOW_CE_STRONG_ONLY and t.get("side") == "CE" and not strong:   # B450: "money down" was right only 25% (PE-side money-up 87%) -> a CE trade leaves on flow only when futures AND options both clearly against
            return False
        if FLOW_EXIT_ON and (strong or held >= FLOW_CONFIRM_S) and now - t["t"] >= FLOW_MIN_AGE_S:
            self._close_with(t["id"], px, "BOT_FLOW_EXIT")
            self._fstat("exit")
            t["closed_by_bot"] = True
            self._log("%s: पैसा उलटा (%s%s) → निकास @ %.2f" % (t["name"], "बहुत साफ़" if strong else "%d सेकंड टिका" % held, ", " + why, px))
            self._jev(t["id"], "बोट ने निकाला @ %.2f: पैसे ने दिशा बदली (%s)" % (px, why))
            return True
        return False

    def _manage(self, mine_open, now):
        """After entry: half booked -> stop to cost + trail; no movement in 25 minutes -> close (time decay)."""
        get_pos = self.deps.get("position")
        if not get_pos:
            return
        for t in mine_open:
            try:
                p, px = get_pos(t["id"])
                if not p or not isinstance(px, (int, float)):
                    continue
                first = (p.get("fills") or [{"price": p["entry"]}])[0]["price"]
                if PLAIN_EXITS and (t.get("exp") or t.get("picked")):   # B652: plain trade - only its stop / target (paper engine) and the 15:15 square-off end it
                    if TAP_RULES and t.get("picked") and not t.get("plain") and not p.get("tag") and self.deps.get("tag"):   # B661: a board trade from before this build / after a restart
                        self.deps["tag"](t["id"], "सीधा")
                        t["plain"] = 1
                    t["peak"] = max(t.get("peak", px), px)
                    continue
                fv = self._flow(t, now)
                t["flow"] = None if fv is None else {"s": fv["s"], "state": fv["state"], "t": fv["t"]}
                if fv is None:   # B409: no fresh money data for this trade: the old rules protect it; say so once so the report shows the gap
                    t.setdefault("nodata_since", now)
                    if now - t["nodata_since"] >= 600 and not t.get("nodata_logged"):
                        t["nodata_logged"] = True
                        self._log("%s: 10 मिनट से पैसे का ताज़ा डेटा नहीं — पुराने नियम (स्टॉप / सलाह) चल रहे हैं" % t["name"])
                else:
                    t.pop("nodata_since", None)
                    t.pop("nodata_logged", None)
                if EARLY_CUT_ON and t.get("exp") and EXP_CUT5 and not t.get("ec") and first > 0 and 60 <= now - (t.get("t") or now) <= 300:   # B534 (owner 12 Dec): any time in the first 5 minutes at -3% or worse -> out (journal 2-11 Dec: 43 trades red at 5 min, only 4 won, -Rs74k)
                    if px <= first * 0.97:
                        t["ec"] = True
                        self._close_with(t["id"], px, "BOT_EARLY_CUT5")
                        t["closed_by_bot"] = True
                        self._log("%s: 5 मिनट के अंदर भाव खरीद से %.1f%% नीचे — जल्दी निकास @ %.2f" % (t["name"], 100.0 * (px / first - 1.0), px))
                        self._jev(t["id"], "बोट ने पहले 5 मिनट में -3%% देखकर निकाला @ %.2f" % px)
                        continue
                if t.get("exp") and EXP_BE_PCT > 0 and not t.get("be") and first > 0 and px >= first * (1 + EXP_BE_PCT / 100.0):   # B534 (owner 12 Dec): +3% reached -> stop to the entry price (39 losers had been +3% first: -Rs42k)
                    try:
                        if first > float(p.get("stop") or 0):
                            self.deps["edit_stop"](t["id"], round(first, 2))
                        t["be"] = True
                        self._log("%s: +%g%% पहुँचा → स्टॉप खरीद-भाव पर (%.2f)" % (t["name"], EXP_BE_PCT, first))
                        self._jev(t["id"], "बोट ने +%g%% पर स्टॉप खरीद-भाव (%.2f) पर किया" % (EXP_BE_PCT, first))
                    except Exception:
                        pass
                if EARLY_CUT_ON and t.get("exp") and not EXP_CUT5 and not t.get("ec") and 180 <= now - (t.get("t") or now) <= 420 and first > 0:   # B507 (owner 10 Dec): 3 minutes after entry the premium is still 3% or more below the entry -> cut (journal: only 2 of 33 such trades recovered; 13 of 15 above +3% won)
                    t["ec"] = True
                    if px <= first * 0.97:
                        self._close_with(t["id"], px, "BOT_EARLY_CUT")
                        t["closed_by_bot"] = True
                        self._log("%s: 3 मिनट बाद भाव खरीद से %.1f%% नीचे — जल्दी निकास @ %.2f" % (t["name"], 100.0 * (px / first - 1.0), px))
                        self._jev(t["id"], "बोट ने 3 मिनट बाद -3%% से नीचे देखकर निकाला @ %.2f" % px)
                        continue
                if self._flow_step(t, p, px, now, fv):   # B402: the money flipped against us twice -> out
                    continue
                fav = fv is not None and fv["state"] == "FAVOUR"
                if fav and px < first * (1 - FAV_MAX_DD_PCT / 100.0):   # B413
                    fav = False
                    if not t.get("fav_dd_logged"):
                        t["fav_dd_logged"] = True
                        self._log("%s: पैसा साथ दिखता है पर भाव खरीद से -%d%% नीचे — पुराने नियम फिर चालू" % (t["name"], FAV_MAX_DD_PCT))
                        self._jev(t["id"], "बोट: पैसा साथ बताता है पर भाव %.2f (खरीद से -%d%% नीचे) — पुराने स्टॉप/सलाह नियम फिर चालू" % (px, FAV_MAX_DD_PCT))
                if int(self._regime(now).get("level") or 0) >= 1 and not fav:   # B402: with the money on our side the wild-day cost-lock / no-average rule stands down
                    try:
                        self._regime_guard(t, p, px, first)
                    except Exception:
                        pass
                _hold = fv is not None and fv["state"] != "ADVERSE"   # B432 (owner 07 Dec): the market decides - the advisor's filter-vote EXIT / averaging-drop only acts when the money has turned ADVERSE or there is no fresh money data; the stop is the floor
                if self._advice_step(t, p, px, now, (True if not ADVICE_DRIVES_BOT else _hold)):   # B346: the order book's own live opinion (advisor.assess) drives the bot's exit / stop-raise too
                    continue
                t["peak"] = max(t.get("peak", px), px)
                if B484 and not INVERT_SIGNALS and not t.get("wait") and not p.get("averaged") and not p.get("booked") and first > 0:   # B497 (owner 10 Dec): no 5-8 / 15 minute time exits during the straight/inverted experiment; stop, target and the cost-lock stay.
                  # B484: price-based early cuts (journal back-test: +18k / +16k on 131 trades), whatever the money flow says
                    _age = now - t["t"]
                    if RED_CHECK_PCT > 0 and RED_CHECK_S <= _age < RED_CHECK_WIN_S and px <= first * (1 - RED_CHECK_PCT / 100.0):
                        self._close_with(t["id"], px, "BOT_RED_CHECK")
                        self._log("%s: %d मिनट बाद भी खरीद से -%g%% नीचे (%.2f) → निकास" % (t["name"], int(_age // 60), RED_CHECK_PCT, px))
                        self._jev(t["id"], "बोट ने निकाला @ %.2f: %d मिनट बाद भी खरीद से -%g%% नीचे (शुरू के मिनटों में लाल = 83%% हारे)" % (px, int(_age // 60), RED_CHECK_PCT))
                        continue
                    if NOPROG_S <= _age < NOPROG_WIN_S and t["peak"] < first * (1 + NOPROG_PEAK_PCT / 100.0):
                        self._close_with(t["id"], px, "BOT_NO_PROGRESS")
                        self._log("%s: 15 मिनट में +%g%% भी नहीं गया (%.2f) → निकास" % (t["name"], NOPROG_PEAK_PCT, px))
                        self._jev(t["id"], "बोट ने निकाला @ %.2f: 15 मिनट में +%g%% की चाल भी नहीं" % (px, NOPROG_PEAK_PCT))
                        continue
                if not INVERT_SIGNALS and not p.get("booked") and (B484 or not fav) and not t.get("rg_be") and t["peak"] >= first * (1 + LOCK_START_PCT / 100.0):   # B412 (a wild day has its own cost-lock rule, B394)
                    try:
                        _ns = round(first + (t["peak"] - first) * LOCK_SHARE, 2)
                        _cur = p.get("stop")
                        if isinstance(_cur, (int, float)) and _cur < _ns < px:
                            self.deps["edit_stop"](t["id"], _ns)
                            t["lock_stop"] = _ns
                            self._log("%s: शिखर %.2f → स्टॉप मुनाफ़े का आधा बचाने %.2f पर" % (t["name"], t["peak"], _ns))
                            self._jev(t["id"], "बोट ने शिखर %.2f पर मुनाफ़े का आधा बचाया: स्टॉप ऊपर → %.2f (पैसा साथ नहीं)" % (t["peak"], _ns))
                    except Exception:
                        pass
                if p.get("booked"):
                    if not t.get("be"):
                        self.deps["edit_stop"](t["id"], round(first * 0.99, 2))
                        t["be"] = True
                        self._log("%s: आधा मुनाफ़ा बुक → स्टॉप खरीद-भाव पर (%.2f)" % (t["name"], first * 0.99))
                    t["peak"] = max(t.get("peak", px), px)
                    if px <= t["peak"] * (1 - TRAIL_PCT / 100.0):
                        self._close_with(t["id"], px, "BOT_TRAIL")
                        self._log("%s: ट्रेल निकास %.2f (शिखर %.2f से -%d%%)" % (t["name"], px, t["peak"], TRAIL_PCT))
                        self._jev(t["id"], "बोट ने ट्रेल से निकाला @ %.2f (शिखर %.2f से -%d%%)" % (px, t["peak"], TRAIL_PCT))
                elif not INVERT_SIGNALS and (B484 or not fav) and not t.get("be") and px >= first * (1 + BE_AT_PCT / 100.0):
                    if round(first * 0.99, 2) > max(t.get("lock_stop") or 0, p.get("stop") or 0):   # B453: never lower a stop the +4% lock has just raised
                        self.deps["edit_stop"](t["id"], round(first * 0.99, 2))
                    t["be"] = True
                    self._log("%s: +%d%% पहुँचा → स्टॉप खरीद-भाव पर (%.2f)" % (t["name"], BE_AT_PCT, first * 0.99))
                    self._jev(t["id"], "बोट ने +%d%% पर स्टॉप खरीद-भाव पर किया" % BE_AT_PCT)
                elif t.get("exit_by") is None and self.cfg.get("time_stop", False) and p.get("carry") is not True and now - t["t"] > (TIME_STOP_S if t["name"] in NAMES else TIME_STOP_SHARE_S) and px < first * 1.05:   # B398: a trade the owner marked "keep" (carry true) is not cut by the 25/40-minute time-stop
                    self._close_with(t["id"], px, "BOT_TIME_STOP")
                    self._log("%s: समय-स्टॉप: चाल नहीं (%.2f)" % (t["name"], px))
                    self._jev(t["id"], "बोट ने समय-स्टॉप से निकाला @ %.2f: %d मिनट में +5%% चाल नहीं हुई" % (px, (TIME_STOP_S if t["name"] in NAMES else TIME_STOP_SHARE_S) // 60))
            except Exception:
                continue

    def _advice_step(self, t, p, px, now, fav=False):
        """True when the bot closed the trade. EXIT advice must persist ADVICE_EXIT_S (and the trade be >= 2 minutes old); RAISE_STOP only ever raises the stop."""
        get_adv = self.deps.get("advice")
        if not get_adv:
            return False
        try:
            a = get_adv(t["id"])
        except Exception:
            return False
        if not isinstance(a, dict):
            return False
        if fav:   # B402: money is on our side -> the filter-vote opinion neither exits nor squeezes the stop (it scratched TCS/CIPLA/HCLTECH winners)
            t.pop("adv_exit_since", None)
            return False
        if a.get("action") == "EXIT" and a.get("level") == "act" and now - t["t"] >= 120:
            since = t.setdefault("adv_exit_since", now)
            if now - since >= ADVICE_EXIT_S:
                self._close_with(t["id"], px, "BOT_ADVICE_EXIT")
                t["closed_by_bot"] = True
                self._log("%s: सलाह-निकास (%s) @ %.2f" % (t["name"], a.get("title", ""), px))
                self._jev(t["id"], "बोट ने ऑर्डर-बुक वाली सलाह पर निकाला @ %.2f: %s" % (px, a.get("title", "")))
                return True
        else:
            t.pop("adv_exit_since", None)
        if p.get("levels") and not p.get("averaged") and self.deps.get("drop_levels") and (
                a.get("level") == "act" or a.get("action") in ("EXIT", "REVIEW")):   # B377: do not add lots to a trade the advisor now doubts
            try:
                self.deps["drop_levels"](t["id"])
                self._log("%s: सलाह बदली → औसत-स्तर हटाया" % t["name"])
                self._jev(t["id"], "बोट ने औसत-स्तर हटाया: सलाह अब साथ नहीं")
            except Exception:
                pass
        ns, cur = a.get("new_stop"), p.get("stop")
        if not INVERT_SIGNALS and a.get("action") == "RAISE_STOP" and isinstance(ns, (int, float)) and isinstance(cur, (int, float)) and cur < ns < px:
            self.deps["edit_stop"](t["id"], round(ns, 2))
            self._log("%s: सलाह पर स्टॉप ऊपर → %.2f" % (t["name"], ns))
            self._jev(t["id"], "बोट ने सलाह पर स्टॉप ऊपर किया → %.2f" % ns)
        return False

    def _close_with(self, pos_id, px, reason):
        """B332: the bot's own exits carry their reason (the order book used to show them all as 'MANUAL'); older 2-argument close hooks still work."""
        try:
            return self.deps["close"](pos_id, px, reason)
        except TypeError:
            return self.deps["close"](pos_id, px)

    def _morning_exit(self, mine_open, minute, now):
        """B320: morning-window trades are closed at the window's exit time, win or lose (they were taken for the first 10-15 minutes only)."""
        get_pos = self.deps.get("position")
        for t in mine_open:
            if t.get("exit_by") is None or minute < t["exit_by"] or not get_pos:
                continue
            if PLAIN_EXITS and (t.get("exp") or t.get("picked")):   # B652: no morning-window exit for a plain trade
                continue
            try:
                p, px = get_pos(t["id"])
                if p and isinstance(px, (int, float)):
                    fv = self._flow(t, now)
                    if fv is not None and fv["state"] != "ADVERSE":   # B404 (owner 4 Dec): no clock cut - with fresh money data the trade stays and the money guard manages it
                        t["exit_by"] = None
                        t["morning_kept"] = True
                        self._fstat("morning_kept")
                        self._log("%s: सुबह की खिड़की ख़त्म, पैसा साथ/बराबर (%s) → सौदा रखा, अब पैसे से चलेगा" % (t["name"], fv["state"]))
                        continue
                    self._close_with(t["id"], px, "BOT_MORNING_EXIT")
                    t["closed_by_bot"] = True
                    self._log("%s: सुबह की खिड़की का निकास %02d:%02d पर (%.2f)" % (t["name"], t["exit_by"] // 60, t["exit_by"] % 60, px))
                    self._jev(t["id"], "बोट ने सुबह-खिड़की के समय पर निकाला @ %.2f" % px)
            except Exception:
                continue

    def fresh_recheck(self):
        """B570: names held by "ताज़ा डेटा मँगाया" are looked at again FRESH_RECHECK_S after the ask (called every 1-3 s by the gateway), so an entry
        does not sit out the rest of the 20 s cycle once the data is in. Only those names; the full cycle (shadows, tape, new names) stays at 20 s."""
        if FRESH_RECHECK_S <= 0 or not FRESH_GATE:
            return 0
        now = self.clock()
        due = [n for n, s in list((self.state.get("seen") or {}).items()) if isinstance(s, dict) and s.get("fw_at") and now - s["fw_at"] >= FRESH_RECHECK_S and not s.get("rk")]
        if not due:
            return 0
        ist = datetime.fromtimestamp(now, IST)
        if nse_day_off(ist) or not self.cfg.get("enabled"):
            return 0
        if not self.lock.acquire(timeout=1.0):
            return 0
        done = 0
        try:
            if self.state.get("day") != ist.date().isoformat():
                return 0
            open_ids = set(self.deps["open_ids"]())
            mine_open = [t for t in self.state["taken"] if t["id"] in open_ids and not t.get("closed_by_bot")]
            minute = ist.hour * 60 + ist.minute
            rules = {r["name"]: r for r in self._active_rules()}
            for name in due:
                s = self.state["seen"].get(name)
                if not isinstance(s, dict) or not s.get("fw_at") or now - s["fw_at"] < FRESH_RECHECK_S or name not in rules:
                    continue
                s["rk"] = True   # one look per ask (a new ask clears it)
                st = self.state["status"].setdefault(name, {})
                before = len(self.state["taken"])
                self._rechk = True
                try:
                    self._one(rules[name], name, st, now, minute, mine_open)
                except RuntimeError as exc:
                    st["why"] = "रुका: %s" % str(exc)[:120]
                    self._fstat("refused")   # B587 33e
                except Exception as exc:
                    st["why"] = "त्रुटि: %s" % type(exc).__name__
                    self._fstat("error")
                finally:
                    self._rechk = False
                self._post_fresh(st, now, len(self.state["taken"]) > before)   # B587 33f
                done += 1
                self._fstat("fresh_recheck")
                if len(self.state["taken"]) > before:
                    try:
                        sp = self.deps["spot"](name)
                        if isinstance(sp, (int, float)) and sp > 0:
                            self._tape_row(name, st, now, sp, True)
                    except Exception:
                        pass
            if done:
                self._save()
        finally:
            self.lock.release()
        return done

    def fast_manage(self):
        """B391 (owner 4 Dec): while a bot trade is open its management (advice exit, trail, add/average follow-up, waiting-order ladder, stops to cost) must not wait for the
        20 s full cycle. Called every ~3 s by the gateway: touches ONLY trades that are already open/waiting - never looks for a new entry."""
        now = self.clock()
        ist = datetime.fromtimestamp(now, IST)
        if nse_day_off(ist) or not self.cfg.get("enabled"):
            return False
        if not self.lock.acquire(timeout=1.0):
            return False
        try:
            if self.state.get("day") != ist.date().isoformat() or not self.state.get("taken"):
                return False
            open_ids = set(self.deps["open_ids"]())
            mine_open = [t for t in self.state["taken"] if t["id"] in open_ids and not t.get("closed_by_bot")]
            if not mine_open:
                if any(w.get("kind") in PLAIN_KINDS and w.get("exit") is None for w in self.state.get("twins") or []):   # B667: the other side may run on after the real trade has ended
                    self._twin_tick(now)
                    self._duel_tick(now)
                return False
            minute = ist.hour * 60 + ist.minute
            self._morning_exit(mine_open, minute, now)
            self._eod_exit(mine_open, minute, now)
            mine_open = [t for t in mine_open if not t.get("closed_by_bot")]
            self._wait_orders(mine_open, now)
            self._manage(mine_open, now)
            self._publish_priority(mine_open, now)
            try:
                self._jtick(open_ids, now)
            except Exception:
                pass
            return True
        finally:
            self.lock.release()

    def _eod_when_off(self, minute, now):
        """B679: switching the bot off stops NEW trades only. A trade it had already opened still ends at 15:15 by the same rules as with the
        bot on (before, step() returned first and the trade stayed open overnight). Stop and target always run in the paper engine."""
        if not (15 * 60 + 15 <= minute < 15 * 60 + 35) or not self.state.get("taken"):
            return
        try:
            open_ids = set(self.deps["open_ids"]())
            mine_open = [t for t in self.state["taken"] if t["id"] in open_ids]
            if mine_open:
                self._eod_exit(mine_open, minute, now)
                self._save()
        except Exception:
            return

    def _eod_exit(self, mine_open, minute, now):
        """B388: with carry-forward OFF the bot's own trades never stay overnight - from 15:15 every open one is closed at the last price,
        and a trade carried over from an earlier day is closed at the first cycle of the next session. With carry-forward ON (default) only waiting orders are dropped."""
        eod = minute >= 15 * 60 + 15
        carry = self.cfg.get("carry", True)   # owner 4 Dec 09:23: a filled trade may carry forward to the next day (default ON); only the waiting orders are dropped at 15:15
        for t in mine_open:
            filled_open = not (t.get("wait") and not t.get("filled"))
            try:
                _pp = (self.deps.get("position")(t["id"]) or (None, None))[0] if self.deps.get("position") else None
            except Exception:
                _pp = None
            _own = _pp.get("carry") if isinstance(_pp, dict) else None   # B397: this trade's own choice wins over the bot-wide switch
            _carry = False if t.get("exp") else (_own if isinstance(_own, bool) else carry)   # B503: experiment trades are always closed at 15:15 (clean daily count)
            if t.get("closed_by_bot") or not (eod or t.get("carried")) or (_carry and filled_open):
                continue
            try:
                if t.get("wait") and not t.get("filled") and self.deps.get("cancel_pending"):
                    if self.deps["cancel_pending"](t["id"], "BOT_EOD"):
                        t["closed_by_bot"] = True
                        self._log("%s: प्रतीक्षा-ऑर्डर दिन के अंत में रद्द" % t["name"])
                        continue
                get_pos = self.deps.get("position")
                p, px = get_pos(t["id"]) if get_pos else (None, None)
                if p and isinstance(px, (int, float)):
                    why = "BOT_SQUARE_OFF" if eod else "BOT_STALE_EXIT"
                    self._close_with(t["id"], px, why)
                    t["closed_by_bot"] = True
                    self._log("%s: %s @ %.2f" % (t["name"], "15:15 का स्क्वायर-ऑफ़" if eod else "पिछले दिन का सौदा बंद", px))
                    self._jev(t["id"], "बोट ने %s @ %.2f" % ("15:15 पर निकाला" if eod else "पिछले दिन का बचा सौदा निकाला", px))
            except Exception:
                continue

    def _direction_stable(self, name, d, now, need_s):
        """B320: record each direction flip; entry only when the direction has held >= need_s and flipped <= MAX_FLIPS_15M times in 15 min."""
        rec = self.state["flips"].setdefault(name, {"dir": d, "since": now, "flips": []})
        if rec["dir"] != d:
            rec["flips"] = [x for x in rec["flips"] if now - x <= 900] + [now]
            rec["dir"], rec["since"] = d, now
        rec["flips"] = [x for x in rec["flips"] if now - x <= 900]
        held = now - rec["since"]
        if held < need_s:
            return False, "दिशा अभी बनी है (%d सेकंड से टिकी, चाहिए %d)" % (held, need_s)
        if len(rec["flips"]) > MAX_FLIPS_15M:
            return False, "बाज़ार झूल रहा है: 15 मिनट में %d बार दिशा पलटी" % len(rec["flips"])
        return True, ""

    def _ready_check(self, today, minute, now):
        """B346: once per day at 09:16 (or the first cycle after) log whether the three indices have boxes and 5m votes, so a data gap is visible at once."""
        if minute < MORNING_FROM or minute > 9 * 60 + 40 or self.state.get("ready_day") == today:
            return
        self.state["ready_day"] = today
        parts = []
        for name in NAMES:
            try:
                box_row, scan_row = self.deps["signals"](name)
                bd, bp, bn = box_confidence(box_row)
                fd, fp, fn = filter_confidence(scan_row)
                parts.append("%s बॉक्स %d • वोट %d%s" % (name, bn, fn, "" if bn >= MIN_BOXES and fn >= MIN_VOTES else " ⚠"))
            except Exception as exc:
                parts.append("%s त्रुटि %s ⚠" % (name, type(exc).__name__))
        self._log("%02d:%02d तैयारी-जाँच: %s" % (minute // 60, minute % 60, " | ".join(parts)))

    # ---- B346: pick board (11 names: which ITM-1/2 premium is worth watching / taking now) + one-tap bot trade ----
    def _pick_names(self):
        with self.lock:
            pool = dict(self.state.get("pool") or {})
            extras = list(pool.get("extras") or []) if self._pool_cfg().get("enabled") else []
        return list(self.five_names()) or list(NAMES) + [n for n in extras if stock_ok(n)]   # B649; B712: today's five

    def _pick_row(self, name):
        row = {"n": name, "idx": name in NAMES, "st": "NO", "d": 0, "pct": None, "why": ""}
        box_row, scan_row = self.deps["signals"](name)
        bd, bp, _bn = box_confidence(box_row)
        fd, fp, _fn = filter_confidence(scan_row)
        if not bd or not fd:
            row["why"] = "आँकड़े अधूरे / बराबर"
            return row
        if bd != fd:
            row["why"] = "बॉक्स और फ़िल्टर उल्टी दिशा में"
            return row
        votes = ((scan_row or {}).get("5m") or {}).get("votes") or []
        cd, ncat, _sign = category_agreement(votes)
        side = "CE" if bd > 0 else "PE"
        row.update({"d": bd, "side": side, "cats": ncat})
        pick = self.deps["strikes"](name)
        spot = (self.deps.get("spot_loose") or self.deps["spot"])(name)   # the board is display only: a 2-minute-old quote is fine (the 10 s live rule is for real entries)
        if not pick or not spot:
            row["why"] = "कॉन्ट्रैक्ट / भाव नहीं"
            return row
        expiry, strikes = pick
        strikes = sorted(strikes)
        atm = min(strikes, key=lambda k: abs(k - spot))
        i = strikes.index(atm)
        step = -1 if side == "CE" else 1      # in-the-money side: a lower strike for a call, a higher one for a put (slower to melt)
        best = None
        for k in (1, 2):
            j = i + step * k
            if not 0 <= j < len(strikes):
                continue
            plan = self.deps["plan"](name, expiry, strikes[j], side)
            if not plan or not plan.get("ok") or not isinstance(plan.get("premium"), (int, float)):
                continue
            score = (1 if plan.get("plan") == "NOW" else 0, plan.get("rr_now") or 0.0)
            if best is None or score > best[0]:
                best = (score, k, strikes[j], plan)
        if not best:
            row["why"] = "प्लान नहीं मिला"
            return row
        _score, k, strike, plan = best
        prem = plan["premium"]
        pct = plan.get("agree_pct") or 0
        strength = (bp + fp) / 2.0
        stop, target, factor, label, _notes = context_levels(prem, plan, strength, pct)
        vix_get = self.deps.get("vix")
        skip, vfactor, _vn = vix_rule(vix_get() if vix_get else None, bd)
        tier = lot_tier(strength, pct, ncat, name not in NAMES)
        lots = max(1, int(round((min(tier, 3) if LOTS_SCALE_UP else 1) * factor * vfactor)))
        if lots < 2:
            target = min(target, round(prem * 1.15, 2))
        if TAP_RULES:   # B661: the board shows the levels a tap really places (-7% / +5%), not the advisor's own
            stop, target = round(prem * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), round(prem * (1.0 + SIMPLE_PCT / 100.0), 2)
        wait = None
        try:
            w0 = None if (NO_DEEP_WAIT or SIG_LIMIT) else (plan.get("wait") or [{}])[0].get("premium")   # B651/B658: the board never shows the advisor's deep pull-back price
            if isinstance(w0, (int, float)) and 0 < w0 < prem:
                wait = round(w0, 2)
        except (IndexError, AttributeError, TypeError):
            pass
        if skip:
            st, why = "NO", skip
        elif cd != bd:
            st, why = "NO", "4 में से %d वर्ग ही एक दिशा में" % ncat
        elif plan.get("plan") == "NOW" and pct >= 70:
            st, why = "NOW", ""
        elif plan.get("plan") in ("NOW", "WAIT") and pct >= 55:
            st, why = "WAIT", ("सलाह कमज़ोर (%d%%)" % pct) if NO_DEEP_WAIT else plan.get("text", "")   # B658: no "रुकिए / पुलबैक पर प्रीमियम ..." text - there is no waiting price any more
        else:
            st, why = "NO", plan.get("text", "") or "सलाह कमज़ोर"
        row.update({"st": st, "pct": int(pct), "why": why[:90], "exp": expiry, "strike": strike, "step": k, "prem": round(prem, 2),
                    "lots": lots, "stop": round(stop, 2), "target": round(target, 2), "wait": wait, "label": label, "strength": round(strength)})
        return row

    def picks_refresh(self):
        """Recompute the board at most once a minute, market hours only. Never trades. Called from the bot loop after step()."""
        now = self.clock()
        ist = datetime.fromtimestamp(now, IST)
        minute = ist.hour * 60 + ist.minute
        if nse_day_off(ist) or not (9 * 60 + 15 <= minute <= 15 * 60 + 30):
            return
        if now - getattr(self, "_picks_last", 0.0) < PICK_EVERY_S:
            return
        self._picks_last = now
        rows = []
        for n in self._pick_names():
            try:
                rows.append(self._pick_row(n))
            except Exception as exc:
                rows.append({"n": n, "idx": n in NAMES, "st": "NO", "d": 0, "pct": None, "why": "त्रुटि " + type(exc).__name__})
        order = {"NOW": 0, "WAIT": 1, "NO": 2}
        rows.sort(key=lambda r: (order.get(r["st"], 2), -(r.get("pct") or 0)))
        with self.lock:
            self.state["picks"] = {"at": int(now), "rows": rows}

    def picks_payload(self):
        if not self.lock.acquire(timeout=READ_WAIT_S):   # B644
            return self._rc.get("picks")
        try:
            pk = dict(self.state.get("picks") or {})
            opened = {t["name"] for t in self._open_mine()}
        finally:
            self.lock.release()
        rows = [dict(r, open=r["n"] in opened) for r in pk.get("rows") or []]
        out_ = {"at": pk.get("at"), "rows": rows, "now_n": sum(1 for r in rows if r["st"] == "NOW"),
                "wait_n": sum(1 for r in rows if r["st"] == "WAIT"), "no_n": sum(1 for r in rows if r["st"] == "NO")}
        self._rc["picks"] = out_
        return out_

    def take_pick(self, name, mode=None):
        """One tap on the board: the bot opens this row's trade with ITS sizing / stop / target and then manages and exits it like its own trades (paper only)."""
        now = self.clock()
        with self.lock:
            if not self.cfg["enabled"]:
                raise ValueError("ऑटो-बॉट बंद है: पहले चालू कीजिए (वरना सौदे को कोई संभालेगा नहीं)")
            pk = self.state.get("picks") or {}
            row = next((r for r in pk.get("rows") or [] if r.get("n") == name), None)
            if not row or now - (pk.get("at") or 0) > PICK_FRESH_S:
                raise ValueError("बोर्ड पुराना है, कुछ सेकंड बाद फिर दबाइए")
            if row.get("st") not in ("NOW", "WAIT") or not row.get("strike"):
                raise ValueError("इस नाम पर अभी सौदा लायक नहीं: %s" % (row.get("why") or "संकेत कमज़ोर"))
            mine_open = self._open_mine()
            if any(t["name"] == name for t in mine_open):
                raise ValueError("इस नाम का सौदा पहले से खुला है")
            if len(mine_open) >= self._max_open():
                raise ValueError("एक साथ %d सौदे खुले हैं" % self._max_open())
            if TAP_RULES:   # B588 (owner 15 Dec "पूरा 27"): a board tap follows the bot's own limits
                _same = sum(1 for t in mine_open if t.get("side") == row["side"])
                if _same >= SAME_DIR_MAX:
                    raise ValueError("एक ही दिशा (%s) के %d सौदे पहले से खुले/रुके — बोट का नियम, और नहीं" % ("तेज़ी" if row["side"] == "CE" else "मंदी", _same))
            lots = int(row["lots"])
            partial = None if (PLAIN_EXITS and TAP_RULES) else (50.0 if lots >= 2 else None)   # B652: no half booking
            # B435 (owner 07 Dec): a WAIT row (or the owner's 'रुककर लें') is a WAITING order at the board's pull-back price, not an instant buy;
            # 'now' buys at once. No mode = follow the board's own advice.
            stop_px, target_px, wait_px = row["stop"], row["target"], None
            _sig_tap = False
            _want_wait = False if (NO_DEEP_WAIT or SIG_LIMIT) else ((mode == "wait") or (mode is None and row.get("st") == "WAIT"))   # B658: a tap never waits at the board's pull-back price (an older app's "रुककर लें" buys at the market too)   # B651: no deep pull-back price; the tap is ordered SIG_OFF_RS under the live premium
            try:
                _w, _pr = float(row.get("wait") or 0), float(row.get("prem") or 0)
            except (TypeError, ValueError):
                _w = _pr = 0.0
            if _want_wait and mode != "now" and 0 < _w < _pr:
                _k = _w / _pr
                wait_px, stop_px, target_px = round(_w, 2), round(float(row["stop"]) * _k, 2), round(float(row["target"]) * _k, 2)
            _live = None
            if TAP_RULES:   # B588 27: levels from the LIVE premium (15 Dec: LT showed 81 on the board, filled at 92.6 with a stop from 81), +-SIMPLE_PCT like the bot's trades
                if wait_px is not None and sum(1 for t in mine_open if t.get("wait") and not t.get("filled")) >= WAIT_MAX_PENDING:
                    raise ValueError("%d रुके ऑर्डर पहले से हैं — बोट का नियम; \"अभी लें\" दबाएँ या कोई रुका ऑर्डर हटाएँ" % WAIT_MAX_PENDING)
                try:
                    _pl = self.deps["plan"](name, row["exp"], row["strike"], row["side"]) if self.deps.get("plan") else None
                    _lv = float((_pl or {}).get("premium") or 0) if (_pl or {}).get("ok") else 0.0
                except Exception:
                    _lv = 0.0
                if _lv <= 0:
                    raise ValueError("इस नाम का लाइव भाव अभी नहीं मिला — कुछ सेकंड बाद फिर दबाइए")
                _live = round(_lv, 2)
                if wait_px is not None:
                    wait_px = round(_live * (_w / _pr), 2)   # the board's dip, measured from the live premium
                elif SIG_LIMIT and self.deps.get("cancel_pending") and _live - SIG_OFF_RS > 0:
                    wait_px, _sig_tap = round(_live - SIG_OFF_RS, 2), True   # B651: live 100 -> order 98
                _base = wait_px if wait_px is not None else _live
                stop_px, target_px = round(_base * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), round(_base * (1.0 + SIMPLE_PCT / 100.0), 2)   # B652: 7% / 5%
            if wait_px is not None:
                pos = self.deps["open"](name, row["exp"], row["strike"], row["side"], lots, stop_px, target_px, partial, limit=wait_px)
            else:
                pos = self.deps["open"](name, row["exp"], row["strike"], row["side"], lots, stop_px, target_px, partial)
                try:   # B588 27: the paper fill can differ from the live quote a moment earlier - levels follow the real entry
                    _ent = float((pos or {}).get("entry") or 0)
                    if TAP_RULES and _ent > 0 and self.deps.get("edit_levels") and abs(_ent - (_live or _ent)) > 0.005 * _ent:
                        stop_px, target_px = round(_ent * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), round(_ent * (1.0 + SIMPLE_PCT / 100.0), 2)
                        self.deps["edit_levels"](pos["id"], {"stop": stop_px, "target": target_px})
                    if TAP_RULES and _ent > 0:
                        _live = _ent
                except Exception:
                    pass
            self.state["taken"].append({"id": pos["id"], "name": name, "t": int(now), "side": row["side"], "strike": row["strike"],
                                        "exit_by": None, "morning": False, "picked": True,
                                        **({"wait": True, "filled": False, "ref": round(_live if _sig_tap else _pr, 2)} if wait_px is not None else {}),
                                        **({"sig": 1} if _sig_tap else {})})
            if _sig_tap:
                self._fstat("sig_place")
                self._ms_add(pos, name, row["exp"], row["strike"], row["side"], _live, now)
            if PLAIN_EXITS and TAP_RULES and self.deps.get("tag"):   # B661 (owner 22 Dec "हाँ"): a board trade ends at its own +5% / -7% too (untagged = stop lifted, target doubled)
                try:
                    self.deps["tag"](pos["id"], "सीधा")
                    self.state["taken"][-1]["plain"] = 1
                except Exception:
                    pass
            self.state["last_trade"][name] = now
            _epx = wait_px if wait_px is not None else (_live or row["prem"])
            try:
                self._jopen(pos, name, row["side"], row["strike"], lots, _epx, stop_px, target_px, partial,
                            "हाथ से चुना (बोर्ड)", {"box": row.get("strength"), "filter": row.get("strength"), "cats": row.get("cats"),
                                                  "advisor": row.get("pct"), "notes": ["बोर्ड से एक टैप: %s ITM-%s" % (row["side"], row.get("step"))]}, now)
            except Exception:
                pass
            self._log("%s %g %s %dलॉट @%.2f स्टॉप %.2f टारगेट %.2f [बोर्ड से चुना, सलाहकार %s%%]" % (
                name, row["strike"], row["side"], lots, _epx, stop_px, target_px, row.get("pct")))
            self._save()
        return {"ok": True, "name": name, "strike": row["strike"], "side": row["side"], "lots": lots, "stop": stop_px, "target": target_px, "wait": wait_px, **({"sig": _live} if _sig_tap else {})}

    # ---- one cycle ----
    def step(self):
        now = self.clock()
        ist = datetime.fromtimestamp(now, IST)
        today = ist.date().isoformat()
        with self.lock:
            if self.state["day"] != today:
                carried = []
                try:   # B388: a bot trade still open at the day change must stay managed (it used to be forgotten and showed up as a 'manual' order nobody closed)
                    live = set(self.deps["open_ids"]())
                    for t in self.state.get("taken", []):
                        if t.get("id") in live and not t.get("closed_by_bot"):
                            t["carried"] = True
                            carried.append(t)
                except Exception:
                    carried = []
                self.state.update({"day": today, "taken": carried, "seen": {}, "last_trade": {}, "last_exit": {}, "status": {}, "flips": {}, "pool": {}})
                self.pool_hist, self._pool_open, self._pool_last = {}, {}, 0.0
            try:
                self._night_step(now, ist.hour * 60 + ist.minute)   # B485: night mode of the pool engine (also at weekends: the data is the same)
            except Exception:
                pass
            try:
                day_off = nse_day_off(ist)   # B702: a listed NSE holiday is a day off like a Sunday (25 Dec: the bot scanned the old prices all day; it could not trade)
                if not day_off:
                    self._scout_step(now, ist.hour * 60 + ist.minute)   # data collection runs even when the bot itself is switched off
                    self._odr_tick(now, ist.hour * 60 + ist.minute)   # B654: day range of each traded name's morning ATM CE / PE (records only)
                    self._pool_step(now, ist.hour * 60 + ist.minute, self._open_mine())
            except Exception:
                pass
            if not self.cfg["enabled"] and not nse_day_off(ist):
                self._eod_when_off(ist.hour * 60 + ist.minute, now)
            if not self.cfg["enabled"] or nse_day_off(ist):
                return
            minute = ist.hour * 60 + ist.minute
            try:
                self._ready_check(today, minute, now)
            except Exception:
                pass
            try:
                open_ids = set(self.deps["open_ids"]())
            except Exception:
                return
            for t in self.state["taken"]:     # B326: the 15-minute pause counts from the EXIT too (HDFCLIFE was re-bought one minute after its time-stop exit)
                if t["id"] in open_ids:
                    t["seen_open"] = True
                elif t.get("seen_open") and not t.get("exit_seen"):
                    t["exit_seen"] = True
                    self.state["last_trade"][t["name"]] = now
                    self.state.setdefault("last_exit", {})[t["name"]] = {"side": t.get("side"), "t": now}   # B415
            for t in self.state["taken"]:   # B388: a trade the bot had written off (wait order 'cancelled') that is in fact OPEN is taken back under management
                if t.get("closed_by_bot") and t["id"] in open_ids and self.deps.get("position"):
                    try:
                        pp, _px = self.deps["position"](t["id"])
                    except Exception:
                        pp = None
                    if pp:
                        t["closed_by_bot"] = False
                        t["filled"] = True
                        self._log("%s: भूला हुआ खुला सौदा वापस सँभाला" % t["name"])
                        self._jev(t["id"], "बोट ने भूला हुआ खुला सौदा वापस अपने प्रबंधन में लिया")
            mine_open = [t for t in self.state["taken"] if t["id"] in open_ids]
            self._morning_exit(mine_open, minute, now)
            self._eod_exit(mine_open, minute, now)
            mine_open = [t for t in mine_open if not t.get("closed_by_bot")]
            self._wait_orders(mine_open, now)
            self._manage(mine_open, now)
            self._publish_priority(mine_open, now)
            try:
                self._jtick(open_ids, now)
            except Exception:
                pass
            self.night_step(now)   # B712
            try:
                self._chain_stop(now)   # B711
            except Exception:
                pass
            rules_now = self._active_rules()
            keep = {r["name"] for r in rules_now} | {t["name"] for t in mine_open}
            for stale in [k for k in self.state["status"] if k not in keep]:   # B332: a name that left the pool must not keep an old 'एक साथ N सौदे खुले'
                self.state["status"].pop(stale, None)
            for rule in rules_now:
                name = rule["name"]
                st = self.state["status"].setdefault(name, {})
                try:
                    before = len(self.state["taken"])
                    try:
                        self._one(rule, name, st, now, minute, self._old4_open(mine_open) if rule.get("rec") else mine_open)
                        if rule.get("rec") and not str(st.get("why") or "").startswith("सिर्फ़ रिकॉर्ड"):
                            st["why"] = "सिर्फ़ रिकॉर्ड: %s" % (st.get("why") or "-")
                    finally:
                        self._post_fresh(st, now, len(self.state["taken"]) > before)   # B587 33f
                        spot_ = None
                        try:
                            spot_ = self.deps["spot"](name)
                        except Exception:
                            pass
                        if isinstance(spot_, (int, float)) and spot_ > 0:
                            self._tape_row(name, st, now, spot_, len(self.state["taken"]) > before)
                            self._watch_moves(name, spot_, now, st, mine_open)
                except RuntimeError as exc:   # the paper engine refused (daily loss limit, closed market, ...): shown, retried next cycle
                    st["why"] = "रुका: %s" % str(exc)[:120]
                    self._fstat("refused")   # B587 33e (owner 15 Dec): engine refusals counted in the G line
                    self._log("%s: %s" % (name, st["why"]))
                except Exception as exc:    # one bad cycle never stops the loop
                    st["why"] = "त्रुटि: %s" % type(exc).__name__
                    self._fstat("error")
            try:
                prices = {}
                for rule in self._active_rules():
                    v = self.deps["spot"](rule["name"])
                    if isinstance(v, (int, float)):
                        prices[rule["name"]] = v
                self._tape_resolve(prices, now)
                self._bp_resolve(now)   # B680
                self._tape_save(now)
            except Exception:
                pass
            self._save()

    # ---- B710: the owner's stop for the rest of the day ----
    def held(self, now=None):
        """Today's stop ({"d", "t", "net"}) or None. It is bound to the date, so it ends by itself with the day."""
        fn = self.deps.get("hold_all")   # B726: Home's one button over every rule; it stays until the owner takes it back, whatever the day
        if fn:
            try:
                v = fn()
                if v.get("on"):
                    return {"d": datetime.fromtimestamp(now or self.clock(), IST).date().isoformat(), "t": int(v.get("at") or now or self.clock()), "net": None, "why": "ALL"}
            except Exception:
                pass
        h = self.state.get("hold")
        return h if isinstance(h, dict) and h.get("d") == datetime.fromtimestamp(now or self.clock(), IST).date().isoformat() else None

    def _stop_day(self, now, why=None, net=None):
        """Under the lock: today's stop, by the owner's press or (why "3L") by the third loss of a 1-3-6 chain."""
        if net is None:
            try:   # the day's result at that moment, counted as on Home
                net = self.deps["day_total"]() if self.deps.get("day_total") else None
            except Exception:
                net = None
        net = round(float(net)) if isinstance(net, (int, float)) and not isinstance(net, bool) and net == net else None
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        self.state["hold"] = {"d": day, "t": int(now), "net": net, **({"why": why} if why else {})}
        self.state["holds"] = (self.state.get("holds") or [])[-199:] + [{"d": day, "t": int(now), "on": True, "net": net, **({"why": why} if why else {})}]   # which days were cut short, for the studies
        self._log("1-3-6 में लगातार 3 हार: आज नए सौदे नहीं" if why == "3L" else "आज के लिए रोका: नए सौदे नहीं")
        self._drop_waiting()

    def drop_waiting(self):
        """B726: the one button over every rule was pressed."""
        with self.lock:
            self._drop_waiting()
            self._save()

    def _drop_waiting(self):
        if self.deps.get("cancel_pending"):   # an order still waiting for its price would be a new trade
            for t in self.state["taken"]:
                if t.get("wait") and not t.get("filled") and not t.get("closed_by_bot"):
                    try:
                        if self.deps["cancel_pending"](t["id"], "BOT_HOLD"):
                            t["closed_by_bot"] = True
                    except Exception:
                        pass

    def _free(self, now):
        """Under the lock: takes trades again. A chain that was lost before this moment never stops the day a second time; after a "3L" stop the count begins anew at 1 lot."""
        h = self.held(now) or {}
        self.state["hold"], self.state["hold_free"] = None, int(now)
        if h.get("why") == "3L":
            self.state["l136_from"] = int(now)
        self.state["holds"] = (self.state.get("holds") or [])[-199:] + [{"d": h.get("d"), "t": int(now), "on": False}]
        self._log("फिर चालू: नए सौदे लेगा")

    def _chain_stop(self, now):
        """B711 (owner 29 Dec 11:36 "हाँ, बनवा दो", 21:23 "बाकी भी सुधार लगा दें"): three losses in a row = no new trade today. A loss is what the count itself calls one (net 0 or
        less after costs), and with B712's rule every closed trade is counted, whatever its lots; with the older rule it is the lost third trade of a chain.
        Read from the journal, so a restart in between changes nothing. A third loss from before "फिर चालू करें" never stops the day again."""
        if self.cfg.get("stop3", True) is not True or not self._step_ok() or self.held(now):
            return self.held(now)
        day0 = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        since, free, rows = max(day0, self.state.get("l136_from") or 0), self.state.get("hold_free") or 0, self._step_rows(now)
        if self.cfg.get("count136", True):
            lost = step_thirds(rows, since)
        else:
            lost = [r["x"][0] for r in rows if r["k"] >= len(STEP_LOTS) and r["t"] >= day0 and r["x"] is not None and isinstance(r["x"][1], (int, float)) and r["x"][1] <= 0 and r["x"][0] > since]
        if any(x > free for x in lost):
            self._stop_day(now, "3L")
        return self.held(now)

    def set_hold(self, on):
        """B710 (owner 29 Dec 11:08 "आदमी उसको स्टॉप कर दे कि दूसरा कोई सौदा नहीं ले"): no NEW trade of the bot's own today. Open trades keep their stop, target and
        15:15; the switch on the Options page is not touched and stays the stronger one. Saved at once, so a restart keeps it."""
        if not isinstance(on, bool):
            raise ValueError("रोकें / चालू सही नहीं")
        with self.lock:
            now = self.clock()
            if not self.cfg["enabled"]:
                raise ValueError("ऑटो-बोट ऑप्शन पेज से बंद है")
            cur = self.held(now)
            if cur and cur.get("why") == "ALL":
                raise ValueError("होम के ऊपर के बटन से सब रुके हैं, वहीं से चालू करें")
            if on != bool(cur):
                self._stop_day(now) if on else self._free(now)
                self._save()
        return self.hold_view()

    def hold_view(self):
        """For Home, without the lock: is the bot on, does it still take trades at this hour, today's stop, and what it would have done after it (record only)."""
        now = self.clock()
        ist = datetime.fromtimestamp(now, IST)
        h = self.held(now)
        out = {"on": bool(self.cfg.get("enabled")), "hours": bool(not nse_day_off(ist) and ist.hour * 60 + ist.minute < 15 * 60 + 15), "held": {"t": h["t"], "net": h.get("net"), **({"why": h["why"]} if h.get("why") else {})} if h else None}
        ws = [w for w in list(self.state.get("twins") or []) if w.get("kind") == "HD" and w.get("entry") and datetime.fromtimestamp(w["t"], IST).date() == ist.date()]
        if ws:
            done = [w["exit"]["pnl"] for w in ws if isinstance((w.get("exit") or {}).get("pnl"), (int, float))]
            out["after"] = {"n": len(ws), "open": len(ws) - len(done), "net": round(sum(done))}
        return out

    def _hold_record(self, name, expiry, strike, side, plan, minute, mine_open, now):
        """The trade the bot would have taken after the owner's stop: 1 lot, the market price, the real stop / target, Rs 50. At most what the bot itself could hold. Record only."""
        try:
            run = [w for w in self.state.get("twins") or [] if w.get("kind") == "HD" and w.get("exit") is None]
            last = next((w for w in reversed(self.state.get("twins") or []) if w.get("kind") == "HD" and w.get("name") == name and w.get("exit") is not None), None)
            ids = {m.get("id") for m in mine_open}
            same = sum(1 for w in run if w.get("side") == side) + sum(1 for t in self.state["taken"] if t.get("id") in ids and t.get("side") == side)
            if any(w.get("name") == name for w in run) or same >= SAME_DIR_MAX or len(run) + len(ids) >= self._max_open() or (last and now - last["exit"]["t"] < 60):
                return
            c = self.deps["contract"](name, expiry, strike, side)
            wid = "hd-%s-%s-%d" % (name, side, int(now))
            self.deps["watch_raw"]("twin:%s" % wid, c["seg"], c["sid"], 8 * 3600)
            self._twin_add({"id": wid, "kind": "HD", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now), "qty": int(plan.get("lot_size") or c.get("lot") or 1),
                            "seg": str(c["seg"]), "sid": str(c["sid"]), "sigp": plan.get("premium")})
        except Exception:
            pass

    # ---- B709: the owner's 1-3-6 lots ----
    def _step_ok(self):
        """The bigger lots exist on paper only: without the gateway's own word that its order engine is the paper one there is no chain at all."""
        fn = self.deps.get("paper_only")
        try:
            return bool(STEP_LOTS_ON and self.cfg.get("lots136", True) and callable(fn) and fn() is True)
        except Exception:
            return False

    def _step_rows(self, now):
        """The bot's own trades of the day out of the journal (board taps left out); a raised trade that is still open counts whatever its day."""
        day, out, info = datetime.fromtimestamp(now, IST).date(), [], self.deps.get("closed_info")
        for j in self.state.get("journal") or []:
            st = j.get("st") or {}
            today = datetime.fromtimestamp(j["t"], IST).date() == day
            if _is_tap(j) or not (today or ((st.get("k") or 1) > 1 and j.get("exit") is None)):
                continue
            ex = j.get("exit")
            if ex is None and info:   # closed a moment ago, not yet written into the journal
                try:
                    c = info(j["id"])
                except Exception:
                    c = None
                ex = {"t": int(c.get("closed_at") or now), "pnl": c.get("pnl")} if c else None
            out.append({"id": j["id"], "t": j["t"], "k": st.get("k") or 1, "c": st.get("c"), "x": None if ex is None else (ex.get("t") or now, real_pnl(ex))})
        return out

    def _step_plan(self, now):
        """{"k": step 1-3 of the next trade, "c": chain id, "from": the loss that starts it, "busy": the chain whose raised trade is open}, or None (switched off / not paper)."""
        if not self._step_ok():
            return None
        day0 = datetime.fromtimestamp(now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        rows = self._step_rows(now)
        if self.cfg.get("count136", True):   # B712
            return step_count(rows, max(day0, self.state.get("l136_from") or 0))
        p = step_state(rows, max(day0, self.state.get("l136_from") or 0))
        if p["k"] > 1 and not p.get("c"):
            p["c"] = "%s-%d" % (datetime.fromtimestamp(now, IST).strftime("%d%m"), 1 + len({r["c"] for r in rows if r["c"]}))
        return p

    def _step_view(self, now):
        """For the phone and the report: is it on, and what the next trade takes. Never raises."""
        try:
            p = self._step_plan(now)
            return {"on": p is not None, "next": STEP_LOTS[p["k"] - 1] if p else 1, "busy": bool((p or {}).get("busy")), **({"all": 1, "lost": p["n"]} if p and p.get("all") else {})}
        except Exception:
            return {"on": False, "next": 1, "busy": False}

    def loss_streak(self):
        """B320 (owner 02 Dec): consecutive CLOSED losing trades today, newest first (a win or a still-open trade ends the count)."""
        res = self.deps.get("result")
        if not res:
            return 0
        n = 0
        for t in reversed(self.state["taken"]):
            try:
                pnl = res(t["id"])
            except Exception:
                return n
            if pnl is None:
                continue          # still open: not a result yet
            if pnl < 0:
                n += 1
            else:
                break
        return n

    def _one(self, rule, name, st, now, minute, mine_open):
        if ENTRY_FROM and minute < _hhmm(ENTRY_FROM, 0):   # B555 (owner 14 Dec): the first 15 minutes are left alone
            st["why"] = "%s से पहले नया सौदा नहीं" % ENTRY_FROM
            self.state["seen"].pop(name, None)
            return
        morn = self.cfg.get("morning") or {}
        in_morning = bool(morn.get("enabled")) and min(_hhmm(morn.get("start"), MORNING_FROM), MORNING_FROM) <= minute < _hhmm(morn.get("last_entry"), 0)
        if not in_morning and not (_hhmm(rule["start"], 0) <= minute < _hhmm(rule["end"], 0)):
            st["why"] = "समय-सीमा के बाहर (%s–%s)" % (rule["start"], rule["end"])
            self.state["seen"].pop(name, None)
            return
        if len(self.state["taken"]) >= self.cfg["max_day"]:
            st["why"] = "आज के %d सौदे पूरे" % self.cfg["max_day"]
            return
        if len(mine_open) >= self._max_open():
            st["why"] = "एक साथ %d सौदे खुले" % self._max_open()
            return
        if any(t["name"] == name for t in mine_open):
            st["why"] = "इस नाम का सौदा पहले से खुला"
            return
        try:
            if SHADOW_VOTE and not self._rechk and _alt_on_now(now):
                self._shadow_vote(name, now)   # B539: weighted-vote paper track (records only)
        except Exception:
            pass
        _rg = self._regime(now)
        _mv = _rg.get("move_pct")
        _tday = (1 if _mv > 0 else -1) if (TREND_REAL and int(_rg.get("level") or 0) >= 2 and isinstance(_mv, (int, float)) and abs(_mv) >= TREND_PCT) else 0   # B538 (owner 12 Dec, test): a one-sided NIFTY day in the safe zone allows trades WITH NIFTY's direction only
        if int(_rg.get("level") or 0) >= 2 and not _tday:      # B394: a wild NIFTY day - the safe zone: no new trade until the market is calm again
            try:   # B522: the safe zone blocks exactly the one-sided trend days - still record the straight trend shadow (paper only) before returning
                if _alt_on_now(now) and not self._rechk:
                    _br, _sr = self.deps["signals"](name)
                    _bd, _bp, _ = box_confidence(_br)
                    _fd, _fp, _ = filter_confidence(_sr)
                    if _bd and _bd == _fd and _bp >= rule["min_box"] and _fp >= rule["min_filter"]:
                        self._shadow_trend(name, _bd, now)
            except Exception:
                pass
            st["why"] = "सुरक्षित क्षेत्र: आज NIFTY की बड़ी चाल (सबसे बड़ा स्विंग %.2f%%, दिन की चाल %.1f%%) — नया सौदा नहीं" % (_rg.get("max_swing", 0), _rg.get("range_pct", 0))
            self.state["seen"].pop(name, None)
            return
        age_get = self.deps.get("age")
        if age_get:
            try:
                age = age_get(name)
            except Exception:
                age = None
            if isinstance(age, (int, float)) and age > STALE_S:
                st["why"] = "आँकड़े पुराने (%d सेकंड) — लाइव नहीं, सौदा नहीं" % age
                self.stale_hold(name, now)
                self.state["seen"].pop(name, None)
                return
        box_row, scan_row = self.deps["signals"](name)
        _lb = (box_row or {}).get("last_bar")
        if LAST_BAR_MAX_S > 0 and type(_lb) in (int, float) and now - (_lb + 60) > LAST_BAR_MAX_S:   # B554: the boxes/votes were built on old candles (e.g. the last session's, before today's first fetch)
            st["why"] = "कैंडल पुरानी (आख़िरी 1-मिनट कैंडल %d सेकंड पहले) — आज की कैंडल आने तक सौदा नहीं" % int(now - _lb - 60)
            self.stale_hold(name, now)
            self.state["seen"].pop(name, None)
            return
        bd, bp, bn = box_confidence(box_row)
        fd, fp, fn = filter_confidence(scan_row)
        st.update({"box": bp, "box_dir": bd, "boxes": bn, "filter": fp, "filter_dir": fd, "votes": fn, "at": int(now), "bx": self._bx_with_d(box_leans(box_row), name)})
        _wvon = wv_engine.on(now)   # B617 (owner 18 Dec "15 सुधार"): from 21 Dec the accuracy-weighted vote decides; the old 3-of-4 path stays as the twin
        if _wvon:
            _wr = self._wv_gate(name, st, now, minute, rule, box_row, scan_row, bd, bp, fd, fp, in_morning)
            if _wr is None:
                self.state["seen"].pop(name, None)
                return
            bd, ncat, is_stock = _wr, st.get("cats"), name not in NAMES
            stable, why_unstable = self._direction_stable(name, bd, now, MORNING_STABLE_S if in_morning else STABLE_S)
            if not stable:
                st["why"] = why_unstable
                self.state["seen"].pop(name, None)
                return
            seen = self.state["seen"].get(name) or {"dir": bd, "n": 0}
            if seen["dir"] != bd:
                seen = {"dir": bd, "n": 0}
            seen["n"] += 1
            self.state["seen"][name] = seen
        else:
            if not bd or not fd:
                st["why"] = "आँकड़े अधूरे / बराबर (बॉक्स %d, फ़िल्टर वोट %d)" % (bn, fn)
                self.state["seen"].pop(name, None)
                return
            if bd != fd:
                st["why"] = "बॉक्स और फ़िल्टर उल्टी दिशा में"
                self.state["seen"].pop(name, None)
                return
            cd, ncat, _sign = category_agreement(bot_votes(((scan_row or {}).get("5m") or {}).get("votes")))
            st["cats"] = ncat
            if cd != bd:
                st["why"] = "4 में से केवल %d वर्ग एक दिशा में (चाहिए 3)" % ncat
                self.state["seen"].pop(name, None)
                return
            need_box = max(rule["min_box"], float(morn.get("min_box", 80))) if in_morning else rule["min_box"]
            need_flt = max(rule["min_filter"], float(morn.get("min_filter", 80))) if in_morning else rule["min_filter"]
            is_stock = name not in NAMES
            if is_stock and not in_morning:   # B325 experiment (owner 02 Dec): shares' boxes are thinner (F/N/O often empty) -> box 60 / filter 80, with the 3-of-4 categories gate unchanged
                need_box, need_flt = STOCK_MIN_BOX, STOCK_MIN_FILTER
            stable, why_unstable = self._direction_stable(name, bd, now, MORNING_STABLE_S if in_morning else STABLE_S)
            if bp < need_box or fp < need_flt:
                st["why"] = "भरोसा कम: बॉक्स %.0f%% (चाहिए %.0f), फ़िल्टर %.0f%% (चाहिए %.0f)%s" % (bp, need_box, fp, need_flt, " • सुबह की खिड़की" if in_morning else "")
                self.state["seen"].pop(name, None)
                return
            try:
                if _alt_on_now(now) and not self._rechk:
                    self._shadow_instant(name, bd, now)   # B519: instant shadows (no stability / confirmation wait)
            except Exception:
                pass
            try:
                if _alt_on_now(now) and not self._rechk:
                    self._shadow_trend(name, bd, now)   # B522: trend-day straight shadow (records only)
                    self._shadow_pullback(name, bd, now)   # B558: pullback-then-entry shadow (records only)
            except Exception:
                pass
            if not stable:
                st["why"] = why_unstable
                self.state["seen"].pop(name, None)
                return
            seen = self.state["seen"].get(name) or {"dir": bd, "n": 0}
            if seen["dir"] != bd:
                seen = {"dir": bd, "n": 0}
            seen["n"] += 1
            self.state["seen"][name] = seen
            if seen["n"] < CONFIRM_CYCLES:
                st["why"] = "शर्त पूरी, पुष्टि %d/%d" % (seen["n"], CONFIRM_CYCLES)
                return
        _gb = self.deps.get("day_bars")   # B457: no trade against a clean 30-minute NIFTY trend
        _exp_on = bool(INVERT_SIGNALS and ALT_FROM and datetime.fromtimestamp(now, IST).date().isoformat() >= ALT_FROM)
        if _gb and not (_exp_on and not REAL_STRAIGHT):   # B533: straight real trades are judged by the trend gate again   # B507 (owner 10 Dec): in the experiment the signal is inverted, so a signal against a clean trend becomes a trade WITH it - the gate must not block those
            _side = "CE" if bd > 0 else "PE"
            try:   # B588 33d (owner 15 Dec "अभी बदलो"): each name is judged by its OWN 30-minute trend, not NIFTY's
                _own = _gb(name)
                _tg = trend_gate(_own, _side, label=name) if trend_ready(_own) else None
                _tgn = trend_gate(_gb("NIFTY"), _side)   # the old NIFTY rule, now shadow-counted only
                if not trend_ready(_own):   # too few of the name's own minutes today: keep the old NIFTY rule so the protection never drops
                    _tg = _tgn
                    if _tgn:
                        self._fstat("trend_nf", name)
                elif _tgn and not _tg:
                    self._fstat("tg_old_only", name)   # the old rule would have blocked this; it passes now
                    st["tgn"] = int(now)
                elif _tg and not _tgn:
                    self._fstat("tg_new_only", name)
            except Exception:
                _tg = None
            if _tg:
                st["why"] = _tg
                self._fstat("trend_block", name)
                self.state["seen"].pop(name, None)
                return
        if _tday and bd != _tday:   # B538: on a trend day only NIFTY's own direction
            st["why"] = "रुझान-दिन (NIFTY खुले से %+.2f%%): सिर्फ़ %s के सौदे" % (_mv, "तेज़ी" if _tday > 0 else "मंदी")
            self._fstat("dir_block", name)
            self.state["seen"].pop(name, None)
            return
        if FRESH_GATE and not _wvon and self.deps.get("fresh"):   # B617: the weighted vote does not wait for a refresh
            try:
                _fa, _oa = self.deps["fresh"](name)
            except Exception:
                _fa = _oa = None
            _old = []
            if _fa is not None and _fa > FRESH_F_S:
                _old.append("F %d से." % _fa)
            if _oa is not None and _oa > FRESH_O_S:
                _old.append("O %d से." % _oa)
            _nonew = False
            if _old and FRESH_RECHECK_S > 0 and seen.get("fw_at"):   # B570: did the fetch we asked for bring anything? (a box whose age only grew = nothing new)
                _el = now - seen["fw_at"]
                _chk = [(a, a0) for a, a0, lim in ((_fa, seen.get("fa0"), FRESH_F_S), (_oa, seen.get("oa0"), FRESH_O_S)) if a is not None and a > lim]
                _nonew = bool(_chk) and all(a0 is not None and a >= a0 + _el - 3 for a, a0 in _chk)
                if _nonew:
                    self._fstat("fresh_nonew")
            if _old and not _nonew and seen.get("fw", 0) < FRESH_MAX_WAITS:
                seen["fw"] = seen.get("fw", 0) + 1
                seen["fw_at"], seen["fa0"], seen["oa0"] = now, _fa, _oa
                seen.pop("rk", None)
                try:
                    if self.deps.get("want_fresh"):
                        self.deps["want_fresh"](name)
                except Exception:
                    pass
                st["why"] = "ताज़ा डेटा मँगाया (%s पुराना) - अगली जाँच में फ़ैसला" % ", ".join(_old)
                self.stale_hold(name, now)
                return
            for _k in ("fw", "fw_at", "fa0", "oa0"):
                seen.pop(_k, None)
        if HARD_STALE_S > 0 and self.deps.get("fresh"):   # B655: a hard floor, also with the weighted vote (which skips the wait above) and after the waits ran out
            try:
                _fa2, _oa2 = self.deps["fresh"](name)
            except Exception:
                _fa2 = _oa2 = None
            _old2 = ["%s %d से." % (lab, a) for lab, a in (("F", _fa2), ("O", _oa2)) if isinstance(a, (int, float)) and a > HARD_STALE_S]
            if _old2:
                try:
                    if self.deps.get("want_fresh"):
                        self.deps["want_fresh"](name)
                except Exception:
                    pass
                st["why"] = "डेटा पुराना (%s, सीमा %d से.) — सौदा नहीं, ताज़ा डेटा मँगाया" % (", ".join(_old2), HARD_STALE_S)
                self._fstat("stale_block", name)
                return
        st["_pf"] = int(now)   # B587 33f: this name got past the fresh-data gate this turn
        side = "CE" if bd > 0 else "PE"
        gside = side   # B493: the side the signal/gates judged
        pick = self.deps["strikes"](name)
        spot = self.deps["spot"](name)
        if not pick:
            st["why"] = "कॉन्ट्रैक्ट सूची में इस नाम के ऑप्शन नहीं"
            return
        if not spot:
            st["why"] = "अंडरलाइंग का ताज़ा भाव नहीं (भाव-लेन धीमी / Dhan cooldown)"
            return
        expiry, strikes = pick
        strike = min(strikes, key=lambda k: abs(k - spot))
        vix_get = self.deps.get("vix")
        skip, vfactor, vnote = vix_rule(vix_get() if vix_get else None, bd)
        if skip:
            st["why"] = skip
            return
        _alt = bool(INVERT_SIGNALS and ALT_FROM and datetime.fromtimestamp(now, IST).date().isoformat() >= ALT_FROM)
        simple = _alt                                  # B496: simple mode = no advisor, fixed stop/target, no averaging
        inv = (False if REAL_STRAIGHT else True if ALT_ONLY_INV else int(self.state.get("alt_n") or 0) % 2 == 1) if _alt else INVERT_SIGNALS   # B503 (owner 10 Dec): from 11 Dec only inverted trades (BOTKING_ALT_ONLY_INV=0 brings back the alternation)   # B496: alternate straight / inverted
        if inv:
            side = "PE" if side == "CE" else "CE"   # B493: bought side is the opposite of the signal
        plan = self.deps["plan"](name, expiry, strike, side)
        if (not plan or not plan.get("ok")) and simple and PLAN_FALLBACK and "कम है" in str((plan or {}).get("reason") or ""):
            # B561 (owner 14 Dec 13:24, no new trade since 11:35): the simple mode never uses the advisor's levels/timing (plan is forced to NOW, fixed +-5%), but a name whose
            # candle / daily history was still thin got "प्लान नहीं मिला" and was skipped although all boxes and filters agreed. Take the live premium itself instead.
            try:
                _fc = self.deps["contract"](name, expiry, strike, side)
                if isinstance(_fc, dict) and _fc.get("seg") is not None and _fc.get("sid") is not None:
                    self.deps["watch_raw"]("plan:%s" % name, _fc["seg"], _fc["sid"], 600)
                    _fp = self.deps["px_raw"](_fc["seg"], _fc["sid"])
                    if isinstance(_fp, (int, float)) and _fp > 0:
                        plan = {"ok": True, "plan": "NOW", "premium": float(_fp), "agree_pct": 0, "ext": None, "fallback": True}
            except Exception:
                pass
        if not plan or not plan.get("ok"):
            st["why"] = "प्लान नहीं मिला: %s" % ((plan or {}).get("reason") or "अज्ञात")
            return
        _ext = plan.get("ext")
        if EXT_MAX > 0 and not inv and isinstance(_ext, (int, float)) and _ext > EXT_MAX:   # B535 (owner 12 Dec): the underlying already ran more than 3 ATR past VWAP in the trade's direction -> no chase (journal 2-11 Dec: 48 such trades, 21% won, -Rs45k)
            st["why"] = "अंडरलाइंग VWAP से %.1f ATR आगे निकल चुका (सीमा %g) — देर हो चुकी, सौदा नहीं" % (_ext, EXT_MAX)
            self._fstat("entry_block", name)
            self.state["seen"].pop(name, None)
            return
        if benched(name, now):   # B537 (owner 12 Dec): names that lost again and again sit out a few days; their paper shadows still record
            st["why"] = "कुछ दिन के लिए बाहर (%s तक) — इसके नुकसान बार-बार हुए" % BENCH_UNTIL
            self._fstat("entry_block", name)
            self.state["seen"].pop(name, None)
            return
        _bad, _bn, _bk = self._name_today_bad(name, gside, now)
        if _bad:   # B475 (owner 09 Dec): a name whose lean was wrong again and again TODAY (HDFCLIFE 0 of 6) is not bought in that direction
            st["why"] = "आज इस नाम की दिशा %d में से सिर्फ़ %d सही रही — सौदा नहीं" % (_bn, _bk)
            self._fstat("entry_block", name)
            return
        _open_ids = {m.get("id") for m in mine_open}
        _same = sum(1 for m in mine_open if m.get("side") == side) if rule.get("rec") else sum(1 for tk in self.state["taken"] if tk.get("id") in _open_ids and tk.get("side") == side)
        if _same >= (TREND_DIR_MAX if _tday else SAME_DIR_MAX):   # B538: a trend day allows TREND_DIR_MAX in its direction   # B410 (owner 4 Dec): 4-5 trades in one direction at the same minute are really one big bet - at most SAME_DIR_MAX open (or waiting) per direction
            st["why"] = "एक ही दिशा (%s) के %d सौदे पहले से खुले — और नहीं%s" % ("तेज़ी" if side == "CE" else "मंदी", _same, " (रुझान-दिन)" if _tday else "")
            self._fstat("dir_block", name)
            if not rule.get("rec"):
                self._dir_record(name, expiry, strike, side, gside, plan, minute, now)   # B667: written down only
            return
        _fv0 = self._fav_fresh(self._flow({"name": name, "side": gside}, now), now)   # B585 (owner 15 Dec): FAVOUR only on fresh futures   # B403 (owner 4 Dec): before buying, the money must not be against the trade; strongly with it -> no waiting
        if _fv0 is not None and _fv0["state"] == "ADVERSE":
            st["why"] = "पैसा उलटी दिशा में (फ्यूचर्स %s) — सौदा नहीं" % (_fv0["ev"].get("fut_state") or "-")
            self._fstat("entry_block", name)
            self.state["seen"].pop(name, None)
            return
        _lx = (self.state.get("last_exit") or {}).get(name)   # B415 (owner 07 Dec): no 15-minute clock. The same name in the OPPOSITE direction is free at once (stopped on a call, the market turns to puts -> take the put);
        _rr = bool(_lx and _lx.get("side") == side and (_fv0 is None or _fv0["state"] != "FAVOUR"))   # B658: what the old re-entry rule would have blocked
        if _rr and DIR_RECENT_BLOCK:   # the SAME direction again only while the money is with it (fresh data, FAVOUR)
            st["why"] = "इसी दिशा का सौदा अभी निकला था — पैसा साथ (FAVOUR, ताज़ा फ़्यूचर्स) दिखे तभी दोबारा%s" % (" • फ़्यूचर्स पुराना" if (_fv0 or {}).get("stale") else "")
            self._fstat("reentry_block", name)
            self.state["seen"].pop(name, None)
            return
        _flow_now = False
        if plan.get("plan") == "WAIT" and _fv0 is not None and _fv0["s"] >= 3 and (plan.get("agree_pct") or 0) >= WAIT_MIN_PCT:
            plan = dict(plan, plan="NOW")
            _flow_now = True
            self._fstat("entry_now")
        if (not _flow_now and plan.get("plan") == "WAIT" and _fv0 is not None and _fv0["state"] == "FAVOUR"   # B451 (owner 08 Dec 10:46): a strong trend never pulls back -> waiting orders missed it
                and (plan.get("agree_pct") or 0) >= WAIT_TREND_NOW_PCT and (plan.get("ext") or 0) <= WAIT_TREND_MAX_EXT):
            plan = dict(plan, plan="NOW")
            _flow_now = True
            self._fstat("entry_now")
        if (inv or simple) and plan.get("plan") != "NOW":   # B493 (owner 10 Dec): the advisor's wait/skip advice was written for the signal's own side - the inverted order is always taken at once at the live premium
            plan = dict(plan, plan="NOW")
        if (NO_DEEP_WAIT or SIG_LIMIT) and plan.get("plan") == "WAIT":   # B651/B658: the advisor's deep pull-back wait is gone - the signal is ordered SIG_OFF_RS under its premium below
            plan = dict(plan, plan="NOW")
        wait_px = None
        sig_lim = False
        if plan.get("plan") == "WAIT":   # B365: a pullback order at the advisor's own waiting premium instead of skipping the name
            try:
                w0 = float(((plan.get("wait") or [{}])[0]).get("premium"))
            except (TypeError, ValueError, IndexError, AttributeError):
                w0 = None
            npend = sum(1 for t in mine_open if t.get("wait") and not t.get("filled"))
            if (w0 and 0 < w0 < plan["premium"] and (plan.get("agree_pct") or 0) >= WAIT_MIN_PCT and npend < WAIT_MAX_PENDING
                    and self.deps.get("cancel_pending")):
                wait_px = round(max(w0, plan["premium"] * (1 - WAIT_MAX_DIP_PCT / 100.0)), 2)
        if B484 and NO_WAIT_ORDERS and wait_px is not None:   # B484: waiting orders 5/23 won (22%) vs 35/92 (38%) for immediate fills
            st["why"] = "प्रतीक्षा-ऑर्डर बंद (B484): अभी लायक नहीं, सौदा नहीं"
            return
        if plan.get("plan") != "NOW" and wait_px is None:
            st["why"] = "प्लान %s: %s" % (plan.get("plan"), plan.get("text", ""))
            return
        premium = plan["premium"]
        premium_ref = premium                 # B383: the live premium when a waiting order is placed (the ladder measures the dip from it)
        strength = (bp + fp) / 2.0
        stop, target, factor, label, notes = context_levels(premium, ({} if simple else plan), strength, plan.get("agree_pct") or 0)
        if SIG_LIMIT and wait_px is None and self.deps.get("cancel_pending") and premium and premium - SIG_OFF_RS > 0:
            wait_px, sig_lim = round(float(premium) - SIG_OFF_RS, 2), True   # B651: signal 100 -> order 98
        if sig_lim:
            _k = wait_px / premium
            stop, target = round(stop * _k, 2), round(target * _k, 2)
            notes.append("संकेत ₹%.2f → ऑर्डर ₹%.2f (−₹%g), %d मिनट तक; न भरे तो 'छूटा' (K|MS)" % (premium, wait_px, SIG_OFF_RS, SIG_WAIT_S // 60))
            label = label + " −₹%g" % SIG_OFF_RS
            premium = wait_px
        elif wait_px is not None:
            _k = wait_px / premium
            stop, target = round(stop * _k, 2), round(target * _k, 2)
            notes.append("प्रतीक्षा-ऑर्डर: भाव %.2f तक गिरे तभी (अभी %.2f)" % (wait_px, premium))
            label = label + " प्रतीक्षा"
            premium = wait_px
        notes.append(vnote)
        if _flow_now:
            notes.append("पैसा मज़बूती से साथ है → इंतज़ार नहीं, अभी लिया")
        if is_stock:
            notes.append("शेयर-प्रयोग: बॉक्स≥%d / फ़िल्टर≥%d" % (STOCK_MIN_BOX, STOCK_MIN_FILTER))
            label = label + " शेयर"
        streak = self.loss_streak()
        sfactor = 0.5 if streak >= 2 else 1.0   # B320: two losses in a row -> half size (never bigger after a loss)
        if streak >= 2:
            notes.append("लगातार %d हार → आधे लॉट" % streak)
        mfactor = 0.5 if in_morning else 1.0   # B320: the opening minutes are the riskiest: half size
        if in_morning:
            notes.append("सुबह की खिड़की: आधे लॉट, %s पर निकास" % morn.get("exit", "09:30"))
        tier = lot_tier(strength, plan.get("agree_pct") or 0, ncat, is_stock)
        notes.append("बाज़ार की ताक़त %.0f%% → %d लॉट-स्तर" % (strength, tier))
        try:   # B488: the name's own recent habit goes into the entry note (read-only for now; the owner's audit decides if it may veto)
            _mp = move_profile((self.state.get("mhist") or {}).get(name), 7)
            if _mp:
                notes.append("इतिहास %d दिन: दायरा %s%%, पुलबैक %s%%, पलटे %s%s" % (_mp["n"], _mp["rng"], _mp["pb"], _mp["flips"], " (कम दिन)" if _mp["n"] < 5 else ""))
        except Exception:
            pass
        lots = max(1, int(round(min(rule["lots"] * tier, (max(3, rule["lots"]) if LOTS_SCALE_UP else rule["lots"])) * factor * vfactor * sfactor * mfactor)))
        _rg_lvl = int(self._regime(now).get("level") or 0)
        if _rg_lvl >= 1:                      # B394: caution day - half size, and no averaging below
            if lots > 1:
                lots = max(1, lots // 2)
            notes.append("बड़ी चाल का दिन (सावधान): आधे लॉट (%d), एवरेज बंद" % lots)
        elif HALF_BEFORE and datetime.fromtimestamp(now, IST).strftime("%H:%M") < HALF_BEFORE and lots > 1:   # B536 (owner 12 Dec "आधा लॉट"): before 14:00 half size (journal 2-11 Dec: before 14:00 26% won, -Rs1.21L; after 49%, +Rs753); not stacked on the caution-day half
            lots = max(1, lots // 2)
            notes.append("%s से पहले: आधे लॉट (%d)" % (HALF_BEFORE, lots))
        _study = None
        if STUDY_ON and not simple and self.deps.get("study"):          # B382: levels from the name's own move study
            try:
                _dt = datetime.fromtimestamp(now, IST)
                _e0 = wait_px if wait_px is not None else premium
                _pr = make_pricer(side, spot, strike, expiry, plan.get("iv"), now)
                _study = study_levels(self.deps["study"](name), _dt.hour * 60 + _dt.minute, _e0, spot, plan.get("delta"), _pr, 1 if side == "CE" else -1)
            except Exception:
                _study = None
            if _study:
                stop, target = _study["stop"], _study["target"]
                notes.append(_study["note"])
                try:   # B383: expected value after costs: P(target)=60% x net gain - 40% x (loss + cost); weak -> half lots (still taken: the day's data is the point)
                    _c = trade_cost_pct(_e0, lots, plan.get("lot_size"))
                    if _c is not None:
                        _g, _l = 100.0 * (target / _e0 - 1.0), 100.0 * (1.0 - stop / _e0)
                        _ev = STUDY_TARGET_REACH * (_g - _c) - (1.0 - STUDY_TARGET_REACH) * (_l + _c)
                        notes.append("ख़र्च ≈ %.1f%% • अपेक्षित कमाई %+.1f%% प्रति सौदा (टारगेट +%.0f%%, स्टॉप -%.0f%%, 60%% संभावना मानकर)" % (_c, _ev, _g, _l))
                        if _ev < 0 and os.environ.get("BOTKING_SIM_EVGATE"):   # B453: simulator-only A/B - skip trades whose own expected value is negative
                            st["why"] = "अपेक्षित कमाई %+.1f%% < 0 (सिम A/B)" % _ev
                            return
                        if _ev < 0 and lots > 1 and not STUDY_WIDE:   # B400: with far stops and averaging this 60%-reach formula is always negative - it no longer halves the lots
                            lots = max(1, lots // 2)
                            notes.append("अपेक्षित कमाई कमज़ोर → आधे लॉट (%d)" % lots)
                except Exception:
                    pass
        _ps_now = None
        if self.deps.get("chain_rows"):          # B384: the strength of this contract itself (weak -> half lots, at most once; the trade is still taken)
            try:
                _ch = self.deps["chain_rows"](name)
                _ps = premium_strength(_ch["rows"], strike, side, premium) if _ch and str(_ch.get("expiry"))[:10] == str(expiry)[:10] else None
                if _ps:
                    notes.append("प्रीमियम-ताक़त %d/100 (%s): %s" % (_ps["score"], _ps["label"], "; ".join(_ps["parts"])))
                    if _ps["label"] == "कमज़ोर" and lots > 1 and not any("आधे लॉट (" in str(n) for n in notes):
                        lots = max(1, lots // 2)
                        notes.append("प्रीमियम कमज़ोर → आधे लॉट (%d)" % lots)
                    self._ps_last = _ps
                    _ps_now = {"score": _ps.get("score"), "label": _ps.get("label")}
            except Exception:
                pass
        if rule.get("rec"):
            lots = 1
        _stp = self._step_plan(now) if simple and PLAIN_EXITS and not rule.get("rec") else None   # B709: 1-3-6 lots; the premium gate below still judges the trade at 1 lot
        if _stp:
            lots = 1
        _gate = self._entry_gate(premium_ref if sig_lim else (wait_px if wait_px is not None else premium), plan.get("lot_size"), lots, minute) if B484 else None   # B651: the floor is checked on the signal's (market) premium
        if _gate:
            st["why"] = _gate
            try:   # B650 (owner 21 Dec "हाँ, जोड़ो"): PG shadow - a trade the premium gate stopped is counted at the MARKET premium of the same
                # contract (+-SIMPLE_PCT, same costs), at most once per name+side per 20 min. "w" = the gate saw the WAIT price, not the market one.
                _pk = "%s|%s" % (name, side)
                _pgl = self.state.setdefault("pg_last", {})
                if now - float(_pgl.get(_pk) or 0) >= PG_EVERY_S and self.deps.get("contract") and self.deps.get("px_raw"):
                    _gc = self.deps["contract"](name, expiry, strike, side)
                    if isinstance(_gc, dict) and _gc.get("seg") is not None and _gc.get("sid") is not None:
                        _pgl[_pk] = int(now)
                        _gid = "pg-%s-%s-%d" % (name, side, int(now))
                        self.deps["watch_raw"]("twin:%s" % _gid, _gc["seg"], _gc["sid"], 8 * 3600)
                        self._twin_add({"id": _gid, "kind": "PG", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                        "qty": (plan.get("lot_size") or 1), "seg": str(_gc["seg"]), "sid": str(_gc["sid"]),
                                        "pgw": 1 if (wait_px is not None and not sig_lim) else 0, "pgp": round(float(premium_ref or 0), 2), "pgx": wait_px})
            except Exception:
                pass
            return
        if rule.get("rec"):   # B712: not one of today's five - written down, never ordered
            st["why"] = "सिर्फ़ रिकॉर्ड (आज के 5 में नहीं)"
            try:
                self._old4_record(name, expiry, strike, side, plan, now)
            except Exception:
                pass
            return
        _hold = self._chain_stop(now)   # B711: also a chain that was lost a moment ago, inside this very round
        if _hold:   # B710: every check above has run and its records are written; only the order itself is not placed
            st["why"] = ("1-3-6 में 3 हार पर आज रुका (%s), सौदा नहीं" if _hold.get("why") == "3L" else "आपने सब नए सौदे रोके (%s), सौदा नहीं" if _hold.get("why") == "ALL" else "आपने आज के लिए रोका (%s), सौदा नहीं") % datetime.fromtimestamp(_hold["t"], IST).strftime("%H:%M")
            self._hold_record(name, expiry, strike, side, plan, minute, mine_open, now)
            return
        if _stp and _stp["k"] > 1:
            lots, _money = step_lots(_stp["k"], premium, plan.get("lot_size"))
            _stp["m"] = round(_money)
            if lots < STEP_LOTS[_stp["k"] - 1]:
                _stp["want"] = STEP_LOTS[_stp["k"] - 1]
                notes.append("₹%d की सीमा: %d की जगह %d लॉट" % (STEP_CAP, _stp["want"], lots))
            notes.append("1-3-6: लगातार %d हार, इसलिए %d लॉट, ₹%d" % (_stp["n"], lots, _money) if _stp.get("all") else "1-3-6 कड़ी %s: सौदा %d, %d लॉट, ₹%d" % (_stp["c"], _stp["k"], lots, _money))
        partial = None if (simple and PLAIN_EXITS) else (50.0 if lots >= 2 else None)   # B652: no half booking in the plain mode
        if partial is None:                   # one lot cannot be split: take the near profit as the target
            target = min(target, round(premium * 1.15, 2))
            if not simple:
                notes.append("1 लॉट: टारगेट +15%")
        if simple and premium:   # B502 (owner 10 Dec): both straight and inverted trades use the same near levels (default +-5% of the entry premium) so the two are compared on equal terms
            stop, target = round(premium * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), round(premium * (1.0 + SIMPLE_PCT / 100.0), 2)
            notes.append("सरल प्रयोग: स्टॉप -%g%% / टारगेट +%g%%%s" % (SIMPLE_STOP_PCT, SIMPLE_PCT, " • बीच में निकास नहीं" if PLAIN_EXITS else ""))
        if simple:   # B507: record the trend strength (ADX of the traded name, 5m) on every experiment trade so Monday can split the results by it
            try:
                _gbx = self.deps.get("day_bars")
                try:
                    from .filter_lab import adx as _adx, resample5 as _rs5
                except ImportError:
                    from filter_lab import adx as _adx, resample5 as _rs5
                _ax = _adx(_rs5(_gbx(name))) if _gbx else None
                if isinstance(_ax, (int, float)):
                    notes.append("ADX %.0f (%s)" % (_ax, "भीड़" if _ax < 20 else "रुझान" if _ax >= 25 else "बीच"))
            except Exception:
                pass
        if simple and not inv:
            label = label + " सीधा"
            notes.append("सीधा प्रयोग (सरल: बिना सलाहकार, तय स्टॉप/टारगेट, एवरेज नहीं)")
        if inv and stop and target:   # B493 (owner 10 Dec): the stop and target swap roles - the original plan's stop distance becomes the target, its target distance the stop
            _e1 = wait_px if wait_px is not None else premium
            _sl_pct, _tg_pct = 1.0 - stop / _e1, target / _e1 - 1.0
            stop, target = round(_e1 * (1.0 - _tg_pct), 2), round(_e1 * (1.0 + _sl_pct), 2)
            label = label + " 🔄उल्टा"
            notes.append("उल्टा प्रयोग: स्टॉप %.0f%% ↔ टारगेट +%.0f%% अदला-बदली" % (100 * _tg_pct, 100 * _sl_pct))
        _ent = wait_px if wait_px is not None else premium
        avg_kw = {}
        _cap = max([int(r.get("lots") or 1) for r in (self.cfg.get("rules") or [])] + [int(rule["lots"])])   # the owner's lots setting (2); shares trade 1 lot but share the same total
        _room = 0 if (_rg_lvl >= 1 or simple) else max(0, _cap - lots)   # B503: no averaging in the simple experiment mode.     # B394: no averaging on a wild day. B393 (owner 04 Dec 10:29): entry + all averaging lots together never exceed the lots setting; 1 lot in -> at most +1 lot averaged
        if _room < 1:
            if AVG_ON and _rg_lvl < 1 and not simple:
                notes.append("लॉट-सीमा %d पूरी: एवरेज नहीं" % _cap)
        elif AVG_ON and _study and stop is not None and 0 < stop < _study["levels"][1] < _study["levels"][0] < _ent:
            _al = min(max(1, int(round(lots * AVG_LOTS_X))), _room)
            _l1, _l2 = _study["levels"]
            _lv = [_l1, _l2] if _room >= 2 * _al else ([_l1] if STUDY_WIDE else [_l2])      # room for one step only: B400 far-averaging mode -> level 1 (about 50 NIFTY points); before: the deeper level
            _avg1 = (_ent * lots + _lv[0] * _al) / float(lots + _al)
            _tg = round(_avg1 * (target / _ent), 2)           # after the first average the target is measured from the blended price (safe if only level 1 fills)
            if _tg > _avg1:
                avg_kw = {"levels": [{"price": p, "lots": _al} for p in _lv], "target_avg": _tg}
                notes.append("एवरेज %s पर +%d लॉट हर बार (अपने-आप); पूरे भरने पर कुल %d लॉट (सीमा %d)" % (" और ".join("₹%.2f" % p for p in _lv), _al, lots + len(_lv) * _al, _cap))
        elif AVG_ON and stop is not None and 0 < stop < _ent:
            _lvl = round(_ent - 0.5 * (_ent - stop), 2)          # halfway between entry and stop
            _al = min(max(1, int(round(lots * AVG_LOTS_X))), _room)
            if stop < _lvl < _ent:
                _avg_px = (_ent * lots + _lvl * _al) / float(lots + _al)
                _tg = round(_avg_px * (target / _ent), 2)
                if _tg > _avg_px:
                    avg_kw = {"levels": [{"price": _lvl, "lots": _al}], "target_avg": _tg}
                    notes.append("औसत-स्तर ₹%.2f पर +%d लॉट (अपने-आप)" % (_lvl, _al))
        try:
            if wait_px is not None:
                pos = self.deps["open"](name, expiry, strike, side, lots, stop, target, partial, limit=wait_px, **avg_kw)
            else:
                pos = self.deps["open"](name, expiry, strike, side, lots, stop, target, partial, **avg_kw)
        except TypeError:                      # an older open hook without averaging
            if wait_px is not None:
                pos = self.deps["open"](name, expiry, strike, side, lots, stop, target, partial, limit=wait_px)
            else:
                pos = self.deps["open"](name, expiry, strike, side, lots, stop, target, partial)
        if simple and PLAIN_EXITS and wait_px is None and self.deps.get("edit_levels"):
            try:   # B653: stop -7% / target +5% from the ACTUAL fill (the market may have moved from 100 to 101 between the quote and the buy)
                _fe = float((pos or {}).get("entry") or 0)
                if _fe > 0 and abs(_fe - float(premium)) > 0.002 * _fe:
                    stop, target = round(_fe * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), round(_fe * (1.0 + SIMPLE_PCT / 100.0), 2)
                    self.deps["edit_levels"](pos["id"], {"stop": stop, "target": target})
                    notes.append("भरा ₹%.2f (संकेत ₹%.2f) → स्टॉप/टारगेट भरे भाव से" % (_fe, premium))
            except Exception:
                pass
        _q1 = pos.get("qty") // lots if _stp and lots > 1 and pos.get("qty") else pos.get("qty")   # B709: every record line follows the trade at 1 lot
        self.state["taken"].append({"id": pos["id"], "name": name, "t": int(now), "side": side, "strike": strike,
                                    "exit_by": _hhmm(morn.get("exit"), None) if in_morning else None, "morning": in_morning,
                                    **({"exp": True} if simple else {}),   # B507: persisted flag (B503 put it only on the throw-away local list, so the 15:15 close never saw it)
                                    **({"wait": True, "filled": False, "ref": round(premium_ref, 2)} if wait_px is not None else {}),
                                    **({"sig": 1} if sig_lim else {})})
        self.state["last_trade"][name] = now
        self.state["seen"].pop(name, None)
        if sig_lim:
            self._fstat("sig_place")
            self._ms_add(dict(pos, qty=_q1), name, expiry, strike, side, premium_ref, now)
        mine_open.append({"id": pos["id"], "name": name, **({"exp": True} if simple else {}), **({"wait": True, "filled": False} if wait_px is not None else {}), **({"sig": 1} if sig_lim else {})})
        try:   # B519 (owner 11 Dec): paper "twin" of every inverted experiment trade = the STRAIGHT trade (signal's own side), same +-5% levels, early cut and costs; the entry is the first live tick of that contract. Records only.
            if simple and self.deps.get("contract") and self.deps.get("px_raw"):   # B533: a straight real trade gets the INVERTED twin (kind I)
                _ts = gside if inv else ("PE" if gside == "CE" else "CE")
                _tc = self.deps["contract"](name, expiry, strike, _ts)
                if isinstance(_tc, dict) and _tc.get("seg") is not None and _tc.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s" % pos["id"], _tc["seg"], _tc["sid"], 8 * 3600)
                    self._twin_add({"id": pos["id"], "kind": "S" if inv else "I", "name": name, "side": _ts, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_tc["seg"]), "sid": str(_tc["sid"])})
                    if not inv:   # B667 (owner 23 Dec 12:59 "हाँ, जोड़ दो"): "उल्टा होता तो" = the same moment, the other option, stop 5% and target 5%. Record only; I (7/5) stays as it was
                        self._twin_add({"id": "%s-I5" % pos["id"], "kind": "I5", "rid": pos["id"], "name": name, "side": _ts, "real_side": side, "strike": strike, "t": int(now),
                                        "qty": _q1, "seg": str(_tc["seg"]), "sid": str(_tc["sid"]), "spct": REV_PCT, "tpct": REV_PCT})
        except Exception:
            pass
        try:   # B667 (owner 23 Dec 14:38): the same trade, same entry, stop 15% and target 5%, followed to 15:15 also after the real one has ended. The contract is on the live feed already
            _wc = self.deps["contract"](name, expiry, strike, side) if simple and self.deps.get("contract") and self.deps.get("px_raw") else None
            _we = float(pos.get("entry") or 0)
            if isinstance(_wc, dict) and _wc.get("seg") is not None and _wc.get("sid") is not None:
                self.deps["watch_raw"]("twin:%s-S15" % pos["id"], _wc["seg"], _wc["sid"], 8 * 3600)
                self._twin_add({"id": "%s-S15" % pos["id"], "kind": "S15", "rid": pos["id"], "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                "qty": _q1, "seg": str(_wc["seg"]), "sid": str(_wc["sid"]), "spct": WIDE_STOP, "tpct": SIMPLE_PCT})
                if _we > 0 and wait_px is None:   # the real fill, not a later tick
                    self.state["twins"][-1].update(entry=round(_we, 2), t0=int(now), stop=round(_we * (1.0 - WIDE_STOP / 100.0), 2), target=round(_we * (1.0 + SIMPLE_PCT / 100.0), 2))
                # B673 (owner 24 Dec 11:34): the same trade once more - the real stop, no target, sold 5 minutes after the entry at the buyer's price
                self._twin_add({"id": "%s-X5" % pos["id"], "kind": "X5", "rid": pos["id"], "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                "qty": _q1, "seg": str(_wc["seg"]), "sid": str(_wc["sid"]), "spct": SIMPLE_STOP_PCT, "gd": True})
                if _we > 0 and wait_px is None:
                    self.state["twins"][-1].update(entry=round(_we, 2), t0=int(now), stop=round(_we * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), target=None)
                # B674 (owner 24 Dec 11:50): stop 10% with target 5% and with target 7%, both out of one followed record
                self._twin_add({"id": "%s-S10" % pos["id"], "kind": "S10", "rid": pos["id"], "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                "qty": _q1, "seg": str(_wc["seg"]), "sid": str(_wc["sid"]), "spct": TEN_STOP, "tpct": TEN_TARGET, "gd": True})
                if _we > 0 and wait_px is None:
                    self.state["twins"][-1].update(entry=round(_we, 2), t0=int(now), stop=round(_we * (1.0 - TEN_STOP / 100.0), 2), target=round(_we * (1.0 + TEN_TARGET / 100.0), 2))
                if datetime.fromtimestamp(now, IST).date().isoformat() >= DAY_LINES_FROM:   # B702: the lock line counts from 28 Dec, like the day lines
                    self._twin_add({"id": "%s-L3" % pos["id"], "kind": "L3", "rid": pos["id"], "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_wc["seg"]), "sid": str(_wc["sid"]), "spct": SIMPLE_STOP_PCT, "tpct": SIMPLE_PCT, "gd": True})
                    if _we > 0 and wait_px is None:
                        self.state["twins"][-1].update(entry=round(_we, 2), t0=int(now), stop=round(_we * (1.0 - SIMPLE_STOP_PCT / 100.0), 2), target=round(_we * (1.0 + SIMPLE_PCT / 100.0), 2))
        except Exception:
            pass
        for _dk in ("o", "a"):
            self._duel_day(now)[_dk].setdefault(pos["id"], None)   # B667: every trade of the bot itself is in the comparison, with or without its other side
        try:   # B560 (owner 14 Dec "हाँ"): PLAIN twin of every real simple trade = SAME contract, only +-SIMPLE_PCT stop/target (no +3%% break-even stop, no money-flow exit), same costs. Records only: shows what the +3%% BE and the flow exit cost or save.
            if simple and self.deps.get("contract") and self.deps.get("px_raw"):
                _pc = self.deps["contract"](name, expiry, strike, side)
                if isinstance(_pc, dict) and _pc.get("seg") is not None and _pc.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s-AP" % pos["id"], _pc["seg"], _pc["sid"], 8 * 3600)
                    self._twin_add({"id": "%s-AP" % pos["id"], "kind": "AP", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_pc["seg"]), "sid": str(_pc["sid"])})
                    for _k, _s in (("P5", 5.0), ("P8", 8.0)):   # B652 (owner 22 Dec): plain twins of the same contract - P5 = the old 5%/5% rule, P8 = 8% stop / 5% target - to compare with the real 7%/5%
                        self._twin_add({"id": "%s-%s" % (pos["id"], _k), "kind": _k, "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                        "qty": _q1, "seg": str(_pc["seg"]), "sid": str(_pc["sid"]), "spct": _s, "tpct": SIMPLE_PCT})
        except Exception:
            pass
        try:   # B646 (owner 21 Dec "इसे शैडो में चलाओ"): LF "कम सौदे" twin - same contract, only entries 09:45-10:59, the first trade of a name+side
            # today, stop -SIMPLE_PCT% and target +2x that (5% / 10%), same costs and early cut, no stop-to-entry. Records only; decide after 5 days.
            _lm = datetime.fromtimestamp(now, IST)
            _lm = _lm.hour * 60 + _lm.minute
            _lfirst = sum(1 for t_ in self.state["taken"] if t_.get("name") == name and t_.get("side") == side) <= 1
            if (simple and LF_FROM <= _lm < LF_TO and _lfirst and self.deps.get("contract") and self.deps.get("px_raw")):
                _lc = self.deps["contract"](name, expiry, strike, side)
                if isinstance(_lc, dict) and _lc.get("seg") is not None and _lc.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s-LF" % pos["id"], _lc["seg"], _lc["sid"], 8 * 3600)
                    self._twin_add({"id": "%s-LF" % pos["id"], "kind": "LF", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_lc["seg"]), "sid": str(_lc["sid"]), "spct": SIMPLE_PCT, "tpct": 2 * SIMPLE_PCT})
                # B647 (owner 21 Dec "हाँ, लागू कर दें"): LI = the same LF trade in the OTHER direction (same strike, other option type)
                _ls = "PE" if side == "CE" else "CE"
                _li = self.deps["contract"](name, expiry, strike, _ls)
                if isinstance(_li, dict) and _li.get("seg") is not None and _li.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s-LI" % pos["id"], _li["seg"], _li["sid"], 8 * 3600)
                    self._twin_add({"id": "%s-LI" % pos["id"], "kind": "LI", "name": name, "side": _ls, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_li["seg"]), "sid": str(_li["sid"]), "spct": SIMPLE_PCT, "tpct": 2 * SIMPLE_PCT})
        except Exception:
            pass
        try:   # B647 (owner 21 Dec "हाँ, लागू कर दें"): SB "सबसे मज़बूत बॉक्स" twin - at the real entry, the one box with the highest % alone picks
            # the direction (the other boxes are ignored); same strike, +-SIMPLE_PCT, same costs. Records only.
            _sb = strongest_box(box_row)
            if simple and _sb and self.deps.get("contract") and self.deps.get("px_raw"):
                _ss = "CE" if _sb[1] > 0 else "PE"
                _sc = self.deps["contract"](name, expiry, strike, _ss)
                if isinstance(_sc, dict) and _sc.get("seg") is not None and _sc.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s-SB" % pos["id"], _sc["seg"], _sc["sid"], 8 * 3600)
                    self._twin_add({"id": "%s-SB" % pos["id"], "kind": "SB", "name": name, "side": _ss, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_sc["seg"]), "sid": str(_sc["sid"]), "sb": "%s%d" % (_sb[0], round(_sb[2]))})
        except Exception:
            pass
        _mc = {}
        try:   # B585 (owner 15 Dec): market context of this entry (records only) + VS twin = same contract, stop/target from the name's usual 15-minute move
            _gb5 = self.deps.get("day_bars")
            _mc = move_ctx(_gb5(name), side) if _gb5 else {}
            _mc["d"] = "T" if _tday else "R"
            self.state["taken"][-1]["mc"] = _mc
            _m5 = _mc.get("m5")
            if simple and isinstance(_m5, (int, float)) and self.deps.get("contract") and self.deps.get("px_raw"):
                # B659 (owner 22 Dec "ओके"): N1 = the trade only when the last 5 minutes went WITH it, N2 = with it by 0.03-0.15 %. Same contract, plain stop/target. Records only.
                _nk = [k for k, ok_ in (("N1", _m5 > 0), ("N2", 0.03 < _m5 <= 0.15)) if ok_]
                if _nk:
                    _nc = self.deps["contract"](name, expiry, strike, side)
                    if isinstance(_nc, dict) and _nc.get("seg") is not None and _nc.get("sid") is not None:
                        self.deps["watch_raw"]("twin:%s-N" % pos["id"], _nc["seg"], _nc["sid"], 8 * 3600)
                        for _k in _nk:
                            self._twin_add({"id": "%s-%s" % (pos["id"], _k), "kind": _k, "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                            "qty": _q1, "seg": str(_nc["seg"]), "sid": str(_nc["sid"]), "spct": SIMPLE_STOP_PCT, "tpct": SIMPLE_PCT})
            _sp5 = self.deps["spot"](name) if self.deps.get("spot") else None
            if (VS_TWIN and _mc.get("m15") and isinstance(_sp5, (int, float)) and _sp5 > 0 and premium and premium > 0
                    and self.deps.get("contract") and self.deps.get("px_raw")):
                _pct = max(SIMPLE_PCT, min(VS_MAX_PCT, _mc["m15"] * 0.5 * _sp5 / premium))   # premium % per 1% of the underlying ~ delta(0.5) x spot / premium
                _vc = self.deps["contract"](name, expiry, strike, side)
                if isinstance(_vc, dict) and _vc.get("seg") is not None and _vc.get("sid") is not None:
                    self.deps["watch_raw"]("twin:%s-VS" % pos["id"], _vc["seg"], _vc["sid"], 8 * 3600)
                    self._twin_add({"id": "%s-VS" % pos["id"], "kind": "VS", "name": name, "side": side, "real_side": side, "strike": strike, "t": int(now),
                                    "qty": _q1, "seg": str(_vc["seg"]), "sid": str(_vc["sid"]), "spct": round(_pct, 1)})
        except Exception:
            pass
        self.state["alt_n"] = int(self.state.get("alt_n") or 0) + 1   # B496: next trade takes the other side
        if (inv or simple) and self.deps.get("tag"):
            try:
                self.deps["tag"](pos["id"], "🔄उल्टा" if inv else "सीधा")   # B498: the order card shows which kind it is
            except Exception:
                pass
        try:   # B551 (owner 12 Dec "जोड़ दें"): deep record of this entry - each box's lean, each filter's vote, ADX / VIX / IV / OI, NIFTY move, bid / ask (records only)
            _chq = self.deps["chain_rows"](name) if self.deps.get("chain_rows") else None
            _vxg = self.deps.get("vix")
            _vxv = _vxg() if _vxg else None
            _gbd = self.deps.get("day_bars")
            _sxd = shadow_extra(_gbd(name), _gbd("NIFTY") if name not in NAMES else None, _chq, (_vxv or {}).get("ltp") if isinstance(_vxv, dict) else None) if _gbd else {}
            self.deep.write("entry", {"id": pos["id"], "name": name, "side": side, "sig": gside, "strike": strike, "expiry": str(expiry)[:10], "lots": lots, "st": _stp,
                                      "prem": premium, "wait": wait_px, "stop": stop, "target": target, "label": label, "morning": in_morning,
                                      "box": bp, "box_dir": bd, "flt": fp, "flt_dir": fd, "cats": ncat, "advisor": plan.get("agree_pct"),
                                      "leans": box_leans(box_row), "fv": deep_record.votes_by_filter(scan_row), "sx": _sxd,
                                      "nifty_mv": _mv, "regime": _rg.get("level"), "trend_day": _tday, "ext": _ext, "ps": _ps_now,
                                      "q": deep_record.leg_quote(_chq, strike, side) if _chq else None}, now)
        except Exception:
            pass
        try:
            self._jopen(pos, name, side, strike, lots, premium, stop, target, partial, label + (" सुबह" if in_morning else ""),
                        {"box": bp, "filter": fp, "cats": ncat, "advisor": plan.get("agree_pct"), "notes": [n for n in notes if n]}, now, st=_stp)
            if _stp and _stp.get("from") and self._jfind(_stp["from"]):   # B709: the loss that started the chain is its first trade
                self._jfind(_stp["from"]).setdefault("st", {"k": 1})["c"] = _stp["c"]
            if _mc:
                (self._jfind(pos["id"]) or {})["mc"] = _mc   # B585
            if _wvon:   # B617: the weighted score of this trade, the trend label and which old filters would have blocked it
                _jj = self._jfind(pos["id"]) or {}
                _jj["wv"], _jj["tl"], _jj["of"] = st.get("wv"), st.get("tl"), st.get("of") or ""
                if isinstance(st.get("wvn"), dict):
                    _jj["wvn"] = [st["wvn"].get("c"), st["wvn"].get("n")]   # B720
            if _rr:   # B658: a re-entry the old dir_recent rule would have blocked
                (self._jfind(pos["id"]) or {})["rr"] = 1
            if in_morning:
                self._jfind(pos["id"])["morning"] = True
        except Exception:
            pass
        st["why"] = (("ऑर्डर ₹%.2f पर लगा (संकेत ₹%.2f)" % (wait_px, premium_ref)) if sig_lim else ("प्रतीक्षा-ऑर्डर लगा @%.2f" % wait_px)) if wait_px is not None else "सौदा लिया"
        self._log("%s %g %s %dलॉट @%.2f स्टॉप %.2f टारगेट %.2f [%s: बॉक्स %.0f%%, फ़िल्टर %.0f%%, सलाहकार %s%%]%s" % (
            name, strike, side, lots, premium, stop, target, label, bp, fp, plan.get("agree_pct"), (" | " + "; ".join(n for n in notes if n)) if any(notes) else ""))


def _alt_on_now(now):
    return bool(INVERT_SIGNALS and ALT_FROM and datetime.fromtimestamp(now, IST).date().isoformat() >= ALT_FROM)


def _stale_hold(self, name, now):
    """B569 (owner 14 Dec): remember an entry held by old/missing data (for the Home data-age line)."""
    h = self.__dict__.setdefault("_stale_holds", [])
    h.append((now, name))
    del h[:-400]


def stale_holds(self, now, window=900):
    """(holds in the last `window` seconds, distinct names) - entries held by old data."""
    h = [x for x in self.__dict__.get("_stale_holds", []) if now - x[0] <= window]
    return len(h), len({x[1] for x in h})


def tape_summary(rows, day_start=None):
    """Plain Hindi lines from the decision tape: per decision code, how often and how often the lean was right 15 minutes later;
    fast moves and whether the bot had a signal / a trade at that moment."""
    rows = [r for r in rows or [] if isinstance(r, dict) and (day_start is None or r.get("t", 0) >= day_start)]
    dec = [r for r in rows if r.get("k") == "d"]
    mv = [r for r in rows if r.get("k") == "m"]
    if not dec and not mv:
        return []
    out = ["ऑटो-बोट टेप (हर मिनट का फ़ैसला और 15 मिनट बाद बाज़ार की चाल):"]
    codes = {}
    prem = []   # B567 (owner 14 Dec item 25): one line for all "प्रीमियम ₹X" codes (was ~100 lines, one per price)
    for r in dec:
        c = str(r.get("c"))
        if c.startswith("प्रीमियम ₹"):
            try:
                prem.append((r.get("t", 0), float(c.split("₹", 1)[1].split()[0])))
            except (ValueError, IndexError):
                pass
            c = "प्रीमियम"
        codes.setdefault(c, []).append(r)
    for code, rs in sorted(codes.items(), key=lambda kv: -len(kv[1])):
        judged = right = 0
        for r in rs:
            d = r.get("bd") or r.get("fd")
            o = r.get("o15")
            if d and o is not None and abs(o) >= 0.03:
                judged += 1
                right += 1 if (o > 0) == (d > 0) else 0
        _pp = (" (सबसे कम ₹%g, सबसे ज़्यादा ₹%g, आख़िरी ₹%g)" % (min(x[1] for x in prem), max(x[1] for x in prem), max(prem)[1])) if code == "प्रीमियम" and prem else ""
        out.append("  %-11s %3d बार%s%s" % (code, len(rs), _pp, (" • झुकाव 15 मिनट बाद सही %d%% (%d में)" % (round(100.0 * right / judged), judged)) if judged else ""))
    bxr = {}
    for r in dec:   # B508: hit rate of each box on its own (15 minutes later), to decide which boxes to keep
        o = r.get("o15")
        if o is None or abs(o) < 0.03 or not isinstance(r.get("bx"), dict):
            continue
        for k, v in r["bx"].items():
            if v:
                a = bxr.setdefault(k, [0, 0])
                a[0] += 1
                a[1] += 1 if (o > 0) == (v > 0) else 0
    if bxr:
        out.append("  हर बॉक्स अकेले 15 मिनट बाद सही: " + " • ".join("%s %d%% (%d में)" % (k, round(100.0 * a[1] / a[0]), a[0]) for k, a in sorted(bxr.items())))
    def _acc(pairs):
        j = [(d, o) for d, o in pairs if d and o is not None and abs(o) >= 0.03]
        return (round(100.0 * sum(1 for d, o in j if (o > 0) == (d > 0)) / len(j)), len(j)) if j else None
    # B509: shadow measurements (record only, no vote): is the box/filter lean more right in some ADX band, time band, or when the name is strong/weak vs NIFTY?
    adxb, timeb, rsl, gapl = {}, {}, [], []
    for r in dec:
        d, o = (r.get("bd") or r.get("fd")), r.get("o15")
        if not d or o is None:
            continue
        sx = r.get("sx") or {}
        if isinstance(sx.get("adx"), (int, float)):
            adxb.setdefault("<20" if sx["adx"] < 20 else ">=25" if sx["adx"] >= 25 else "20-25", []).append((d, o))
        h = datetime.fromtimestamp(r["t"], IST).hour
        timeb.setdefault("सुबह(<11)" if h < 11 else "दोपहर(11-14)" if h < 14 else "बाद(14+)", []).append((d, o))
        if isinstance(sx.get("rs"), (int, float)) and abs(sx["rs"]) >= 0.1:
            rsl.append((1 if sx["rs"] > 0 else -1, o))
        if isinstance(sx.get("gap"), (int, float)) and abs(sx["gap"]) >= 0.1:
            gapl.append((1 if sx["gap"] > 0 else -1, o))
    mvb, vxb, oil = {}, {}, []
    bymin = {}
    for r in dec:
        d, o = (r.get("bd") or r.get("fd")), r.get("o15")
        sx = r.get("sx") or {}
        if not d or o is None:
            continue
        if isinstance(sx.get("mv15"), (int, float)):
            mvb.setdefault("<0.15%" if sx["mv15"] < 0.15 else ">=0.30%" if sx["mv15"] >= 0.30 else "0.15-0.30%", []).append((d, o))
        if isinstance(sx.get("vix"), (int, float)):
            vxb.setdefault("<13" if sx["vix"] < 13 else ">16" if sx["vix"] > 16 else "13-16", []).append((d, o))
        if isinstance(sx.get("oi"), (int, float)) and abs(sx["oi"]) >= 0.2:
            oil.append((1 if sx["oi"] > 0 else -1, o))
        if isinstance(sx.get("rs"), (int, float)):
            bymin.setdefault(int(r["t"] // 60), []).append((abs(sx["rs"]), d, o))
    top, rest = [], []
    for g in bymin.values():
        g.sort(key=lambda x: -x[0])
        top += [(d, o) for _, d, o in g[:3]]
        rest += [(d, o) for _, d, o in g[3:]]
    for title, groups in (("नाम की 15-मिनट औसत चाल के हिसाब से झुकाव सही (अपनी चाल कम = ±5% तक पहुँचना मुश्किल)", mvb), ("VIX के हिसाब से झुकाव सही", vxb)):
        parts = ["%s %d%% (%d में)" % ((k,) + a) for k, v in sorted(groups.items()) for a in [_acc(v)] if a]
        if parts:
            out.append("  %s: %s" % (title, " • ".join(parts)))
    sec_with, sec_against = [], []
    for r in dec:
        d, o, sm = (r.get("bd") or r.get("fd")), r.get("o15"), (r.get("sx") or {}).get("sm")
        if d and o is not None and isinstance(sm, (int, float)) and abs(sm) >= 0.1:
            (sec_with if (sm > 0) == (d > 0) else sec_against).append((d, o))
    for title, lst in (("झुकाव सेक्टर के साथ (साथी नाम उसी दिशा में) सही", sec_with), ("झुकाव सेक्टर के उल्टा सही", sec_against)):
        a = _acc(lst)
        if a:
            out.append("  %s: %d%% (%d में)" % (title, a[0], a[1]))
    for title, lst in (("OI बदलाव की दिशा (पुट OI बढ़ा=तेज़ी) सही", oil), ("क्रम: इंडेक्स से सबसे ज़्यादा आगे/पीछे वाले टॉप-3 नाम सही", top), ("क्रम: बाकी नाम सही", rest)):
        a = _acc(lst)
        if a:
            out.append("  %s: %d%% (%d में)" % (title, a[0], a[1]))
    for title, groups in (("ADX के हिसाब से झुकाव सही", adxb), ("समय के हिसाब से झुकाव सही", timeb)):
        parts = ["%s %d%% (%d में)" % ((k,) + a) for k, v in sorted(groups.items()) for a in [_acc(v)] if a]
        if parts:
            out.append("  %s: %s" % (title, " • ".join(parts)))
    for title, lst in (("इंडेक्स से आगे=तेज़ी/पीछे=मंदी वाला संकेत सही", rsl), ("गैप की दिशा आगे चली (गैप-अप=तेज़ी)", gapl)):
        a = _acc(lst)
        if a:
            out.append("  %s: %d%% (%d में)" % (title, a[0], a[1]))
    if mv:
        had = sum(1 for r in mv if (r.get("bd") or r.get("fd")) and ((r["mv"] > 0) == ((r.get("bd") or r.get("fd")) > 0)))
        intr = sum(1 for r in mv if r.get("in_trade"))
        out.append("  तेज़ चालें (3 मिनट में ≥%.2f%%): %d • सही दिशा का संकेत था: %d • बोट सौदे में था: %d" % (MOVE_PCT, len(mv), had, intr))
        for r in mv[-4:]:
            out.append("    %s %s %+.2f%% (%s) — संकेत %s • %s" % (datetime.fromtimestamp(r["t"], IST).strftime("%H:%M"), r["n"], r["mv"], r["s"],
                       {1: "तेज़ी", -1: "मंदी"}.get(r.get("bd") or r.get("fd"), "नहीं"), r.get("why") or "-"))
    return out



SHADOW_MARKS = ("हर बॉक्स अकेले", "ADX के हिसाब से", "समय के हिसाब से", "इंडेक्स से आगे", "गैप की दिशा", "15-मिनट औसत चाल", "VIX के हिसाब", "OI बदलाव की दिशा", "क्रम:", "सेक्टर के")


def shadow_lines(rows, day_start=None):
    """B512: only the shadow-measurement lines of tape_summary (they never vote) - for the phone's 'शैडो जाँच' card."""
    try:
        return [l.strip() for l in tape_summary(rows, day_start) if any(m in l for m in SHADOW_MARKS)]
    except Exception:
        return []


def postexit_summary(journal, day_start=None):
    """B477 (owner 09 Dec): after a LOSING exit, did the underlying turn back in our direction? Plain Hindi lines for the server report."""
    rows = [j for j in journal or [] if isinstance(j, dict) and isinstance(j.get("post"), dict) and (day_start is None or j.get("t", 0) >= day_start)]
    if not rows:
        return ["स्टॉप/हार के बाद वापसी: अभी कोई नमूना नहीं (हर हारे निकास के बाद 15/30/60 मिनट देखे जाते हैं)"]
    out = []
    for key in ("15", "30", "60"):
        v = [j["post"]["r"][key] for j in rows if key in j["post"].get("r", {})]
        if v:
            back = sum(1 for x in v if x > 0.1)
            out.append("%s मिनट बाद: %d हारे निकासों में %d बार अंडरलाइंग हमारी दिशा में लौटा (>0.1%%) • औसत %+.2f%%" % (key, len(v), back, sum(v) / len(v)))
    if not out:
        out.append("स्टॉप/हार के बाद वापसी: %d निकास देखे जा रहे हैं, 15 मिनट बाद पहला नतीजा" % len(rows))
    else:
        out.insert(0, "स्टॉप/हार के बाद वापसी (निकास के बाद अंडरलाइंग हमारी दिशा में कितना गया):")
    return out


def postexit_premium_lines(journal, day_start=None):
    """B518 (owner 11 Dec): for every exit, the same option's premium for 60 minutes after it: the highest / lowest point (in % of the exit price and in minutes)
    and whether it got back to the entry price - to judge if the stop / target was too tight, too loose or right."""
    rows = [j for j in journal or [] if isinstance(j, dict) and isinstance(j.get("post2"), dict) and isinstance(j.get("exit"), dict) and (day_start is None or j.get("t", 0) >= day_start)]
    if not rows:
        return ["निकास के बाद प्रीमियम की चाल (60 मिनट): अभी कोई नमूना नहीं"]
    out = ["निकास के बाद उसी ऑप्शन के प्रीमियम की चाल (निकास-भाव से %, कितने मिनट बाद; 60 मिनट तक):"]
    for j in rows[-12:]:
        po, ex = j["post2"], j["exit"]
        p0 = po["p0"]
        if not p0:
            continue
        hi, lo = 100.0 * (po["hi"] - p0) / p0, 100.0 * (po["lo"] - p0) / p0
        mh, ml = int((po["hi_t"] - po["t"]) // 60), int((po["lo_t"] - po["t"]) // 60)
        back = "एंट्री-भाव तक लौटा" if j.get("entry") and po["hi"] >= j["entry"] else "एंट्री तक नहीं लौटा"
        end = ("" if po.get("end") is None else " • 60 मि पर %+.1f%%" % (100.0 * (po["end"] - p0) / p0))
        age = (po["t"] and 0) or 0
        out.append("  %s %s %s • निकास %.2f (%s) • ऊँचा %+.1f%% (%d मि बाद) • नीचा %+.1f%% (%d मि बाद) • %s%s" % (
            datetime.fromtimestamp(j["t"], IST).strftime("%H:%M"), j.get("name"), j.get("side"), p0, ex.get("reason"), hi, mh, lo, ml, back, end))
    return out


TREND_PCT = float(os.environ.get("BOTKING_TREND_PCT", "0.5") or 0.5)   # B522


def twin_lines(twins, journal, day_start=None):
    """B519 (owner 11 Dec): four paper tracks side by side (after-wait = what the bot really does; instant = the moment the signal first agreed, no stability/confirm wait):
    REAL inverted (after wait) / STRAIGHT twin (after wait) / INVERTED instant / STRAIGHT instant. % = net P&L on the premium paid."""
    tw = [w for w in twins or [] if isinstance(w, dict) and (day_start is None or w.get("t", 0) >= day_start)]
    if not tw:
        return ["चार चाल की तुलना (कागज़ पर): अभी कोई सौदा नहीं"]
    real = {j.get("id"): j for j in journal or [] if isinstance(j, dict)}
    acc = {"A": [], "S": [], "AS": [], "I": [], "CI": [], "CS": [], "TR": [], "WV": [], "PB": [], "AP": []}
    pairs = []
    for w in tw:
        ex = w.get("exit") or {}
        if w.get("entry") and isinstance(ex.get("pnl"), (int, float)):
            acc.setdefault(w.get("kind") or "S", []).append((ex["pnl"], 100.0 * ex["pnl"] / (w["entry"] * (w.get("qty") or 1))))
        if w.get("kind") in ("S", "I"):
            j = real.get(w["id"]) or {}
            rp = (j.get("exit") or {}).get("pnl")
            if isinstance(rp, (int, float)) and j.get("entry"):
                acc["A" if w["kind"] == "S" else "AS"].append((rp, 100.0 * rp / (j["entry"] * (w.get("qty") or 1))))
            pairs.append("  %s %s • %s %s %s • %s %s %s" % (
                datetime.fromtimestamp(w["t"], IST).strftime("%H:%M"), w["name"], "असली उल्टा" if w["kind"] == "S" else "असली सीधा", w.get("real_side"),
                ("%+d (%s)" % (rp, (j.get("exit") or {}).get("reason"))) if isinstance(rp, (int, float)) else "चल रहा",
                "सीधा-जुड़वाँ" if w["kind"] == "S" else "उल्टा-जुड़वाँ", w.get("side"), ("%+d (%s)" % (ex["pnl"], ex.get("reason"))) if isinstance(ex.get("pnl"), (int, float)) else "चल रहा"))
    names = (("AS", "असली सीधा (वेट के बाद)"), ("I", "उल्टा-जुड़वाँ (वेट के बाद)"), ("A", "असली उल्टा (वेट के बाद)"), ("S", "सीधा-जुड़वाँ (वेट के बाद)"), ("CI", "उल्टा तुरंत (बिना वेट)"), ("CS", "सीधा तुरंत (बिना वेट)"), ("TR", "रुझान-दिन सीधा (NIFTY खुले से ≥%.1f%% उसी दिशा में, VIX नियम बिना)" % TREND_PCT), ("WV", "शैडो वोट F0.8/C0.4/T0.2 ≥%g (फ़िल्टर सिर्फ़ दिखाने को)" % SHADOW_MIN), ("AP", "असली का पुराने-नियम वाला जुड़वाँ (±5%% + %g%% पर स्टॉप एंट्री पर)" % TWIN_BE_PCT), ("PB", "पुलबैक के बाद एंट्री (संकेत के बाद %.2f%% उल्टा गिरा, फिर %.2f%% लौटा)" % (float(os.environ.get("BOTKING_PB_DIP", "0.10") or 0.10), float(os.environ.get("BOTKING_PB_BOUNCE", "0.04") or 0.04))))
    out = ["चार चाल की तुलना (कागज़ पर; वही ±5%% / 3-मिनट कटौती / ₹25 खर्च; %% = प्रीमियम पर):"]
    for k, title in names:
        v = acc[k]
        if v:
            out.append("  %s: %d सौदे • जीते %d • कुल %+d • औसत %+.1f%%" % (title, len(v), sum(1 for x in v if x[0] > 0), sum(x[0] for x in v), sum(x[1] for x in v) / len(v)))
        else:
            out.append("  %s: अभी कोई बंद सौदा नहीं" % title)
    return out + pairs[-8:]


def pnl_one_lot(net, lots):
    """B709: a trade's net at 1 lot out of its net at `lots` lots (the paper book takes Rs 50 a trade, whatever its size)."""
    return round((net + TRADE_COST) / float(max(1, lots)) - TRADE_COST, 2)


def real_pnl(ex):
    """B709: the money a closed trade really made (journal exit["pnl"] is the 1-lot net, "all" the net with the lots taken)."""
    return ex["all"] if ex.get("all") is not None else ex.get("pnl")


def step_state(rows, since):
    """B709, pure. rows = [{"id", "t", "k": step the trade was opened at, "c": chain, "x": None while open or (closed at, net or None = never filled)}] of the bot's own trades.
    Only the raised trades (k 2 / 3) move a chain, one at a time; with none under way the first loss closed after `since` (or after the last chain's end) starts one."""
    raised = sorted((r for r in rows if r["k"] > 1), key=lambda r: r["t"])
    for r in raised:
        if r["x"] is None:
            return {"k": 1, "c": None, "busy": r["c"]}
    raised = [r for r in raised if r["t"] >= since]
    if raised:
        last = raised[-1]
        t, net = last["x"]
        if net is None:   # the order never filled: the same step again
            return {"k": last["k"], "c": last["c"]}
        if net <= 0 and last["k"] < len(STEP_LOTS):
            return {"k": last["k"] + 1, "c": last["c"]}
        since = max(since, t)
    lost = [r for r in rows if r["k"] < 2 and r["x"] is not None and isinstance(r["x"][1], (int, float)) and r["x"][1] <= 0 and r["x"][0] > since]
    if not lost:
        return {"k": 1, "c": None}
    return {"k": 2, "c": None, "from": min(lost, key=lambda r: (r["x"][0], r["t"]))["id"]}


def step_count(rows, since):
    """B712 (owner 29 Dec 12:15 "136 वाला गलत तरीके से लगा था", his rule of 09:49), pure: EVERY closed trade of the bot moves the count, in the order they closed after `since`:
    a loss adds one, a win clears it, the third loss in a row clears it too. The next trade takes 1 / 3 / 6 lots at 0 / 1 / 2, also while another raised trade is open.
    An order that never filled is no trade."""
    n = 0
    for r in _count_order(rows, since):
        n = 0 if r["x"][1] > 0 else (n + 1) % len(STEP_LOTS)
    return {"k": n + 1, "c": None, "n": n, "all": 1}


def _count_order(rows, since):
    return sorted((r for r in rows if r["x"] is not None and isinstance(r["x"][1], (int, float)) and r["x"][0] > since), key=lambda r: (r["x"][0], r["t"]))


def step_thirds(rows, since):
    """B711, pure: when each third loss in a row closed, by the very count of step_count."""
    n, out = 0, []
    for r in _count_order(rows, since):
        n = 0 if r["x"][1] > 0 else n + 1
        if n == len(STEP_LOTS):
            out.append(r["x"][0])
            n = 0
    return out


def step_lots(k, premium, lot_size):
    """B709, pure: (lots, rupees) of a raised trade - 3 or 6 lots, cut down to what fits in STEP_CAP."""
    one = float(premium) * int(lot_size or 1)
    n = STEP_LOTS[k - 1]
    if STEP_CAP > 0 and one > 0:
        n = max(1, min(n, int(STEP_CAP // one)))
    return n, one * n


def step_line(js):
    """B709: the day's report line - the bot's own closed trades with their real lots against the same trades at 1 lot, and how the chains went."""
    own = [j for j in js if not _is_tap(j)]
    done = [j for j in own if isinstance((j.get("exit") or {}).get("pnl"), (int, float))]
    up = [j for j in own if ((j.get("st") or {}).get("k") or 1) > 1]
    if not any(j.get("st") for j in own):
        return []
    out = []
    if any((j.get("st") or {}).get("all") for j in own):   # B712: a line of its own, the old one is only for trades counted by the old rule
        new = [j for j in own if (j.get("st") or {}).get("all")]
        dn = [j for j in new if j in done]
        k = lambda n: [j for j in new if j["st"]["k"] == n]
        out = ["L136A|हर हार गिनी|असल %+d|1लॉट %+d|3लॉट n%d w%d|6लॉट n%d w%d|खुला %d|सीमा से कटे %d" % (
            sum(real_pnl(j["exit"]) for j in dn), sum(j["exit"]["pnl"] for j in dn), len(k(2)), sum(1 for j in k(2) if j in dn and j["exit"]["pnl"] > 0),
            len(k(3)), sum(1 for j in k(3) if j in dn and j["exit"]["pnl"] > 0), sum(1 for j in new if j["st"]["k"] > 1 and j.get("exit") is None), sum(1 for j in new if j["st"].get("want")))]
        own = [j for j in own if j.get("st") and not j["st"].get("all")]
        if not own:
            return out
        done, up = [j for j in done if j in own], [j for j in up if j in own]
    end = {}
    for j in up:
        if j in done:
            e = end.setdefault(j["st"].get("c"), {})
            e[j["st"]["k"]] = real_pnl(j["exit"]) > 0
    return out + ["L136|असल %+d|1लॉट %+d|3लॉट n%d w%d|6लॉट n%d w%d|कड़ी जीती %d, तीनों हार %d|खुला %d|सीमा से कटे %d" % (
        sum(real_pnl(j["exit"]) for j in done), sum(j["exit"]["pnl"] for j in done),
        sum(1 for j in up if j["st"]["k"] == 2), sum(1 for e in end.values() if e.get(2)), sum(1 for j in up if j["st"]["k"] == 3), sum(1 for e in end.values() if e.get(3)),
        sum(1 for e in end.values() if e.get(2) or e.get(3)), sum(1 for e in end.values() if e.get(3) is False), sum(1 for j in up if j.get("exit") is None), sum(1 for j in up if j["st"].get("want")))]


def _is_tap(j):
    """B584: journal entry opened by a tap on the board (take_pick labels it 'हाथ से चुना (बोर्ड)')."""
    return "बोर्ड" in str(j.get("label") or "")


def _prem_vs_code(j, vs=None):
    """B599 (owner 16 Dec "हाँ, जोड़ो"): T-line - |pr buy premium at entry; |vs the VS shadow's stop=target %% and its result (Rs, after Rs50) or 'चल' while open. Records only."""
    out = ""
    if isinstance(j.get("entry"), (int, float)) and j["entry"] > 0:
        out += "|pr%.1f" % j["entry"]
    if isinstance(vs, dict) and isinstance(vs.get("spct"), (int, float)):
        pn = (vs.get("exit") or {}).get("pnl")
        out += "|vs%.1f%% %s" % (vs["spct"], ("%+d" % pn) if isinstance(pn, (int, float)) else ("चल" if vs.get("entry") else "-"))
    return out


def _entry_code(j):
    """B592: T-line tail - |da F12 O40 ... (age in s of each box's data at entry) |bx F+ O- ... (lean) |sl fill vs plan premium %."""
    out = ""
    da = j.get("da") if isinstance(j.get("da"), dict) else {}
    if da:
        out += "|da " + " ".join("%s%d" % (k, v) for k, v in sorted(da.items()))
    bx = j.get("bx") if isinstance(j.get("bx"), dict) else {}
    if bx:
        out += "|bx " + "".join("%s%s" % (k, "+" if v > 0 else ("-" if v < 0 else "=")) for k, v in sorted(bx.items()))
    if isinstance(j.get("fill"), (int, float)) and j.get("entry"):
        out += "|sl%+.1f%%" % (100.0 * (j["fill"] / j["entry"] - 1))
    return out


def box_hits(dec):
    """B598: {box: [checked, right]} - each box's lean vs the underlying's 15-minute move (>= 0.03%) over decision rows (X line, 5-day HX table)."""
    bxr = {}
    for r in dec or []:
        o = r.get("o15") if isinstance(r, dict) else None
        if o is None or abs(o) < 0.03 or not isinstance(r.get("bx"), dict):
            continue
        for k, v in r["bx"].items():
            if v:
                a = bxr.setdefault(k, [0, 0])
                a[0] += 1
                a[1] += 1 if (o > 0) == (v > 0) else 0
    return bxr


def box_hits_day(tape, day_start):
    return box_hits([r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)])


def compact_lines(journal, twins, tape, day_start, ast=None):
    """B575 (owner 15 Dec): BK2 - the day's whole picture in short codes (no words) so it reads fast and saves usage limit.
    T = every real trade; K = every paper track (n / wins / total / avg%% on premium); R = decision codes (count, share right 15 min later); X = each box alone;
    N = chain / data notes added by the report. Key printed once at the end."""
    hm = lambda ts: datetime.fromtimestamp(ts, IST).strftime("%H%M")
    out = ["BK2|T=सौदा K=ट्रैक R=फ़ैसला-कोड X=बॉक्स-अकेले"]
    js = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0)]
    _vsm = {str(w.get("id"))[:-3]: w for w in twins or [] if isinstance(w, dict) and w.get("kind") == "VS" and str(w.get("id") or "").endswith("-VS")}   # B599
    for j in js:
        ex = j.get("exit") or {}
        pk = 100.0 * (j.get("peak", 0) / j["entry"] - 1) if j.get("entry") and j.get("peak") else 0
        tr = 100.0 * (j.get("trough", 0) / j["entry"] - 1) if j.get("entry") and j.get("trough") else 0
        out.append("T|%s|%s %s|%s-%s|pk%+.1f lo%+.1f|%s|%s|%s" % (j.get("name"), j.get("side"), j.get("strike"), hm(j["t"]), hm(ex["t"]) if ex.get("t") else "..", pk, tr,
                                                          str(ex.get("reason") or "OPEN")[:14], ("%+d" % real_pnl(ex)) if isinstance(ex.get("pnl"), (int, float)) else "-", "L%s%s" % (j.get("lots") or 1, ("k%d" % j["st"]["k"]) if (j.get("st") or {}).get("k", 1) > 1 else ""))
                   + _prem_vs_code(j, _vsm.get(str(j.get("id")))) + ("|टैप" if _is_tap(j) else "") + _mc_code(j.get("mc")) + _entry_code(j))   # B585: market context at entry   # B584: a trade opened by a tap on the board (take_pick) is marked - it skips the bot's direction/wait limits and uses the board's stop/target
    if js:
        done = [j for j in js if isinstance(((j.get("exit") or {}).get("pnl")), (int, float))]
        line = "T=|n%d|w%d|%+d" % (len(js), sum(1 for j in done if j["exit"]["pnl"] > 0), sum(real_pnl(j["exit"]) for j in done))
        taps = [j for j in done if _is_tap(j)]
        if any(_is_tap(j) for j in js):   # B584: split the day into board taps and the bot's own trades
            bot = [j for j in done if not _is_tap(j)]
            line += "|टैप n%d %+d|बोट n%d %+d" % (sum(1 for j in js if _is_tap(j)), sum(j["exit"]["pnl"] for j in taps),
                                                    sum(1 for j in js if not _is_tap(j)), sum(real_pnl(j["exit"]) for j in bot))
        out.append(line)
        out.extend(step_line(js))   # B709
        mcd = [j for j in done if isinstance(j.get("mc"), dict) and j["mc"].get("m15") and not _is_tap(j)]
        if mcd:   # B585 idea B (records only): the bot's trades split by 'the move had already run' at entry
            a = [j for j in mcd if _mc_ran(j["mc"])]
            b = [j for j in mcd if not _mc_ran(j["mc"])]
            out.append("TB|चल-निकली n%d w%d %+d|बाकी n%d w%d %+d" % (len(a), sum(1 for j in a if j["exit"]["pnl"] > 0), sum(j["exit"]["pnl"] for j in a),
                                                               len(b), sum(1 for j in b if j["exit"]["pnl"] > 0), sum(j["exit"]["pnl"] for j in b)))
    if js:   # B592: names traded 2+ times today - n, re-entries within 15 min after a stop-loss, total
        _by = {}
        for j in sorted(js, key=lambda x: x.get("t", 0)):
            _by.setdefault(j.get("name"), []).append(j)
        _re = []
        for nm, lst in _by.items():
            if len(lst) < 2:
                continue
            rs = sum(1 for a, b in zip(lst, lst[1:]) if "STOP" in str((a.get("exit") or {}).get("reason") or "").upper()
                     and (a.get("exit") or {}).get("t") and 0 <= b.get("t", 0) - a["exit"]["t"] <= 900)
            _re.append((nm, len(lst), rs, sum(x["exit"]["pnl"] for x in lst if isinstance((x.get("exit") or {}).get("pnl"), (int, float)))))
        if _re:
            out.append("RE|" + "|".join("%s n%d sl15→%d %+d" % r for r in sorted(_re, key=lambda r: -r[1])[:6]))
    _da = da_line(js)
    if _da:
        out.append(_da)
    try:   # B603 items 17/19-25 (owner 17 Dec): loss reasons counted + what each C rule WOULD have blocked (shadow only, no trade change)
        out.extend(loss_c_lines(js))
    except Exception:
        pass
    try:   # B608 (owner 17 Dec, shadow only): D box coverage and the U-turn warning (new high/low while delta leans the other way)
        out.extend(delta_lines(js, [r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)]))
    except Exception:
        pass
    _ew = {}
    for r in tape or []:   # B592: what the engine refusals / bot errors were, top 3
        if isinstance(r, dict) and r.get("ew") and r.get("t", 0) >= (day_start or 0):
            _ew[r["ew"]] = _ew.get(r["ew"], 0) + 1
    if _ew:
        out.append("ER|बोट|" + "|".join("%s:%d" % kv for kv in sorted(_ew.items(), key=lambda kv: -kv[1])[:3]))
    acc = {}
    for w in twins or []:
        if not isinstance(w, dict) or w.get("t", 0) < (day_start or 0):
            continue
        ex = w.get("exit") or {}
        if w.get("entry") and isinstance(ex.get("pnl"), (int, float)):
            acc.setdefault(w.get("kind") or "?", []).append((ex["pnl"], 100.0 * ex["pnl"] / (w["entry"] * (w.get("qty") or 1))))
    try:   # B712: today's names, and the old four as a record
        _n5 = (ast or {}).get("n5") or {}
        if _n5:
            _o4 = [w for w in twins or [] if isinstance(w, dict) and w.get("kind") == "O4" and w.get("t", 0) >= (day_start or 0) and w.get("entry")]
            _v = [w["exit"]["pnl"] for w in _o4 if isinstance((w.get("exit") or {}).get("pnl"), (int, float))]
            out.append("N5|%s|%s|पुराने नाम सिर्फ़ रिकॉर्ड n%d %+d" % (str(_n5.get("d"))[5:], " ".join(_n5.get("names") or []) or "पुराने 4 (%s)" % _n5.get("why"), len(_o4), sum(_v)))
    except Exception:
        pass
    try:   # B654: data capture for the weekly stop/target study - trades with an in-trade path, with the 60-minute after-exit path, and the day ranges
        _jt = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0)]
        _pp = [j for j in _jt if isinstance(j.get("post2"), dict) and j["post2"].get("path")]
        out.append("DC|सौदे%d|पाथ%d|बाद60:%d(%dपॉइंट)|पूरे60:%d" % (len(_jt), sum(1 for j in _jt if len(j.get("path") or []) >= 2), len(_pp),
                   sum(len(j["post2"]["path"]) for j in _pp), sum(1 for j in _jt if isinstance(j.get("post2"), dict) and j["post2"].get("end") is not None)))
        _od = ((ast or {}).get("odr") or {})
        if _od:
            _d = sorted(_od)[-1]
            _cells = []
            for _n, _v in sorted(_od[_d].items()):
                _c = []
                for _s in ("U", "CE", "PE"):
                    _r = _v.get(_s)
                    if _r and _r.get("f"):
                        _c.append("%s%.1f" % ({"U": "u", "CE": "c", "PE": "p"}[_s], 100.0 * (_r["h"] - _r["l"]) / _r["f"]))
                _cells.append("%s %s" % (_n[:5], "/".join(_c)))
            out.append("OD|%s|दायरा%%|" % _d[5:] + "|".join(_cells))
    except Exception:
        pass
    try:   # B658: trades the old 70% vote limit (wv 60-70) and the old re-entry rule (rr) would have blocked: n / closed / wins / net
        _today = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0)]
        for _lab, _sel in (("WB|60-70", lambda j: isinstance(j.get("wv"), (int, float)) and j["wv"] < 70), ("RR|दोबारा", lambda j: j.get("rr"))):
            _g = [j for j in _today if _sel(j)]
            _gv = [j["exit"]["pnl"] for j in _g if isinstance((j.get("exit") or {}).get("pnl"), (int, float))]
            out.append("%s सौदे%d|बंद%d|जीते%d|%+d" % (_lab, len(_g), len(_gv), sum(1 for v in _gv if v > 0), sum(_gv)))
    except Exception:
        pass
    try:   # B657: the 11:00-11:59 trades the old noon11 block would have stopped (n / wins / total net)
        _nn = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0)
               and 11 * 60 <= (lambda d: d.hour * 60 + d.minute)(datetime.fromtimestamp(j["t"], IST)) < 12 * 60]
        _nv = [j["exit"]["pnl"] for j in _nn if isinstance((j.get("exit") or {}).get("pnl"), (int, float))]
        out.append("NN|11-12 सौदे%d|बंद%d|जीते%d|%+d" % (len(_nn), len(_nv), sum(1 for v in _nv if v > 0), sum(_nv)))
    except Exception:
        pass
    _ks = kind_stats(twins, journal, day_start)
    if "AS" in _ks:
        out.append("K|AS|n%d|w%d|%+d|real" % tuple(_ks["AS"]))
    for k in ("S", "I", "I5", "CS", "CI", "TR", "WV", "PB", "AP", "VS", "LF", "LI", "SB", "PG", "MS", "RD", "RX", "HD", "O4", "S15", "X5", "S10", "BO", "BW", "P5", "P8", "N1", "N2"):
        v = acc.get(k)
        if v:
            out.append("K|%s|n%d|w%d|%+d|%+.1f%%" % (k, len(v), sum(1 for x in v if x[0] > 0), sum(x[0] for x in v), sum(x[1] for x in v) / len(v)))
    dec = [r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)]
    codes = {}
    for r in dec:
        c = str(r.get("c"))
        c = "prem" if c.startswith("प्रीमियम ₹") else c
        codes.setdefault(c, []).append(r)
    _rk = sorted(codes.items(), key=lambda kv: -len(kv[1]))
    for code, rs in _rk[:8]:   # B595 (owner 16 Dec): top 8, the rest in one line
        judged = right = 0
        for r in rs:
            d, o = r.get("bd") or r.get("fd") or r.get("rd"), r.get("o15")   # B721: the big-move block stops before the boxes are read, so its own direction is judged
            if d and o is not None and abs(o) >= 0.03:
                judged += 1
                right += 1 if (o > 0) == (d > 0) else 0
        _rd = [r["rd"] for r in rs if r.get("rd")]
        out.append("R|%s|%d|%s" % (code[:12], len(rs), ("%d%%/%d" % (round(100.0 * right / judged), judged)) if judged else "-")
                   + ("|चाल ऊपर%d नीचे%d" % (_rd.count(1), _rd.count(-1)) if _rd else ""))
    if len(_rk) > 8:
        out.append("R|बाकी|%d कोड|%d|%s" % (len(_rk) - 8, sum(len(v) for _, v in _rk[8:]), ",".join("%s:%d" % (c[:9], len(v)) for c, v in _rk[8:14])))
    _nx = {}
    for r in codes.get("refresh") or []:   # B587 33f: what the "refresh" waits would meet next (the gate after fresh data)
        if r.get("nx"):
            _nx[r["nx"]] = _nx.get(r["nx"], 0) + 1
    if _nx:
        out.append("RF|" + ",".join("%s:%d" % kv for kv in sorted(_nx.items(), key=lambda kv: -kv[1])[:6]))
    for _lab, _rs in (("new", codes.get("trend") or []), ("old", [r for r in dec if r.get("tn")])):   # B588 33d: own-trend blocks vs passes the old NIFTY rule would have blocked
        if _rs:
            _j = _r = 0
            for r in _rs:
                d, o = r.get("bd") or r.get("fd"), r.get("o15")
                if d and o is not None and abs(o) >= 0.03:
                    _j += 1
                    _r += 1 if (o > 0) == (d > 0) else 0
            out.append("TG|%s|%d|%s|T%d" % (_lab, len(_rs), ("%d%%/%d" % (round(100.0 * _r / _j), _j)) if _j else "-", sum(1 for r in _rs if r.get("c") == "taken")))
    bxr = box_hits(dec)
    if bxr:
        out.append("X|" + "|".join("%s%d%%/%d" % (k, round(100.0 * a[1] / a[0]), a[0]) for k, a in sorted(bxr.items())))
    out.append("कुंजी: T|नाम|CE/PE strike|एंट्री-निकास hhmm|pk शिखर% lo तल%|कारण|नतीजा|लॉट|टैप=बोर्ड से हाथ का|pr खरीद प्रीमियम ₹|vs VS शैडो का स्टॉप=टारगेट% और उसका नतीजा ₹ (चल = खुला)|d दिन T रुझान R दायरा z झूले में ऊ ऊपर बी बीच नी नीचे r पिछले 15मि चाल/नाम की आम 15मि चाल • TB बोट के सौदे: चाल-निकली (r≥आम) बनाम बाकी • K|ट्रैक S सीधा-जुड़वाँ I उल्टा CS/CI तुरंत TR रुझान WV वोट PB पुलबैक AP सादा VS नाम-की-चाल वाला स्टॉप|n सौदे|w जीते|कुल|औसत% • R|कोड|बार|15मि बाद सही%/नमूने")
    return out


DA_OLD_S = 300


SHADOW_DATA_S = 60      # C1: box data older than this at entry
SHADOW_DAY_AGAINST = -0.3   # C3: the name already moved this much (%) against the trade since the open
# C6: target distance / stop distance below this. B661: never above the plain rule's own ratio (5/7 = 0.71), else C6 "blocked" every trade; 0.02 = rounding room
SHADOW_RR_MIN = 1.0 if SIMPLE_PCT >= SIMPLE_STOP_PCT else round(SIMPLE_PCT / SIMPLE_STOP_PCT - 0.02, 3)
SHADOW_CODES = (("C1", "पुराना-डेटा"), ("C2", "स्टॉप-बाद"), ("C3", "दिन-उल्टा"), ("C4", "बीच-ज़ोन"), ("C5", "बॉक्स-असहमत"), ("C6", "अनुपात"),
                ("C7", "डेल्टा-उल्टा"),   # B608: the D (delta) box leaned against the trade at entry
                ("C8", "20मि-दोबारा"), ("C9", "T-उल्टा"))   # B645 (owner 21 Dec "हाँ, शैडो में जोड़ो"): shadow only, decide 24 Dec
SHADOW_REENTRY_S = 1200   # C8: same name + same side within 20 min after a TARGET or STOP exit
SHADOW_BE_PCT = 2.5       # BE: stop moved to the entry price once the premium was this % up


def shadow_flags(j, prev=None):
    """B603: which shadow rule (C1-C6) would have blocked this trade. Value True / False, or None when the trade has no data for it.
    prev = the same name's previous trade today. Records only - the bot never reads this."""
    f = {}
    da = j.get("da") if isinstance(j.get("da"), dict) else {}
    _ages = [v for k, v in da.items() if k in ("T", "C", "M", "F", "O") and isinstance(v, (int, float))]
    f["C1"] = (max(_ages) > SHADOW_DATA_S) if _ages else None
    pe = (prev or {}).get("exit") or {}
    f["C2"] = bool(prev) and "STOP" in str(pe.get("reason") or "").upper() and bool(pe.get("t")) and 0 <= j.get("t", 0) - pe["t"] <= 900
    mc = j.get("mc") if isinstance(j.get("mc"), dict) else {}
    f["C3"] = (mc["day"] <= SHADOW_DAY_AGAINST) if isinstance(mc.get("day"), (int, float)) else None
    f["C4"] = (0.2 < mc["pos"] < 0.8) if isinstance(mc.get("pos"), (int, float)) else None
    bx = j.get("bx") if isinstance(j.get("bx"), dict) else {}
    five = [bx[k] for k in ("T", "C", "M", "F", "O") if k in bx]
    d = 1 if j.get("side") == "CE" else -1
    f["C5"] = (not all(v == d for v in five)) if len(five) == 5 else None
    f["C7"] = (bx["D"] == -d) if bx.get("D") in (1, -1, 0) else None
    f["C8"] = (bool(prev) and prev.get("side") == j.get("side") and bool(pe.get("t"))
               and any(k in str(pe.get("reason") or "").upper() for k in ("TARGET", "STOP"))
               and 0 <= j.get("t", 0) - pe["t"] <= SHADOW_REENTRY_S)
    f["C9"] = (bx["T"] == -d) if bx.get("T") in (1, -1, 0) else None
    try:
        e, sp, tg = float(j["entry"]), float(j["stop"]), float(j["target"])
        f["C6"] = ((tg - e) / (e - sp) < SHADOW_RR_MIN) if e > sp and tg > e else None
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        f["C6"] = None
    return f


def loss_c_lines(js):
    """B603 items 17 + 19 (owner 17 Dec): L = today's losing trades by reason (a trade can have several);
    SH = per rule C1-C6: trades it would have blocked, their P&L, and the day's net without them. Shadow only."""
    done = sorted([j for j in js or [] if isinstance(j, dict) and isinstance((j.get("exit") or {}).get("pnl"), (int, float))], key=lambda x: x.get("t", 0))
    if not done:
        return []
    last = {}
    flags = []
    for j in sorted([j for j in js or [] if isinstance(j, dict)], key=lambda x: x.get("t", 0)):
        fl = shadow_flags(j, last.get(j.get("name")))
        last[j.get("name")] = j
        if j in done:
            flags.append((j, fl))
    net = sum(j["exit"]["pnl"] for j in done)
    losers = [(j, fl) for j, fl in flags if j["exit"]["pnl"] < 0]
    lpart = []
    for c, w in SHADOW_CODES:
        hit = [j for j, fl in losers if fl.get(c)]
        if hit:
            lpart.append("%s %s n%d %+d" % (c, w, len(hit), sum(j["exit"]["pnl"] for j in hit)))
    none = [j for j, fl in losers if not any(fl.get(c) for c, _ in SHADOW_CODES)]
    if none:
        lpart.append("अन्य n%d %+d" % (len(none), sum(j["exit"]["pnl"] for j in none)))
    out = ["L|हार n%d %+d|" % (len(losers), sum(j["exit"]["pnl"] for j, _ in losers)) + "|".join(lpart)] if losers else ["L|हार 0"]
    sp = []
    for c, _w in SHADOW_CODES:
        blk = [j for j, fl in flags if fl.get(c)]
        unk = sum(1 for _j, fl in flags if fl.get(c) is None)
        bp = sum(j["exit"]["pnl"] for j in blk)
        sp.append("%s रोकता n%d %+d→नेट %+d%s" % (c, len(blk), bp, net - bp, (" ?%d" % unk) if unk else ""))
    # B645 BE: a loser whose premium had been >= +2.5% would have closed near 0 with the stop moved to the entry (approx.: path order not checked)
    _be = [j for j in done if j["exit"]["pnl"] < 0 and j.get("entry") and j.get("peak") and 100.0 * (j["peak"] / j["entry"] - 1) >= SHADOW_BE_PCT]
    _bs = -sum(j["exit"]["pnl"] for j in _be)
    sp.append("BE%g बचाता n%d %+d→नेट %+d" % (SHADOW_BE_PCT, len(_be), _bs, net + _bs))
    out.append("SH|नेट %+d|" % net + "|".join(sp) + "|(सिर्फ़ बोट+बोर्ड के सौदे, दिन का कुल HS में)")
    return out


def delta_lines(js, dec):
    """B608: DF = decision rows that had a D (delta) lean / all decision rows, and how they leaned (+ / - / flat).
    DU = open trades where the future made a new high (CE) / low (PE) while the last 5 minutes' delta leaned the other way:
    count, premium % at that moment vs the real exit %, ₹ an exit there would have given vs the real ₹, and how often it was better. Shadow only."""
    out = []
    if dec:
        dd = [r["bx"]["D"] for r in dec if isinstance(r.get("bx"), dict) and r["bx"].get("D") in (1, -1, 0)]
        out.append("DF|%d/%d|+%d -%d =%d" % (len(dd), len(dec), dd.count(1), dd.count(-1), dd.count(0)))
    w = [j for j in js or [] if isinstance(j, dict) and isinstance((j.get("du") or {}).get("w"), list) and j.get("entry")]
    seen = sum(1 for j in js or [] if isinstance(j, dict) and isinstance(j.get("du"), dict))
    if not w:
        if seen:
            out.append("DU|चेतावनी 0|देखे %d" % seen)
        return out
    wp, rp, wr, rr, better, done = [], [], 0.0, 0.0, 0, 0
    for j in w:
        e, wpx = float(j["entry"]), float(j["du"]["w"][1])
        wp.append(100.0 * (wpx / e - 1))
        ex = j.get("exit") or {}
        if isinstance(ex.get("px"), (int, float)) and isinstance(ex.get("pnl"), (int, float)):
            done += 1
            rp.append(100.0 * (ex["px"] / e - 1))
            q = j.get("qty") or 1
            wr += (wpx - e) * q - 50.0   # qty = units at entry (lot size x lots); 50 = rough fees
            rr += ex["pnl"]
            better += 1 if wpx > ex["px"] else 0
    out.append("DU|चेतावनी %d/%d|वहाँ %+.1f%%%s|%s" % (len(w), seen, sum(wp) / len(wp), (" असल %+.1f%%" % (sum(rp) / len(rp))) if rp else "",
                                                ("बंद %d ≈₹%+d बनाम %+d|बेहतर %d" % (done, wr, rr, better)) if done else "सब खुले"))
    return out


def da_line(js):
    """B595 (owner 16 Dec): trades whose box data was older than 5 minutes at entry (from the T-line da ages), e.g. TITAN O1052."""
    bad = []
    for j in js or []:
        da = j.get("da") if isinstance(j.get("da"), dict) else {}
        old = sorted(((k, v) for k, v in da.items() if k != "R" and isinstance(v, (int, float)) and v > DA_OLD_S), key=lambda kv: -kv[1])
        if old:
            bad.append("%s@%s %s" % (j.get("name"), datetime.fromtimestamp(j.get("t", 0), IST).strftime("%H%M"), " ".join("%s%d" % kv for kv in old[:3])))
    withda = sum(1 for j in js or [] if isinstance(j.get("da"), dict) and j["da"])
    if not withda:
        return None
    return "DA|>%ds|n%d/%d" % (DA_OLD_S, len(bad), withda) + ("|" + "|".join(bad[:8]) if bad else "")


def tb_stats(journal, day_start=None):
    """B595: [n, wins, total] of the bot's own trades where the move had already run at entry (the TB 'चल-निकली' group) - kept per day for the H table."""
    a = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0) and not _is_tap(j)
         and isinstance((j.get("exit") or {}).get("pnl"), (int, float)) and isinstance(j.get("mc"), dict) and j["mc"].get("m15") and _mc_ran(j["mc"])]
    return [len(a), sum(1 for j in a if j["exit"]["pnl"] > 0), sum(j["exit"]["pnl"] for j in a)] if a else None


def q429_line(tape, day_start, em, n429=0):
    """B595 (owner 16 Dec): what the Dhan 429s cost - minutes with a 429 (em = {"HH:MM": n} from dhan-count.json) matched with the bot's
    decision rows in those minutes: fresh-data waits ("refresh"), trades taken, bot errors."""
    em = em if isinstance(em, dict) else {}
    hm = lambda ts: datetime.fromtimestamp(ts, IST).strftime("%H:%M")
    dec = [r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)]
    allref = [r for r in dec if r.get("c") == "refresh"]
    if not em:
        if n429:   # B597: the DH line counted 429s but no minute list was kept (minutes are recorded only since B595) - do not say "all without 429"
            return "Q4|429 मिनट दर्ज नहीं (कुल 429 %d)|ताज़ा-डेटा रुके %d" % (n429, len(allref))
        return "Q4|429 मिनट 0|ताज़ा-डेटा रुके %d (सब बिना 429)" % len(allref)
    inm = [r for r in dec if hm(r["t"]) in em]
    ref = [r for r in inm if r.get("c") == "refresh"]
    tk = [r for r in inm if r.get("c") in ("taken", "सौदा लिया")]
    ew = [r for r in tape or [] if isinstance(r, dict) and r.get("ew") and r.get("t", 0) >= (day_start or 0) and hm(r["t"]) in em]
    ok15 = [r for r in ref if (r.get("bd") or r.get("fd")) and r.get("o15") is not None and abs(r["o15"]) >= 0.03]
    right = sum(1 for r in ok15 if (r["o15"] > 0) == ((r.get("bd") or r.get("fd")) > 0))
    return "Q4|429 मिनट %d (%d बार)|उन मिनटों में फ़ैसले %d|ताज़ा-डेटा रुके %d/%d|सही-दिशा वाले रुके %d/%d|सौदे लिए %d|बोट-त्रुटि %d" % (
        len(em), sum(em.values()), len(inm), len(ref), len(allref), right, len(ok15), len(tk), len(ew))


def wv_report_lines(journal, tape, day_start, tape_path=None, now=None):
    """B617 (owner 18 Dec "15 सुधार"): WV = each input's weight today (CE/PE, accuracy-50; 0 = not used) and the score of every trade;
    FS = trades the removed filters (inc = incomplete, cat = 3-of-4 categories, low = low confidence) would have blocked, and their Rs;
    TR = win / Rs of today's trades by the name's own day trend (चढ़ता / गिरता / रेंज) and decisions with a trend that were not taken."""
    out = []
    now = now or time.time()
    try:
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        w = wv_engine.apply_holds(wv_engine.weights_from(wv_engine.tally(wv_engine.archive_rows(tape_path, day))), day)   # B639
        out.append(wv_engine.wv_line(w) + "|%s से %s" % ("चालू" if wv_engine.on(now) else "बंद", wv_engine.WV_FROM))
    except Exception as exc:
        out.append("WV|पढ़ नहीं सके (%s)" % type(exc).__name__)
    js = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0) and j.get("wv") is not None]
    done = [j for j in js if isinstance((j.get("exit") or {}).get("pnl"), (int, float))]
    if js:
        out.append("WV|सौदे|" + " ".join("%s:%.0f%s%s" % (j.get("name"), j["wv"], ("%+d" % j["exit"]["pnl"]) if j in done else "", "(%s/%s)" % tuple(j["wvn"]) if j.get("wvn") else "") for j in js[:12]))
        fs = [j for j in done if j.get("of")]
        out.append("FS|पुराने फ़िल्टर रोकते %d/%d सौदे|₹%+d|बाकी ₹%+d|%s|(देर का असर नहीं मापा)" % (
            len(fs), len(done), sum(j["exit"]["pnl"] for j in fs), sum(j["exit"]["pnl"] for j in done if not j.get("of")),
            ",".join("%s:%d" % (k, sum(1 for j in fs if k in j["of"])) for k in ("inc", "cat", "low"))))
        g = {}
        for j in done:
            e = g.setdefault(j.get("tl") or "-", [0, 0, 0])
            e[0] += 1
            e[1] += 1 if j["exit"]["pnl"] > 0 else 0
            e[2] += j["exit"]["pnl"]
        out.append("TR|" + " ".join("%s:%d/%d ₹%+d" % (k, v[1], v[0], v[2]) for k, v in sorted(g.items())))
    dec = [r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)
           and isinstance((r.get("sx") or {}).get("dm"), (int, float)) and abs(r["sx"]["dm"]) >= wv_engine.DAY_TREND_MIN and r.get("c") != "taken"]
    if dec:
        ok = [r for r in dec if isinstance(r.get("o15"), (int, float)) and abs(r["o15"]) >= wv_engine.WV_MOVE_MIN]
        good = sum(1 for r in ok if (r["o15"] > 0) == (r["sx"]["dm"] > 0))
        out.append("TR|छूटे रुझान-फ़ैसले %d|15मि बाद रुझान चला %d/%d" % (len(dec), good, len(ok)))
    return out



def day_stop_pick(trades, level=None, loss=None):
    """B683: the bot's trades of one day as (opened, closed or None, net or None, ...) -> (the ones a bot that took no NEW trade once the day's closed net
    reached +level (or fell to -loss) would have had, the moment it would have stopped or None). Trades open at that moment stay in with their real result."""
    level = DAY_STOP_RS if level is None else level
    cum, stop = 0.0, None
    for t1, v in sorted((x[1], x[2]) for x in trades if isinstance(x[1], (int, float)) and isinstance(x[2], (int, float))):
        cum += v
        if cum >= level or (loss is not None and cum <= -loss):
            stop = t1
            break
    return [x for x in trades if stop is None or x[0] <= stop], stop


def day_lots_pick(trades, seq=None):
    """B683: "1-2-4 लॉट" - trades in the order they were opened; each one's lots come only from the trades already closed when it opened: 1, after a loss 2,
    after two 4; no new trade once the day's closed net is above 0 or three trades in a row have lost. -> [(trade, lots)]."""
    seq, out = seq or DAY_LOTS, []
    for x in sorted(trades, key=lambda r: r[0]):
        done = sorted((o for o, _n in out if isinstance(o[1], (int, float)) and isinstance(o[2], (int, float)) and o[1] <= x[0]), key=lambda o: o[1])
        streak = 0
        for o in reversed(done):
            if o[2] > 0:
                break
            streak += 1
        net = sum(o[2] * n - DAY_LOT_COST * (n - 1) for o, n in out if o in done)
        if streak >= len(seq) or (done and net > 0):
            break
        out.append((x, seq[min(streak, len(seq) - 1)]))
    return out


def day_lots_count(trades, seq=None):
    """B712: the lots of every trade of a day when each closed loss moves the count (step_count): 1, after a loss the 2nd, after two the 3rd; a win or the third loss puts it back.
    -> [(trade, lots)], every trade of the day."""
    seq = seq or DAY_LOTS
    rows = [{"t": x[0], "x": None if x[1] is None else (x[1], x[2])} for x in trades]
    return [(x, seq[step_count([r for r in rows if r["x"] is not None and r["x"][0] <= x[0]], 0)["k"] - 1]) for x in sorted(trades, key=lambda r: r[0])]


def duel_view(du, run=None):
    """B667: {"since", "d", "a": the bot with its real lots, "o": the same trades at 1 lot, "r": every trade the other way round, "b": what the direction rule stopped, "w": stop 15% / target 5%, "x": sold after 5 minutes, "p" / "q": stop 10% with target 5% / 7%} - each {"n", "open", "w", "l", "net"} of the day (running trades at their price now)
    and {"tn", "tw", "tnet"} since the first day, today included."""
    if "a" not in du["tot"]:   # B709: a record from before the lot chain
        du = dict(du, a=du.get("o") or {}, tot=dict(du["tot"], a=du["tot"].get("o")))
    out = {"since": du.get("since"), "d": du.get("d")}
    for k in DUEL_KEYS:
        du.setdefault(k, {})
        v = [x for x in du[k].values() if isinstance(x, (int, float))]
        t = du["tot"].get(k) or [0, 0, 0.0]
        net = sum(v) + (run or {}).get(k, 0.0)
        out[k] = {"n": len(du[k]), "open": len(du[k]) - len(v), "w": sum(1 for x in v if x > 0), "l": sum(1 for x in v if x <= 0), "net": round(net),
                  "tn": t[0] + len(v), "tw": t[1] + sum(1 for x in v if x > 0), "tnet": round(t[2] + sum(v))}
        if (du.get("from") or {}).get(k):
            out[k]["from"] = du["from"][k]
        e = du.get("era")
        if isinstance(e, dict):   # B712: the same line since the bot's rule last changed, closed trades only (Home shows this one, the full total stays beside it)
            p = (e.get("pre") or {}).get(k) or [0, 0, 0.0]
            out.setdefault("era", {"from": e.get("from"), "m": e.get("m")})[k] = {"n": len(v), "net": round(sum(v)), "tn": out[k]["tn"] - p[0], "tw": out[k]["tw"] - p[1], "tnet": round(t[2] + sum(v) - p[2])}
    for k in DAY_KEYS:   # B683: worst day so far (today's running net included) and the frozen levels
        w = (du.get("worst") or {}).get(k)
        if out[k]["n"]:
            w = out[k]["net"] if w is None else min(w, out[k]["net"])
        out[k]["worst"] = round(w) if isinstance(w, (int, float)) else None
    if du.get("eras"):
        out["eras"] = du["eras"][-40:]
    out["s"].update(at=du.get("s_at"), lvl=DAY_STOP_RS)
    out["s2"].update(at=du.get("s2_at"), lvl=DAY_STOP_RS, loss=DAY_LOSS_RS)
    return out


def kind_stats(twins, journal, day_start=None):
    """B576: {kind: [n, wins, total]} for today - AS = the real (straight) trades of the journal, every other key a paper twin track."""
    out = {}
    for j in journal or []:
        if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0):
            pnl = (j.get("exit") or {}).get("pnl")
            if isinstance(pnl, (int, float)):
                a = out.setdefault("AS", [0, 0, 0])
                a[0] += 1
                a[1] += 1 if pnl > 0 else 0
                a[2] += pnl
    for w in twins or []:
        if isinstance(w, dict) and w.get("t", 0) >= (day_start or 0):
            pnl = (w.get("exit") or {}).get("pnl")
            if w.get("entry") and isinstance(pnl, (int, float)):
                a = out.setdefault(w.get("kind") or "?", [0, 0, 0])
                a[0] += 1
                a[1] += 1 if pnl > 0 else 0
                a[2] += pnl
    return out


def rules_line():
    """B576: the rules that were live when this report was made (so days can be compared with the right rule set)."""
    return "Z|cut%d|be%g|beAP%g|pf%d|ent%s|half%s|bench%d@%s|sp%g|box%s/%d|rs%d|sl%g|plain%d|sig%d|noon%d" % (
        1 if EARLY_CUT_ON else 0, EXP_BE_PCT, TWIN_BE_PCT, 1 if PLAN_FALLBACK else 0, ENTRY_FROM or "-", HALF_BEFORE or "-", len(BENCH), BENCH_UNTIL,
        SIMPLE_PCT, os.environ.get("BOTKING_BOXES", "T,C,M,F,O").replace(",", ""), MIN_BOXES, 1 if REAL_STRAIGHT else 0, SIMPLE_STOP_PCT, 1 if PLAIN_EXITS else 0, 1 if SIG_LIMIT else 0, 1 if wv_engine.NOON_ON else 0)


def compact_extra(journal, tape, day_start, fstat=None, cost_per_order=25.0, vix=None):
    """B576: more BK2 lines - M market (NIFTY from the tape), P money check (bot net / costs / gross), N per-name funnel, G gate counters.
    B595: M also for BANKNIFTY / SENSEX (when the tape has them) and India VIX (last value / change)."""
    out = []
    for _ix in ("NIFTY", "BANKNIFTY", "SENSEX"):
        ni = [r for r in tape or [] if isinstance(r, dict) and r.get("n") == _ix and r.get("t", 0) >= (day_start or 0) and isinstance(r.get("s"), (int, float))]
        if ni:
            ss = [r["s"] for r in ni]
            o, h, l, c = ss[0], max(ss), min(ss), ss[-1]
            if o:
                out.append("M|%s|o%.0f h%.0f l%.0f c%.0f|rng%.2f%%|mv%+.2f%%|%s" % ({"BANKNIFTY": "BN", "SENSEX": "SX"}.get(_ix, _ix), o, h, l, c, 100.0 * (h - l) / o, 100.0 * (c - o) / o, "T" if abs(c - o) >= 0.6 * (h - l) else "R"))
        elif _ix != "NIFTY":
            out.append("M|%s|टेप में नहीं" % {"BANKNIFTY": "BN", "SENSEX": "SX"}[_ix])
    if isinstance(vix, dict) and vix.get("ltp") is not None:
        out.append("M|VIX|%s|chg%s%%|@%s" % (vix.get("ltp"), vix.get("chg"), datetime.fromtimestamp(vix["at"], IST).strftime("%H%M") if isinstance(vix.get("at"), (int, float)) else "-"))
    js = [j for j in journal or [] if isinstance(j, dict) and j.get("t", 0) >= (day_start or 0)]
    done = [j for j in js if isinstance((j.get("exit") or {}).get("pnl"), (int, float))]
    if js:
        net = sum(real_pnl(j["exit"]) for j in done)   # B709: the real lots
        cost = 2 * cost_per_order * len(done)
        out.append("P|bot n%d|net%+d|cost~%d|gross~%+d|(सिर्फ़ बोट + बोर्ड के सौदे; दिन का कुल नहीं, वह HS में)" % (len(done), net, cost, net + cost))
    dec = [r for r in tape or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("t", 0) >= (day_start or 0)]
    per = {}
    for r in dec:
        c = str(r.get("c"))
        c = "prem" if c.startswith("प्रीमियम ₹") else c[:9]
        d = per.setdefault(r.get("n"), {})
        d[c] = d.get(c, 0) + 1
    _all = sorted(per.items(), key=lambda kv: (-kv[1].get("taken", 0) - kv[1].get("सौदा लिया", 0), -sum(kv[1].values())))
    rows = _all[:8]   # B595 (owner 16 Dec): top 8, the rest in one line
    for n, d in rows:
        top = sorted(d.items(), key=lambda kv: -kv[1])[:3]
        out.append("N|%s|%d|%s|T%d" % (n, sum(d.values()), ",".join("%s:%d" % kv for kv in top), d.get("taken", 0) + d.get("सौदा लिया", 0)))
    if len(_all) > 8:
        _rest = _all[8:]
        out.append("N|बाकी|%d नाम|%d|T%d" % (len(_rest), sum(sum(d.values()) for _, d in _rest), sum(d.get("taken", 0) + d.get("सौदा लिया", 0) for _, d in _rest)))
    if isinstance(fstat, dict) and fstat:
        out.append("G|" + "|".join("%s:%s" % (k, (len(v) if isinstance(v, list) else v)) for k, v in sorted(fstat.items()) if k != "day"))
    return out


def grid_lines(twins, day_start=None):
    """B527: for each track, the stop/target pairs ranked by total after Rs50 per trade (1 lot); 5/5 shown for reference. Pair = stop%/target% on the premium."""
    tit = {"S": "सीधा-जुड़वाँ", "I": "उल्टा-जुड़वाँ", "CI": "उल्टा तुरंत", "CS": "सीधा तुरंत", "TR": "रुझान-दिन", "WV": "शैडो वोट", "PB": "पुलबैक-एंट्री", "AP": "असली+3%BE"}
    out = []
    for kind in ("CI", "CS", "S", "I", "TR", "WV", "PB", "AP"):
        ws = [w for w in twins or [] if isinstance(w, dict) and w.get("kind") == kind and w.get("entry") and w.get("gd") and (day_start is None or w.get("t", 0) >= day_start)]
        if not ws:
            continue
        tot = {}
        for w in ws:
            q = w.get("qty") or 1
            for k, (px, why) in (w.get("g") or {}).items():
                c = tot.setdefault(k, [0, 0, 0.0])
                pnl = (px - w["entry"]) * q - 50.0
                c[0] += 1
                c[1] += 1 if pnl > 0 else 0
                c[2] += pnl
        rank = sorted(tot.items(), key=lambda kv: -kv[1][2])
        pick = rank[:4] + ([x for x in rank if x[0] == "5/5" and x not in rank[:4]])
        out.append("  %s (%d सौदे पूरे): " % (tit[kind], len(ws)) + " | ".join("स्टॉप%s%%/टारगेट%s%% जीते %d/%d कुल %+d" % (k.split("/")[0], k.split("/")[1], c[1], c[0], c[2]) for k, c in pick))
    if not out:
        return ["स्टॉप/टारगेट के जोड़े (3/4/5%% x 3/4/5/6%%): अभी कोई पूरा सौदा नहीं"]
    return ["स्टॉप/टारगेट के जोड़े — हर ट्रैक में सबसे अच्छे 4 + 5/5 (पहले-छुआ, ₹50 खर्च, 1 लॉट; 60 मिनट/15:15 तक):"] + out


def twin_market_lines(twins, day_start=None):
    """B525 (owner 11 Dec): every paper track split by the market at entry (NIFTY % since open: up >= +0.3 / down <= -0.3 / flat) and by whether the bought direction went WITH the market
    (CE in an up market, PE in a down market) or AGAINST it; plus how far the premium ran (best +x%) and went on after the exit - for the profit-booking / stop research."""
    tw = [w for w in twins or [] if isinstance(w, dict) and w.get("entry") and (w.get("exit") or {}).get("pnl") is not None and (day_start is None or w.get("t", 0) >= day_start)]
    if not tw:
        return ["बाज़ार की दिशा के हिसाब से ट्रैक: अभी कोई बंद सौदा नहीं"]
    tit = {"S": "सीधा-जुड़वाँ", "I": "उल्टा-जुड़वाँ", "CI": "उल्टा तुरंत", "CS": "सीधा तुरंत", "TR": "रुझान-दिन", "WV": "शैडो वोट", "PB": "पुलबैक-एंट्री", "AP": "असली+3%BE"}
    grp = {}
    for w in tw:
        mv = w.get("mv")
        if not isinstance(mv, (int, float)) or abs(mv) < 0.3:
            b = "बाज़ार सपाट"
        else:
            up = mv > 0
            b = ("तेज़ी में साथ" if (w["side"] == "CE") == up else "तेज़ी में उल्टा") if up else ("मंदी में साथ" if (w["side"] == "PE") else "मंदी में उल्टा")
        grp.setdefault((w.get("kind") or "S", b), []).append(w)
    out = ["बाज़ार की दिशा के हिसाब से ट्रैक (साथ = CE तेज़ी में / PE मंदी में; सौदे • जीते • कुल):"]
    for (k, b), v in sorted(grp.items()):
        out.append("  %s • %s: %d • %d • %+d" % (tit.get(k, k), b, len(v), sum(1 for w in v if w["exit"]["pnl"] > 0), sum(w["exit"]["pnl"] for w in v)))
    hi = [100.0 * (w["hi"] - w["entry"]) / w["entry"] for w in tw if w.get("hi")]
    if hi:
        n = len(hi)
        out.append("  प्रीमियम का शिखर (एंट्री से): %d सौदों में +3%% तक %d • +5%% तक %d • +8%% तक %d • औसत शिखर %+.1f%%" % (
            n, sum(1 for x in hi if x >= 3), sum(1 for x in hi if x >= 5), sum(1 for x in hi if x >= 8), sum(hi) / n))
    af = [(w["exit"]["reason"], 100.0 * (w["pp"]["hi"] - w["exit"]["px"]) / w["exit"]["px"], 100.0 * (w["pp"]["lo"] - w["exit"]["px"]) / w["exit"]["px"]) for w in tw if w.get("pp") and w["exit"].get("px")]
    for reason in ("TARGET", "STOP_LOSS"):
        v = [x for x in af if x[0] == reason]
        if v:
            out.append("  %s के बाद 30 मिनट में (निकास-भाव से): %d सौदे • औसत ऊँचा %+.1f%% • औसत नीचा %+.1f%%" % (reason, len(v), sum(x[1] for x in v) / len(v), sum(x[2] for x in v) / len(v)))
    return out


def missed_lines(rows, day_start=None):
    """B518 (owner 11 Dec): the names the bot did NOT trade (it had a lean, a reason stopped it): what the underlying did in the next 10 and 15 minutes -
    with the signal's direction and with the INVERTED direction (the experiment trades inverted), and whether +-0.15% (about +-5% on the option) was reachable.
    Grouped by the reason that stopped it, so the weak rule can be named."""
    rows = [r for r in rows or [] if isinstance(r, dict) and r.get("k") == "d" and r.get("c") != "taken" and (day_start is None or r.get("t", 0) >= day_start)]
    groups = {}
    for r in rows:
        d = r.get("bd") or r.get("fd")
        if not d or r.get("o15") is None:
            continue
        groups.setdefault(r["c"], []).append(r)
    if not groups:
        return ["छोड़े गए नाम (बॉट ने सौदा नहीं लिया): अभी 15 मिनट का नतीजा किसी का नहीं आया"]
    out = ["छोड़े गए नाम: बाद की चाल (अंडरलाइंग; 'संकेत' = संकेत की दिशा, 'उल्टा' = प्रयोग की दिशा; 0.15% ऊपर-नीचे ≈ ऑप्शन पर ±5%):"]
    for code, rs in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:8]:
        parts = []
        for h, key in ((10, "o10"), (15, "o15")):
            v = [((r.get("bd") or r.get("fd")) > 0, r[key]) for r in rs if r.get(key) is not None]
            v = [(up, o) for up, o in v]
            if not v:
                continue
            sig = [o if up else -o for up, o in v]   # move in the signal's direction
            ok = sum(1 for x in sig if x > 0.03)
            bad = sum(1 for x in sig if x < -0.03)
            parts.append("%d मि: %d में संकेत सही %d / उल्टा सही %d • औसत संकेत-दिशा %+.2f%%" % (h, len(v), ok, bad, sum(sig) / len(sig)))
        pk = [r for r in rs if "mx" in r and "mn" in r]
        if pk:
            fav = sum(1 for r in pk if ((r["mx"] if (r.get("bd") or r.get("fd")) > 0 else -r["mn"]) >= 0.15))
            inv = sum(1 for r in pk if ((-r["mn"] if (r.get("bd") or r.get("fd")) > 0 else r["mx"]) >= 0.15))
            parts.append("15 मि में 0.15%% तक पहुँचा: संकेत-दिशा %d/%d • उल्टी दिशा %d/%d" % (fav, len(pk), inv, len(pk)))
        out.append("  %s (%d बार): %s" % (code, len(rs), " | ".join(parts)))
    return out


def postexit_backfill(journal, bars):
    """B478 (owner 09 Dec): the SAME question answered from the stored 1-minute candles of the past days: for every losing bot exit that lies inside the
    candle window, how far did the underlying go in our direction 15 / 30 / 60 minutes later? Split: stop-loss exits vs the guard's own exits."""
    groups = {"STOP_LOSS": [], "गार्ड/अन्य": []}
    for j in journal or []:
        try:
            ex = j.get("exit") or {}
            pnl = ex.get("pnl")
            ser = bars.get(j.get("name")) or []
            if not isinstance(pnl, (int, float)) or pnl >= 0 or not ser:
                continue
            t0 = ex["t"]
            if ser[0][0] > t0 or ser[-1][0] < t0:
                continue
            i0 = max(i for i, b in enumerate(ser) if b[0] <= t0)
            s0 = float(ser[i0][4])
            if s0 <= 0:
                continue
            sign = 1.0 if j.get("side") == "CE" else -1.0
            res = {}
            for h in (15, 30, 60):
                tgt = t0 + h * 60
                if ser[-1][0] < tgt:
                    continue
                k = min(range(len(ser)), key=lambda q: abs(ser[q][0] - tgt))
                res[h] = sign * 100.0 * (float(ser[k][4]) - s0) / s0
            if res:
                groups["STOP_LOSS" if str(ex.get("reason")) == "STOP_LOSS" else "गार्ड/अन्य"].append(res)
        except Exception:
            continue
    out = []
    for g, rows in groups.items():
        if not rows:
            continue
        parts = []
        for h in (15, 30, 60):
            v = [r[h] for r in rows if h in r]
            if v:
                parts.append("%d मि: %d में से %d लौटे, औसत %+.2f%%" % (h, len(v), sum(1 for x in v if x > 0.1), sum(v) / len(v)))
        if parts:
            out.append("  %s निकास (%d) — %s" % (g, len(rows), " • ".join(parts)))
    return ["बीते हारे निकासों पर (कैंडल से, निकास के बाद अंडरलाइंग हमारी दिशा में):"] + out if out else ["बीते हारे निकासों पर (कैंडल से): कैंडल-अवधि में कोई हारा निकास नहीं मिला"]


def scout_summary(rows, day_start=None):
    """Plain Hindi lines: how many names qualified, how often the TOP candidate's lean was right 15 minutes later, and which names
    were reliable (needs a few days of data before it means anything)."""
    rows = [r for r in rows or [] if isinstance(r, dict) and (day_start is None or r.get("t", 0) >= day_start)]
    if not rows:
        return []
    last = rows[-1]
    out = ["ऑटो-बोट छाया-स्काउट (सभी ऑप्शन वाले नाम, सौदा नहीं): %d मिनट • अभी %d/%d नाम शर्त पर" % (len(rows), last.get("n", 0), last.get("total", 0))]
    if last.get("top"):
        out.append("  अभी के शीर्ष: " + " | ".join("%s %s %.0f%%(वर्ग %d)" % (c[0], "तेज़ी" if c[1] > 0 else "मंदी", c[2], c[5]) for c in last["top"][:3]))
    top1 = [(r["top"][0]) for r in rows if r.get("top")]
    j = k = 0
    per = {}
    for r in rows:
        for rank, c in enumerate(r.get("top") or []):
            o = (c[7].get("o15") if len(c) > 7 else None)
            if o is None or abs(o) < 0.03:
                continue
            ok = (o > 0) == (c[1] > 0)
            if rank == 0:
                j += 1
                k += 1 if ok else 0
            st = per.setdefault(c[0], [0, 0])
            st[0] += 1
            st[1] += 1 if ok else 0
    if j:
        out.append("  सबसे ऊपर वाले दावेदार की दिशा 15 मिनट बाद सही: %d%% (%d में)" % (round(100.0 * k / j), j))
    good = sorted(((n, a, b) for n, (a, b) in per.items() if a >= 5), key=lambda x: -x[2] / x[1])
    if good:
        out.append("  नाम-वार (≥5 मौक़े): " + " • ".join("%s %d%%/%d" % (n, round(100.0 * b / a), a) for n, a, b in good[:8]))
    return out


def pool_summary(cfg, state):
    """B322: plain Hindi lines about the 11-name pool from the saved cfg/state (used by the server report)."""
    pc = dict(POOL_DEFAULT)
    pc.update((cfg or {}).get("pool") or {})
    pool = (state or {}).get("pool") or {}
    if not pc.get("enabled"):
        return ["पूल: बंद"]
    ex = pool.get("extras") or []
    out = ["पूल (3 पक्के + %d चुने) • %s • चुने: %s" % (
        int(pc.get("extras", POOL_EXTRAS)), "चुने नामों पर भी सौदा चालू (स्टॉक 1 लॉट)" if pc.get("trade_stocks") else "शैडो (चुने नामों पर सिर्फ़ निगरानी, सौदा सिर्फ़ NIFTY/BANKNIFTY/SENSEX)", ", ".join(ex) or "अभी नहीं")]
    if pool.get("no_vote"):   # B549
        out.append("  वोट नहीं बनता (पूल में नहीं): " + ", ".join(pool["no_vote"]))
    _bn = [n for n in sorted(BENCH) if datetime.fromtimestamp(time.time(), IST).date().isoformat() < BENCH_UNTIL]
    if _bn:
        out.append("  कुछ दिन बाहर (%s तक, पूल और सौदे में नहीं): %s" % (BENCH_UNTIL, ", ".join(_bn)))
    if pool.get("ranks"):
        out.append("  रैंक (टॉप): " + ", ".join("%s %s" % kv for kv in list(pool["ranks"].items())[:8]))
    cy = pool.get("cycle") or {}
    if cy.get("at"):   # B442: the batch cycle (shortlist vs one batch of the other shares every ~90 s)
        now = time.time()
        ist = datetime.fromtimestamp(now, IST)
        live = not nse_day_off(ist) and 9 * 60 + 22 <= ist.hour * 60 + ist.minute <= 15 * 60 + 29
        age = int(now - cy["at"])
        nsw = sum(len(x[1]) for x in (pool.get("swaps") or []) if datetime.fromtimestamp(x[0], IST).date() == ist.date())
        out.append("  टोली-चक्र: टोली %s/%s • हर ~%d s • आख़िरी चक्र %s (%d s पहले, पिछले से %s s) • जाँचे %s, रैंक मिले %s • आज बदले %d नाम%s" % (
            (cy.get("bi") or 0) + 1, cy.get("n_batches"), POOL_CYCLE_S, datetime.fromtimestamp(cy["at"], IST).strftime("%H:%M:%S"), age,
            cy.get("took_gap"), cy.get("checked"), cy.get("ranked"), nsw, " • ⚠ टोली-चक्र रुका" if (live and age > 300) else ""))
        if pool.get("next"):
            out.append("  अगली टोली: " + ", ".join(pool["next"]))
    for r in (pool.get("reviews") or [])[-1:]:
        s_, n_ = r["sel"], r["non"]
        rs = 100.0 * s_["hit"] / s_["n"] if s_["n"] else 0.0
        rn = 100.0 * n_["hit"] / n_["n"] if n_["n"] else 0.0
        both_better = bool(s_["n"] and n_["n"] and s_["avg"] > n_["avg"] and rs > rn)
        verdict = "सही दिख रहा" if both_better else ("औसत चाल बेहतर पर सही-दर कम — अभी साफ़ नहीं" if s_["n"] and n_["n"] and s_["avg"] > n_["avg"] else "अभी साफ़ नहीं")
        out.append("  समीक्षा: चुने %d/%d सही %.0f%% (औसत %+.2f%%) • न चुने %d/%d सही %.0f%% (औसत %+.2f%%) — चुनाव %s" % (
            s_["hit"], s_["n"], rs, s_["avg"], n_["hit"], n_["n"], rn, n_["avg"], verdict))
    return out


AutoBot.stale_hold = _stale_hold   # B569
AutoBot.stale_holds = stale_holds
