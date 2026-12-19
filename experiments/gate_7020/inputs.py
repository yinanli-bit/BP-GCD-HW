"""Offline profiles and matrix checks. The gate has no dependency on the old tree."""
from dataclasses import dataclass
from hashlib import sha256
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build/gate_7020'
OUT = ROOT / 'results/gate_7020'
sys.path.insert(0, str(ROOT / 'codes'))
import prepare
import planar as q

CODES = ('r9','u9','gross','r13','u13','u15')
DIGEST = ('9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a',
          'dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9')


def gross():
    def block(terms):
        return q.Matrix([sum(1 << (6*((i-x)%12)+(j-y)%6) for x,y in terms)
                         for i in range(12) for j in range(6)],72)
    a = block([(3,0),(0,1),(0,2)])
    b = block([(0,3),(1,0),(2,0)])
    return q.hstack(a,b),q.hstack(q.transpose(b),q.transpose(a))


def relations(h):
    # Each discarded row gives a parity relation on the original syndrome bits.
    elim, deps = {}, []
    for i,row in enumerate(h.rows):
        mask = 1 << i
        while row:
            k = row.bit_length()-1
            if k not in elim:
                elim[k] = row,mask
                break
            v,d = elim[k]
            row ^= v
            mask ^= d
        if not row:
            deps.append(mask)
    return tuple(deps)


@dataclass(frozen=True)
class Axis:
    n: int
    m: int
    r: int
    f: int
    u: int
    H: tuple
    deps: tuple

    def valid(self,syndrome):
        return syndrome.bit_length() <= self.m and all(
            not (d & syndrome).bit_count()%2 for d in self.deps)


def profiles():
    all_axes = {}
    for name in CODES:
        path = BUILD/'matrices'/name
        hx,hz = gross() if name=='gross' else prepare.build(name)
        if name=='gross':
            assert hx.cols==hz.cols==144
            assert all(len(h.rows)==72 and q.gf2_rank(h)==66 for h in (hx,hz))
            assert all(row.bit_count()==6 for h in (hx,hz) for row in h.rows)
            assert all(row.bit_count()==3 for h in (hx,hz) for row in q.transpose(h).rows)
            assert all(not (x&z).bit_count()%2 for x in hx.rows for z in hz.rows)
            x,z = prepare.paired(hx,hz)
            assert len(x)==len(z)==12
            assert all((a&b).bit_count()%2==(i==j) for i,a in enumerate(x) for j,b in enumerate(z))
            expected = DIGEST
        else:
            prepare.verify(name,hx,hz)
            expected = tuple(prepare.CODES[name][f] for f in ('hx.txt','hz.txt'))
        q.save_stabilizers(path,hx,hz)
        hashes = tuple(sha256((path/f).read_bytes()).hexdigest() for f in ('hx.txt','hz.txt'))
        assert hashes==expected, (name,hashes)
        axes = []
        for h in (hz,hx):
            r = q.gf2_rank(h)
            a = Axis(h.cols,len(h.rows),r,h.cols-r,128 if name=='gross' else 64,
                     tuple(h.rows),relations(h))
            assert len(a.deps)==a.m-a.r and a.valid(0)
            for d in a.deps:
                assert not a.valid(d & -d)
            axes.append(a)
        all_axes[name] = tuple(axes)
        print(name, 'X/Z (n,m,r,f,U,dependencies)',[(a.n,a.m,a.r,a.f,a.u,len(a.deps)) for a in axes],
              'hashes',*hashes, 'PASS')
    return all_axes


def command(name,axes,p,first,count,n3,n4):
    path = BUILD/'matrices'/name
    w = next(w for w in (192,320,448) if w>=axes[0].n)
    return list(map(str,[BUILD/f'gate_{w}',path/'hx.txt',path/'hz.txt',axes[0].u,
                         p/1000,first,count,n3,n4]))


def save(name,rows):
    with (OUT/name).open('w') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

