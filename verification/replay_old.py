"""Only run against original binaries from the isolated git archive."""

from common import *
from concurrent.futures import ThreadPoolExecutor
import gzip

cache = build / "replay"
cache.mkdir(exist_ok=True)


def replay(d):
    c = d["code"]
    path = cache / d["name"]
    if path.exists() and sha(gzip.decompress(path.read_bytes())) == d["sha"]:
        return
    data = run(
        old / "out/multi_sim_",
        c,
        old / "tools/hw_p3/plans/holdout.txt",
        d["first"],
        d["count"],
        d["seed"],
        d["p"],
        old / "out",
    )
    assert sha(data) == d["sha"], d
    path.with_suffix(".tmp").write_bytes(gzip.compress(data, 1, mtime=0))
    path.with_suffix(".tmp").replace(path)


with ThreadPoolExecutor(8) as pool:
    list(pool.map(replay, map(json.loads, (gold / "holdout.jsonl").read_text().splitlines())))
