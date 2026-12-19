#pragma once
#include "integer_gcd.hpp"
// All datapath arguments and state are integral. Units 2^-f. Guard bits
// retained through the difference of soft minima, then rounded once.
struct Fixed {
    using T=int;
    Meter &meter;
    int bits,f,guard,vg;
    static int rne(int x,int shift) {
        if(!shift) return x;
        int mag=std::abs(x), q=mag>>shift,rem=mag-(q<<shift);
        int half=1<<(shift-1);
        q+=rem>half || (rem==half && (q&1));
        return x<0?-q:q;
    }
    int take(Level l,int x,bool lost=false) {
        int limit=(1<<(bits+(l==APP?guard:l==V2C?vg:0)-1))-1;
        int v=std::clamp(x,-limit,limit);
        return meter.put(l,v,x!=v,lost);
    }
    // 32 segments, delta=1/4. Knots are Q14. Segment 31 ends at zero.
    int soft(int x,int y) const {
        constexpr int knot[32]={11357,9436,7767,6338,5132,4128,3300,2625,2080,1642,1293,1015,796,623,487,381,297,232,181,141,110,86,67,52,41,32,25,19,15,12,9,7};
        int d=std::abs(x-y),seg=d>>(f-2);
        int low=std::min(x,y)*(1<<(14-f));
        if(seg>=32) return low;
        int offset=d-(seg<<(f-2));
        int slope=knot[seg]-(seg==31?0:knot[seg+1]);
        return low-knot[seg]+rne(slope*offset,f-2);
    }
    int llr(const int *v,int own) {
        int q=soft(v[(own+1)%3],v[(own+2)%3])-soft(0,v[own]);
        int x=rne(q,14-f);
        return take(LAMBDA,x,x==0 && q!=0);
    }
    int update(int v,int old,const Schedule &s) {
        int four=(v+v)+(v+v);
        int num=s.alpha==5?four+v:s.alpha==6?four+(v+v):four+four-v;
        if(s.gamma==6) return scaled(2*num+num+8*old,5);
        if(s.gamma==4) return scaled(num+8*old,4);
        return scaled(num,3);
    }
    int scaled(int num,int shift) {
        int x=rne(num,shift);
        return take(C2V,x,x==0 && num!=0);
    }
};
struct Format {int bits,f,guard,vg;};
inline void marginal(Meter &m,const Fixed &a,const css::Bank &b,const BitVector &syndrome,
                     int probes,const Engine<Fixed> &bp,Format rho,integer_gcd::Input &out) {
    out.unit=1<<rho.f;
    out.probes=probes;
    for(int j=0;j<b.n;++j) {
        int w[4]={0,bp.app[0][j],bp.app[1][j],bp.app[2][j]};
        int low=*std::min_element(w,w+4);
        for(auto &x:w) x=m.put(SWT,x-low); // unsigned b bits suffice
        for(int axis=0;axis<2;++axis) {
            int d=a.soft(w[axis?3:1],w[2])-a.soft(w[0],w[axis?1:3]);
            int v=Fixed::rne(std::abs(d),14-rho.f),cap=(1<<rho.bits)-1;
            out.hard[axis][j]=d<0;
            out.rel[axis][j]=m.put(REL,std::min(cap,v),v>cap,v==0 && d!=0);
        }
    }
    for(int i=0;i<2;++i) {
        auto &checks=b.axes[i].checks;
        for(int j=0;j<int(checks.size());++j) out.s[i][j]=syndrome.data[checks[j]];
    }
}

