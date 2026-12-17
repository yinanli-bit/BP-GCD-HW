from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Matrix:
    rows: list[int]
    cols: int


def set_bits(value):
    while value:
        bit = value & -value
        yield bit.bit_length() - 1
        value ^= bit


def transpose(matrix):
    rows = [0] * matrix.cols
    for i, row in enumerate(matrix.rows):
        for j in set_bits(row):
            rows[j] |= 1 << i
    return Matrix(rows, len(matrix.rows))


def identity(size):
    return Matrix([1 << i for i in range(size)], size)


def hstack(left, right):
    return Matrix([a | (b << left.cols) for a, b in zip(left.rows, right.rows)],
                  left.cols + right.cols)


def kronecker(left, right):
    rows = []
    for a in left.rows:
        columns = list(set_bits(a))
        for b in right.rows:
            rows.append(sum(b << (j * right.cols) for j in columns))
    return Matrix(rows, left.cols * right.cols)


def hp(a, b):
    """Section 5.1 hypergraph product, including rectangular binary inputs."""
    ma, na = len(a.rows), a.cols
    mb, nb = len(b.rows), b.cols
    hx = hstack(kronecker(a, identity(mb)), kronecker(identity(ma), b))
    hz = hstack(kronecker(identity(na), transpose(b)),
                kronecker(transpose(a), identity(nb)))
    return hx, hz


def surface_code(distance):
    """Unrotated planar [[d²+(d-1)²,1,d]], the open repetition-code product.

    First d² qubits are (row,column) on a d by d grid; the remaining
    (d-1)² qubits lie between them. Checks have weight 3 at the boundary, 4 inside.
    """
    repetition = Matrix([3 << j for j in range(distance - 1)], distance)
    return hp(repetition, transpose(repetition))


SURFACE_CODES = {f"surface_d{d}": d for d in (5, 7, 9, 11, 13, 15)}

def gf2_rank(matrix):
    """Eliminate temporary integer rows without changing the Tanner graph."""
    basis = {}
    for row in matrix.rows:
        while row:
            pivot = row.bit_length() - 1
            if pivot not in basis:
                basis[pivot] = row
                break
            row ^= basis[pivot]
    return len(basis)


def verify(name, hx, hz):
    if name in SURFACE_CODES:
        d = SURFACE_CODES[name]
        n = d*d + (d-1)**2
        weights = Counter({3: 2*(d-1), 4: (d-1)*(d-2)})
        if any(h.cols != n or len(h.rows) != d*(d-1) or
               gf2_rank(h) != d*(d-1) or Counter(r.bit_count() for r in h.rows) != weights
               for h in (hx, hz)):
            raise ValueError(f"{name}: invalid planar dimensions/rank/boundary weights")
        if any((x & z).bit_count() % 2 for x in hx.rows for z in hz.rows):
            raise ValueError(f"{name}: H_X H_Z^T != 0")
        return d*(d-1), d*(d-1)
def write_matrix(path, rows, cols):
    """Write bit j as token j; zero padding is streamed, not densely allocated."""
    blank = bytearray(b"0 " * cols)
    blank[-1] = ord("\n")
    with path.open("wb") as stream:
        stream.write(f"{len(rows)} {cols}\n".encode("ascii"))
        for row in rows:
            line = blank.copy()
            for j in set_bits(row):
                line[2 * j] = ord("1")
            stream.write(line)


def save_stabilizers(directory, hx, hz):
    """Repository convention: hx=[H_X;0], hz=[0;H_Z], including redundant rows."""
    directory.mkdir(parents=True, exist_ok=True)
    write_matrix(directory / "hx.txt", hx.rows + [0] * len(hz.rows), hx.cols)
    write_matrix(directory / "hz.txt", [0] * len(hx.rows) + hz.rows, hz.cols)


