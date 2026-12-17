"""Concrete request trace. Identical X/Z ports use independent banks.
Simulate one axis (arbitrary permutations) + common tail ROM. Tag all writable RAM."""

from collections import Counter, defaultdict
from schedule import *
import random


def audit(s, frames=12, perms=None, contexts=None, axis=0):
    k, m, n = s.k, s.m, s.n
    # A physical entry holds a generation tag as well as payload. Memory is synchronous.
    ops = defaultdict(list)

    def access(t, bank, addr, wr=False, tag=None, meta=()):
        ops[t].append((bank, addr, wr, tag, meta))

    retired = []
    previous = defaultdict(int)
    rng = random.Random(18461)
    for fid in range(frames):
        off = fid * s.ii
        a = fid % s.slots
        l = fid % s.list_slots
        ids = perms[fid] if perms else (rng.sample(range(m), 8) if fid % 3 else list(range(8)))
        assert len(set(ids)) == 8 and min(ids) >= 0 and max(ids) < m
        # Arbitrary, legal column addresses. Order does not affect port count.
        free = [rng.sample(range(s.f), 12) for _ in range(8)]
        real = contexts is not None
        if real:
            ctx = contexts[fid]
            ax = ctx.axes[axis]
            idx = {z.t: z for pairs in ctx.waves.values() for aa, z in pairs if aa == axis}
            free = [[x[2] for x in idx[t].S] for t in range(8)]
            anchor = ctx.out.anchor[axis]
            winner = ctx.out.best
            out_idx = 1 if winner == 1 else winner // 2 if (winner & 1) == axis else 0
            output_pos = anchor if out_idx == 0 else 0 if out_idx == anchor else out_idx
        else:
            anchor, output_pos = rng.randrange(64), rng.randrange(64)
        for row in s.timeline():
            stage = row["stage"]
            if stage in (
                "input",
                "T0||risk",
                "PW",
                "out",
                "local",
                "fetch+D",
                "expand+loss",
                "project+S",
            ):
                assert off + row["start"] >= previous[stage], (fid, stage)
                previous[stage] = off + row["stop"]
        ar = 0 if s.stream else a
        for i in range(s.I):
            t = off + i + s.cfg.margin + 2
            if m == 16 or not s.stream:
                for b in range(m // 2):
                    access(t, ("rho", ar, b), i, True, fid)
            if s.stream and k < 4:
                access(t, ("rhoB", a), i, True, fid)
            access(t, ("rhoDE", a), i, True, fid)
        v = off + s.load
        for j in range(s.r):
            access(v + 3 + j, ("T0",), j)
        if m == 16:
            for j in range(s.f):
                for b in range(m):
                    access(v + j, ("F", b), j)
                    addr = ax.rom.F[b][j] // s.cfg.ingress if real else j % s.I
                    access(v + j + 1, ("rho", ar, b // 2), addr, False, fid)
        for z in range(s.waves):
            B, D, J, E = (off + t for t in s.starts(z))
            for h in range(k):
                rank = z * k + h
                bid = ids[rank]
                if s.stream:
                    access(B, ("mask", bid), 0)
                    # Exactly f reads in n cycles, never more than one per rank.
                    places = sorted(ax.rom.F[bid]) if real else sorted(rng.sample(range(n), s.f))
                    for j, u in enumerate(places):
                        access(B + 1 + u, ("G", bid), j)
                else:
                    for j in range(s.f):
                        access(B + j, ("F", bid), j)
                        access(B + j, ("G", bid), j)
                        addr = ax.rom.F[bid][j] // s.cfg.ingress if real else j % s.I
                        access(B + j + 1, ("rho", ar, bid // 2), addr, False, fid)
                for j in range(12):
                    if not s.stream:
                        access(D + j, ("F", bid), free[rank][j])
                    access(D + j, ("G", bid), free[rank][j])
                if s.depth:
                    start = ((fid * s.waves + z) % s.depth) * n
                    for j in range(n):
                        data = idx[rank].stream[j] if real else 0
                        access(D + 15 + j, ("delay", h), start + j, True, (fid, z, j, data))
                        access(E + j, ("delay", h), start + j, False, (fid, z, j, data))
                for ch in range(s.C):
                    word = 0
                    if real:
                        # Re-encode the actual FIFO tuples into the packed Q-lane memory.
                        for g, (_, _, mask, *_) in enumerate(idx[rank].win):
                            for j in range(ch * s.cfg.chunk, min(n, (ch + 1) * s.cfg.chunk)):
                                x = idx[rank].stream[j]
                                bit = (x >> 12) ^ ((x & mask).bit_count() & 1)
                                word |= bit << (g * s.cfg.chunk + j % s.cfg.chunk)
                    access(
                        E + 7 + min((ch + 1) * s.cfg.chunk, n),
                        ("list", l, h),
                        z * s.C + ch,
                        True,
                        (fid, rank, ch, word),
                    )
            for j in range(n):
                if s.stream:
                    access(B + 1 + j, ("rhoB" if k < 4 else "rhoDE", a), j // s.cfg.ingress, False, fid)
                for t in (D + 15 + j, E + j):
                    access(t, ("rhoDE", a), j // s.cfg.ingress, False, fid)
            for batch in range(s.u // s.p):
                access(J + (30 if s.join else 0) + batch * s.batch, ("tails",), batch)

        def read(t, rank, ch):
            word = 0
            if real:
                for g in range(8):
                    w = ctx.sides[axis][8 * g + rank][3]
                    word |= ((w >> (ch * s.cfg.chunk)) & ((1 << s.cfg.chunk) - 1)) << (s.cfg.chunk * g)
            access(t, ("list", l, rank % k), rank // k * s.C + ch, False, (fid, rank, ch, word))

        pre = off + s.tail + s.anchor
        for j, rank in enumerate((0, 1, anchor % 8)):
            for ch in range(s.C):
                t = pre + j * s.C + ch
                read(t, rank, ch)
                access(t + 2, ("special", j), ch, True, fid)
        for i in range(s.batches):
            for ch in range(s.C):
                t = pre + s.pre + i * s.C + ch
                read(t, i % 8, ch)
                for j in range(3):
                    access(t, ("special", j), ch, False, fid)
        for ch in range(s.C):
            read(off + s.lat - s.output + ch, output_pos % 8, ch)
        retired.append((off + s.lat, fid))
    assert [f for _, f in sorted(retired)] == list(range(frames))
    limits = {row["name"]: row for row in s.memory()}
    last = {}
    counts = Counter()
    reads = Counter()
    peak = Counter()
    dual = Counter()
    for t in sorted(ops):
        ports = Counter()
        writes = set()
        reading = set()
        at = Counter()
        for bank, addr, wr, tag, _ in ops[t]:
            name = bank[0]
            lim = limits[name]
            addrkey = bank, addr
            assert 0 <= addr < lim["depth"]
            if wr:
                writes.add(addrkey)
                last[addrkey] = (tag, t)
            elif tag is not None:
                reading.add(addrkey)
                val, tw = last[addrkey]
                assert val == tag and tw < t, (bank, tag, val, tw, t)
            ports[bank, wr] += 1
            at[name] += 1
            counts[name] += 1
            if not wr:
                reads[name] += 1
        assert not (writes & reading)
        assert at["G"] <= s.k and at["F"] <= s.k + (m if m == 16 else 0)
        for (bank, w), num in ports.items():
            lim = limits[bank[0]]["ports"]
            assert num <= (2 if not w and lim.startswith("2R") else 1), (bank, w, t, num)
            if ports[bank, not w]:
                assert lim == "1R+1W"
            dual[bank[0]] = max(dual[bank[0]], num + ports[bank, not w])
        peak |= at
    return [
        dict(
            name=h,
            frames=frames,
            requests_axis=counts[h] // frames,
            reads_axis=reads[h] // frames,
            peak_axis=peak[h],
            peak_bank=dual[h],
            last_retire=retired[-1][0],
        )
        for h in sorted(counts)
    ]
