// Offline data preparation only. Uses upstream's MIT-licensed binpack reader.
#include <algorithm>
#include <string>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <bit>
#include "binpack.h"
using namespace std;
struct Row {
    uint64_t key;
    uint16_t pcs[32];
    int16_t score;
    uint16_t ply;
    uint8_t kw,kb,stm;
    int8_t result;
};
static_assert(sizeof(Row)==80);
uint64_t mix(uint64_t x) {
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
int main(int argc,char**argv){
    if(argc!=6)return 2;
    binpack::CompressedTrainingDataEntryReader input(argv[1],ios::in);
    ofstream out(argv[2],ios::binary), sample(argv[3]);
    auto cap=stoull(argv[4]);
    uint64_t skipped=0, omit=stoull(argv[5]);
    uint64_t total=0, kept=0, bad=0, early=0, tactical=0, extreme=0, invalid=0;
    while(input.hasNext()){
        auto e=input.next(); total++;
        if(e.score==32002 || abs(int(e.result))>1){bad++;continue;}
        if(e.ply<12 || e.pos.rule50Counter()>=80){early++;continue;}
        if(abs(int(e.score))>3000){extreme++;continue;}
        if(e.move.type==chess::MoveType::Promotion || e.move.type==chess::MoveType::EnPassant ||
           e.isCapturingMove() || e.pos.isCheck()){tactical++;continue;}
        if(!e.isValid()){invalid++;continue;}
        Row r{};
        r.stm=chess::ordinal(e.pos.sideToMove());
        r.result=e.result; r.ply=e.ply; r.score=e.score;
        r.kw=r.kb=64;
        int n=0;
        uint64_t h=mix(1234567+r.stm);
        for(int sq=0;sq<64;sq++){
            auto pc=e.pos.pieceAt(chess::Square(sq));
            if(pc==chess::Piece::none())continue;
            int type=chess::ordinal(pc.type())+6*chess::ordinal(pc.color());
            if(type==5)r.kw=sq;
            if(type==11)r.kb=sq;
            if(n>=32 || type>=12)return 3;
            r.pcs[n++]=type*64+sq;
            h^=mix(0x987654321ULL+type*64+sq);
        }
        if(r.kw>=64||r.kb>=64)return 4;
        if(n<=4){extreme++;continue;}
        if(skipped++<omit)continue;
        if(mix(h^0x345abb1ULL)%3!=0)continue;
        fill(r.pcs+n,r.pcs+32,768);
        r.key=mix(h);
        if(kept<3 || kept%65537==0)
            sample<<kept<<'\t'<<e.pos.fen()<<'\t'<<chess::uci::moveToUci(e.pos,e.move)<<'\t'<<e.score<<'\t'<<int(e.result)<<'\n';
        out.write(reinterpret_cast<char*>(&r),sizeof(r));
        if(++kept>=cap)break;
    }
    out.close(); sample.close();
    cout<<total<<" "<<kept<<" "<<bad<<" "<<early<<" "<<extreme<<" "<<tactical<<" "<<invalid<<endl;
    return (!out||!sample||!kept)?5:0;
}
