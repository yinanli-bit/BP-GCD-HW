"""Reproducible paired shards. The compact archive stores hashes, not raw BP data."""

import csv, sys, math, gzip, hashlib, subprocess, json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
from common import *

sys.path.insert(0, str(root / "architecture"))
from schedule import dump


def plan(stage):
    if stage == "screen":
        return (
            82031,
            root / "experiments/screen.txt",
            [(c, 10, 4000) for c in ("u9", "r9", "u13", "r13", "u15", "r15")],
        )
    assert stage == "final"
    return (
        943817,
        root / "reference/C64.txt",
        [(c, 10, 20000) for c in codes]
        + [(c, p, 20000) for p in (7, 12) for c in ("u9", "r9", "u13", "r13")],
    )


def bounds(n, k):
    # Equal-tail 97.5% Clopper-Pearson. Counts are sparse discordances.
    def cdf(p, h):
        if h < 0:
            return 0.0
        if p <= 0:
            return 1.0
        if p >= 1:
            return 0.0
        logq = math.log1p(-p)
        logratio = math.log(p) - logq
        z = n * logq
        total = math.exp(z)
        for j in range(h):
            z += math.log((n - j) / (j + 1)) + logratio
            total += math.exp(z)
        return total

    def root(h, target):
        l, r = 0.0, 1.0
        for _ in range(47):
            mid = (l + r) / 2
            if cdf(mid, h) > target:
                l = mid
            else:
                r = mid
        return (l + r) / 2

    return (root(k - 1, 0.9875) if k else 0.0), (root(k, 0.0125) if k < n else 1.0)


def estimates(n, e, rep, add):
    z = 1.95996398454
    p = e / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    lo, hi = bounds(n, add)
    l, h = bounds(n, rep)
    return dict(
        LER=p,
        lo95=max(0.0, mid - rad),
        hi95=min(1.0, mid + rad),
        zero95=1 - 0.05 ** (1 / n) if not e else "",
        repair=rep,
        new=add,
        delta_pp=100 * (add - rep) / n,
        low_pp=100 * (lo - h),
        high_pp=100 * (hi - l),
    )


