"""B615 (owner 18 Dec): repaint a card in place instead of throwing it away.

The Home trade card was rebuilt wholesale every ~15 s while a trade ran (live price/P&L change every poll), so its captions vanished and came
back. patch(old, new) copies only the changed values of `new` onto the already-mounted `old` tree when both have the SAME shape (same control
types, same number of children). Different shape -> returns (False, False) and the caller replaces the card as before. Handlers (on_click...)
are always refreshed so a button never keeps an old trade's id. Pure Python: works on any objects with these attributes (tested without Flet).
"""
SINGLE = ("content", "title", "subtitle", "leading", "trailing")
LISTS = ("controls",)
VALUES = ("value", "text", "color", "size", "weight", "bgcolor", "visible", "icon", "name", "icon_color", "tooltip", "disabled", "opacity",
          "border", "expand")   # B663: the card frame (profit / loss colour) and the ▲▼ strip lengths stayed at their first paint; B728: name = which picture an ft.Icon shows
HANDLERS = ("on_click", "on_change", "data")


def _is_ctl(x):
    return x is not None and not isinstance(x, (str, int, float, bool, list, tuple, dict)) and hasattr(x, "__dict__")


def _same_shape(a, b):
    if type(a) is not type(b):
        return False
    for n in SINGLE:
        x, y = getattr(a, n, None), getattr(b, n, None)
        if _is_ctl(x) != _is_ctl(y):
            return False
        if _is_ctl(x) and not _same_shape(x, y):
            return False
    for n in LISTS:
        x, y = getattr(a, n, None), getattr(b, n, None)
        if isinstance(x, list) != isinstance(y, list):
            return False
        if isinstance(x, list):
            if len(x) != len(y):
                return False
            for p, q in zip(x, y):
                if _is_ctl(p) != _is_ctl(q) or (_is_ctl(p) and not _same_shape(p, q)):
                    return False
    return True


def _span_sig(c):
    """B663: the parts of a many-coloured line (text + colour); such a line has no .value, so its numbers never moved in place."""
    out = []
    for x in getattr(c, "spans", None) or []:
        st = getattr(x, "style", None)
        out.append((getattr(x, "text", None), getattr(st, "color", None), getattr(st, "size", None)))
    return out


def _apply(a, b, changed):
    if getattr(b, "spans", None) or getattr(a, "spans", None):
        if _span_sig(a) != _span_sig(b):
            try:
                a.spans = b.spans
                if hasattr(b, "plain"):
                    a.plain = b.plain
                changed.append(a)
            except Exception:
                pass
    for n in VALUES:
        if hasattr(b, n) or hasattr(a, n):
            nv, ov = getattr(b, n, None), getattr(a, n, None)
            if nv != ov:
                try:
                    setattr(a, n, nv)
                    changed.append(a)
                except Exception:
                    pass
    for n in HANDLERS:
        if hasattr(b, n):
            try:
                setattr(a, n, getattr(b, n))
            except Exception:
                pass
    for n in SINGLE:
        x, y = getattr(a, n, None), getattr(b, n, None)
        if _is_ctl(x) and _is_ctl(y):
            _apply(x, y, changed)
    for n in LISTS:
        x, y = getattr(a, n, None), getattr(b, n, None)
        if isinstance(x, list) and isinstance(y, list):
            for p, q in zip(x, y):
                if _is_ctl(p) and _is_ctl(q):
                    _apply(p, q, changed)


def patch(old, new):
    """Returns (done, changed_count). done=False -> shape differs, replace the card instead."""
    if old is None or new is None or old is new:
        return (old is new and old is not None), 0
    if not _same_shape(old, new):
        return False, 0
    changed = []
    _apply(old, new, changed)
    return True, len(changed)
