"""Run article configuration from JSON, check wave overlap, every port and PW."""

from scheduled import *
import hashlib, gzip

config = Config(**json.loads((root / "architecture/default.json").read_text()))


def example(s, rows, ctx):
    for e, row in zip(ctx, rows):
        i = e.out.best
        results = []
        for a in range(2):
            pos = 1 if i == 1 else i // 2 if i % 2 == a else 0
            anchor = e.out.anchor[a]
            raw = anchor if pos == 0 else 0 if pos == anchor else pos
            g, t = divmod(raw, 8)
            z = next(z for aa, z in e.waves[t // s.k] if aa == a and z.t == t)
            value, num, mask, diff, address = z.win[g]
            G = [z.G[j] for j in range(12) if mask >> j & 1]
            word = z.y ^ fold(G)
            assert word == e.out.pw[i][1 + a]
            results.append(
                dict(
                    axis="XZ"[a],
                    index=pos,
                    anchor=anchor,
                    raw=raw,
                    rank=t,
                    basis=z.b,
                    slot=g,
                    wave=t // s.k,
                    free=[x[1] for x in z.S],
                    free_rho=[x[0] for x in z.S],
                    pivot=[x[1] for x in z.D],
                    pivot_rho=[x[0] for x in z.D],
                    rows=[hex(x[2]) for x in z.D],
                    rhs=hex(z.rhs),
                    tail_id=num,
                    tail=hex(tails[num]),
                    table_address=address,
                    head=z.table[address][1],
                    mask=hex(mask),
                    diff=hex(diff),
                    J=value,
                    base=hex(z.y),
                    xor_columns=list(map(hex, G)),
                    recovery=hex(word),
                    hard=hex(e.axes[a].hard),
                    v=hex(e.axes[a].v),
                    ids=e.axes[a].ids,
                    syndrome=hex(e.axes[a].syndrome),
                    anchor_loss=e.sides[a][anchor][0],
                )
            )
        if not any(z["head"] and z["tail_id"] for z in results):
            continue
        fixture = dict(
            code="u13",
            p=0.10,
            seed=6501,
            frame=int(row["frame"][0][0]),
            posterior_hex=row["posterior"],
            syndrome=[int(v[0]) for v in row["syndrome"]],
            logical_ok=int(row["recovery"][0][-1]),
            winner=i,
            pw=e.out.pw[i][0],
            all_pw=[w[0] for w in e.out.pw],
            axes=results,
        )
        (OUT / "example.json").write_text(json.dumps(fixture, indent=2) + "\n")
        return
    raise ValueError("No nonzero head in fixture")


def trial_compare(c, ctx, rows, seed=6501, p=10):
    cp = run(
        build / "bin/trial_",
        c,
        root / "reference/C64.txt",
        count=12,
        seed=seed,
        p=p,
        stderr=subprocess.DEVNULL,
    )
    stream = [line.split(",") for line in cp.decode().splitlines() if ",Stream," in line]
    assert len(stream) == len(ctx)
    for out, e, row in zip(stream, ctx, rows):
        assert int(out[0]) == int(row["frame"][0][0])
        assert int(out[5]) == e.out.best + 1 and int(out[6]) == e.out.pw[e.out.best][0]
        assert int(out[2]) == 1 - int(row["recovery"][0][-1])
        # C++ trial also checks all 128 X/Z vectors against the reference.


def validate():
    checks = []
    pressure = []
    timing = []
    mem = []
    arms = []
    for c, v in CODES.items():
        s = Schedule(v["n"], config)
        rows, ctx = check(c, s, build / "bin/trace_")
        trial_compare(c, ctx, rows)
        checks.append(
            dict(
                code=c,
                frames=len(ctx),
                comparisons=128 * len(ctx),
                cycles=s.lat,
                II=s.ii,
                last=ctx[-1].retired,
            )
        )
        # The subtracted 15 is the D prefetch. Every reuse follows its last read.
        assert s.depth * s.T > s.lag and s.T >= s.n + 28 and s.ii >= s.W
        assert s.B == s.n + 16 and s.T == max(s.n + 30, 150)
        assert s.lat == s.front + s.T + 3 * s.n + 205 + s.W and s.ii == 2 * s.T
        print(checks[-1], flush=True)
        if c == "u13":
            example(s, rows, ctx)
        pressure.extend(dict(code=c, **x) for x in audit(s, 24))
        timing.extend(dict(code=c, **x) for x in s.timeline())
        mem.extend(dict(code=c, **x) for x in s.memory())
        for arm in ["C64", "C8", "CP64", "CP96", "Cshort"]:
            # Paired S8 ablation, because Cshort has only four groups.
            variant = Schedule(s.n, Config(4, 16, 8, "stream", arm))
            if c == "u13":
                audit(variant, 6)
            arms.append(dict(code=c, **variant.metrics()))
    for name, data in [
        ("frozen_check", checks),
        ("ports", pressure),
        ("timing", timing),
        ("memory", mem),
        ("ablation_cost", arms),
    ]:
        dump(OUT / (name + ".csv"), data)


if __name__ == "__main__":
    validate()
