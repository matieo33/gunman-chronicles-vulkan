"""Run the pacer against a simulated graphics card. Standard library only, no hardware, a few seconds.

    python -I tools/texture_remaster/converter/test_pacer.py
"""
import collections
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pacer import Pacer  # noqa: E402


def simulate(limit=100, seconds=240, piece=.05, full=50, tau=.23, lag=.1, idle=45, edge_limit=85, slow=0.0, jump=None):
    """full: degrees of the hotspot above the edge under endless load; an RX 6650 XT gains 33 C in 0.31 s."""
    p, dt, now, above, edge, until = Pacer(limit, edge_limit), .005, 0.0, 0.0, float(idle), None
    p.slow = slow
    delayed, worked, peak, start = collections.deque(), 0.0, 0.0, 0.0
    while now < seconds:
        on = until is not None
        power = full * (jump if jump and now > seconds / 2 else 1)
        above += ((power if on else 0) - above) * (1 - math.exp(-dt / tau))
        edge += ((idle + 32 * (power / 50) if on else idle) - edge) * dt / 40
        peak, worked = max(peak, edge + above), worked + dt * on
        delayed.append((now, edge + above, edge))
        if round(now / dt) % 10 == 0:                       # 20 readings a second, whole degrees, late
            while len(delayed) > 1 and delayed[1][0] <= now - lag:
                delayed.popleft()
            p.update(now, int(delayed[0][1]), int(delayed[0][2]))
        if on and now >= until:
            p.did('x', start, now)
            until = None
        elif not on and p.may_start(now, 'x'):
            start, until = now, now + piece
        now += dt
    return peak, worked / seconds, p


def main():
    bad = 0
    for name, most, least, a in (('normal card', 100, .35, {}), ('long pieces', 100, .25, {'piece': .1}),
                                 ('short pieces', 100, .35, {'piece': .025}), ('late sensor', 101, .25, {'lag': .2}),
                                 ('hotter card', 101, .25, {'full': 65}), ('25% more heat halfway', 101, .3, {'jump': 1.25}),
                                 ('low limit', 91, .2, {'limit': 90}), ('CPU too warm', 100, .1, {'slow': 1.0}),
                                 ('cold case', 100, .4, {'idle': 35}), ('warm while idle', 81, .001, {'limit': 80, 'idle': 66})):
        peak, share, p = simulate(**a)
        ok = peak <= most and share >= least
        bad += not ok
        print('%-4s %-22s true peak %5.1f C, working %2.0f%%, aim %.0f, learned %.0f C/s, holds %d' % (
            'ok' if ok else 'BAD', name, peak, 100 * share, p.aim, p.rate, p.holds))
    p = Pacer(100, 85)
    p.update(0, 50, 45)
    if p.may_start(1, 'x'):
        bad += 1
        print('BAD  starts work without a fresh reading')
    print('FAILED' if bad else 'all passed')
    return bad


if __name__ == '__main__':
    sys.exit(main() != 0)
