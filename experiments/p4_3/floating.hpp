#pragma once
#include "qbp.hpp"
struct World {
    Setup e;
    std::unique_ptr<Bank> b;
    std::unique_ptr<Diagnostics> diag;
    std::unique_ptr<Codebook> book;
    std::unique_ptr<Graph> g;
    Plan plan;
    Pauli raw[N];
    double p,prior[3],priors[N];
    int start,count,seed;
    World(char **args) {
        e.init(args+1);
        b=std::make_unique<Bank>(e.code);
        diag=std::make_unique<Diagnostics>(*b);
        g=std::make_unique<Graph>(e.code);
        int u=std::stoi(args[3]);
        require(u==64 || u==128,"profile");
        book=std::make_unique<Codebook>(*b,u==128?Design::Balanced:Design::Complement);
        plan={16,8,u,12,128,Rule::Risk,Mode::Join,true,false,false,8,0,0,true};
        p=std::stod(args[4]);start=std::stoi(args[5]); count=std::stoi(args[6]);seed=std::stoi(args[7]);
        PauliProbabilities prob{};
        require(quantum_depolarizing_probabilities(p,&prob)==QUANTUM_OK &&
                quantum_prior_llr(&prob,prior)==QUANTUM_OK,"channel");
        std::fill_n(priors,b->n,prior[0]);
    }
    Pair sample(int f) {
        require(quantum_depolarizing_sample(p,seed,f,b->n,raw)==QUANTUM_OK &&
                quantum_code_syndrome(&e.code,raw,b->n,&e.s)==QUANTUM_OK,"sample");
        return b->pack(raw);
    }
    void compare(const Engine<Floating> &bp) {
        QbpResult ref{};
        QbpConfig cfg{};cfg.max_iterations=8;cfg.nms_scale=.625;
        QbpPrior prior_in{size_t(b->n),priors,priors,priors};
        require(qbp_decode(&e.bp,&cfg,&prior_in,&e.s,&ref)==QUANTUM_OK &&
                bp.matched==ref.syndrome_matched && bp.it==int(ref.iterations_used),"BP mismatch");
        for(int j=0;j<b->n;++j)
            require(bp.hard[j]==ref.hard_estimate[j] && bp.app[0][j]==ref.post_x[j] &&
                    bp.app[1][j]==ref.post_y[j] && bp.app[2][j]==ref.post_z[j],"posterior mismatch");
    }
};
struct Decision {int it,tr,bad,miss;};
Decision fp_result(World &w,Engine<Floating> &bp,const Pair &err,Meter &meter,bool q8=false) {
    if(bp.matched) return {bp.it,0,!w.diag->correct(w.b->pack(bp.hard),err),0};
    QbpResult post{};
    post.length=w.b->n; post.post_x=bp.app[0];post.post_y=bp.app[1];post.post_z=bp.app[2];
    Output result;
    online=true;
    Input v(*w.b,post,w.e.s);
    for(int j=0;j<w.b->n;++j) {
        for(double x:v.weights[j].w) meter.put(SWT,x);
        for(auto &rho:v.rel) {
            double before=rho[j];
            double raw=q8?std::nearbyint(before*16):before;
            double after=q8?std::min(255.,raw)/16:raw;
            rho[j]=meter.put(REL,after,q8 && raw>255,after==0 && before!=0);
        }
    }
    multi::search(*w.book,v,w.plan,result);
    online=false;
    const auto &l=result.list;
    require(l.count==128,"quota");
    bool hit=false;
    for(int i=0;i<128 && !hit;++i) hit=w.diag->correct(l.items[i].word,err);
    return {bp.it,1,!w.diag->correct(l.items[l.best].word,err),!hit};
}
void totals(Meter *a,int count) {
    for(int i=0;i<count;++i) {
        printf("M %d",i);
        for(const auto &q:a[i].q) for(auto n:q) printf(" %llu",(unsigned long long)n);
        puts("");
    }
    require(!online && !allocations && !ge && !std::ferror(stdout),"online guard");
    fprintf(stderr,"allocations=%u ge=%u\n",allocations,ge);
}
void emit(Decision d) {printf(" %d %d %d %d",d.it,d.tr,d.bad,d.miss);}

