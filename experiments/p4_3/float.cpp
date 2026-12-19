#include "watch.hpp"
#include "floating.hpp"
#include <fstream>
int main(int argc,char **argv) {
    try {
        require(argc==8 || argc==9,"hx hz U p start count seed [schedule]");
        World w(argv);
        std::vector<Schedule> plans;
        const bool floor=argc==8;
        if(floor) {
            Schedule s;
            std::iota(s.row,s.row+w.g->m,0);
            plans.push_back(s);
        } else {
            std::ifstream file(argv[8]);
            Schedule s;
            while(file>>s.kind>>s.alpha>>s.gamma>>s.cap) {
                for(int i=0;i<w.g->m;++i) require(bool(file>>s.row[i]),"row");
                plans.push_back(s);
            }
        }
        require(!plans.empty(),"plans");
        std::vector<Meter> meter(floor?2:plans.size());
        for(int f=w.start;f<w.start+w.count;++f) {
            auto err=w.sample(f);
            printf("%d",f);
            for(int i=0;i<int(plans.size());++i) {
                Engine<Floating> bp;
                Floating a{meter[i]};
                online=true;
                bp.solve(a,*w.g,plans[i],w.e.s,w.prior[0]);
                if(!plans[i].kind && (floor || f==w.start)) w.compare(bp);
                online=false;
                emit(fp_result(w,bp,err,meter[i]));
                if(floor) emit(fp_result(w,bp,err,meter[1],true));
            }
            puts("");
        }
        if(floor) for(int i=0;i<5;++i) for(int j=0;j<4;++j)
            meter[1].q[i][j]=meter[0].q[i][j];
        totals(meter.data(),int(meter.size()));
    } catch(const std::exception &e) {fprintf(stderr,"%s\n",e.what());return 1;}
}
