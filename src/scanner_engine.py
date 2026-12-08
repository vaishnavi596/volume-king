"""Transparent, candle-only screening. No broker quotes or probability claims."""
from datetime import datetime, timezone, timedelta
import math

DEFAULT_FILTERS = ["Supertrend", "EMA 9/21", "RSI 14", "MACD", "VWAP",
                   "SMC Structure", "Order Block", "Pivot Points", "FVG", "Liquidity Sweep"]
OPTION_FILTERS = ["OI Support", "OI Resistance", "OI Profile", "Dhan Max Pain"]
ALL_FILTERS = DEFAULT_FILTERS + OPTION_FILTERS + ["SMA 5/20", "Volume", "ATR 14", "News Headlines"]

TEST_OFF = ("RSI 14", "SMC Structure")   # B450 (owner 08 Dec): filter-lab 38% right (coin-flip or worse) -> stop voting for today's live test
OWNER_FILTERS = [f for f in ALL_FILTERS[:17] if f not in TEST_OFF]   # B261: the owner's 17-of-18 selection (all but News Headlines); 13 candle filters vote, 4 OI are context only


def server_filters(path=None):
    """Filter set the SERVER uses so its numbers match the phone: the owner's saved selection when a
    filters.json exists next to the private files (written later by the phone), else the 17-filter default."""
    import json
    import os
    path = path or os.environ.get("BOTKING_FILTERS_FILE", "/home/opc/botking-clone-v2-private/filters.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        chosen = canonical_filter_selection(raw.get("filters") if isinstance(raw, dict) else None)
        if chosen and len(chosen) <= len(ALL_FILTERS):
            return chosen
    except (OSError, ValueError, TypeError):
        pass
    return list(OWNER_FILTERS)


def canonical_filter_selection(saved):
    """One-way legacy migration: keep Dhan Max Pain, never a second Max Pain.

    Works on local saved selections/backups only. The broker's internal
    max_pain metric stays unchanged because Dhan Max Pain uses that value.
    Unknown labels cannot enter the Scanner registry.
    """
    if not isinstance(saved, (list, tuple)):
        return []
    result = []
    for name in saved:
        if name == "Max Pain":
            name = "Dhan Max Pain"
        if isinstance(name, str) and name in ALL_FILTERS and name not in result:
            result.append(name)
    return result


def ema(values, period):
    out = []
    alpha = 2.0 / (period + 1)
    for value in values:
        out.append(value if not out else alpha * value + (1 - alpha) * out[-1])
    return out

def supertrend_series(bars):
    """Per-bar Supertrend (ATR14 x3), the SAME recurrence analyze() uses. Returns [(line_value, trend)] per bar."""
    clean=[b for b in bars if len(b)>=5]
    if not clean:return []
    high=[float(b[2]) for b in clean];low=[float(b[3]) for b in clean];close=[float(b[4]) for b in clean]
    tr=[high[0]-low[0]]+[max(high[i]-low[i],abs(high[i]-close[i-1]),abs(low[i]-close[i-1])) for i in range(1,len(close))]
    atr=tr[0];atrs=[]
    for t in tr:atr=(atr*13+t)/14;atrs.append(atr)
    upper=lower=None;trend=1;out=[]
    for i in range(len(close)):
        mid=(high[i]+low[i])/2
        ub=mid+3*atrs[i];lb=mid-3*atrs[i]
        if upper is not None:
            ub=min(ub,upper) if close[i-1]<=upper else ub
            lb=max(lb,lower) if close[i-1]>=lower else lb
            if trend==1 and close[i]<lower:trend=-1
            elif trend==-1 and close[i]>upper:trend=1
        upper,lower=ub,lb
        out.append((lower if trend==1 else upper,trend))
    return out


def pivot_value(bars):
    """Previous-bar pivot, the SAME value analyze() votes on (None when fewer than 2 bars)."""
    clean=[b for b in bars if len(b)>=5]
    if len(clean)<2:return None
    return (float(clean[-2][2])+float(clean[-2][3])+float(clean[-2][4]))/3


def analyze(bars, selected=None, timeframe="5m"):
    selected = DEFAULT_FILTERS if selected is None else selected
    if not isinstance(selected, (list, tuple, set)) or any(not isinstance(name, str) for name in selected):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Invalid indicator selection",
                "count":0,"timeframe":timeframe,"timestamp":None}
    if not selected or len(set(selected)) != len(selected) or any(name not in ALL_FILTERS for name in selected):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Invalid indicator selection",
                "count":0,"timeframe":timeframe,"timestamp":None}
    if timeframe not in ("1m", "2m", "3m", "5m", "10m", "15m", "30m", "1h", "1d"):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Unsupported candle timeframe",
                "count":0,"timeframe":timeframe,"timestamp":None}
    if not isinstance(bars, (list, tuple)):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Invalid candle collection",
                "count":0,"timeframe":timeframe,"timestamp":None}
    # Do not evaluate candles with timestamps in the future.
    now = datetime.now(timezone.utc).timestamp()
    clean = [b for b in bars if isinstance(b, (list, tuple)) and len(b) >= 6
             and all(type(b[i]) in (int, float) and math.isfinite(b[i]) and b[i] > 0 for i in (0,1,2,3,4))
             and 946684800 <= b[0] <= now + 60
             and b[2] >= max(b[1], b[4]) and b[3] <= min(b[1], b[4]) and b[2] >= b[3]
             and type(b[5]) in (int, float) and math.isfinite(b[5]) and b[5] >= 0]
    # Never silently drop malformed OHLC bars: filtering them can turn a
    # discontinuous feed into apparently valid signals or 100% vote bars.
    if len(clean) != len(bars):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Invalid or future candle in series",
                "count":len(clean),"timeframe":timeframe,"timestamp":None}
    # Out-of-order or duplicate bars can create false crossovers and invalid freshness.
    if any(clean[i][0] <= clean[i-1][0] for i in range(1, len(clean))):
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Candles out of order or duplicated",
                "count":len(clean),"timeframe":timeframe,"timestamp":None}
    # Detect missing bars only inside the same NSE session; overnight gaps are normal.
    market_tz = timezone(timedelta(hours=5, minutes=30))
    interval_seconds = {"1m":60, "2m":120, "3m":180, "5m":300, "10m":600, "15m":900, "30m":1800, "1h":3600}.get(timeframe)
    if interval_seconds is not None:
        for previous, current in zip(clean, clean[1:]):
            same_session = (datetime.fromtimestamp(previous[0], market_tz).date() ==
                            datetime.fromtimestamp(current[0], market_tz).date())
            # Reject both missing bars and implausibly compressed timestamps:
            # a burst of nearly identical bars is not 30 independent candles.
            if same_session and (current[0] - previous[0] > interval_seconds * 1.5
                                 or current[0] - previous[0] < interval_seconds * 0.5):
                # Preserve the fail-closed vote gate, but disclose the exact
                # source timestamps so Doctor can distinguish an in-session
                # missing bar from a possible after-close extra broker row.
                previous_ist = datetime.fromtimestamp(previous[0], market_tz)
                current_ist = datetime.fromtimestamp(current[0], market_tz)
                def regular_cash_bar(dt):
                    clock = (dt.hour, dt.minute)
                    return (9, 15) <= clock < (15, 30)
                gap = {"previous_timestamp": int(previous[0]),
                       "current_timestamp": int(current[0]),
                       "delta_seconds": int(current[0] - previous[0]),
                       "expected_seconds": interval_seconds,
                       "previous_ist": previous_ist.isoformat(),
                       "current_ist": current_ist.isoformat(),
                       "regular_cash_session_boundary": (
                           regular_cash_bar(previous_ist) != regular_cash_bar(current_ist)),
                       "raw_dhan_provenance": "UNVERIFIED",
                       "next_action": "COMPARE_RAW_DHAN_WITH_GATEWAY_AND_PHONE"}
                return {"bias":"WAIT","score":0,"votes":[],"reason":"Irregular candle spacing within trading session",
                        "count":len(clean),"timeframe":timeframe,"timestamp":None,
                        "spacing_diagnostic":gap}
    if len(clean)<30:
        return {"bias":"WAIT","score":0,"votes":[],"reason":"Need 30 valid candles","count":len(clean),"timeframe":timeframe,"timestamp":None}
    close=[float(b[4]) for b in clean]
    high=[float(b[2]) for b in clean]
    low=[float(b[3]) for b in clean]
    vol=[float(b[5] or 0) for b in clean]
    votes=[]
    def add(name, side, detail):
        if name in selected:votes.append({"name":name,"vote":side,"detail":detail})
    p=close[-1]
    fast=sum(close[-5:])/5;slow=sum(close[-20:])/20
    add("SMA 5/20",1 if p>fast>slow else -1 if p<fast<slow else 0,f"MA5 {fast:.2f}, MA20 {slow:.2f}")
    e9=ema(close,9)[-1];e21=ema(close,21)[-1]
    add("EMA 9/21",1 if p>e9>e21 else -1 if p<e9<e21 else 0,f"EMA9 {e9:.2f}, EMA21 {e21:.2f}")
    dif=[close[i]-close[i-1] for i in range(1,len(close))]
    g=sum(max(v,0) for v in dif[-14:]);l=sum(max(-v,0) for v in dif[-14:])
    # Flat closes are neutral (RSI 50), not an overbought RSI 100.
    rsi=50 if g==0 and l==0 else 100 if l==0 else 100-100/(1+g/l)
    add("RSI 14",1 if 52<=rsi<=70 else -1 if 30<=rsi<=48 else 0,f"RSI {rsi:.1f}")
    macd=[a-b for a,b in zip(ema(close,12),ema(close,26))]
    sig=ema(macd,9)[-1]
    add("MACD",1 if macd[-1]>sig else -1 if macd[-1]<sig else 0,f"MACD {macd[-1]:.2f}, signal {sig:.2f}")
    # Session VWAP must not blend previous days.
    # NSE/BSE trading sessions follow Asia/Kolkata, not UTC calendar dates.
    market_tz=timezone(timedelta(hours=5,minutes=30))
    last_day=datetime.fromtimestamp(clean[-1][0],market_tz).date()
    session=[b for b in clean if datetime.fromtimestamp(b[0],market_tz).date()==last_day]
    vtotal=sum(float(b[5] or 0) for b in session)
    if vtotal:
        vwap=sum((b[2]+b[3]+b[4])/3*float(b[5] or 0) for b in session)/vtotal
        add("VWAP",1 if p>vwap else -1 if p<vwap else 0,f"Session VWAP {vwap:.2f}")
    else:add("VWAP",None,"Volume unavailable")
    tr=[high[0]-low[0]]+[max(high[i]-low[i],abs(high[i]-close[i-1]),abs(low[i]-close[i-1])) for i in range(1,len(close))]
    atr=tr[0];atr_values=[]
    for t in tr:atr=(atr*13+t)/14;atr_values.append(atr)
    add("ATR 14",0,f"ATR {atr_values[-1]:.2f}; volatility, not a direction")
    upper=lower=None;trend=1
    for i in range(len(close)):
        mid=(high[i]+low[i])/2
        ub=mid+3*atr_values[i];lb=mid-3*atr_values[i]
        if upper is not None:
            ub=min(ub,upper) if close[i-1]<=upper else ub
            lb=max(lb,lower) if close[i-1]>=lower else lb
            if trend==1 and close[i]<lower:trend=-1
            elif trend==-1 and close[i]>upper:trend=1
        upper,lower=ub,lb
    # A flat 14-bar window cannot confirm an UP trend just because the
    # Supertrend state initializes bullish before any reversal.
    confirmed_trend=0 if max(close[-14:])==min(close[-14:]) else trend
    add("Supertrend",confirmed_trend,"ATR(14) multiplier 3; "+("FLAT" if confirmed_trend==0 else "UP" if trend==1 else "DOWN"))
    # Confirmed swing structure uses prior completed bars, not current bar.
    prev_high=max(high[-21:-1]);prev_low=min(low[-21:-1])
    structure=1 if p>prev_high else -1 if p<prev_low else 0
    add("SMC Structure",structure,f"20-bar break: high {prev_high:.2f}, low {prev_low:.2f}")
    # Last opposite candle before an impulse is an approximation, not institutional order evidence.
    ob=0;ob_detail="No confirmed impulse / order block"
    for i in range(len(close)-2,max(1,len(close)-18),-1):
        body=close[i]-clean[i][1]
        if close[-1]>high[i] and body<0 and close[-1]-close[i]>atr_values[-1]:
            ob=1;ob_detail=f"Bullish candidate zone {low[i]:.2f}-{high[i]:.2f}";break
        if close[-1]<low[i] and body>0 and close[i]-close[-1]>atr_values[-1]:
            ob=-1;ob_detail=f"Bearish candidate zone {low[i]:.2f}-{high[i]:.2f}";break
    add("Order Block",ob,ob_detail)
    ph=(high[-2]+low[-2]+close[-2])/3
    add("Pivot Points",1 if p>ph else -1 if p<ph else 0,f"Previous-bar pivot {ph:.2f}")
    fvg=0;fvg_detail="No recent unfilled 3-candle gap"
    for i in range(len(close)-1,max(2,len(close)-12),-1):
        if low[i]>high[i-2] and p>=high[i-2]:fvg=1;fvg_detail=f"Bullish FVG {high[i-2]:.2f}-{low[i]:.2f}";break
        if high[i]<low[i-2] and p<=low[i-2]:fvg=-1;fvg_detail=f"Bearish FVG {high[i]:.2f}-{low[i-2]:.2f}";break
    add("FVG",fvg,fvg_detail)
    sweep=1 if low[-1]<min(low[-11:-1]) and p>min(low[-11:-1]) else -1 if high[-1]>max(high[-11:-1]) and p<max(high[-11:-1]) else 0
    add("Liquidity Sweep",sweep,"10-bar wick sweep with close back inside range" if sweep else "No confirmed sweep")
    # A bar stamped at/after 15:30 IST is a post-close print, not a trading
    # candle (e.g. volume 2249 against a 1.7M average). It must never be the
    # volume comparison bar; use the last regular-session bar instead.
    vol_idx=len(vol)-1
    try:
        _ist=timezone(timedelta(hours=5,minutes=30))
        while vol_idx>21:
            _c=datetime.fromtimestamp(clean[vol_idx][0],_ist)
            if (_c.hour,_c.minute)>=(15,30) and (_c.hour,_c.minute)<(24,0):
                vol_idx-=1
            else:
                break
    except (OverflowError,OSError,ValueError):
        vol_idx=len(vol)-1
    avgvol=sum(vol[vol_idx-20:vol_idx])/20
    # Preserve a truthful WAIT for an incomplete/zero-volume last bar.
    # The reason code distinguishes source OHLCV gaps from an empty baseline
    # without silently replacing Dhan volume or manufacturing a direction.
    volume_input_status=("NO_BASELINE_VOLUME" if avgvol <= 0 else
                         "ZERO_LAST_BAR_VOLUME" if vol[vol_idx] <= 0 else "OK")
    if volume_input_status != "OK":
        add("Volume",None,"UNAVAILABLE: valid source volume required ("+
            volume_input_status+")")
    else:
        vp=close[vol_idx];vprev=close[vol_idx-1]
        volume_side=(1 if vol[vol_idx]>avgvol*1.2 and vp>vprev
                     else -1 if vol[vol_idx]>avgvol*1.2 and vp<vprev else 0)
        add("Volume",volume_side,f"Volume {vol[vol_idx]:.0f}, 20-bar avg {avgvol:.0f}")
    for name in OPTION_FILTERS:
        add(name,None,"WAIT: Dhan option-chain metrics are informational, not verified directional votes")
    # News can be selected, but headlines are never converted into a candle vote.
    add("News Headlines",None,"WAIT: news headlines are informational; no verified directional vote")
    directional=[v for v in votes if v["vote"] in (-1,1)]
    bulls=sum(v["vote"]==1 for v in directional)
    bears=sum(v["vote"]==-1 for v in directional)
    total=bulls+bears
    agreement=max(bulls,bears)/total if total else 0
    bias="BULLISH" if bulls>=3 and agreement>=.7 else "BEARISH" if bears>=3 and agreement>=.7 else "WAIT"
    # Require actual structure or trend confirmation to avoid indicator-count inflation.
    if bias!="WAIT" and not any(v["name"] in ("Supertrend","SMC Structure","EMA 9/21") and v["vote"]==(1 if bias=="BULLISH" else -1) for v in directional):bias="WAIT"
    return {"bias":bias,"score":round(agreement*100) if bias!="WAIT" else 0,
            "votes":votes,"reason":f"{bulls} bullish / {bears} bearish; {total} directional votes (NOT success probability)",
            "count":len(clean),"timeframe":timeframe,"timestamp":clean[-1][0],
            "atr":atr_values[-1],"price":p,
            "volume_input_status":volume_input_status}

