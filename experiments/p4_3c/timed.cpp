// Tag trace writers and the frozen integer arithmetic. Only the original
// harness' main is replaced. The two executables are compared byte for byte.
#include "trace_helpers.hpp"
#include <array>

namespace {
constexpr int MAX_T=2048;
struct Packet {
    int row=0, count=0, id[6]{};
};
struct Program {
    int lanes,per,offset,syn,beats,trans;
    int app[N],msg[6*N],site[6*N],issue[6*N];
    Packet ops[MAX_T]{}, gather[N]{};
    explicit Program(const char *path,const Graph &g) {
        std::ifstream f(path);
        f>>lanes>>per>>offset>>syn>>beats>>trans;
        require(f && (lanes==4 || lanes==6) && per<=MAX_T && trans<=N,"geometry");
        for(int j=0;j<g.n;++j)
            require((f>>app[j]) && app[j]>=0 && app[j]<6*N,"APP location");
        for(int e=0;e<g.edges;++e)
            require((f>>msg[e]) && msg[e]>=0 && msg[e]<36*N,"C2V location");
        int rows[6*N]{};
        for(int i=0;i<g.m;++i) {
            const auto &r=g.row[i];
            for(int h=0;h<r.deg;++h) {
                rows[r.edge[h]]=i;
                site[r.edge[h]]=r.j[h];
            }
        }
        bool seen[6*N]{};
        int last=-1,used=0;
        for(int b=0;b<beats;++b) {
            int t;
            require((f>>t) && last<t && t<per-syn-offset,"lookup");
            auto &p=ops[t];
            require((f>>p.row>>p.count) && p.count>0 && p.count<=lanes,"packet");
            for(int h=0;h<p.count;++h) {
                int &e=p.id[h];
                require((f>>e) && e>=0 && e<g.edges && !seen[e] && rows[e]==p.row,"edge");
                seen[e]=true;
                issue[e]=t;
                ++used;
            }
            last=t;
        }
        require(used==g.edges && last+offset+1+syn==per,"coverage");
        bool got[N]{};
        used=0;
        for(int t=0;t<trans;++t) {
            auto &p=gather[t];
            require((f>>p.row>>p.count) && p.count>0 && p.count<=4,"gather");
            for(int h=0;h<p.count;++h) {
                int &j=p.id[h];
                require((f>>j) && j>=0 && j<g.n && !got[j] && j/4==p.row,"site");
                got[j]=true;
                ++used;
            }
        }
        require(used==g.n,"transfer");
    }
};

using Triple=std::array<int,3>;
// A simulation history indexed by edge represents the fixed-depth pipeline.
// There is only one live check accumulator. No associative lookup at runtime.
struct Replay {
    Triple ram[6*N],sample[6*N],post[6*N];
    int c[36*N],old[6*N],delta[6*N];
    Pauli hard[6*N];
    void init(const Program &p,const Graph &g,Fixed &a,int prior) {
        for(int j=0;j<g.n;++j) for(int &v:ram[p.app[j]]) v=a.take(CH,prior);
        for(int e=0;e<g.edges;++e) c[p.msg[e]]=0;
    }
    bool step(const Program &p,const Graph &g,const Schedule &s,Fixed &a,const BitVector &syndrome) {
        int pending=0,active=-1,ids[6],llr[6],retired=0;
        bool valid[6*N]{};
        for(int t=0;t<p.per-p.syn;++t) {
            if(t>=p.offset) {
                const Packet &w=p.ops[t-p.offset];
                for(int h=0;h<w.count;++h) {
                    int e=w.id[h],addr=p.app[p.site[e]];
                    require(valid[e],"late pipeline");
                    ram[addr]=post[e];
                    c[p.msg[e]]=delta[e];
                    int low=0;
                    hard[addr]=PAULI_I;
                    for(int k=0;k<3;++k) if(post[e][k]<low) {
                        hard[addr]=Pauli(k+1);
                        low=post[e][k];
                    }
                    ++retired;
                }
            }
            if(t>=2) {
                const Packet &r=p.ops[t-2];
                for(int h=0;h<r.count;++h) {
                    int e=r.id[h];
                    sample[e]=ram[p.app[p.site[e]]];
                    old[e]=c[p.msg[e]];
                }
            }
            if(t<4 || !p.ops[t-4].count) continue;
            const Packet &v=p.ops[t-4];
            if(!pending) active=v.row;
            require(active==v.row,"row context");
            auto &r=g.row[v.row];
            for(int h=0;h<v.count;++h) {
                require(pending<r.deg,"accumulator size");
                int e=ids[pending]=v.id[h],xyz[3];
                for(int k=0;k<3;++k)
                    xyz[k]=a.take(V2C,sample[e][k]-(k==r.own?0:old[e]));
                llr[pending++]=a.llr(xyz,r.own);
            }
            if(pending<r.deg) continue;
            // Independent leave-one-out reference for the min1/min2 tree.
            for(int h=0;h<pending;++h) {
                int e=ids[h],mag=std::numeric_limits<int>::max();
                require(p.issue[e]+p.offset>=t+11,"arithmetic slack");
                bool sign=syndrome.data[active];
                for(int d=0;d<pending;++d) if(h!=d) {
                    mag=std::min(mag,std::abs(llr[d]));
                    sign^=llr[d]<0;
                }
                delta[e]=a.update(sign?-mag:mag,old[e],s);
                for(int k=0;k<3;++k)
                    post[e][k]=a.take(APP,sample[e][k]+(k==r.own?0:delta[e]-old[e]));
                valid[e]=true;
            }
            pending=0;
        }
        require(!pending && retired==g.edges,"missing write");
        bool match=true;
        for(int i=0;i<g.m;++i) {
            auto &r=g.row[i];
            bool bit=syndrome.data[i];
            for(int h=0;h<r.deg;++h) {
                int d=hard[p.app[r.j[h]]];
                bit^=d!=0 && d!=r.own+1;
            }
            match&=!bit;
        }
        return match;
    }
    void transfer(const Program &p,Engine<Fixed> &out) const {
        // RAM response after two beats, reordered into physical words.
        for(int t=2;t<p.trans+2;++t) {
            const auto &b=p.gather[t-2];
            for(int h=0;h<b.count;++h) {
                int j=b.id[h],addr=p.app[j];
                for(int k=0;k<3;++k) out.app[k][j]=ram[addr][k];
                out.hard[j]=hard[addr];
            }
        }
    }
};

int iterations=0;
void compare(const Program &p,const Graph &g,const Schedule &s,const BitVector &syndrome,
             int prior,Fixed &a,Engine<Fixed> &out,bool early) {
    Replay model;
    online=true;
    model.init(p,g,a,prior);
    online=false;
    for(int it=1;it<=s.cap;++it) {
        Schedule cut=s;
        cut.cap=it;
        Engine<Fixed> gold;
        online=true;
        gold.solve(a,g,cut,syndrome,prior);
        out.matched=model.step(p,g,s,a,syndrome);
        online=false;
        require(gold.it==it && out.matched==gold.matched,"syndrome/exit mismatch");
        for(int j=0;j<g.n;++j) {
            for(int k=0;k<3;++k)
                require(model.ram[p.app[j]][k]==gold.app[k][j],"APP mismatch");
            require(model.hard[p.app[j]]==gold.hard[j],"hard mismatch");
        }
        for(int e=0;e<g.edges;++e)
            require(model.c[p.msg[e]]==gold.c[e],"C2V mismatch");
        ++iterations;
        if(out.matched || it==s.cap) {
            out.it=it;
            require(out.matched==early && it==(early?1:6),"exit");
            online=true;
            model.transfer(p,out);
            online=false;
            return;
        }
    }
}
} // namespace


