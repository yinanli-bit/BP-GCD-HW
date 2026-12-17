"""Independent scheduled oracle. One call per wave-stage event, in clock order.
This module never sees an error, a frame number, or a logical class."""

import math
from itertools import product
from functools import reduce
from operator import xor
from types import SimpleNamespace as Obj


def bit(x, i):
    return (x >> i) & 1


def pack(bs):
    return sum(x << i for i, x in enumerate(bs))


def parity(x):
    return x.bit_count() & 1


def syn(H, w):
    return pack(parity(row & w) for row in H)


def fold(fs):
    return reduce(xor, fs, 0)


def ordered(xs):
    acc = 0.0
    for x in xs:
        acc += x
    return acc


def select(stream, reverse=False):
    # Stream through the 12 stable compare/retain cells (pipeline retimed).
    cells = [None] * 12
    for incoming in stream:
        for i in range(12):
            if cells[i] is None or ((incoming[:2] > cells[i][:2]) == reverse):
                cells[i], incoming = incoming, cells[i]
                if incoming is None:
                    break
    return [x for x in cells if x is not None]


def marginal(post):
    def soft(a, b):
        return min(a, b) - math.log1p(math.exp(-abs(a - b)))

    for x, y, z in post:
        small = min(0.0, x, y, z)
        i, x, y, z = -small, x - small, y - small, z - small
        yield soft(x, y) - soft(i, z), soft(z, y) - soft(i, x)


def front(rom, post, syndrome):
    axes = []
    for a, delta in enumerate(zip(*marginal(post))):
        A = rom[a]
        rho = list(map(abs, delta))
        hard = pack(d < 0 for d in delta)
        e = syndrome[a] ^ syn(A.H, hard)
        v = fold(t for j, t in enumerate(A.T) if bit(e, j))
        scores = [ordered(max(0.0, 4 - rho[j]) for j in F) for F in A.F]
        rank = sorted(range(16), key=lambda b: (scores[b], b))[:8]
        axes.append(Obj(hard=hard, rho=rho, v=v, ids=rank, rom=A, syndrome=syndrome[a]))
    return axes


def project(a, t, physical):
    b = a.ids[t]
    F, G = a.rom.F[b], a.rom.G[b]
    if physical:
        # ROM in physical order. Only a serial mask and a running free-slot counter.
        ordered_pairs = sorted(zip(F, G))
        F = [x[0] for x in ordered_pairs]
        G = [x[1] for x in ordered_pairs]
    y = a.hard ^ a.v
    for j, g in zip(F, G):
        if bit(a.v, j):
            y ^= g
    S = select((a.rho[j], j, l) for l, j in enumerate(F))
    return Obj(axis=a, b=b, t=t, y=y, S=S, G=[G[l] for _, _, l in S])


def scan(z, n):
    a = z.axis
    free = {i for _, i, _ in z.S}
    z.stream = [pack(bit(g, j) for g in z.G) | (bit(z.y, j) << 12) for j in range(n)]
    z.D = select(
        (
            (a.rho[j], j, x & 4095, bit(x, 12) ^ bit(a.hard, j))
            for j, x in enumerate(z.stream)
            if x & 4095 and j not in free
        ),
        True,
    )


tails = sorted(
    (x << 3 for x in range(512) if x.bit_count() <= 4),
    key=lambda x: (sum(j - 2 for j in range(3, 12) if bit(x, j)), x),
)[:64]


