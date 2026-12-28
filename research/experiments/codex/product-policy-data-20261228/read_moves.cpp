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

// Convert standard castling from king-to-rook to the ordinary king move.
int move_id(const chess::Move &m) {
    const int f=chess::ordinal(m.from);
    int t=chess::ordinal(m.to);
    if (m.type==chess::MoveType::Castle)
        t=f+(t>f?2:-2);
    return f+64*t;
}
int main(int argc,char**argv){
    if(argc!=7)return 2;
    binpack::CompressedTrainingDataEntryReader input(argv[1],ios::in);
    ifstream prior(argv[2],ios::binary), mask(argv[3],ios::binary);
    ofstream out(argv[4],ios::binary);
    const int cap=stoi(argv[5]), target=stoi(argv[6]);
    int total=0, kept=0, selected=0, forced=0, wide=0;
    while(input.hasNext()){
        auto e=input.next(); total++;
        if(e.score==32002 || abs(int(e.result))>1)continue;
        if(e.ply<12 || e.pos.rule50Counter()>=80 || abs(int(e.score))>3000)continue;
        if(e.move.type==chess::MoveType::Promotion || e.move.type==chess::MoveType::EnPassant ||
           e.isCapturingMove() || e.pos.isCheck())continue;
        if(!e.isValid())return 3;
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
        if(n<=4)continue;
        fill(r.pcs+n,r.pcs+32,768);
        r.key=mix(h);
        Row ref{};
        if(!prior.read(reinterpret_cast<char*>(&ref),sizeof(ref)) ||
           r.key!=ref.key || r.kw!=ref.kw || r.kb!=ref.kb || r.score!=ref.score ||
           r.result!=ref.result || r.ply!=ref.ply || r.stm!=ref.stm ||
           !equal(r.pcs,r.pcs+32,ref.pcs))return 5;
        int take=mask.get();
        if(take!=0 && take!=1)return 6;
        if(take){
            uint16_t ids[64]{};
            int answer=move_id(e.move), cnt=1, hit=0;
            if(!answer || answer>=4096)return 7;
            ids[0]=answer;
            chess::movegen::forEachLegalMove(e.pos,[&](chess::Move m){
                if(m.type==chess::MoveType::Promotion || m.type==chess::MoveType::EnPassant)return;
                if(m.type!=chess::MoveType::Castle && e.pos.pieceAt(m.to)!=chess::Piece::none())return;
                int mid=move_id(m);
                if(mid==answer){ hit++;return; }
                if(cnt<64)ids[cnt]=mid;
                cnt++;
            });
            if(hit!=1)return 8;
            if(cnt>64){wide++; fill(ids,ids+64,0);}
            if(cnt==1)forced++;
            out.write(reinterpret_cast<char*>(ids),sizeof(ids));
            selected++;
        }
        if(++kept>=cap)break;
    }
    out.close();
    cout<<total<<" "<<kept<<" "<<selected<<" "<<forced<<" "<<wide<<endl;
    if(!out || cap!=kept || selected!=target || prior.peek()!=EOF || mask.peek()!=EOF)return 9;
    return 0;
}
