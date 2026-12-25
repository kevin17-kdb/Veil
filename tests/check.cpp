#include "Vveil.h"
#include <array>
#include <random>
#include <fstream>
#include <iostream>
#include <stdexcept>
using namespace std;
#ifndef W
#define W 1920
#define H 1080
#endif
struct Box { unsigned l,t,r,b; };
using Policy=array<Box,4>;
Vveil d;
mt19937 rng(1729);
unsigned cycles=0, checked=0, stalls=0, hidden=0, faults=0;
struct Pixel { unsigned rgb; bool sof,eol,mask,err; };
Pixel pending;
bool full=false;
void tick(){d.clk=1;d.eval();d.clk=0;d.eval();cycles++;}
void require(bool ok){if(!ok) throw runtime_error("Mismatch at cycle "+to_string(cycles));}
void reset(){
    d.rst=1;d.s_valid=0;tick();require(!d.m_valid && !d.s_ready);
    d.rst=0;full=false;
}
void config(const Policy& p,unsigned en,bool valid){
    d.cfg_enable=en; d.cfg_valid=valid;
    for(int i=0;i<6;i++)d.cfg_rect[i]=0;
    unsigned k=0;
    for(auto a:p) for(unsigned v:{a.l,a.t,a.r,a.b})
        for(unsigned j=0;j<12;j++,k++)d.cfg_rect[k/32]|=((v>>j)&1u)<<(k%32);
}
bool step(bool send,Pixel expected,bool ready){
    d.s_valid=send;d.m_ready=ready;d.eval();
    require(d.m_valid==full && d.s_ready==(!full||ready));
    if(full){
        require(d.m_rgb==pending.rgb && d.m_sof==pending.sof &&
          d.m_eol==pending.eol && d.m_hidden==pending.mask && d.m_fault==pending.err);
        if(ready){checked++;hidden+=pending.mask;faults+=pending.err;}
        else stalls++;
    }
    bool take=d.s_ready && send;
    if(d.s_ready){full=send;pending=expected;}
    tick();return take;
}
void emit(unsigned rgb,bool first,bool last,bool mask,bool err,bool jitter){
    d.s_rgb=rgb;d.s_sof=first;d.s_eol=last;
    if(jitter && rng()%4==0)step(false,{},rng()%2);
    while(!step(true,{mask?0u:rgb,first,last,mask,err},!jitter||rng()%3!=0)){}
}
int main(int argc,char**argv){
    Verilated::commandArgs(argc,argv);
    reset();
    if(argc>=3){
        bool inject=argc==4;
        ifstream in(argv[1],ios::binary);ofstream out(argv[2],ios::binary);
        Policy p={{{390,320,710,957},{1280,320,1550,957},{1470,84,1840,172},{}}};
        config(p,7,true);
        // One input and one output per clock after filling the register.
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){
            unsigned char c[3];require(bool(in.read((char*)c,3)));
            bool mask=false;
            for(auto a:p)mask|=x>=a.l&&x<a.r&&y>=a.t&&y<a.b;
            bool glitch=inject && y==528 && x==960;
            bool fault=inject && (y>528 || (y==528 && x>=960));
            emit(c[0]*65536+c[1]*256+c[2],x+y==0,x==W-1||glitch,mask||fault,fault,false);
            for(int shift:{16,8,0})out.put(char(d.m_rgb>>shift));
        }
        step(false,{},true);require(checked==W*H && out.good());
    }else{
        config({},0,false);
        emit(123,false,false,true,true,false);
        step(false,{},true);
        for(unsigned f=0;f<400;f++){
            Policy p;
            for(auto &a:p){
                unsigned x=rng()%W,y=rng()%H;
                a={x,y,unsigned(x+1+rng()%(W-x)),unsigned(y+1+rng()%(H-y))};
            }
            unsigned en=1+rng()%15;
            bool valid=true, broken=false;
            int corrupt=-1;
            switch(f%10){
                case 0:valid=false;broken=true;break;
                case 1:en=0;broken=true;break;
                case 2:p[0]={1,0,1,1};en|=1;broken=true;break;
                case 3:p[3]={0,0,W,H+1};en|=8;broken=true;break;
                case 4:corrupt=W-1;break;
                case 5:corrupt=rng()%(W*H);break;
                case 6:p[0]={0,0,1,1};p[1]={W-1,H-1,W,H};en=3;break;
                case 7:p[0]={0,0,W,H};en=1;break;
            }
            config(p,en,valid);
            for(unsigned n=0;n<W*H;n++){
                unsigned x=n%W,y=n/W;
                if(n==1)config({},0,false); // mid-frame bus change
                if(int(n)==corrupt)broken=true;
                bool mask=broken;
                for(int j=0;j<4;j++)if(en&(1<<j)){
                    auto a=p[j];mask|=x>=a.l&&x<a.r&&y>=a.t&&y<a.b;
                }
                emit(1+rng()%0xffffff,n==0,(x==W-1)^(int(n)==corrupt),mask,broken,true);
            }
            emit(42,false,false,true,true,true);
        }
        step(false,{},true);
        // Reset flushes an occupied output register.
        emit(7,false,false,true,true,false);reset();
        emit(9,false,false,true,true,false);step(false,{},true);
    }
    cout<<"PASS "<<W<<"x"<<H<<" pixels checked="<<checked<<" hidden="<<hidden
        <<" fault pixels="<<faults<<" stalled cycles="<<stalls<<" cycles="<<cycles<<"\n";
    d.final();
}
