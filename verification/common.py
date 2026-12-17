from pathlib import Path
import json, subprocess, hashlib

root = Path(__file__).resolve().parents[1]
build = root / "build"
old = build / "p3"
gold = root / "results/migration"
codes = json.loads((root / "codes/certificates.json").read_text())


def width(c):
    return next(i for i in (192, 320, 448) if i >= codes[c]["n"])


def run(binary, c, plan, start=0, count=16, seed=6501, p=10, source=None, **kw):
    data = (source or build / "matrices") / c
    return subprocess.run(
        list(
            map(
                str,
                [
                    str(binary) + str(width(c)),
                    data / "hx.txt",
                    data / "hz.txt",
                    p / 100,
                    start,
                    count,
                    seed,
                    plan,
                    0,
                ],
            )
        ),
        check=True,
        stdout=subprocess.PIPE,
        **kw,
    ).stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()
