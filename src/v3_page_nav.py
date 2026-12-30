"""B718 (owner 30 Dec 10:14 "यहाँ से वापस आने का बटन नहीं है", on the report page). No Flet import, so it can be tested alone.

A page that a link opens and that is not in the swipe order (the report page) had arrows that counted from Home: "<" went to the LAST page (Demo hedge),
">" to Options, and no dot was filled. Such a page now has one clear way: back to Home. The phone's own back button closed the app from every page; now
it goes to Home first and closes the app only there, as before.
"""
HOME = 0
UNDER = "/under"   # route name of the empty view that lies under the app while a page other than Home is open


def linked(order, i):
    """True for a page that is opened by a link only."""
    return i not in order


def step(order, i, d):
    """The page that an arrow or a swipe leads to."""
    if linked(order, i):
        return HOME
    return order[(order.index(i) + d) % len(order)]


def back_sync(page, i, make_view):
    """Android asks the app only while something lies under the open page; with a single view the system closes the app. So an empty view is put UNDER the app
    on every page but Home, and taken away on Home. The app's own view is always the last one and is never touched. Returns True when the list changed."""
    views = getattr(page, "views", None)
    if not isinstance(views, list) or not views:
        return False
    under = [v for v in views[:-1] if getattr(v, "route", None) == UNDER]
    if i == HOME and under:
        views[:] = [v for v in views if v not in under]
        return True
    if i != HOME and not under:
        views.insert(0, make_view())
        return True
    return False
