// Offline only, MIT binpack headers and original local decoder adaptations.
#include <algorithm>
#include <array>
#include <cstdint>
#include <bit>
#include <fstream>
#include <iostream>
#include "binpack.h"
using namespace std;
struct Row {
    uint16_t psq[32];
    uint16_t moves[64];
};
static_assert(sizeof(Row)==192);
uint64_t mix(uint64_t x){
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
int main(int argc,char** argv){
    if(argc!=5)return 2;
    binpack::CompressedTrainingDataEntryReader src(argv[1],ios::in);
    ofstream out(argv[2],ios::binary),verify(argv[3]);
    size_t n=stoull(argv[4]),seen=0,kept=0,bad=0;
    bool valid=n<100000;
    while(src.hasNext() && kept<n){
        auto e=src.next();++seen;
        if(abs(int(e.score))>1400 || e.ply<12 || e.pos.rule50Counter()>=80 || abs(int(e.result))>1 ||
            e.move.type==chess::MoveType::Promotion || e.move.type==chess::MoveType::EnPassant ||
            e.isCapturingMove() || e.pos.isCheck() || !e.isValid())continue;
        Row r{};
        int q=0,flip=chess::ordinal(e.pos.sideToMove())*56;
        uint64_t h=0;
        for(int i=0;i<64;i++){
            auto pc=e.pos.pieceAt(chess::Square(i^flip));
            if(pc==chess::Piece::none())continue;
            if(q>=32)return 3;
            int f=64*(chess::ordinal(pc.type())+6*int(pc.color()!=e.pos.sideToMove()))+i;
            h^=mix(1234+f);
            r.psq[q++]=f;
        }
        if(q<14 || (mix(h)%32==0)!=valid)continue;
        fill(r.psq+q,r.psq+32,768);
        auto action=[&](chess::Move m){
            int fr=chess::ordinal(m.from)^flip,to=chess::ordinal(m.to)^flip;
            int p=chess::ordinal(e.pos.pieceAt(m.from).type());
            if(m.type==chess::MoveType::Castle)to=to>fr?6:2;
            return (p*64+fr)*64+to;
        };
        int a=action(e.move);
        int j=1,hit=0;
        r.moves[0]=a;
        chess::movegen::forEachLegalMove(e.pos,[&](chess::Move m){
            if(m.type==chess::MoveType::Promotion || m.type==chess::MoveType::EnPassant)return;
            if(m.type!=chess::MoveType::Castle && e.pos.pieceAt(m.to)!=chess::Piece::none())return;
            if(m==e.move){hit++;return;}
            if(j<64)r.moves[j]=action(m);
            j++;
        });
        if(hit!=1){bad++;continue;}
        if(j>64||j<2)continue;
        if(kept%8192==0)verify<<kept<<'\t'<<e.pos.fen()<<'\t'<<chess::uci::moveToUci(e.pos,e.move)<<'\n';
        out.write(reinterpret_cast<char*>(&r),sizeof(r));
        kept++;
    }
    out.close();verify.close();
    cout<<seen<<" "<<kept<<" "<<bad<<endl;
    return kept==n && !bad && out && verify ? 0 : 4;
}
