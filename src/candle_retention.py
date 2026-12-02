"""Preserve last valid Dhan candles across missing/partial historical refreshes.

Display-only history retention. Never invent exchange-live timestamps or a quote.
"""
from math import isfinite


def _valid_bars(rows, *, minimum=30):
    if not isinstance(rows,(list,tuple)) or len(rows)<minimum:
        return False
    previous=None
    for row in rows:
        if not isinstance(row,(list,tuple)) or len(row)<6:
            return False
        try:
            ts,op,hi,lo,cl,vol=row[:6]
            vals=(float(ts),float(op),float(hi),float(lo),float(cl),0.0 if vol is None else float(vol))
        except (TypeError,ValueError,OverflowError):
            return False
        if not all(isfinite(v) for v in vals):
            return False
        t,o,h,l,c,v=vals
        if min(t,o,h,l,c)<=0 or v<0 or l>min(o,c) or h<max(o,c) or previous is not None and t<=previous:
            return False
        previous=t
    return True


_VALID_CACHE = {}


def valid_candle_history(rows):
    """Enough ordered OHLCV bars to support completed-candle filter analysis.

    B320: the full walk over every bar of every name ran on the app loop many times a second (freeze watchdog: 2 s stalls in
    _valid_bars via shared_history/capture). The verdict is remembered per list while its length, first bar and last bar are
    unchanged - the live last bar is part of the key, so an updated bar is always re-checked.
    """
    if not isinstance(rows, (list, tuple)) or len(rows) < 30:
        return False
    try:
        key = id(rows)
        sig = (len(rows), tuple(rows[0]) if isinstance(rows[0], (list, tuple)) else None,
               tuple(rows[-1]) if isinstance(rows[-1], (list, tuple)) else None)
    except TypeError:
        return _valid_bars(rows)
    hit = _VALID_CACHE.get(key)
    if hit is not None and hit[0] == sig:
        return hit[1]
    ok = _valid_bars(rows)
    if len(_VALID_CACHE) > 600:
        _VALID_CACHE.clear()
    _VALID_CACHE[key] = (sig, ok)
    return ok


