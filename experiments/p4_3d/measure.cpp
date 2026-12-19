// Simulation harness. Truth and frame indices are used only by the offline scorer.
#include "watch.hpp"
#include "floating.hpp"
#include "fixed_core.hpp"
#include "rank_sweep.hpp"
#include <fstream>
namespace ig=integer_gcd;
using W8=wide::Sweep<8>;
using W16=wide::Sweep<16>;

template<class OutputT>
Decision assess(const World &w,const Pair &noise,const OutputT &o,int it) {
    bool hit=false;
    for(unsigned j=0;j<sizeof(o.pw)/sizeof(int) && !hit;++j)
        hit=w.diag->correct(o.get(j),noise);
    return {it,1,!w.diag->correct(o.word,noise),!hit};
}

int main(int argc,char **argv) {
    try {
        require(argc==10,"arguments");
        World w(argv);
        int probes=std::stoi(argv[3]);
        std::ifstream f(argv[8]);
        Schedule s;
        f>>s.kind>>s.alpha>>s.gamma>>s.cap;
        for(int i=0;i<w.g->m;++i) require(bool(f>>s.row[i]),"order");
        int b,q,g,v;
        f>>b>>q>>g>>v;
        require(f && b==10 && q==5 && g==3 && v==3 && s.cap==6 &&
                s.kind==1 && s.alpha==6 && s.gamma==8,"spec");
        std::string mode(argv[9]);
        bool profile=mode=="profile",mfe=mode=="explore" || mode=="qualified";
        require(w.seed==82031 || w.seed==943817,"seed");
        require(profile || mfe || mode=="pure","mode");
        if(mfe) require(probes==128 && (w.p==.1 || w.p==.07) &&
                        w.seed==(mode=="explore"?82031:943817),"MFE split");
        if(profile) require(w.seed==943817,"service samples");
        Meter m[4]{};
        ig::Rom rom(*w.book);
        int prior=int(std::nearbyint(w.prior[0]*32));
        int nr=mfe?2:4;
        for(int i=w.start;i<w.start+w.count;++i) {
            auto err=w.sample(i);
            Fixed a{m[0],10,5,3,3};
            Engine<Fixed> bp;
            online=true;
            bp.solve(a,*w.g,s,w.e.s,prior);
            online=false;
            if(profile) {
                // Codes 1..6 are matched exits, code 7 is the only possible trigger.
                int t=bp.it+int(!bp.matched);
                require(t>=1 && t<=7 && (bp.matched || t==7),"termination");
                std::putchar(t);
                continue;
            }
            Decision d[4]{};
            if(bp.matched) {
                d[0]=d[1]={bp.it,0,!w.diag->correct(w.b->pack(bp.hard),err),0};
            } else {
                ig::Input in;
                ig::Result ref;
                online=true;
                marginal(m[0],a,*w.b,w.e.s,probes,bp,{8,4,0,0},in);
                ig::decode(rom,in,ref);
                online=false;
                d[0]=assess(w,err,ref,bp.it);
                if(mfe) {
                    W8::Result eight;
                    W16::Result all;
                    online=true;
                    W8::decode(rom,in,eight);
                    W16::decode(rom,in,all);
                    online=false;
                    require(eight.best==ref.best,"W8 winner");
                    for(int h=0;h<128;h++)
                        require(eight.pw[h]==ref.pw[h] && eight.get(h).x==ref.get(h).x &&
                                eight.get(h).z==ref.get(h).z,"W8 parity");
                    for(int k=0;k<2;++k) {
                        unsigned mask=0;
                        for(int j=0;j<16;++j) {
                            int id=all.sides[k].ids[j];
                            require(id>=0 && id<16 && (j>=8 || id==ref.sides[k].ids[j]),"risk rank");
                            mask|=1u<<id;
                        }
                        require(mask==65535,"16 ranks");
                        // Undo the virtual anchor swap and compare all 64
                        // candidates of the shared eight-rank prefix per axis.
                        auto original=[](const auto &axis,int index) {
                            return axis.words[index==0?axis.anchor:index==axis.anchor?0:index];
                        };
                        for(int group=0;group<8;group++) for(int t=0;t<8;t++)
                            require(original(all.sides[k],16*group+t)==
                                    original(ref.sides[k],8*group+t),"shared candidates");
                        for(int j=0;j<128;++j) {
                            const auto &word=all.sides[k].words[j];
                            const auto &checks=w.b->axes[k].H;
                            for(int h=0;h<int(checks.size());++h)
                                require(bool((word&checks[h]).count()&1)==in.s[k][h],"W16 syndrome");
                        }
                    }
                    d[1]=assess(w,err,all,bp.it);
                }
            }
            if(!mfe) {
                for(int k=1;k<4;++k) {
                    auto cut=s;
                    cut.cap=k==1?11:k==2?14:15;
                    Engine<Fixed> pure;
                    Fixed alg{m[k],10,5,3,3};
                    online=true;
                    pure.solve(alg,*w.g,cut,w.e.s,prior);
                    online=false;
                    if(bp.matched) require(pure.it==bp.it && pure.matched &&
                        std::equal(bp.hard,bp.hard+w.g->n,pure.hard),"pure prefix");
                    d[k]={pure.it,!pure.matched,!pure.matched ||
                        !w.diag->correct(w.b->pack(pure.hard),err),0};
                }
            }
            std::printf("%d",i);
            for(int k=0;k<nr;++k) emit(d[k]);
            std::puts("");
        }
        if(mfe) m[1]=m[0];
        totals(m,profile?0:nr);
    } catch(const std::exception &e) {
        std::fprintf(stderr,"%s\n",e.what());
        return 1;
    }
    return 0;
}
