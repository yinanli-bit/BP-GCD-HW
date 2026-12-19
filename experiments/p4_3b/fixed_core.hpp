#pragma once
#include "integer_gcd.hpp"
// All datapath arguments and state are integral. Units 2^-f. Guard bits
// retained through the difference of soft minima, then rounded once.
constexpr uint16_t soft_rom[256]={
    11357,11117,10877,10637,10397,10156,9916,9676,9436,9227,9019,8810,8602,8393,8184,7976,
    7767,7588,7410,7231,7053,6874,6695,6517,6338,6187,6036,5886,5735,5584,5434,5283,
    5132,5006,4881,4756,4630,4504,4379,4254,4128,4024,3921,3818,3714,3610,3507,3404,
    3300,3216,3131,3047,2962,2878,2794,2709,2625,2557,2489,2421,2353,2284,2216,2148,
    2080,2025,1970,1916,1861,1806,1752,1697,1642,1598,1555,1511,1468,1424,1380,1337,
    1293,1258,1223,1189,1154,1119,1085,1050,1015,988,960,933,905,878,851,823,
    796,774,753,731,710,688,666,645,623,606,589,572,555,538,521,504,
    487,474,461,447,434,421,407,394,381,371,360,349,339,329,318,307,
    297,289,281,273,265,256,248,240,232,226,219,213,206,200,194,187,
    181,176,171,166,161,156,151,146,141,137,133,129,125,122,118,114,
    110,107,104,101,98,95,92,89,86,84,81,79,76,74,72,69,
    67,65,63,61,59,58,56,54,52,51,49,48,46,45,44,42,
    41,40,39,38,37,35,34,33,32,31,30,29,28,28,27,26,
    25,24,23,23,22,21,21,20,19,19,18,17,17,17,16,15,
    15,15,14,14,13,13,13,12,12,12,11,11,10,10,10,9,
    9,9,9,8,8,8,7,7,7,6,5,4,3,3,2,1,
};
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
    // Frozen input Q5, correction Q14. The separate equivalence test uses the tagged PWL.
    int soft(int x,int y) const {
        int d=std::abs(x-y);
        return std::min(x,y)*512-(d>=256 ? 0 : soft_rom[d]);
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
        for(auto &x:w) x=m.put(SWT,x-low); // unsigned 13 bits suffice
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