def rank_candidates(candidates, max_results=5, max_age_seconds=1800):
    now=datetime.now(timezone.utc).timestamp()
    if not isinstance(candidates, dict) or type(max_results) is not int or max_results <= 0:
        return []
    if type(max_age_seconds) not in (int, float) or not math.isfinite(max_age_seconds) or max_age_seconds <= 0:
        return []
    good=[]
    for symbol, result in candidates.items():
        if not isinstance(symbol, str) or not symbol.strip() or symbol != symbol.strip():continue
        if not isinstance(result, dict) or result.get("bias") not in ("BULLISH", "BEARISH"):continue
        timestamp=result.get("timestamp")
        score=result.get("score")
        votes=result.get("votes")
        if result.get("source")=="Dhan" and result.get("live_verified") is not True:continue
        if type(result.get("count")) is not int or result["count"] < 30:continue
        if type(timestamp) not in (int, float) or not math.isfinite(timestamp):continue
        if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100:continue
        # Explicitly stale or unverified provider data must never become a live Top Five pick.
        if result.get("freshness") in ("stale", "stale_or_missing", "unverified", "historical_unverified"):
            continue
        if result.get("live_verified") is False or result.get("historical") is True or result.get("cached") is True:
            continue
        # Dhan historical candles are not live-verified merely because a timestamp is recent.
        if result.get("source")=="Dhan" and (result.get("freshness") not in ("verified_live","live_verified") or result.get("live_verified") is not True):
            continue
        if not isinstance(votes, list) or len(votes) < 3:continue
        if any(not isinstance(v, dict) or "vote" not in v or type(v["vote"]) is not int and v["vote"] is not None or v["vote"] not in (-1, 0, 1, None) for v in votes):continue
        # A repeated indicator must not count as multiple independent confirmations.
        names = [v.get("name") for v in votes]
        if any(not isinstance(name, str) or not name.strip() for name in names) or len(set(names)) != len(names):continue
        matching_votes=sum(v["vote"] == (1 if result["bias"] == "BULLISH" else -1) for v in votes)
        directional_votes=sum(v["vote"] in (-1, 1) for v in votes)
        if matching_votes < 3 or not directional_votes or matching_votes / directional_votes < .7:continue
        # Never let a supplied score inflate the verified vote agreement.
        # Rank on the recomputed agreement, not on untrusted candidate metadata.
        verified_score=round(100 * matching_votes / directional_votes)
        if score > verified_score + 1:continue
        if not any(v.get("name") in ("Supertrend", "SMC Structure", "EMA 9/21") and v["vote"] == (1 if result["bias"] == "BULLISH" else -1) for v in votes):continue
        age=now-timestamp
        if age<0 or age>max_age_seconds:continue
        # The displayed/ranked strength is derived from validated votes,
        # never from a caller-supplied score (which may be understated too).
        good.append({**result,"score":verified_score,
                     "symbol":symbol,"age":int(age)})
    # Equal-strength candidates: prefer more independent confirming votes,
    # then newer verified candle timestamps; alphabetic order is only final tie-break.
    good.sort(key=lambda x:(-x["score"],
                            -sum(v["vote"] == (1 if x["bias"] == "BULLISH" else -1)
                                 for v in x["votes"]),
                            -x["timestamp"], x["symbol"]))
    return good[:max_results]
