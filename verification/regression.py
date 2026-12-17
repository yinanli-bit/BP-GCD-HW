"""Short checks use immutable old trace digests. Full checks also verify common rows."""

from common import *
import argparse, gzip, csv, io
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest

arg = argparse.ArgumentParser()
arg.add_argument("--old", action="store_true")
arg.add_argument("--full", action="store_true")
arg.add_argument("--create", action="store_true", help="once, from original archive only")
a = arg.parse_args()
exe = build / "bin"
plan = root / "reference/C64.txt"


def save(name, data):
    path = gold / name
    if a.create:
        assert a.old
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data, name


def compare(x, y, c):
    for u, v in zip_longest(x.splitlines(), y.splitlines()):
        if u != v:
            raise ValueError((c, u, v))


def probe(c, p, original):
    d = old / "out" if original else exe
    paths = old / "out" if original else None
    kw = dict(count=8 if p == 10 else 2, p=p, source=paths)
    with (build / "events.txt").open("wb") as f:
        stdout = run(d / "trace_", c, plan, **kw, stderr=f)
    compare(
        stdout,
        run(d / ("multi_sim_" if original else "ref_"), c, plan, **kw, stderr=subprocess.DEVNULL),
        c,
    )
    parts = defaultdict(bytearray)
    frame = -1
    for line in (build / "events.txt").read_bytes().splitlines():
        if not line.startswith(b"@"):
            continue
        tag, data = line[1:].split(b" ", 1)
        if tag == b"frame":
            frame = int(data)
        parts[frame, tag].extend(data + b"\n")
    hist = Counter()
    for (i, tag), v in parts.items():
        if tag == b"project":
            hist["short"] += sum(int(row.split()[0]) < 12 for row in v.splitlines())
        if tag == b"pw":
            ws = [int(row.split()[-1]) for row in v.splitlines()]
            hist["ties"] += ws.count(min(ws)) > 1
    for row in stdout.splitlines():
        fields = list(map(int, row.split(b",")))
        if fields[1] == 0:
            hist["trigger" if fields[3] else "early"] += 1
        if fields[1] == 2:
            hist["dup"] += fields[6] > 0
    lines = [f"{c},{p},{i},{tag.decode()},{sha(v)}\n" for (i, tag), v in parts.items()]
    lines.append(f"{c},{p},-1,stdout,{sha(stdout)}\n")
    return "".join(lines).encode(), hist


for w in (192, 320, 448):
    subprocess.run(
        [exe / f"unit_{w}"] + [build / "matrices" / c for c in codes if width(c) == w], check=True
    )


def quick(original):
    result = b"code,p100,frame,field,sha256\n"
    for c in codes:
        counts = Counter()
        for p in (10, 1):
            row, h = probe(c, p, original)
            counts += h
            result += row
        assert counts["early"] and counts["trigger"]
        print(c, counts, flush=True)
    return result


if a.old:
    save("gold.csv", quick(True))
compare((gold / "gold.csv").read_bytes(), quick(False), "trace")
print("trace PASS")


def subset(row):
    data = gzip.decompress((build / "replay" / row["name"]).read_bytes())
    assert sha(data) == row["sha"]
    # BP, CorePW and C64 are IDs 0,1,2 in BOTH plans.
    return b"".join(
        l for l in data.splitlines(keepends=True) if l.split(b",", 2)[1] in (b"0", b"1", b"2")
    )


def check(row):
    c = row["code"]
    data = run(exe / "ref_", c, plan, row["first"], row["count"], stderr=subprocess.DEVNULL)
    if a.old:
        compare(subset(row), data, (c, row["first"]))
    assert sha(data) == expected[row["name"]], (c, row["first"])
    stats = Counter()
    i = row["first"] - 1
    for line in data.splitlines():
        f, m, b, t, *_ = map(int, line.split(b",", 4)[:4])
        if not m:
            i += 1
            stats.update(frames=1, direct=b - t, trigger=t)
        else:
            stats[["", "CorePW", "C64"][m]] += b
        assert f == i
    assert stats["frames"] == row["count"]
    return c, stats


if a.full:
    rows = list(map(json.loads, (gold / "holdout.jsonl").read_text().splitlines()))
    assert len(rows) == 200 and all(d["seed"] == 6501 and d["p"] == 10 for d in rows)
    if a.old:
        save("paired.sha256", "".join(sha(subset(r)) + "  " + r["name"] + "\n" for r in rows).encode())
    expected = {k: v for v, k in map(str.split, (gold / "paired.sha256").read_text().splitlines())}
    totals = defaultdict(Counter)
    with ThreadPoolExecutor(8) as pool:
        for c, h in pool.map(check, rows):
            totals[c] += h
    dest = io.StringIO()
    writer = csv.writer(dest, lineterminator="\n")
    writer.writerow(["code", "frames", "trigger", "direct", "CorePW", "C64"])
    for c, v in totals.items():
        writer.writerow(
            [
                c,
                v["frames"],
                v["trigger"],
                v["direct"],
                v["direct"] + v["CorePW"],
                v["direct"] + v["C64"],
            ]
        )
    print(dest.getvalue())
    save("holdout.csv", dest.getvalue().encode())
    print("holdout PASS")
