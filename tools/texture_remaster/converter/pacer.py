"""Decide when the next short piece of graphics card work may start.

The hotspot follows the load within a fraction of a second, and work that has started cannot be stopped. So the pacer predicts: reading
now + heat of the work the sensor has not shown yet + heat of the next piece. A piece starts when that stays below the aim. The degrees
per second of work are learned all the time. The aim rises steadily to just below the limit and steps back after a peak that came too close.
No clock and no hardware in here, so that test_pacer.py can run it against a simulated card.
"""
import collections


class Pacer:
    START, BELOW, CLOSE = 70, 7, 3      # first aim; highest aim and "too close" in degrees below the limit
    LAG = .15                           # seconds until work shows in the sensor
    SLOWEST, FASTEST = 60, 220          # accepted range of degrees per second of work

    def __init__(self, limit, edge_limit):
        self.limit, self.edge_limit = limit, edge_limit
        self.highest = limit - self.BELOW
        self.aim, self.climb = min(self.START, self.highest), 1.0
        self.rate, self.length = 120.0, {}
        self.readings, self.work = collections.deque(maxlen=12), collections.deque(maxlen=400)
        self.held, self.holds, self.top, self.slow = False, 0, 0, 0.0
        self.last, self.again, self.near = None, 0.0, False

    def busy(self, a, b):
        return sum(max(0, min(b, y) - max(a, x)) for x, y in self.work)

    def share(self, now, over=5):
        return min(1, self.busy(now - over, now) / over)

    def update(self, now, hot, edge):
        """A new sensor reading."""
        step = 0 if self.last is None else min(1, now - self.last)
        self.last, self.top = now, max(self.top, hot)
        self.readings.append((now, hot, edge))
        low = min(self.readings, key=lambda r: r[1])
        worked = self.busy(low[0] - self.LAG, now)
        if worked > .03:
            seen = max(0, hot - low[1]) / worked
            self.rate += (seen - self.rate) * (.3 if seen > self.rate else .01)
            self.rate = min(self.FASTEST, max(self.SLOWEST, self.rate))
        if hot >= self.limit - self.CLOSE:
            if not self.near:                               # once for each peak
                self.aim, self.climb = max(self.START, self.aim - 2), .02
            self.near = True
        elif hot < self.aim - 3:
            self.near = False
        if edge > self.edge_limit - 4:
            self.aim = max(min(self.START, self.highest), self.aim - step)
        elif not self.near:
            self.aim = min(self.highest, self.aim + self.climb * step)
        if hot >= self.limit - 1 or edge >= self.edge_limit - 1:
            self.holds += not self.held
            self.held = True
        elif self.held and hot < self.aim - 10 and edge < self.edge_limit - 3:
            self.held = False

    def expected(self, now, key):
        return self.readings[-1][1] + self.rate * (self.busy(now - self.LAG, now) + self.length.get(key, .07))

    def may_start(self, now, key):
        if not self.readings or now - self.readings[-1][0] > .5 or self.held or now < self.again:
            return False
        if self.expected(now, key) <= self.aim:
            return True
        # never wait for ever on a card that is warm while idle: single pieces with long pauses
        return self.readings[-1][1] < self.limit - 10 and (not self.work or now - self.work[-1][1] > 2)

    def did(self, key, a, b):
        self.work.append((a, b))
        self.length[key] = max(b - a, self.length.get(key, 0) * .9) if b - a < .3 else self.length.get(key, .07)
        self.again = b + (b - a) * 4 * self.slow            # slow: 0 to 1, set when the CPU is too warm
