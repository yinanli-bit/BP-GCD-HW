"""Generate observability-only translation units. No edits to either source."""
from pathlib import Path
import sys
src, app, dest = map(Path, sys.argv[1:])
dest.mkdir(parents=True, exist_ok=True)
pre = r'''
#include <cstdio>
#include <sstream>
namespace {
template<class ...T> void event(const char *field,const T&... args) {
    std::ostringstream out;
    out << std::hexfloat;
    ((out << ' ' << args), ...);
    std::fprintf(stderr,"@%s%s\n",field,out.str().c_str());
}
}
'''
def observe(text, marker, body):
    assert text.count(marker)==1,marker
    return text.replace(marker, body+'\n'+marker)
s = src.read_text()
s = observe(s,'    Bits residual =', '''
    for(int i=0;i<n;i++) event("order",a,order[i],rho[order[i]]);
    event("marginal",a,hard,in.s[a]);''')
s = observe(s,'    Key chosen[16]', '    event("shared",a,shared);')
s = observe(s,'        s.selected[a]', '        event("chosen",a,t,id,chosen[t].cost);')
s = observe(s,'        unsigned rhs =','''
        event("base",a,t,base);
        for (int u:fv) event("free",u,f.free[u]);''')
s = observe(s,'            if (hard[j] != base[j])','            event("pivot",j);')
s = observe(s,'        Key list[128]', '''
        event("project",d,rhs);
        for(auto c:col) event("col",c);
        if (p.mode==Mode::Join) for(auto k:table) event("head",k.id,k.cost);''')
s = observe(s,'            s.kept_nonzero', '''
            event("local",i,k,masks[k],diffs[k],list[i].cost);''')
s = observe(s,'            if (!pos || loss', '            event("component",pos,w,loss);')
s = observe(s,'    std::swap(side.words', '    event("anchor",a,side.anchor,anchor);')
s = observe(s,'    auto emit =', '''
    for(int k=0;k<p.limit/2;k++) event("axes",x.words[k],z.words[k]);''')
s = observe(s,'        if (!l.count ||', '        event("pw",i,j,u,v,w);')
(dest/'multi.cpp').write_text(pre+s)
s = app.read_text()
s = observe(s,'    PauliProbabilities prob', '''
    for(int a=0;a<2;a++) {
        for(auto &h:b.axes[a].H) event("matrix",a,h);
        for(auto &m:books[4]->bank[a]){
            for(int j:m.pivot) event("P",j);
            for(int j:m.free) event("F",j);
            for(auto &g:m.generator) event("G",g);
            for(auto &v:m.transform) event("T",v);
        }
    }''')
s = observe(s,'        if (post.syndrome_matched)', '''
        event("frame",f);
        event("physical",err.x,err.z);
        for(size_t j=0;j<e.s.length;j++) event("syndrome",int(e.s.data[j]));
        for(int j=0;j<b.n;j++) event("posterior",post.post_x[j],post.post_y[j],post.post_z[j]);
        auto h=b.pack(post.hard_estimate);
        event("bp",post.iterations_used,post.syndrome_matched,h.x,h.z,wrong);''')
s = observe(s,'            auto &list = o.list;', '''
            auto result=o.list.items[o.list.best].word;
            event("recovery",o.list.best,result.x,result.z,d.correct(result,err));''')
(dest/'sim.cpp').write_text(pre+s)
