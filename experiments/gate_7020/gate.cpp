// TASK-001 harness. Offline construction and validation never feed logical data back.
#include "css_experiment.hpp"
#include "bplcgcd/multi_gcd.hpp"
#include <cfenv>
#include <cstdint>
#include <cstdlib>
#include <tuple>
using namespace experiment;
using namespace multi;
namespace {
bool online;
unsigned allocations, ge;
}
extern "C" {
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void *__real__Znwm(size_t);
void *__real__Znam(size_t);
Gf2Status __real_binary_matrix_systematize(const BinaryMatrix *, BinarySystematic *);
void *__wrap_malloc(size_t n) { allocations += online; return __real_malloc(n); }
void *__wrap_calloc(size_t n, size_t w) { allocations += online; return __real_calloc(n,w); }
void *__wrap_realloc(void *p, size_t n) { allocations += online; return __real_realloc(p,n); }
void *__wrap__Znwm(size_t n) { allocations += online; return __real__Znwm(n); }
void *__wrap__Znam(size_t n) { allocations += online; return __real__Znam(n); }
Gf2Status __wrap_binary_matrix_systematize(const BinaryMatrix *m, BinarySystematic *b) {
    ge += online;
    return __real_binary_matrix_systematize(m,b);
}
}
namespace {
struct Counts {
    int sat=0, zero=0, rounded_zero=0;
    int encode(double x, int scale, int lo, int hi) {
        require(std::isfinite(x), "nonfinite");
        int q = int(std::nearbyint(x*scale));
        sat += q < lo || q > hi;
        zero += q == 0;
        rounded_zero += q == 0 && x != 0;
        return std::clamp(q, lo, hi);
    }
};
// Reorder only the offline free-column representation, retaining physical generator labels.
void pack_rom(Codebook &book) {
    for (int a=0; a<2; ++a) for (int b=0; b<16; ++b) {
        auto &f=book.bank[a][b];
        auto old=f;
        auto &index=book.index[a][b];
        std::sort(f.free.begin(),f.free.end());
        for (int i=0; i<int(f.free.size()); ++i) {
            int j=f.free[i], k=index[j];
            f.generator[i]=old.generator[k];
            f.fanout[i]=old.fanout[k];
            index[j]=i;
        }
    }
}
using Rank = std::array<std::pair<int,int>,16>;
Rank ranks(const Codebook &book,const Input &in,int a,int scale) {
    Rank r;
    for(int b=0; b<16; ++b) {
        int sum=0;
        for(int j:book.bank[a][b].free) sum+=std::max(0,4*scale-int(in.rel[a][j]*scale));
        require(sum < 1024*scale,"risk overflow");
        r[b]={sum,b};
    }
    std::sort(r.begin(),r.end());
    return r;
}
void quantized(const Codebook &orig,const Codebook &phys,const Plan &plan,const Input &src,
               int frac,Output &out,Counts &cnt) {
    Input v=src;
    const int scale=1<<frac, hi=frac==7?4095:255;
    for(auto &axis:v.rel) for(int j=0;j<orig.base.n;++j)
        axis[j]=double(cnt.encode(axis[j],scale,0,hi))/scale;
    // Exact dyadic data; unchanged double accumulators represent these bounded integers exactly.
    multi::search(phys,v,plan,out);
    for(int a=0; a<2; ++a) {
        auto slot=ranks(orig,v,a,scale), scan=ranks(phys,v,a,scale);
        require(slot==scan,"risk order mismatch");
        unsigned bits=0;
        for(int t=0;t<8;++t) bits |= 1u<<scan[t].second;
        require(bits==out.work.selected[a],"selection mismatch");
    }
}
struct Soft {
    int pick[4]={};
    Counts stats[3];
};
// Read only the same immutable reference list. Tie order is always the original index.
Soft rescore(const List &l,const Input &v,int n) {
    int coeff[N][4]={};
    Soft s;
    for(int j=0;j<n;++j) {
        auto w=v.weights[j].w;
        double x=w[PAULI_X]-w[PAULI_I], z=w[PAULI_Z]-w[PAULI_I];
        const double d[]={x,z,w[PAULI_Y]-w[PAULI_I]-x-z};
        // 0,1,2,3 below are x+2*z, not Pauli enum values.
        for(int h=0;h<3;++h)
            coeff[j][h+1]=s.stats[h].encode(d[h],4,-128,127);
        coeff[j][3]+=coeff[j][1]+coeff[j][2];
    }
    double exact[128]={}, marginal[128]={};
    int q[128]={};
    for(int i=0;i<128;++i) {
        const auto &c=l.items[i].word;
        double lx=0,lz=0;
        for(int j=0;j<n;++j) {
            const bool x=c.x[j], z=c.z[j];
            const Pauli state=x?(z?PAULI_Y:PAULI_X):(z?PAULI_Z:PAULI_I);
            exact[i]+=v.weights[j].w[state];
            q[i]+=coeff[j][int(x)+2*int(z)];
            if(x!=v.hard[0][j]) lx+=v.rel[0][j];
            if(z!=v.hard[1][j]) lz+=v.rel[1][j];
        }
        marginal[i]=lx+lz;
        auto &p=s.pick;
        if(exact[i]<exact[p[0]]) p[0]=i;
        if(q[i]<q[p[1]]) p[1]=i;
        if(std::tie(l.items[i].weight,exact[i]) <
           std::tie(l.items[p[2]].weight,exact[p[2]])) p[2]=i;
        if(marginal[i]<marginal[p[3]]) p[3]=i;
    }
    return s;
}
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
void trace(int frame,const Input &v,const Output &o,int n) {
    std::printf("FRAME %d %d %u %u\n",frame,o.list.best,o.work.selected[0],o.work.selected[1]);
    for(int a=0;a<2;++a) {
        std::printf("IN %d",a);dump(v.hard[a]);dump(v.s[a]);
        for(int j=0;j<n;++j) std::printf(" %a",v.rel[a][j]);
        puts("");
    }
    for(int i=0;i<128;++i) {
        auto &e=o.list.items[i];
        std::printf("PW %d",e.weight);dump(e.word.x);dump(e.word.z);puts("");
    }
}
void record(const Diagnostics &d,const Pair &err,const List &l) {
    bool hit=false;
    for(int i=0;i<128;++i) hit |= d.correct(l.items[i].word,err);
    std::printf(" %d %d",!d.correct(l.items[l.best].word,err),!hit);
}
void stats(const Counts &q) {std::printf(" %d %d %d",q.sat,q.zero,q.rounded_zero);}
void run(char **arg) {
    Setup e; e.init(arg+1);
    const int probes=std::stoi(arg[3]), first=std::stoi(arg[5]), end=first+std::stoi(arg[6]);
    const int n3=std::stoi(arg[7]),n4=std::stoi(arg[8]);
    const bool tracing=n3<=0 && n4==0;
    double p=std::stod(arg[4]);
    require(probes==64 || probes==128,"plan");
    Plan plan{16,8,probes,12,128,Rule::Risk,Mode::Join,true,false,false,8,0,0,true};
    Bank b(e.code);
    Diagnostics diag(b);
    Codebook orig(b,probes==64?Design::Complement:Design::Balanced);
    auto phys=orig; pack_rom(phys);
    if(tracing) rom(orig);
    PauliProbabilities prob{}; double prior[3];
    require(quantum_depolarizing_probabilities(p,&prob)==QUANTUM_OK &&
            quantum_prior_llr(&prob,prior)==QUANTUM_OK,"prior");
    std::vector<double> x(b.n,prior[0]);
    QbpPrior prior_in{size_t(b.n),x.data(),x.data(),x.data()};
    QbpConfig cfg{}; cfg.max_iterations=8; cfg.nms_scale=.625;
    std::vector<Pauli> raw(b.n);
    int triggers=0;
    for(int f=first; f<end; ++f) {
        require(quantum_depolarizing_sample(p,82031,f,b.n,raw.data())==QUANTUM_OK &&
                quantum_code_syndrome(&e.code,raw.data(),b.n,&e.s)==QUANTUM_OK,"sample");
        QbpResult post{};
        online=true;
        require(qbp_decode(&e.bp,&cfg,&prior_in,&e.s,&post)==QUANTUM_OK,"BP");
        online=false;
        if(post.syndrome_matched) {
            if(!tracing) std::printf("%d %zu 0 %d\n",f,size_t(post.iterations_used),
                                    !diag.correct(b.pack(post.hard_estimate),b.pack(raw.data())));
            continue;
        }
        ++triggers;
        require(post.iterations_used==8,"early trigger");
        Output gold, quant[3]; Counts counts[3]; Soft soft;
        online=true;
        Input input(b,post,e.s);
        if(tracing && n3<0) {
            int scale=1<<(-n3);
            Counts tmp;
            for(auto &axis:input.rel) for(int j=0;j<b.n;++j)
                axis[j]=double(tmp.encode(axis[j],scale,0,n3==-7?4095:255))/scale;
        }
        multi::search(orig,input,plan,gold);
        require(gold.list.count==128,"list size");
        if(f<n3) {
            int frac[]={4,3,7};
            for(int i=0;i<3;++i)
                quantized(orig,phys,plan,input,frac[i],quant[i],counts[i]);
        }
        if(f<n4) soft=rescore(gold.list,input,b.n);
        online=false;
        if(tracing) {
            trace(f,input,gold,b.n);
            if(triggers==24) break;
            continue;
        }
        auto err=b.pack(raw.data());
        std::printf("%d 8 1 0",f);
        record(diag,err,gold.list);
        if(f<n3) {
            int zero=0;
            for(const auto &axis:input.rel)
                zero+=std::count(axis.begin(),axis.begin()+b.n,0.);
            std::printf(" %d",zero);
        }
        if(f<n3) for(int i=0;i<3;++i) {
            record(diag,err,quant[i].list);stats(counts[i]);
        }
        if(f<n4) {
            for(int pick:soft.pick)
                std::printf(" %d",!diag.correct(gold.list.items[pick].word,err));
            for(auto &c:soft.stats) stats(c);
        }
        puts("");
    }
    require(!tracing || triggers==24,"not enough triggers");
    require(!allocations && !ge && !std::ferror(stdout),"guard or output");
    std::fprintf(stderr,"triggers=%d allocations=%u ge=%u\n",triggers,allocations,ge);
}
}
int main(int argc,char **argv) {
    try {
        require(argc==9 && std::fesetround(FE_TONEAREST)==0,"args: hx hz U p first count n3 n4");
        run(argv);
    } catch(const std::exception &e) {
        std::fprintf(stderr,"%s\n",e.what());return 1;
    }
}