def local(z, s):
    D = z.D
    h = 0
    for j in range(len(D)):
        if h < 3 and D[j][2] & 7:
            D[h], D[j] = D[j], D[h]
            h += 1
    D.extend([(0.0, -1, 0, 0)] * (12 - len(D)))

    def project_mask(x):
        return pack(parity(row[2] & x) for row in D)

    def free_cost(x):
        return ordered(row[0] for i, row in enumerate(z.S) if bit(x, i))

    rhs = pack(row[3] for row in D)
    table = [(math.inf, 8)] * 8
    for h in range(8):
        dest = project_mask(h) & 7
        table[dest] = min(table[dest], (free_cost(h), h))
    for j in range(3):
        table = [
            min(v, (table[i ^ (1 << j)][0] + D[j][0], table[i ^ (1 << j)][1]))
            for i, v in enumerate(table)
        ]
    win = [None] * 8
    for batch in range(64 // s.p):
        for lane in range(s.p):
            i = batch * s.p + lane
            tail = tails[i]
            address = (rhs ^ project_mask(tail)) & 7
            mask = tail | table[address][1]
            diff = rhs ^ project_mask(mask)
            cost = free_cost(mask)
            for j, row in enumerate(D):
                if bit(diff, j):
                    cost += row[0]
            item = (cost, i, mask, diff, address)
            if win[i % 8] is None or item < win[i % 8]:
                win[i % 8] = item
    z.win, z.rhs, z.table = win, rhs, table


def expand(z, s, side):
    words = [0] * 8
    loss = [0.0] * 8
    for j, x in enumerate(z.stream):
        for g, (_, i, mask, *_) in enumerate(z.win):
            b = bit(x, 12) ^ parity(mask & x)
            words[g] |= b << j
            if b != bit(z.axis.hard, j):
                loss[g] += z.axis.rho[j]
    for g, w in enumerate(words):
        assert syn(z.axis.rom.H, w) == z.axis.syndrome
        side[z.t + 8 * g] = (loss[g], z.t, g, w)


def score(s, sides):
    # Physical reads by slot group then basis. Logical position is a separate tag.
    anchor = [min(range(64), key=lambda i: side[i][:3]) for side in sides]

    def word(a, i):
        raw = anchor[a] if i == 0 else (0 if i == anchor[a] else i)
        return sides[a][raw][-1]

    pw = [None] * 128
    beats = s.s // 2
    for batch in range(s.batches):
        t = batch % 8
        for lane in range(beats):
            i = t + 8 * (batch // 8 * beats + lane)
            for ax in (0, 1):
                x, z = ((i, 0) if ax == 0 else (0, i)) if i else (ax, ax)
                u, v = word(0, x), word(1, z)
                count = sum(
                    (((u | v) >> (ch * s.cfg.chunk)) & ((1 << s.cfg.chunk) - 1)).bit_count()
                    for ch in range(s.C)
                )
                assert pw[2 * i + ax] is None
                pw[2 * i + ax] = (count, u, v)
    pick = min(range(128), key=lambda i: (pw[i][0], i))
    return Obj(pw=pw, best=pick, anchor=anchor)


def execute(s, rom, inputs):
    assert s.cfg.arm == "C64"
    ctx = [Obj(sides=[[None] * 64 for _ in range(2)], waves={}) for _ in inputs]
    events = []
    # Dispatch by completion time. Ties ordered upstream before downstream.
    for i in range(len(inputs)):
        for row in s.timeline():
            events.append((i * s.ii + row["stop"], i, row))
    for end, i, row in sorted(events, key=lambda e: e[0]):
        frame = ctx[i]
        stage, wave = row["stage"], row["wave"]
        if stage == "T0||risk":
            frame.axes = front(rom, *inputs[i])
        if stage == "project+S":
            frame.waves[wave] = [
                (a, project(axis, t, s.stream))
                for a, axis in enumerate(frame.axes)
                for t in range(wave * s.k, (wave + 1) * s.k)
            ]
        if stage in ("fetch+D", "local", "expand+loss"):
            for a, z in frame.waves[wave]:
                if stage == "fetch+D":
                    scan(z, s.n)
                if stage == "local":
                    local(z, s)
                if stage == "expand+loss":
                    expand(z, s, frame.sides[a])
        if stage == "PW":
            frame.out = score(s, frame.sides)
        if stage == "out":
            frame.retired = end
    return ctx
