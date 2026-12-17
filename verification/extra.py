"""Check additional independent trigger streams and an adverse RAM layout."""

from frozen import *
from collections import Counter
from math import ceil


def conflict(c, rom):
    # Try one unreplicated 4-wide store interleaved over 8 dual-read banks.
    # Coalesce equal word requests for free. Stall all lanes on the slowest bank.
    for a, M in enumerate(rom):
        counts = []
        peak = 0
        for requests in zip(*M.F):
            distinct = {j // 4 for j in requests}
            loads = Counter(word % 8 for word in distinct)
            high = max(loads.values())
            peak = max(peak, high)
            counts.append(ceil(high / 2))
        yield dict(
            code=c,
            axis="XZ"[a],
            issue=len(counts),
            conflicts=sum(x > 1 for x in counts),
            peak=peak,
            actual=sum(counts),
            stalls=sum(counts) - len(counts),
        )


def run_extra():
    results = []
    bad = []
    for c, v in CODES.items():
        s = Schedule(v["n"], config)
        for p in (10, 7, 12) if c in ("u9", "r9", "u13", "r13") else (10,):
            seed = 943817
            rows, ctx = check(c, s, build / "bin/trace_", seed, p)
            trial_compare(c, ctx, rows, seed, p)
            results.append(
                dict(
                    code=c,
                    p=p / 100,
                    seed=seed,
                    physical=12,
                    trigger=len(ctx),
                    matched=128 * len(ctx),
                    latency=s.lat,
                    II=s.ii,
                )
            )
            if p == 10:
                bad.extend(conflict(c, [x.rom for x in ctx[0].axes]))
    dump(OUT / "independent_check.csv", results)
    dump(OUT / "conflicts.csv", bad)
    print("additional schedule tests", sum(x["trigger"] for x in results))


if __name__ == "__main__":
    run_extra()
