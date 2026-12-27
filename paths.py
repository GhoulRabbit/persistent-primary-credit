"""Projection and lifting for primary-credit spells. Amounts are in cents."""

from collections import Counter, defaultdict
from datetime import date
from itertools import groupby

from ledger import M, cal, day, ds, events, read, rows, spells, weeks
from analysis import bounds, panels, certify, rolling

Y1, Y2, Y3 = map(day, ("2020-12-31", "2021-12-30", "2022-12-29"))
START = day("2019-01-01")
LAST = day("2023-03-08")
IDLE = frozenset(
    t for t in range(START, LAST + 1) if t not in events and date.fromordinal(t).weekday() < 5
)
ZERO = -1


def terms(z):
    """Residual amounts paid out of each row before the next draw."""
    active = {}
    r = z[0].start
    for t, it in groupby(z, key=lambda x: x.start):
        draw = list(it)
        old = [(x, p) for x, p in active.items() if x.end > t]
        target = draw[0].total - sum(x.draw for x in draw) - len(old)
        new = {}
        for x, p in sorted(old, key=lambda z: (-z[0].end, z[0].ref)):
            new[x] = min(p, target)
            target -= new[x]
        assert not target and all(p >= 0 for p in new.values())
        if active:
            packs = [
                (min(x.end, t), x.ref, p - new.get(x, 0))
                for x, p in active.items()
                if p > new.get(x, 0)
            ]
            yield r, t, sorted(packs)
        for x in draw:
            new[x] = x.draw - 1
        r = t
        active = new
    yield r, max(x.end for x in z), sorted((x.end, x.ref, p) for x, p in active.items() if p)


def lift(z, state, baseline):
    """Make voluntary payments in deadline order on each anchor interval."""
    amounts = {x.ref: x.draw for x in z}
    exits = {x.ref: x.end for x in z}
    for r, t, packets in terms(z):
        rest = sum(p for e, ref, p in packets)
        pos = 0
        for s in range(r + 1, t + 1):
            target = state[s] - baseline[s] if s < t else 0
            assert 0 <= target <= rest
            while rest > target:
                e, ref, p = packets[pos]
                assert s <= e
                cost = min(p, rest - target)
                rest -= cost
                amounts[ref] -= cost
                if s < exits[ref]:
                    assert amounts[ref] > 0
                    yield ref, s, amounts[ref]
                if cost == p:
                    pos += 1
                else:
                    packets[pos] = (e, ref, p - cost)
        assert rest == 0


def contains_primary(z, h):
    """Whether a window contained in a continuous primary spell can end in Y."""
    end = -1
    for x in z:
        if x.kind != "P":
            continue
        if x.start > end:
            start = x.start
        end = max(end, x.end)
        if max(start + h - 1, Y1) < min(Y3, end):
            return True
    return False