def retain_candle_history(incoming,previous,*,provider="Dhan"):
    """Keep a valid previous history if a same-provider new history is unusable.

    The return is always HISTORICAL / unverified if fallback is applied.
    No old data may be promoted as a fresh quote, and a cross-provider
    history must never be reused as the selected Dhan source.
    """
    new=incoming if isinstance(incoming,dict) else {}
    prior=previous if isinstance(previous,dict) else {}
    if new.get("source")!=provider or prior.get("source")!=provider:
        return dict(new)
    # A complete or failed refresh cannot borrow a different explicit
    # timeframe's candles. The short 2-4 bar merge gate alone is not enough:
    # the ordinary last-good fallback below must enforce the same rule.
    new_tf=new.get("_scanner_timeframe")
    old_tf=prior.get("_scanner_timeframe")
    # A tagged 1m/3m/5m request must not inherit a legacy cache whose
    # timeframe is unknown. Matching explicit tags remain eligible for HIST.
    if new_tf is not None and (old_tf is None or new_tf!=old_tf):
        return dict(new)
    new_bars=new.get("bars")
    old_bars=prior.get("bars")
    if not _valid_bars(old_bars):
        return dict(new)
    # A recent Dhan refresh may contain just 2–4 completed candles. Revise
    # matching timestamps inside the last four retained bars without dropping
    # earlier valid history. Never accept isolated/gapped or cross-TF rows.
    if (isinstance(new_bars,(list,tuple)) and 2<=len(new_bars)<=4
            and _valid_bars(new_bars,minimum=2)
            and new.get("_scanner_timeframe")==prior.get("_scanner_timeframe")):
        old_index={row[0]:i for i,row in enumerate(old_bars)}
        recent={row[0] for row in old_bars[-4:]}
        incoming_ts={row[0] for row in new_bars}
        if (incoming_ts.issubset(recent) and len(incoming_ts)==len(new_bars)
                and [old_index[row[0]] for row in new_bars]
                ==list(range(old_index[new_bars[0][0]],old_index[new_bars[0][0]]+len(new_bars)))):
            merged=[list(row) for row in old_bars]
            for row in new_bars:
                merged[old_index[row[0]]]=list(row)
            revised=dict(new,bars=merged,historical=True,live_verified=False,
                         freshness="historical_unverified",
                         candle_fetched_at=new.get("candle_fetched_at") or prior.get("candle_fetched_at",0),
                         candle_transport_integrity="MERGED_HISTORY_NOT_DIRECT_DIGEST",
                         _candle_partial_revised=True)
            return revised
    if _valid_bars(new_bars):
        if new_bars[-1][0]>=old_bars[-1][0]:
            return dict(new)
        # A live-qualified response holds COMPLETED bars only. It legitimately
        # ends one frame before an earlier unqualified fetch that still carried
        # the forming bar; that is not an "older provider window".
        width={"1m":60,"3m":180,"5m":300}.get(new_tf)
        if (width and new.get("live_verified") is True and new.get("historical") is False
                and new.get("freshness")=="exchange_verified" and not new.get("cached")
                and new_bars[-1][0]+width>=old_bars[-1][0]
                and old_bars[-1][0] not in {row[0] for row in new_bars}):
            return dict(new)
        # A provider's older historical window must not discard newer bars.
    # Preserve only the candle series; an independently verified quote LTP
    # and its source/freshness metadata are handled by the quote batch path.
    retained=dict(new,bars=list(old_bars),candle_fetched_at=prior.get("candle_fetched_at",0),
                  historical=True,cached=True,freshness="historical_unverified",
                  live_verified=False,
                  candle_transport_integrity=("RETAINED_PRIOR_TRANSPORT_SHA256_MATCH"
                      if prior.get("candle_transport_integrity")=="SHA256_MATCH"
                      else "RETAINED_PRIOR_TRANSPORT_UNVERIFIED"),
                  _candle_retained=True)
    return retained

def retain_last_filter_votes(incoming,previous,*,selected_filters,provider="Dhan"):
    """Keep historical directional votes when a refresh has no usable analysis.

    Never reuse a different filter configuration, provider or a vote lacking
    the original candle timestamp. No live signal, score or trade eligibility.
    """
    new=dict(incoming) if isinstance(incoming,dict) else {}
    old=previous if isinstance(previous,dict) else {}
    if new.get("source")!=provider or old.get("source")!=provider:
        return new
    # A saved 5m directional ratio cannot become a 1m/3m HIST ratio merely
    # because the filter names are identical.
    new_tf=new.get("timeframe")
    old_tf=old.get("timeframe")
    # A new explicitly tagged result must never inherit untagged legacy votes:
    # their timeframe cannot be proven to match this analysis.
    if new_tf is not None and (old_tf is None or new_tf!=old_tf):
        return new
    votes=new.get("votes") or ()
    if not isinstance(votes, (list, tuple)):
        votes = ()
    if any(isinstance(row,dict) and type(row.get("vote")) is int
           and row["vote"] in (-1,1) for row in votes):
        return new
    prior_votes=old.get("votes") or ()
    if not isinstance(prior_votes, (list, tuple)):
        return new
    selected=set(selected_filters)
    prior_names={v.get("name") for v in prior_votes if isinstance(v,dict)}
    if not selected or prior_names!=selected:
        return new
    if not any(isinstance(row,dict) and type(row.get("vote")) is int
               and row["vote"] in (-1,1) for row in prior_votes):
        return new
    timestamp=old.get("timestamp")
    if type(timestamp) not in (int,float) or not isfinite(timestamp) or timestamp<=0:
        return new
    new.update(votes=list(prior_votes),timestamp=timestamp,
               historical=True,live_verified=False,freshness="unverified",
               bias="WAIT",score=0,_last_votes_retained=True,
               reason="Last valid completed-candle filter votes retained as HIST; current analysis unavailable")
    return new
