#include "watch.hpp"
#include "floating.hpp"
#include "fixed_core.hpp"
#define Fixed FrozenPwl
#define Format FrozenFormat
#define marginal frozen_marginal
#include "../p4_3/fixed_core.hpp"
#undef marginal
#undef Format
#undef Fixed

int main() {
    Meter m;
    Fixed rom{m,10,5,3,3};
    FrozenPwl old{m,10,5,3,3};
    int mismatch=0,err=0;
    static_assert(sizeof(soft_rom)/sizeof(*soft_rom)==256);
    online=true;
    for(int d=0;d<=16383;d++) {
        int r=-rom.soft(0,d),gold=-old.soft(0,d);
        err=std::max(err,std::abs(gold-r));
        mismatch+=r!=gold;
        require(r>=0 && r<(1<<14) && old.soft(d-4095,-4095)==rom.soft(d-4095,-4095),"signed input");
    }
    online=false;
    require(!err && !mismatch,"ROM equivalence");
    printf("{\"domain_min\":0,\"domain_max\":16383,\"inputs_checked\":16384,"
           "\"depth\":256,\"width\":14,\"max_abs_err\":%d,\"mismatch_count\":%d}\n",err,mismatch);
    totals(&m,0);
}
