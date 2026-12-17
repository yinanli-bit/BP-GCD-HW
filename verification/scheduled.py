"""Cross-check the independently executed event model against scalar traces."""

from common import *
import sys

sys.path.insert(0, str(root / "architecture"))
from datapath import *
from ports import *
from collections import defaultdict


def traces(c, binary, seed, p):
    data = defaultdict(list)
    records = []
    res = subprocess.run(
        [
            str(binary) + str(width(c)),
            build / "matrices" / c / "hx.txt",
            build / "matrices" / c / "hz.txt",
            str(p / 100),
            "0",
            "12",
            str(seed),
            root / "reference/C64.txt",
            "0",
        ],
        capture_output=True,
        check=True,
    )
    for raw in res.stderr.decode().splitlines():
        if not raw.startswith("@"):
            continue
        tag, *args = raw[1:].split()
        if tag == "frame":
            records.append(data)
            data = defaultdict(list)
        data[tag].append(args)
    records.append(data)
    return records[0], [d for d in records[1:] if d["pw"]]


def load(d, s):
    n, r, f = s.n, s.r, s.f
    rom = []
    for a in range(2):
        H = [int(row[1], 2) for row in d["matrix"] if int(row[0]) == a]
        T = [int(v[0], 2) for v in d["T"][16 * a * r : 16 * a * r + r]]
        F, G = [], []
        for b in range(16):
            h = (a * 16 + b) * f
            F.append([int(v[0]) for v in d["F"][h : h + f]])
            G.append([int(v[0], 2) for v in d["G"][h : h + f]])
        rom.append(Obj(F=F, G=G, H=H, T=T))
    return rom


def stim(row, s):
    raw = [int(v[0]) for v in row["syndrome"]]
    return [tuple(map(float.fromhex, p)) for p in row["posterior"]], (pack(raw[s.r :]), pack(raw[: s.r]))


def check(c, s, binary, seed=6501, p=10):
    init, rows = traces(c, binary, seed, p)
    rom = load(init, s)
    stimuli = [stim(row, s) for row in rows]
    ctx = execute(s, rom, stimuli)
    for i, (e, row) in enumerate(zip(ctx, rows)):
        expected = [(int(w), int(u, 2), int(v, 2)) for _, _, u, v, w in row["pw"]]
        assert e.out.pw == expected and e.out.best == int(row["recovery"][0][0]), (c, i)
        assert e.retired == s.lat + i * s.ii
        assert e.out.anchor == [int(x[1]) for x in row["anchor"]]
        assert [b for a in e.axes for b in a.ids] == [int(x[2]) for x in row["chosen"]]
        for w in e.waves.values():
            for a, z in w:
                idx = 8 * a + z.t
                assert z.y == int(row["base"][idx][2], 2)
                assert [l[1] for l in z.S] == [int(j) for h, j in row["free"][idx * 12 : idx * 12 + 12]]
                for l, exp in zip(z.win, row["local"][8 * idx : 8 * idx + 8]):
                    assert l[:4] == (float.fromhex(exp[4]), *map(int, exp[1:4]))
    assert len(ctx) > 1
    for a in range(2):
        audit(s, len(ctx), [e.axes[a].ids for e in ctx], ctx, a)
    return rows, ctx


if __name__ == "__main__":
    result = []
    for c, v in CODES.items():
        s = Schedule(v["n"], Config())
        rows, ctx = check(c, s, build / "bin/trace_")
        result.append(
            dict(
                code=c,
                frames=len(ctx),
                comparisons=128 * len(ctx),
                cycles=s.lat,
                II=s.ii,
                last=ctx[-1].retired,
            )
        )
        print(result[-1], flush=True)
    dump(OUT / "baseline_check.csv", result)