int main(int argc,char **argv) {
    try {
        require(argc==10,"hx hz U p first count seed specs program/stats");
        World w(argv);
        std::ifstream file(argv[8]);
        Schedule s;
        file>>s.kind>>s.alpha>>s.gamma>>s.cap;
        for(int i=0;i<w.g->m;++i) require(bool(file>>s.row[i]),"order");
        int b,f,guard,vg;
        require((file>>b>>f>>guard>>vg) && b==10 && f==5 && guard==3 && vg==3 &&
                s.kind==1 && s.alpha==6 && s.gamma==8 && s.cap==6,"frozen parameters");
        Meter meter;
        Fixed a{meter,b,f,guard,vg};
        const int prior=int(std::nearbyint(w.prior[0]*(1<<f)));
        if(std::string(argv[9])=="stats") {
            require(w.seed==943817 && w.p==.03 && w.count==50000 && !w.start,"profile only");
            int histogram[7]{},trigger=0;
            for(int i=0;i<w.count;++i) {
                (void)w.sample(i);
                Engine<Fixed> bp;
                online=true;
                bp.solve(a,*w.g,s,w.e.s,prior);
                online=false;
                ++histogram[bp.it];
                trigger+=!bp.matched;
            }
            printf("%d",trigger);
            for(int k=1;k<=6;++k) printf(" %d",histogram[k]);
            puts("");
            totals(&meter,1);
            return 0;
        }
        require(w.seed==82031 && w.p==.10,"replay only");
        Program program(argv[9],*w.g);
        ig::Rom memory(*w.book);
        rom(*w.book);
        std::fill_n(w.e.s.data,w.e.s.length,0);
        Engine<Fixed> bp;
        compare(program,*w.g,s,w.e.s,prior,a,bp,true);
        for(auto &row:bp.app) {
            printf("EARLY %d",prior);
            for(int j=0;j<w.b->n;++j) printf(" %d",row[j]);
            puts("");
        }
        int seen=0;
        const int probes=std::stoi(argv[3]);
        for(int i=w.start;i<w.start+w.count && seen<24;++i) {
            (void)w.sample(i);
            Engine<Fixed> select;
            online=true;
            select.solve(a,*w.g,s,w.e.s,prior);
            online=false;
            if(select.matched) continue;
            compare(program,*w.g,s,w.e.s,prior,a,bp,false);
            ig::Input v;
            ig::Result out;
            online=true;
            marginal(meter,a,*w.b,w.e.s,probes,bp,rho_specs[0],v);
            ig::decode(memory,v,out);
            online=false;
            check_list(w,v,out);
            trace(i,w.b->n,v,out,prior);
            for(auto &row:bp.app) {
                printf("APP");
                for(int j=0;j<w.b->n;++j) printf(" %d",row[j]);
                puts("");
            }
            ++seen;
        }
        require(seen==24 && iterations==145,"coverage");
        fprintf(stderr,"triggers=%d early=1 iterations=%d ",seen,iterations);
        totals(&meter,0);
    } catch(const std::exception &e) {
        fprintf(stderr,"%s\n",e.what());
        return 1;
    }
    return 0;
}
