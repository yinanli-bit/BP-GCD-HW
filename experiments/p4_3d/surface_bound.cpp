// Offline finite-frontier branch and bound. No frame data, no online symbols.
// A state retains only the last max_span groups. Future costs are invariant
// to simultaneous bank relabeling, so normalize the newest group to 0123.
#include <algorithm>
#include <array>
#include <iostream>
#include <map>
#include <vector>
#include <cassert>
#include <cstdint>
using namespace std;
using Byte=unsigned char;
struct Row { int n=0,j[4]{}; };
struct State { int cost=0; Byte perm[44]{}; };
int main() {
    int n,m,ub,cap;
    if(!(cin>>n>>m>>ub>>cap)) return 1;
    int words=(n+3)/4,span=0;
    assert(words<=44 && cap>=2);
    vector<vector<Row>> end(words);
    for(int i=0;i<m;++i) {
        Row r;
        cin>>r.n;
        assert(r.n==2 || r.n==4);
        for(int k=0;k<r.n;++k) cin>>r.j[k];
        assert(is_sorted(r.j,r.j+r.n));
        int t=r.j[r.n-1]/4;
        span=max(span,t-r.j[0]/4);
        end.at(t).push_back(r);
    }
    assert(span>=1 && span<=4);
    int enc[24],rename_word[24][256]{};
    array<int,4> p{0,1,2,3};
    int nr=0;
    do {
        int w=0,inverse[4]{};
        for(int i=0;i<4;i++) {
            w|=p[i]<<(2*i);
            inverse[p[i]]=i;
        }
        enc[nr]=w;
        for(int x=0;x<256;x++) for(int i=0;i<4;i++)
            rename_word[nr][x]|=inverse[(x>>(2*i))&3]<<(2*i);
        ++nr;
    } while(next_permutation(p.begin(),p.end()));
    assert(nr==24);
    map<uint32_t,State> states;
    states[0]=State{};
    long long expanded=0,pruned=0;
    for(int t=0;t<words;++t) {
        map<uint32_t,State> next;
        for(const auto &entry:states) {
            State v=entry.second;
            for(int rank=0;rank<(t==0?1:24);++rank) {
                ++expanded;
                v.perm[t]=enc[rank];
                int cost=v.cost;
                for(const Row &r:end[t]) {
                    int hits[4]{},peak=0;
                    for(int i=0;i<r.n;++i) {
                        int j=r.j[i];
                        int b=(v.perm[j/4]>>(2*(j%4)))&3;
                        peak=max(peak,++hits[b]);
                    }
                    cost+=peak-1;
                    if(peak>cap) cost=ub+1;
                    if(cost>ub) break;
                }
                if(cost>ub) {++pruned;continue;}
                uint32_t key=0;
                for(int j=max(0,t-span+1);j<=t;++j)
                    key=(key<<8)|rename_word[rank][v.perm[j]];
                auto [it,inserted]=next.try_emplace(key);
                State &u=it->second;
                if(!inserted && u.cost<=cost) {++pruned;continue;}
                u.cost=cost;
                for(int j=0;j<=t;++j) u.perm[j]=rename_word[rank][v.perm[j]];
            }
        }
        assert(!next.empty());
        states.swap(next);
        int best=ub;
        for(auto &item:states) best=min(best,item.second.cost);
        cout<<states.size()<<" "<<best<<"\n";
    }
    State answer;
    answer.cost=ub+1;
    for(auto &item:states) if(item.second.cost<answer.cost) answer=item.second;
    cout<<span<<" "<<expanded<<" "<<pruned<<" "<<answer.cost<<"\n";
    for(int i=0;i<n;++i) cout<<((answer.perm[i/4]>>(2*(i%4)))&3)<<" ";
    cout<<"\n";
}
