from ports import *


def baseline():
    rows = []
    pressure = []
    for c, v in CODES.items():
        n = v["n"]
        for k, p, score in [(4, 16, 16), (4, 8, 8), (2, 8, 8), (1, 4, 4)]:
            s = Schedule(n, Config(k, p, score))
            # Independent serial sum with all widths including partial final transfer.
            assert (
                s.lat
                == ceil(n / 4)
                + 10
                + (n + 1) // 2
                + 16
                + 8 // k * (s.f + 16 + 12 + 3 + n + 15 + 30 + 64 // p * (29 + (p == 16)) + n + 9)
                + 7
                + 3 * s.C
                + 3
                + 128 // score * s.C
                + 9
                + lg(score)
                + s.C
                + 3
            )
            rows.append(dict(code=c, **s.metrics()))
            if k == 4 and p == 16:
                pressure.extend(dict(code=c, **x) for x in audit(s, 6))
                if c == "u13":
                    dump(OUT / "baseline_timing.csv", s.timeline())
                    dump(OUT / "baseline_memory.csv", s.memory())
    dump(OUT / "baseline.csv", rows)
    dump(OUT / "baseline_ports.csv", pressure)


if __name__ == "__main__":
    baseline()
