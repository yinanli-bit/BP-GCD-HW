#pragma once
// Offline controls only. Capture completed Pauli candidates at the scorer
// interface. The callback has no access to the channel error or logical class.
namespace {
Pauli captured[130][N];
int observed=-1;
}
extern "C" double __real_quantum_candidate_cost(const Pauli *,const PauliSwt *,size_t,QuantumScoreMode);
extern "C" double __wrap_quantum_candidate_cost(const Pauli *p,const PauliSwt *s,size_t n,QuantumScoreMode mode) {
    if(observed>=0) {
        require(n<=N && observed<130,"LC candidate bound");
        std::copy_n(p,n,captured[observed++]);
    }
    return __real_quantum_candidate_cost(p,s,n,mode);
}

struct Controls {
    QuantumOsdWorkspace *osd=nullptr;
    QuantumLcosdWorkspace *lc=nullptr;
    int n;
    explicit Controls(const QuantumCode &code):n(int(code.graph.cols)) {
        QuantumLcosdConfig cfg=quantum_lcosd_defaults;
        cfg.candidate_limit=128;
        require(cfg.delta==8 && cfg.score_mode==PRIOR_WEIGHT,"LC defaults");
        require(quantum_osd_init(&osd,&code)==DECODE_SUCCESS &&
                quantum_lcosd_init(&lc,&code,&cfg)==DECODE_SUCCESS,"offline init");
    }
    ~Controls(){quantum_osd_free(osd);quantum_lcosd_free(lc);}
    void evaluate(const Engine<Fixed> &bp,const BitVector &s,const Check &check,Decision *d) {
        require(!online,"offline boundary");
        double app[3][N];
        for(int k=0;k<3;++k) for(int j=0;j<n;++j) app[k][j]=bp.app[k][j]*(1/32.0);
        QbpResult post{};
        post.length=n;post.iterations_used=bp.it;post.syndrome_matched=bp.matched;
        post.post_x=app[0];post.post_y=app[1];post.post_z=app[2];post.hard_estimate=bp.hard;
        QuantumDecodeResult q{},l{};
        // Public qOSD-10 performs the same full elimination and returns its winner.
        require(quantum_bp_osd_decode(osd,&post,&s,&q)==DECODE_SUCCESS,"OSD status");
        observed=0;
        auto status=quantum_bp_lcosd_decode(lc,&post,&s,&l);
        int seen=observed;
        observed=-1;
        require(status==DECODE_SUCCESS || status==DECODE_TRUNCATED,"LC status");
        for(auto *out:{&q,&l}) {
            require(out->candidate_valid && out->syndrome_matched &&
                    out->postprocess_invoked==!bp.matched &&
                    out->posterior.iterations_used==size_t(bp.it) &&
                    out->posterior.syndrome_matched==bp.matched,"front metadata");
        }
        if(bp.matched) {
            Pair hard=check.bank.pack(bp.hard);
            require(same(hard,check.bank.pack(q.recovery)) && same(hard,check.bank.pack(l.recovery)),
                    "direct recovery");
            std::fill_n(d,4,Decision{bp.it,0,check.wrong(hard),0});
            return;
        }
        if(l.stats.candidates_evaluated!=128 || seen<128 || seen>129) {
            fprintf(stderr,"LC evaluated=%llu seen=%d\n",(unsigned long long)l.stats.candidates_evaluated,seen);
            throw std::runtime_error("LC coverage");
        }
        require(q.stats.candidates_evaluated==1024,"qOSD quota");
        if(seen==129) {
            bool duplicate=false;
            for(int i=0;i<128;++i)
                duplicate|=std::equal(captured[i],captured[i]+n,captured[128]);
            require(duplicate,"LC extra comparison must repeat an existing candidate");
        }
        bool lc_hit=false;
        for(int i=0;i<seen;++i) lc_hit|=!check.wrong(check.bank.pack(captured[i]));
        d[3]={bp.it,1,check.wrong(check.bank.pack(l.recovery)),!lc_hit};

        // make_candidate assigns exactly 10 information bits. Fix unused high
        // bits to their information-set hard values for order 0 and order 7.
        unsigned base=0;
        for(int j=0;j<10;++j) base|=unsigned(osd->hard[osd->information[j]])<<j;
        int best[3]={n+1,n+1,n+1},evaluated[3]{};
        bool hit[3]{};
        Pair winner[3];
        for(unsigned mask=0;mask<1024;++mask) {
            int wt=int(make_candidate(osd,mask));
            Pair p;
            for(int j=0;j<n;++j) {
                p.x[j]=osd->candidate[j];
                p.z[j]=osd->candidate[n+j];
            }
            bool pass=!check.wrong(p);
            for(int k=0;k<3;++k) {
                if((mask^base)>>(k==0?0:k==1?7:10)) continue;
                ++evaluated[k];
                hit[k]|=pass;
                if(wt<best[k]) {best[k]=wt;winner[k]=p;}
            }
        }
        require(evaluated[0]==1 && evaluated[1]==128 && evaluated[2]==1024 &&
                same(winner[2],check.bank.pack(q.recovery)),"OSD control lists");
        for(int k=0;k<3;++k) {
            for(int a=0;a<2;++a) {
                auto &axis=check.bank.axes[a];
                auto &word=a?winner[k].z:winner[k].x;
                for(int j=0;j<int(axis.H.size());++j)
                    require(((word&axis.H[j]).count()&1)==s.data[axis.checks[j]],"OSD syndrome");
            }
            d[k]={bp.it,1,check.wrong(winner[k]),!hit[k]};
        }
    }
};
