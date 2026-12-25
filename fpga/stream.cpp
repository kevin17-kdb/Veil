// Binary stdin/stdout bridge to the actual Verilated AXI-stream top.
#include "Vveil_axis.h"
#include <vector>
#include <iostream>
#include <random>
#include <cstdint>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(int argc,char**argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    constexpr int N=1280*720;
    Vveil_axis d;
    auto tick=[&](){d.aclk=1;d.eval();d.aclk=0;d.eval();};
    d.aresetn=0;d.s_axis_tvalid=0;d.m_axis_tready=0;tick();d.aresetn=1;
    std::mt19937 gen(42);
    bool jitter=argc>1;
    std::vector<uint32_t> in(N+7), out(N);
    while(std::cin.read((char*)in.data(),in.size()*4)) {
        int i=0,j=0;
        bool presenting=false, held=false;
        uint32_t value=0;
        for(int t=0;j<N;t++){
            if(t>N*8)return 2;
            presenting=i<N+7 && (presenting||!jitter||gen()%4);
            d.s_axis_tvalid=presenting;
            d.s_axis_tdata=i<N+7 ? in[i] : 0;
            d.s_axis_tkeep=15;
            d.s_axis_tlast=i==N+6;
            d.m_axis_tready=!jitter||gen()%3;
            d.eval();
            if(held && (!d.m_axis_tvalid||value!=d.m_axis_tdata))return 3;
            held=d.m_axis_tvalid&&!d.m_axis_tready;
            value=d.m_axis_tdata;
            if(d.s_axis_tready&&presenting){i++;presenting=false;}
            if(d.m_axis_tvalid){
                if(d.m_axis_tlast!=(j==N-1)||d.m_axis_tkeep!=15)return 4;
                if(d.m_axis_tready)out[j++]=value;
            }
            tick();
        }
        if(i!=N+7)return 5;
        std::cout.write((char*)out.data(),N*4).flush();
    }
    return std::cin.eof() && !std::cin.gcount() ? 0 : 6;
}
