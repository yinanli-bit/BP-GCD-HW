from ports import *
from itertools import product


def study():
    rows = []
    feasible = []
    for bits in (8, 12, 16):
        for style in ("serial", "wave", "pipe", "fifo", "stream"):
            for k, p, sc in (
                (4, 16, 16),
                (4, 16, 8),
                (4, 16, 4),
                (4, 8, 16),
                (4, 8, 8),
                (2, 16, 8),
                (2, 8, 8),
                (1, 4, 4),
            ):
                records = []
                for c, v in CODES.items():
                    n = v["n"]
                    s = Schedule(n, Config(k, p, sc, style, bits=bits))
                    base = Schedule(n, Config(bits=bits)).metrics()
                    if n in (145, 421) and bits == 12:
                        proof = audit(s, 5)
                        ops = {r["name"]: r["requests_axis"] for r in proof}
                        d = s.metrics()
                        assert 2 * ops["G"] == d["Greads"] and 2 * ops["F"] == d["Freads"]
                        assert 2 * ops["list"] == d["listReads"] + d["listWrites"]
                        assert (
                            2 * sum(r["reads_axis"] for r in proof if r["name"].startswith("rho"))
                            == d["rhoReads"]
                        )
                    d = s.metrics()
                    d.update(
                        rel_bits=d["total"] / base["total"],
                        rel_ff=d["ff"] / base["ff"],
                        rel_latency=d["latency"] / base["latency"],
                    )
                    records.append(dict(code=c, **d))
                large = [x for x in records if x["n"] >= 145]
                maxbit = max(x["rel_bits"] for x in large)
                maxff = max(x["rel_ff"] for x in large)
                maxlat = max(x["rel_latency"] for x in records)
                eligible = maxlat < 1 and max(maxbit, maxff) <= 1.30
                feasible.append(
                    dict(
                        style=style,
                        k=k,
                        p=p,
                        score=sc,
                        bits=bits,
                        maxbit=maxbit,
                        maxff=maxff,
                        maxlat=maxlat,
                        eligible=int(eligible),
                        worstII=max(x["II"] for x in records),
                        sum_bits=sum(x["total"] for x in records),
                        maxcycles=max(x["latency"] for x in records),
                    )
                )
                if bits == 12:
                    rows.extend(records)
    dump(OUT / "study.csv", rows)
    dump(OUT / "sensitivity.csv", feasible)
    for bits in (8, 12, 16):
        print(
            bits,
            sorted(
                (x for x in feasible if x["eligible"] and x["bits"] == bits),
                key=lambda x: (x["worstII"], x["sum_bits"], x["maxcycles"]),
            )[:2],
            flush=True,
        )


if __name__ == "__main__":
    study()