def main(stage):
    seed, path, points = plan(stage)
    directory = build / "shards" / stage
    directory.mkdir(exist_ok=True, parents=True)
    provenance = sha(
        b"".join(
            p.read_bytes()
            for p in (
                root / "reference.sha256",
                path,
                root / "model/stream.hpp",
                root / "experiments/trial.cpp",
            )
        )
    )
    keys = {}
    for c, p, n in points:
        mat = build / "matrices" / c
        for name in ("hx.txt", "hz.txt"):
            assert sha((mat / name).read_bytes()) == codes[c][name]
        keys[c, p] = sha(
            (
                provenance
                + sha((build / "bin" / f"trial_{width(c)}").read_bytes())
                + str((c, p, n, seed))
            ).encode()
        )

    def launch(point):
        c, p, start = point
        pref = directory / f"{c}_{p}_{start}"
        shard = pref.with_suffix(".gz")
        meta = pref.with_suffix(".json")
        key = keys[c, p]
        if shard.is_file() and meta.is_file():
            obj = json.loads(meta.read_text())
            if obj["key"] == key and sha(shard.read_bytes()) == obj["gzip"]:
                return
        mat = build / "matrices" / c
        cmd = [
            build / "bin" / f"trial_{width(c)}",
            mat / "hx.txt",
            mat / "hz.txt",
            p / 100,
            start,
            1000,
            seed,
            path,
            0,
        ]
        raw = subprocess.run(list(map(str, cmd)), capture_output=True)
        if raw.returncode:
            raise RuntimeError((point, raw.stderr))
        blob = gzip.compress(raw.stdout, 1, mtime=0)
        shard.write_bytes(blob)
        meta.write_text(json.dumps(dict(key=key, gzip=sha(blob), peaks=raw.stderr.decode().split())))

    queue = [(c, p, j) for c, p, n in points for j in range(0, n, 1000)]
    with ThreadPoolExecutor(9) as pool:
        for i, _ in enumerate(pool.map(launch, queue)):
            if i % 10 == 0:
                print(i + 1, len(queue), flush=True)
    summary = []
    manifest = []
    examples = []
    bpstats = []
    for c, p, n in points:
        total = defaultdict(Counter)
        bp = Counter()
        seen = set()
        peaks = [0.0] * 4
        methods = ["CorePW", "C64", "Stream"] + [l.split()[0] for l in path.read_text().splitlines()[1:]]
        for start in range(0, n, 1000):
            pref = directory / f"{c}_{p}_{start}"
            raw = gzip.decompress(pref.with_suffix(".gz").read_bytes())
            peaks = list(
                map(max, peaks, map(float, json.loads(pref.with_suffix(".json").read_text())["peaks"]))
            )
            lines = iter(raw.decode().splitlines())
            digest = hashlib.sha256()
            for f in range(start, start + 1000):
                header = next(lines)
                digest.update((header + "\n").encode())
                frame, kind, direct, it, trigger, *_ = header.split(",")
                assert kind == "BP" and int(frame) == f
                bp["direct"] += int(direct)
                bp[int(it)] += 1
                if not int(trigger):
                    continue
                bp["trigger"] += 1
                rec = {}
                for name in methods:
                    idx, m, *fields = next(lines).split(",")
                    assert int(idx) == f and m == name
                    rec[m] = tuple(map(int, fields[:-1]))
                assert rec["Stream"] == rec["C64"]
                base = rec["C64"][0]
                for m, (fail, _, hit, pos, pw, minpw, dup, L) in rec.items():
                    v = total[m]
                    v.update(
                        errors=fail,
                        miss=int(not hit),
                        hit_wrong=int(hit and fail > 0),
                        repair=int(base > fail),
                        new=int(base < fail),
                        dup=dup,
                        L=L,
                    )
                    case = (
                        "new"
                        if base < fail
                        else "repair"
                        if base > fail
                        else "miss"
                        if not hit
                        else "wrong"
                        if fail
                        else ""
                    )
                    if case and (m, case) not in seen:
                        seen.add((m, case))
                        examples.append(
                            dict(
                                code=c,
                                p=p / 100,
                                seed=seed,
                                frame=f,
                                method=m,
                                case=case,
                                first=hit,
                                winner=pos,
                                pw=pw,
                                correct_min=minpw,
                                base_err=base,
                                base_first=rec["C64"][2],
                                base_pos=rec["C64"][3],
                                base_pw=rec["C64"][4],
                            )
                        )
            assert next(lines, None) is None
            manifest.append(
                dict(
                    code=c,
                    p=p,
                    seed=seed,
                    start=start,
                    n=1000,
                    inputs=digest.hexdigest(),
                    output=sha(raw),
                    sources=provenance,
                )
            )
        point = dict(code=c, p=p / 100, seed=seed, n=n, trigger=bp["trigger"], direct=bp["direct"])
        bpstats.append(
            dict(
                **point,
                rate=bp["trigger"] / n,
                iterations=sum(i * bp[i] for i in range(1, 9)) / n,
                **{f"it{i}": bp[i] for i in range(1, 9)},
                maxAPP=peaks[0],
                maxRho=peaks[1],
                maxSum=peaks[2],
                maxRisk=peaks[3],
            )
        )
        for m, v in total.items():
            e = v["errors"] + bp["direct"]
            assert e == v["miss"] + v["hit_wrong"] + bp["direct"]
            assert v["errors"] - total["C64"]["errors"] == v["new"] - v["repair"]
            d = dict(
                **point,
                method=m,
                miss=v["miss"],
                hit_wrong=v["hit_wrong"],
                errors=e,
                **estimates(n, e, v["repair"], v["new"]),
                unique=(v["L"] - v["dup"]) / bp["trigger"],
            )
            summary.append({k: round(x, 9) if isinstance(x, float) else x for k, x in d.items()})
    for suffix, rows in [("", summary), ("_bp", bpstats), ("_cases", examples), ("_manifest", manifest)]:
        dump(root / "results" / f"{stage}{suffix}.csv", rows)


if __name__ == "__main__":
    main(sys.argv[1])
