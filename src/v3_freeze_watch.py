"""B666 (owner 23 Dec 10:28 "जोड़ दो"): where the app's loop stalls.

Until now the FZ line of the report said how long the loop stood still but almost never where: the watchdog looked for the place only once the stall
was already past 1.5 s, on a 0.5 s tick, so a stall of 1.5-1.7 s usually ended first. It also counted pauses that Android makes when the app
leaves the screen (23 Dec 09:42:42, two seconds after "hide"). Pure logic, no Flet and no clock of its own: main.py feeds it.
"""
from collections import Counter

MIN_S = 1.5      # a shorter gap is not a stall the owner notices
MAX_S = 8.0      # a longer gap = the phone was asleep (B322); main.py logs that case itself
SAMPLE_S = 0.6   # the watchdog starts noting the place this early, so every stall of 1.5 s has samples
LIFE_S = 4.0     # a gap this close to a lifecycle event belongs to the phone's own switching
NO_PLACE = "जगह नहीं मिली"


class FreezeBook:
    def __init__(self):
        self.n = 0            # stalls with the app on screen, since the app was opened
        self.away = 0         # gaps while the app was leaving / off the screen: not stalls
        self.places = Counter()
        self._samples = []
        self._life_at = None
        self._last = None     # (monotonic, place) of the newest counted stall

    def life(self, now):
        """A lifecycle event (hide / pause / resume). Its event can reach the loop just after the gap it caused: take that gap back."""
        self._life_at = now
        if self._last and now - self._last[0] <= 1.0:
            self.n -= 1
            self.away += 1
            self.places[self._last[1]] -= 1
            self._last = None

    def sample(self, stalled, where):
        """Watchdog thread: what the loop (or the thread holding it up) was doing at this moment of the stall."""
        if stalled >= SAMPLE_S and where:
            self._samples = (self._samples + [str(where)])[-40:]

    def beat(self, gap, now, off_screen):
        """Loop: the time since the last beat. Returns (seconds, place) for a real stall, else None."""
        got, self._samples = self._samples, []
        if not MIN_S < gap <= MAX_S:
            return None
        if off_screen or (self._life_at is not None and now - self._life_at <= gap + LIFE_S):
            self.away += 1
            return None
        place = Counter(got).most_common(1)[0][0] if got else NO_PLACE
        self.n += 1
        self.places[place] += 1
        self._last = (now, place)
        return gap, place

    def tail(self):
        """The part of the FZ line after the count: gaps off screen, then the places by how often they stalled."""
        top = [(p, c) for p, c in self.places.most_common(3) if c > 0]
        return "|पीछे %d" % self.away + "".join("|%d× %s" % (c, p[:110]) for p, c in top)
