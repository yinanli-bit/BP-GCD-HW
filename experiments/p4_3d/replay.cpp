// Adapted from p4_3c/timed.cpp for first touch and persistent RAM.
#include "trace_helpers.hpp"
#include <array>

namespace {
constexpr int MAX_T=2048;
struct Packet {
    int row=0, count=0, id[6]{}, mask=0;
};
struct Program {
    int lanes,per,offset,syn,beats,trans;
    int app[N],msg[6*N],site[6*N],issue[6*N];
    Packet ops[MAX_T]{}, gather[N]{};
    explicit Program(const char *path,const Graph &g) {
        std::ifstream f(path);
        f>>lanes>>per>>offset>>syn>>beats>>trans;
        require(f && (lanes==4) && per<=MAX_T && trans<=N,"geometry");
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
        bool seen[6*N]{}, touched[N]{};
        int last=-1,used=0;
        for(int b=0;b<beats;++b) {
            int t;
            require((f>>t) && last<t && t<per-syn-offset,"lookup");
            auto &p=ops[t];
            require((f>>p.row>>p.count>>p.mask) && p.count>0 && p.count<=lanes,"packet");
            for(int h=0;h<p.count;++h) {
                int &e=p.id[h];
                require((f>>e) && e>=0 && e<g.edges && !seen[e] && rows[e]==p.row,"edge");
                seen[e]=true;
                require(bool(p.mask & (1<<(msg[e]%4)))==!touched[site[e]],"first touch");
                touched[site[e]]=true;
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
    Replay() {
        // Poison only once. No simulated clearing between frames.
        for(auto &v:ram) v={-8001,6001,-7001};
        std::fill_n(c,36*N,-1001);
    }
    bool step(const Program &p,const Graph &g,const Schedule &s,Fixed &a,
              const BitVector &syndrome,int it,int prior) {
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
                    const bool first=it==1 && ((r.mask>>(p.msg[e]%4))&1);
                    if(first) {
                        for(int &v:sample[e]) v=a.take(CH,prior);
                    } else sample[e]=ram[p.app[p.site[e]]];
                    old[e]=it==1?0:c[p.msg[e]];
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

struct Coverage { int frames=0,steps=0,triggers=0; };

void exercise(World &w,Replay &ram,const Program &p,const Schedule &s,const ig::Rom &memory,
              int frame,int prior,Fixed &a,int probes,int iters,bool trig,Coverage &count,bool emit_trace) {
    // The stimulus, scoring and sequence control below are outside the datapath.
    if(frame<0) std::fill_n(w.e.s.data,w.e.s.length,0);
    else (void)w.sample(frame);
    auto &g=*w.g;
    Engine<Fixed> gold,out;
    ++count.frames;
    for(int it=1;it<=iters;++it) {
        Schedule cut=s;
        cut.cap=it;
        online=true;
        gold.solve(a,g,cut,w.e.s,prior);
        bool matched=ram.step(p,g,s,a,w.e.s,it,prior);
        online=false;
        require(gold.it==it && gold.matched==matched && matched==(!trig && it==iters),"exit mismatch");
        ++count.steps;
        for(int j=0;j<g.n;++j) {
            for(int k=0;k<3;++k)
                require(ram.ram[p.app[j]][k]==gold.app[k][j],"APP mismatch");
            require(ram.hard[p.app[j]]==gold.hard[j],"hard mismatch");
        }
        for(int e=0;e<g.edges;++e)
            require(ram.c[p.msg[e]]==gold.c[e],"C2V mismatch");
    }
    if(!trig) {
        // Matched frames use only latched hard bits. EARLY is a debug RAM tap
        // for trace compatibility, never a scheduled memory port or marginal.
        if(emit_trace) for(int k=0;k<3;++k) {
            printf("EARLY %d",prior);
            for(int j=0;j<g.n;++j) printf(" %d",ram.ram[p.app[j]][k]);
            puts("");
        }
        return;
    }
    require(iters==s.cap,"short trigger");
    ++count.triggers;
    ig::Input input,reference;
    ig::Result result,expected;
    online=true;
    ram.transfer(p,out);
    marginal(a.meter,a,*w.b,w.e.s,probes,out,rho_specs[0],input);
    ig::decode(memory,input,result);
    marginal(a.meter,a,*w.b,w.e.s,probes,gold,rho_specs[0],reference);
    ig::decode(memory,reference,expected);
    online=false;
    for(int k=0;k<2;++k) {
        require(input.hard[k]==reference.hard[k] && input.s[k]==reference.s[k],"marginal signs");
        for(int j=0;j<g.n;++j) require(input.rel[k][j]==reference.rel[k][j],"rho");
    }
    for(int i=0;i<128;++i) require(result.pw[i]==expected.pw[i] &&
        result.get(i).x==expected.get(i).x && result.get(i).z==expected.get(i).z,"PW");
    require(result.best==expected.best && result.word.x==expected.word.x &&
            result.word.z==expected.word.z,"winner");
    if(emit_trace) {
        check_list(w,input,result);
        trace(frame,g.n,input,result,prior);
        for(auto &axis:out.app) {
            printf("APP");
            for(int j=0;j<g.n;++j) printf(" %d",axis[j]);
            puts("");
        }
    }
}
} // namespace

int main(int argc,char **argv) {
    try {
        require(argc==10,"arguments");
        World w(argv);
        require(w.seed==82031 && w.p==.10 && w.start==0,"trace selection");
        std::ifstream file(argv[8]);
        Schedule s;
        file>>s.kind>>s.alpha>>s.gamma>>s.cap;
        for(int i=0;i<w.g->m;++i) require(bool(file>>s.row[i]),"order");
        int b,f,guard,vg;
        require((file>>b>>f>>guard>>vg) && b==10 && f==5 && guard==3 && vg==3 &&
                s.kind==1 && s.alpha==6 && s.gamma==8 && s.cap==6,"parameters");
        Meter meter;
        Fixed a{meter,b,f,guard,vg};
        const int prior=int(std::nearbyint(w.prior[0]*(1<<f)));
        const int probes=std::stoi(argv[3]);
        Program program(argv[9],*w.g);
        ig::Rom memory(*w.book);
        int matched[7]{},trigger[24],num=0,left=6;
        std::fill_n(matched,7,-1);
        for(int i=0;i<w.count && (left || num<24);++i) {
            (void)w.sample(i);
            Engine<Fixed> bp;
            online=true;
            bp.solve(a,*w.g,s,w.e.s,prior);
            online=false;
            if(bp.matched) {
                if(matched[bp.it]<0) {matched[bp.it]=i; --left;}
            } else if(num<24) trigger[num++]=i;
        }
        require(num==24 && left==0 && trigger[23]<5000,"real exits");
        Replay ram;
        auto run=[&](int id,int iter,bool tr,Coverage &stats,bool trace=false) {
            exercise(w,ram,program,s,memory,id,prior,a,probes,iter,tr,stats,trace);
        };
        rom(*w.book);
        Coverage original;
        run(-1,1,false,original,true);
        for(int id:trigger) run(id,6,true,original,true);
        require(original.steps==145 && original.triggers==24,"golden set");
        for(int cap=1;cap<=6;++cap) {
            for(int seq=0;seq<3;++seq) {
                Coverage count;
                for(int id:trigger) {
                    if(seq!=1) run(id,6,true,count);
                    if(seq!=0) run(matched[cap],cap,false,count);
                }
                require(count.steps==24*((seq!=1?6:0)+(seq!=0?cap:0)),"stream coverage");
                fprintf(stderr,"seq %d %d %d %d %d %d\n",cap,seq,matched[cap],count.frames,count.steps,count.triggers);
            }
        }
        totals(&meter,0);
    } catch(const std::exception &e) {
        fprintf(stderr,"%s\n",e.what());
        return 1;
    }
    return 0;
}
