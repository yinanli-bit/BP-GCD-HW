"""MFE only. Instantiate the frozen eight-group datapath for W=8 and W=16.
Only rank loop bounds and storage strides change. P, S, anchor (loss,t,g),
logical interleaving and the probe budget U remain frozen."""
from dcommon import ROOT,BUILD
src=(ROOT/'experiments/p4_3/integer_gcd.hpp').read_text()
body=src[src.index('struct Axis {'):src.index('} // namespace integer_gcd')]
for old,new,count in [
    ('words[64]','words[8*W]',1),('ids[8]','ids[W]',1),('pw[128]','pw[16*W]',1),
    ('bases[8]','bases[W]',1),('t < 8;','t < W;',2),
    ('8 * group + t','W * group + t',1),('8 * g + t','W * g + t',1)]:
    assert body.count(old)==count,old
    body=body.replace(old,new)
body=body.replace('inline void','static void')
(BUILD/'rank_sweep.hpp').write_text('''namespace wide {
using integer_gcd::Input; using integer_gcd::Rom; using integer_gcd::Basis;
using integer_gcd::Candidate; using integer_gcd::insert; using integer_gcd::INF;
template<int W> struct Sweep {
    static_assert(W==8 || W==16);
'''+body+'''}; }
''')