class Data:
    def __init__(self):
        self.witness = certify()
        self.records = list(panels(1, M // 2, self.witness))
        assert all(w in weeks for w in range(day("2020-03-25"), LAST + 1, 7))
        assert all(t not in events for t in IDLE)
        assert all(day(d) in events for ref, d, p in read("witness.csv"))


class Projection:
    """Pure paths are products of chains between consecutive anchors.

    A mixed spell may be fixed to the original witness to find examples,
    or enclosed between zero and open primary face for bounding purposes.
    """

    def __init__(self, data, blocked=frozenset(), freeze=False):
        self.data = data
        self.blocked = frozenset(blocked)
        assert set(blocked) <= IDLE
        self.closed = frozenset(blocked) | frozenset(
            t for t in range(START, LAST + 1) if date.fromordinal(t).weekday() >= 5
        )
        self.slot = []
        self.low = []
        self.high = []
        self.chains = []
        self.index = []
        self.location = {}
        self.units = {}
        self.mixed = []
        self.fixed = Counter()
        self.calendar = defaultdict(list)
        self.keep = set()
        self.freeze = freeze
        for z, mixed, (l, q, g, u, f) in data.records:
            if z[0].start > LAST or max(u) < START:
                continue
            if mixed:
                self.mixed.append((z, g, u))
                if freeze:
                    self.fixed.update(g)
                else:
                    for t in u:
                        if t < START or t > LAST or not u[t]:
                            continue
                        if t in self.closed:
                            assert u[t] == u[t - 1]
                        else:
                            j = self.add(z[0].unit, t, 0, u[t], True)
                        self.calendar[t].append(j)
                continue
            self.keep.add(z[0].ref)
            i = z[0].unit
            ticks = {}
            change = True
            for t in u:
                if t < START or t > LAST:
                    continue
                if t in self.closed:
                    p, j = ticks[t - 1]
                    assert u[t] == u[t - 1]
                elif u[t] == l[t]:
                    p, j = u[t], ZERO
                    change = True
                else:
                    p = l[t]
                    j = self.add(i, t, q[t] - p, u[t] - p, change)
                    change = False
                ticks[t] = (p, j)
                self.fixed[t] += p
                if j != ZERO:
                    self.calendar[t].append(j)
            if len(ticks) >= 31 and max(ticks) >= Y1 and min(ticks) < Y3:
                self.units[i, z[0].start] = ticks
        for chain in self.chains:
            for j in reversed(chain[1:]):
                self.low[j - 1] = max(self.low[j - 1], self.low[j])
                assert self.high[j] <= self.high[j - 1] and self.low[j - 1] <= self.high[j - 1]
        self.obs = {}
        for w, (level, avg) in weeks.items():
            if w > LAST:
                continue
            for n, value in ((1, level), (7, 7 * avg)):
                group = range(w - n + 1, w + 1)
                row = Counter(j for t in group for j in self.calendar[t])
                mid = value - sum(self.fixed[t] for t in group)
                self.obs[w, n] = row, mid - n * (M // 2), mid + n * (M // 2)

    def add(self, i, t, l, u, change):
        j = len(self.low)
        assert 0 <= l <= u
        self.location[i, t] = j
        self.slot.append((i, t))
        self.low.append(l)
        self.high.append(u)
        if change:
            self.chains.append([])
        self.chains[-1].append(j)
        self.index.append(len(self.chains) - 1)
        return j

    def windows(self, h, direction=1):
        """Only the last close in each nonincreasing stretch can matter."""
        for z, g, u in self.mixed:
            if not contains_primary(z, h):
                continue
            for t, value in rolling(g if self.freeze else u, h):
                if (
                    Y1 <= t < Y3
                    and value
                    and (self.freeze or direction * (1 if t >= Y2 else -1) < 0)
                ):
                    yield z[0].unit, t, value, []
        for (i, r), path in self.units.items():
            if len(path) < h:
                continue
            last = []
            for t, (p, j) in path.items():
                block = self.index[j] if j != ZERO else -t
                if last and block == last[-1][0]:
                    last.pop()
                last.append((block, t, p, j))
                if t < max(r, START) + h - 1 or t < Y1:
                    continue
                if t >= Y3:
                    break
                while last[0][1] <= t - h:
                    last.pop(0)
                candidates = last
                top = min(p + (0 if v == ZERO else self.high[v]) for _, _, p, v in candidates)
                choices = [
                    (v, p) for _, _, p, v in candidates if v != ZERO and p + self.low[v] < top
                ]
                yield i, t, top, choices

    def balances(self, x, z, low):
        i = z[0].unit
        path = self.units.get((i, z[0].start))
        for t in low:
            if t < START:
                continue
            if t > LAST:
                continue
            if path is not None:
                p, j = path[t]
                yield t, p + (0 if j == ZERO else x[j])
            else:
                s = t
                while s in self.closed and s > START:
                    s -= 1
                j = self.location.get((i, s), ZERO)
                yield t, low[s] + (0 if j == ZERO else x[j])
