"""Produce only new traces from tag-verified inputs and the unmodified B executable."""
from dcommon import BUILD,CODES,AUXILIARY,call,sha,dump,TAG_B,ROOT
HISTORIC={
    'u9':'5995c00de5fdbc027f6753bf8d911533a9cd9f7b39036bb5b544f67ccd3d1c6d',
    'u13':'9f3c7dae403700be24229a9259e2bae922289445b8a2a78aa69d25e055cf7a2a',
    'u15':'c67202a512e834d383e4ef807027e9efe362f7e187a301783eae1c72ba17766b'
}
EXPECTED={
    'gross':'08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8',
    'r9':'96acae753c667ff1760ae7dd7654d40eb85946647240428da680faeaeee9a6c6',
    'r13':'a777372a7e4daea4aa3a5c3e43ab46182c7febcf007277fee8224ac0eb148ad2'
}

def rebuild():
    manifest={}
    for code in CODES+AUXILIARY:
        exe={'u13':'frozen320','u15':'frozen448'}.get(code,'frozen')
        data,guard=call(exe,code,10,82031,5000,'0')
        path=BUILD/(code+'.integer_trace')
        path.write_bytes(data)
        assert sha(path)==(EXPECTED|HISTORIC)[code] and 'triggers=24' in guard
        prior=ROOT/'build/p4_3b'/path.name
        if prior.exists(): assert sha(prior)==sha(path)
        manifest[code]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),
           expected_sha256=(EXPECTED|HISTORIC)[code],bytes=len(data),frames=24,early=1,
           matrix_sha256=[sha(BUILD/code/name) for name in ('hx.txt','hz.txt','frozen.spec')],
           command=f"build/p4_3d/{exe} build/p4_3d/{code}/hx.txt build/p4_3d/{code}/hz.txt "
                   f"{128 if code=='gross' else 64} 0.10 0 5000 82031 build/p4_3d/{code}/frozen.spec 0 > build/p4_3d/{path.name}")
        print('gold',code,sha(path),guard,flush=True)
    dump('d4_golden_traces.json',dict(tag=TAG_B,commit='de9039bd64692d9b52ee883de29db76c04b057b5',
        rebuild_command='bash experiments/p4_3d/rebuild_golden.sh',
        source='Use D scripts from this checkout, check all decoder sources against the B tag, no checkout or old build needed.',
        seed=82031,p=.10,start=0,limit=5000,format='u8.4',traces={c:manifest[c] for c in CODES},
        historical_only={c:manifest[c] for c in AUXILIARY}))

def physical(code,s):
    path=BUILD/code/'program.txt'
    with path.open('w') as f:
        print(4,s['per_iter'],s['O'],s['syndrome'],len(s['stream']),s['transfer']-2,file=f)
        for m in ('APP','C2V'):
            print(*(4*r+b for r,b in zip(s[m+'_addr'],s[m+'_bank'])),file=f)
        for (t,i,beat),mask in zip(s['stream'],s['first_touch_masks']):
            print(t,i,len(beat),mask,*beat,file=f)
        for j,(beat,) in enumerate(s['handoff']): print(j,len(beat),*beat,file=f)
    raw,log=call('replay',code,10,82031,100000,path)
    assert raw==(BUILD/(code+'.integer_trace')).read_bytes()
    counts={}
    for line in log.splitlines():
        if line.startswith('seq '):
            it,seq,matched,n,steps,trig=map(int,line.split()[1:])
            assert n==(48 if seq==2 else 24) and trig==(0 if seq==1 else 24)
            counts[it,seq]=(matched,n,steps,trig)
    assert len(counts)==18
    print('A1 physical',code,len(counts),'sequences + frozen 25, byte match, allocations=0 ge=0')
    return counts

if __name__=='__main__':
    rebuild()

