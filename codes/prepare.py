"""Construct the twelve frozen CSS matrices and check the P3 certificates."""
import hashlib
import json
import sys
from pathlib import Path
import planar as q
CODES = json.loads(Path(__file__).with_name("certificates.json").read_text())
def rotated(d):
    # Checkerboard of full faces with alternating weight-two truncated faces.
    x, z = [], []
    for i in range(-1, d):
        for j in range(-1, d):
            row = sum(
                1 << (a * d + b) for a in (i, i + 1) for b in (j, j + 1) if 0 <= a < d and 0 <= b < d
            )
            xc = (i + j) % 2 == 0
            if row.bit_count() == 4 or (row.bit_count() == 2 and (i in (-1, d - 1)) == xc):
                (x if xc else z).append(row)
    return q.Matrix(x, d * d), q.Matrix(z, d * d)


def build(code):
    if code not in CODES:
        raise ValueError(code)
    return (q.surface_code if code[0] == "u" else rotated)(int(code[1:]))


def quotient(check, stabilizer):
    # Independent null vectors modulo the specified stabilizer row space.
    basis = {}

    def add(table, x):
        while x:
            j = x.bit_length() - 1
            if j not in table:
                table[j] = x
                return True
            x ^= table[j]
        return False

    for r in check.rows:
        add(basis, r)
    span = {}
    for r in stabilizer.rows:
        add(span, r)
    generators = []
    for j in range(check.cols):
        if j in basis:
            continue
        x = 1 << j
        for i in sorted(basis):
            if (x & basis[i]).bit_count() % 2:
                x |= 1 << i
        if add(span, x):
            generators.append(x)
    return generators


def paired(hx, hz):
    x, z = quotient(hz, hx), quotient(hx, hz)
    for i, a in enumerate(x):
        k = next(j for j in range(i, len(z)) if (a & z[j]).bit_count() % 2)
        z[k], z[i] = z[i], z[k]
        for j in range(len(z)):
            if i != j and (a & z[j]).bit_count() % 2:
                z[j] ^= z[i]
    return x, z


def verify(code, hx, hz, prove=False):
    n, k, d = (hx.cols, 1, int(code[1:]))
    r = (n - k) // 2
    assert hx.cols == hz.cols == n and all(
        (x & z).bit_count() % 2 == 0 for x in hx.rows for z in hz.rows
    )
    assert all(q.gf2_rank(h) == r for h in (hx, hz))
    x, z = paired(hx, hz)
    assert len(x) == len(z) == k
    for i, a in enumerate(x):
        for j, b in enumerate(z):
            assert (a & b).bit_count() % 2 == (i == j)
    for h, ls in [(hz, x), (hx, z)]:
        assert not any((s & a).bit_count() % 2 for s in h.rows for a in ls)
    cert = {
        "n": n,
        "k": k,
        "d": d,
        "rank_x": r,
        "rank_z": r,
        "checks": len(hx.rows) + len(hz.rows),
        "lx": list(map(hex, x)),
        "lz": list(map(hex, z)),
    }
    if code.startswith("r"):
        assert n == d * d
        for h in (hx, hz):
            assert len(h.rows) == r
            assert sorted(s.bit_count() for s in h.rows) == [2] * (d - 1) + [4] * (r - d + 1)
    else:
        q.verify(f"surface_d{d}", hx, hz)
    rows = [((1 << d) - 1) << (i * d) for i in range(d)]
    cols = [sum(1 << (j * d + i) for j in range(d)) for i in range(d)]
    if code.startswith("r"):
        rows, cols = cols, rows
    for h, ls, op in [(hz, rows, z), (hx, cols, x)]:
        assert not any((s & a).bit_count() % 2 for s in h.rows for a in ls)
        assert all((a & op[0]).bit_count() % 2 for a in ls)
        assert sum(ls).bit_count() == d * d and all(a.bit_count() == d for a in ls)
    return cert


def prepare(root, prove=False):
    result = {}
    for name in CODES:
        hx, hz = build(name)
        item = verify(name, hx, hz, prove)
        q.save_stabilizers(root / name, hx, hz)
        for f in ("hx.txt", "hz.txt"):
            item[f] = hashlib.sha256((root / name / f).read_bytes()).hexdigest()
        result[name] = item
        print(name, item["n"], item["k"], item["d"], item["rank_x"], item["rank_z"], "PASS", flush=True)
    return result


if __name__ == "__main__":
    actual = prepare(Path(sys.argv[1]))
    if actual != CODES:
        raise ValueError("P3 certificate mismatch")
