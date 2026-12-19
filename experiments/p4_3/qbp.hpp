#pragma once
// Flooding follows reference/src/qbp.c (see docs/third_party_sources.md).
// Layered keeps one APP per qubit and subtracts the old edge correction first.
#include <limits>
#include <type_traits>
enum Level {CH, APP, V2C, LAMBDA, C2V, SWT, REL};
struct Meter {
    uint64_t q[7][4]{};
    template<class T> T put(Level l,T z,bool sat=false,bool lost=false) {
        auto &s=q[l];
        ++s[0]; s[1]+=sat; s[2]+=z==0; s[3]+=lost;
        return z;
    }
};
struct Schedule {
    int kind=0,alpha=5,gamma=8,cap=8;
    int row[N]{};
};
struct Graph {
    struct Row {int deg=0,j[6],edge[6],own;};
    Row row[N];
    int n,m,edges;
    explicit Graph(const QuantumCode &code) {
        auto &g=code.graph; n=int(g.cols);m=int(g.rows);edges=int(g.edge_count);
        require(n<=N && m<=N && edges<=6*N,"graph bounds");
        for(int i=0;i<m;i++) {
            auto *h=&g.row_header[i];auto &r=row[i];
            for(auto *e=h->right;e!=h;e=e->right) {
                require(r.deg<6,"row bound");
                r.j[r.deg]=int(e->col);r.edge[r.deg++]=int(e->edge_index);
                r.own=int(e->pauli)-1;
            }
            require(r.deg>=2,"row degree");
        }
    }
};
struct Floating {
    using T=double;
    Meter &meter;
    T take(Level l,T x) {return meter.put(l,x);}
    T llr(const T *xyz,int own) {
        return take(LAMBDA,qbp_commutation_llr(xyz,Pauli(own+1)));
    }
    T update(T v,T old,const Schedule &s) {
        return take(C2V,(s.gamma*(s.alpha*v/8)+(8-s.gamma)*old)/8);
    }
};
template<class A> struct Engine {
    using T=typename A::T;
    T app[3][N],c[6*N],next[6*N];
    Pauli hard[N];
    int it;
    bool matched;
    void solve(A &a,const Graph &g,const Schedule &s,const BitVector &measured,T prior) {
        for(int j=0;j<g.n;++j) for(auto &v:app) v[j]=a.take(CH,prior);
        std::fill_n(c,g.edges,T(0));
        for(it=1;it<=s.cap;++it) {
            for(int pos=0;pos<g.m;++pos) {
                const int i=s.row[pos];
                const auto &r=g.row[i];
                T mn=std::numeric_limits<T>::max(),second=mn;
                bool sign[6],parity=measured.data[i];
                int arg=-1;
                for(int h=0;h<r.deg;++h) {
                    T xyz[3];
                    for(int k=0;k<3;++k)
                        xyz[k]=a.take(V2C,app[k][r.j[h]]-(k!=r.own?c[r.edge[h]]:0));
                    T ll=a.llr(xyz,r.own);
                    sign[h]=ll<0;
                    parity^=sign[h];
                    T mag=std::abs(ll);
                    if(mag<mn) {second=mn;mn=mag;arg=h;}
                    else if(mag<second) second=mag;
                }
                for(int h=0;h<r.deg;++h) {
                    int edge=r.edge[h],j=r.j[h];
                    T v=h==arg?second:mn;
                    T out=a.update((parity^sign[h])?-v:v,c[edge],s);
                    if(s.kind) {
                        for(int k=0;k<3;++k)
                            app[k][j]=a.take(APP,app[k][j]+(k==r.own?0:(out-c[edge])));
                        c[edge]=out;
                    } else next[edge]=out;
                }
            }
            if(!s.kind) {
                for(auto &v:app) std::fill_n(v,g.n,prior);
                for(int i=0;i<g.m;++i) {
                    const auto &r=g.row[i];
                    for(int h=0;h<r.deg;++h) {
                        T msg=c[r.edge[h]]=next[r.edge[h]];
                        for(int k=0;k<3;++k) if(k!=r.own) app[k][r.j[h]]+=msg;
                    }
                }
                for(auto &v:app) for(int j=0;j<g.n;++j) v[j]=a.take(APP,v[j]);
            }
            for(int j=0;j<g.n;++j) {
                hard[j]=PAULI_I; T low=0;
                for(int k=0;k<3;++k) if(app[k][j]<low) {
                    low=app[k][j]; hard[j]=Pauli(k+1);
                }
            }
            matched=true;
            for(int i=0;i<g.m;++i) {
                const auto &r=g.row[i];
                bool d=measured.data[i];
                for(int h=0;h<r.deg;++h) {
                    int p=int(hard[r.j[h]]);
                    d^=p!=0 && p!=r.own+1;
                }
                matched &= !d;
            }
            if(matched || it==s.cap) break;
        }
    }
};

