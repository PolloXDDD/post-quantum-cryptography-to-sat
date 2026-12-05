// FIPS 202 round. Compute the round constants from the eight-bit LFSR.
#pragma once
#include "emit.hpp"
inline int at(int x,int y,int z) { return 64*(5*(y%5)+x%5)+(z%64); }
inline void perm(W& a) {
    const int r[5][5]={{0,36,3,41,18},{1,44,10,45,2},{62,6,43,15,61},
                        {28,55,25,21,56},{27,20,39,8,14}};
    Bit h[5][64],b[1600]; uint8_t l=1;
    for(int j=0;j<24;j++) {
        for(int x=0;x<5;x++) for(int z=0;z<64;z++) {
            Bit p=X(a[at(x,0,z)],a[at(x,1,z)]);
            Bit q=X(a[at(x,2,z)],a[at(x,3,z)]);
            h[x][z]=X(X(p,q),a[at(x,4,z)]);
        }
        for(int x=0;x<5;x++) for(int z=0;z<64;z++) {
            Bit d=X(h[(x+4)%5][z],h[(x+1)%5][(z+63)%64]);
            for(int y=0;y<5;y++)
                b[at(y,2*x+3*y,z+r[x][y])]=X(d,a[at(x,y,z)]);
        }
        for(int x=0;x<5;x++) for(int y=0;y<5;y++) for(int z=0;z<64;z++)
            a[at(x,y,z)]=X(b[at(x,y,z)],A(-b[at(x+1,y,z)],b[at(x+2,y,z)]));
        for(int i=0;i<7;i++) {
            if(l&1) a[(1<<i)-1]=-a[(1<<i)-1];
            l=uint8_t((l<<1)^((l&128)?0x71:0));
        }
    }
}
// Default SHAKE256. SHA3-512 uses rate 72 and the delimiter 6.
inline W hashbits(W msg,int n,int rate=136,int suffix=31) {
    assert(msg.size()%8==0);
    msg=cat(move(msg),fixedbits(suffix,8));
    int r=8*rate;
    msg.resize(((msg.size()+r-1)/r)*r,F); msg.back()=-msg.back();
    W a(1600,F),out;
    for(int j=0;j<int(msg.size());j+=r) {
        for(int i=0;i<r;i++) a[i]=X(a[i],msg[j+i]);
        perm(a);
    }
    for(int j=0;j<n*8;j+=r) {
        if(j) perm(a);
        out=cat(move(out),slice(a,0,min(n*8-j,r)));
    }
    return out;
}
// SLH-DSA-SHAKE-128f. Fixed all-zero public seed, top layer 21, tree 0.
inline W addressed(int kind,int pair,int chain,int step,const W& v) {
    Bytes p(16,0);
    for(int k:{21,0,0,0,kind,pair,chain,step})
        for(int s:{24,16,8,0}) p.push_back((k>>s)&255);
    return hashbits(cat(bytes(p),v),16);
}
inline W slhroot() {
    vector<W> level;
    for(int leaf=0;leaf<8;leaf++) {
        W ends;
        for(int chain=0;chain<35;chain++) {
            W b=addressed(5,leaf,chain,0,c->input);
            for(int t=0;t<15;t++) b=addressed(0,leaf,chain,t,b);
            ends=cat(move(ends),b);
        }
        level.push_back(addressed(1,leaf,0,0,ends));
    }
    for(int h=1;h<=3;h++) {
        for(int j=0;j<(8>>h);j++)
            level[j]=addressed(2,0,h,j,cat(level[2*j],level[2*j+1]));
    }
    return level[0];
}
