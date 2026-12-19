// Harness: generate noise and priors offline, score only after online has ended.
#include "watch.hpp"
#include "floating.hpp"
#include "fixed_core.hpp"
#include <fstream>
namespace ig=integer_gcd;
constexpr Format rho_specs[]={{8,4,0,0},{9,4,0,0},{12,7,0,0}};

void dump(const Bits &x) { std::printf(" %s",x.to_string().c_str()); }
void rom(const Codebook &b) {
    for(int a=0;a<2;++a) {
        for(auto &h:b.base.axes[a].H) {std::printf("H %d",a);dump(h);puts("");}
        for(auto &v:b.bank[a][0].transform) {std::printf("T %d",a);dump(v);puts("");}
        for(int k=0;k<16;k++) {
            auto &f=b.bank[a][k];
            for(int j:f.free) {
                std::printf("G %d %d %d",a,k,j);dump(f.generator[b.index[a][k][j]]);puts("");
            }
        }
    }
}
void trace(int f,int n,const ig::Input &v,const ig::Result &o,int prior) {
    unsigned sel[2]={};
    for(int a=0;a<2;++a) for(int b:o.sides[a].ids) sel[a]|=1u<<b;
    printf("FRAME %d %d %u %u %d %d %d\n",f,o.best,sel[0],sel[1],
           o.sides[0].anchor,o.sides[1].anchor,prior);
    for(int a=0;a<2;++a) {
        printf("IN %d",a);dump(v.hard[a]);dump(v.s[a]);
        for(int j=0;j<n;++j) printf(" %d",v.rel[a][j]);
        puts("");
    }
    for(int i=0;i<128;++i) {
        auto u=o.get(i);
        printf("PW %d",o.pw[i]);dump(u.x);dump(u.z);puts("");
    }
}
void check_list(World &w,const ig::Input &v,const ig::Result &o) {
    // Offline dyadic check against frozen GCD, with exactly the same input integers.
    double zeros[N]{};
    QbpResult post{};
    post.length=w.b->n;post.post_x=zeros;post.post_y=zeros;post.post_z=zeros;
    css::Input ref(*w.b,post,w.e.s);
    ref.hard=v.hard;
    require(ref.s==v.s,"syndrome");
    for(int a=0;a<2;++a) for(int j=0;j<w.b->n;++j)
        ref.rel[a][j]=double(v.rel[a][j])/v.unit;
    Output golden;
    multi::search(*w.book,ref,w.plan,golden);
    require(golden.list.best==o.best && golden.list.count==128,"best");
    for(int j=0;j<128;++j) {
        auto &e=golden.list.items[j];
        require(o.pw[j]==e.weight && o.get(j).x==e.word.x && o.get(j).z==e.word.z,"word");
    }
}
int main(int argc,char **argv) {
    try {
        require(argc==10,"hx hz U p first count seed specs trace(-1 for measurements)");
        World w(argv);
        ig::Rom memory(*w.book);
        std::ifstream file(argv[8]);
        Schedule s;
        file>>s.kind>>s.alpha>>s.gamma>>s.cap;
        for(int i=0;i<w.g->m;++i) require(bool(file>>s.row[i]),"order");
        std::vector<Format> configs;
        Format cfg;
        while(file>>cfg.bits>>cfg.f>>cfg.guard>>cfg.vg) {
            require(cfg.bits>=8 && cfg.bits<=18 && cfg.guard<=3 && cfg.vg<=3 && cfg.f>=4 && cfg.f<=7,"word");
            configs.push_back(cfg);
        }
        int run=std::stoi(argv[9]),seen=0,probes=std::stoi(argv[3]);
        require(!configs.empty() && run>=-1 && run<3,"mode");
        bool tracing=run>=0;
        if(tracing) {
            require(configs.size()==1 && w.seed==82031,"trace set");
            rom(*w.book);
            // A known syndrome, independent of the RNG, exercises the 1-iteration exit.
            auto c=configs.front();
            Meter early_counter;
            Fixed a{early_counter,c.bits,c.f,c.guard,c.vg};
            int prior=int(std::nearbyint(w.prior[0]*(1<<c.f)));
            std::fill_n(w.e.s.data,w.e.s.length,0);
            Engine<Fixed> early;
            online=true;
            early.solve(a,*w.g,s,w.e.s,prior);
            online=false;
            require(early.matched && early.it==1,"early exit");
            for(auto &row:early.app) {
                printf("EARLY %d",prior);
                for(int j=0;j<w.b->n;++j) printf(" %d",row[j]);
                puts("");
            }
        }
        std::vector<Meter> counters(1+configs.size()*3);
        for(int f=w.start;f<w.start+w.count && (!tracing || seen<24);++f) {
            auto err=w.sample(f);
            if(!tracing) {
                printf("%d",f);
                Engine<Floating> ref;
                Floating a{counters[0]};
                online=true;
                ref.solve(a,*w.g,s,w.e.s,w.prior[0]);
                online=false;
                emit(fp_result(w,ref,err,counters[0]));
            }
            int idx=1;
            for(auto c:configs) {
                int prior=int(std::nearbyint(w.prior[0]*(1<<c.f)));
                Engine<Fixed> bp;
                Fixed a{counters[idx],c.bits,c.f,c.guard,c.vg};
                online=true;
                bp.solve(a,*w.g,s,w.e.s,prior);
                online=false;
                for(int r=0;r<3;++r) {
                    if(tracing && r!=run) continue;
                    if(bp.matched) {
                        if(!tracing) emit({bp.it,0,!w.diag->correct(w.b->pack(bp.hard),err),0});
                        continue;
                    }
                    ig::Input v;
                    ig::Result out;
                    online=true;
                    marginal(counters[idx+r],a,*w.b,w.e.s,probes,bp,rho_specs[r],v);
                    ig::decode(memory,v,out);
                    online=false;
                    if(tracing) {
                        check_list(w,v,out);
                        trace(f,w.b->n,v,out,prior);
                        for(auto &row:bp.app) {
                            printf("APP");
                            for(int j=0;j<w.b->n;++j) printf(" %d",row[j]);
                            puts("");
                        }
                        ++seen;
                    } else {
                        bool hit=false;
                        for(int i=0;i<128 && !hit;++i) hit=w.diag->correct(out.get(i),err);
                        emit({bp.it,1,!w.diag->correct(out.word,err),!hit});
                    }
                }
                idx+=3;
            }
            if(!tracing) puts("");
        }
        if(tracing) {
            require(seen==24,"trigger coverage");
            fprintf(stderr,"triggers=%d ",seen);
        }
        for(int i=1;i<int(counters.size());i+=3)
            for(int k:{1,2}) for(int j=0;j<5;++j) for(int t=0;t<4;++t)
                counters[i+k].q[j][t]=counters[i].q[j][t];
        totals(counters.data(),tracing?0:int(counters.size()));
    } catch(const std::exception &e) {fprintf(stderr,"%s\n",e.what());return 1;}
}

