// Simulation harness. Only the separately linked comparator contains old OSD.
#ifdef OFFLINE_CONTROLS
extern "C" {
#include "quantum_decoder.h"
#include "quantum_lcosd.h"
}
#include "quantum_osd.cpp"
#endif
#include "watch.hpp"
#include "floating.hpp"
#include "fixed_core.hpp"
#include <fstream>
namespace ig=integer_gcd;

bool same(const Pair &a,const Pair &b) {return a.x==b.x && a.z==b.z;}

struct Check {
    const Bank &bank;
    const Diagnostics &diag;
    const Pair &err;
    bool wrong(const Pair &r) const {return !diag.correct(r,err);}
    Decision score(const ig::Result &out,int it) const {
        bool hit=false;
        for(int i=0;i<128 && !hit;++i) hit=!wrong(out.get(i));
        return {it,1,wrong(out.word),!hit};
    }
};
#ifdef OFFLINE_CONTROLS
#include "controls.hpp"
#endif

// Emit decisions only for each variant. Identity is a comparison of the full
// Pauli vector, i.e. equality on both physical bit planes, before logical scoring.
int main(int argc,char **argv) {
    try {
        require(argc==10,"hx hz probes p start count seed spec mode");
        World w(argv);
        int probes=std::stoi(argv[3]);
        ig::Rom rom(*w.book);
        std::ifstream file(argv[8]);
        Schedule s;
        file>>s.kind>>s.alpha>>s.gamma>>s.cap;
        for(int i=0;i<w.g->m;++i) require(bool(file>>s.row[i]),"row missing");
        int b,f,g,v;
        file>>b>>f>>g>>v;
        require(file && s.kind==1 && s.alpha==6 && s.gamma==8 && s.cap==6 &&
                b==10 && f==5 && g==3 && v==3,"unfrozen parameters");
        require(w.seed==82031 || w.seed==943817,"seed");
        std::string mode=argv[9];
        Meter meter[8]{};
        Decision dec[8]{};
#ifdef OFFLINE_CONTROLS
        require(mode=="controls","offline mode");
        Controls cmp(w.e.code);
        constexpr Format formats[]={{8,4,0,0},{9,4,0,0}};
        int count=8,lanes=2;
#else
        bool verify=mode=="verify";
        require(verify || mode=="enrich","online mode");
        constexpr Format formats[]={{16,4,0,0},{8,4,0,0},{9,4,0,0},{12,7,0,0}};
        int count=verify?5:3,lanes=verify?4:3;
#endif
        int prior=int(std::nearbyint(w.prior[0]*32));
        for(int frame=w.start;frame<w.start+w.count;++frame) {
            auto noise=w.sample(frame);
            Check check{*w.b,*w.diag,noise};
            Engine<Fixed> bp;
            Fixed a{meter[0],10,5,3,3};
            online=true;
            bp.solve(a,*w.g,s,w.e.s,prior);
            online=false;
            Pair words[4];
            auto hard=w.b->pack(bp.hard);
            for(int k=0;k<lanes;++k) {
                if(bp.matched) {
                    words[k]=hard;
                    dec[k]={bp.it,0,check.wrong(hard),0};
                } else {
                    ig::Input in;
                    ig::Result out;
                    online=true;
                    marginal(meter[k],a,*w.b,w.e.s,probes,bp,formats[k],in);
                    ig::decode(rom,in,out);
                    online=false;
                    words[k]=out.word;
                    dec[k]=check.score(out,bp.it);
                }
            }
#ifdef OFFLINE_CONTROLS
            cmp.evaluate(bp,w.e.s,check,dec+2);
            for(int k=1;k<6;++k)
                require(dec[k].it==dec[0].it && dec[k].tr==dec[0].tr &&
                        (dec[k].tr || dec[k].bad==dec[0].bad),"front mismatch");
            for(int k=6;k<8;++k) {
                Schedule longer=s;
                longer.cap=k==6?9:11;
                Engine<Fixed> pure;
                Fixed alg{meter[k],10,5,3,3};
                online=true;
                pure.solve(alg,*w.g,longer,w.e.s,prior);
                online=false;
                // A nonmatching syndrome is an unresolved frame, not a list miss.
                dec[k]={pure.it,!pure.matched,!pure.matched || check.wrong(w.b->pack(pure.hard)),0};
                if(bp.matched) require(pure.matched && pure.it==bp.it &&
                    same(hard,w.b->pack(pure.hard)),"pure prefix");
                else require(pure.it>6,"premature convergence");
            }
#else
            if(verify) {
                Engine<Floating> fp;
                Floating alg{meter[4]};
                online=true;
                fp.solve(alg,*w.g,s,w.e.s,w.prior[0]);
                online=false;
                dec[4]=fp_result(w,fp,noise,meter[4]);
            }
#endif
            printf("%d",frame);
            for(int k=0;k<count;++k) emit(dec[k]);
            for(int k=1;k<lanes;++k) printf(" %d",same(words[0],words[k]));
            puts("");
        }
        for(int k=1;k<lanes;++k) for(int j=0;j<5;++j)
            std::copy_n(meter[0].q[j],4,meter[k].q[j]);
#ifdef OFFLINE_CONTROLS
        for(int k=2;k<6;++k) for(int j=0;j<5;++j)
            std::copy_n(meter[0].q[j],4,meter[k].q[j]);
#else
        require(meter[0].q[REL][1]==0,"u16.4 overflow");
#endif
        totals(meter,count);
    } catch(const std::exception &e) {fprintf(stderr,"%s\n",e.what());return 1;}
}
