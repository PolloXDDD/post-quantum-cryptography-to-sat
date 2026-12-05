// C++17. Signed wires carry depth and eight forward test bits.
#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef NDEBUG
#error This experiment requires assertions.
#endif
using namespace std;
using I = int64_t;
using Bytes = vector<unsigned char>;

// Buffered DIMACS syntax and little-endian 32-bit blocks for compact storage.
struct Sink {
    char buffer[1<<16], *p = buffer;
    void flush() {
        size_t n = p-buffer;
        if (fwrite(buffer,1,n,stdout)!=n) throw runtime_error("short write");
        p = buffer;
    }
    void space() { if (p > buffer+sizeof(buffer)-256) flush(); }
    void num(int x) { p=to_chars(p,p+16,x).ptr; *p++=' '; }
    void cl(int a, int b=0, int c=0) {
        num(a); if(b) num(b); if(c) num(c); *p++='0'; *p++='\n';
    }
    void gate(bool x,int z,int a,int b) {
        space();
        if(x) { cl(a,b,-z); cl(a,-b,z); cl(-a,b,z); cl(-a,-b,-z); }
        else { cl(-a,-b,z); cl(a,-z); cl(b,-z); }
    }
    void port(int y,int t,int pin) {
        space(); cl(-y,t); cl(y,-t);
        if(pin!=2) cl(pin?y:-y);
    }
    void word(uint32_t v) {
        space(); for(int j=0;j<4;j++) { *p++=char(v&255); v>>=8; }
    }
    void end() { flush(); if(fflush(stdout)) throw runtime_error("write failure"); }
};
struct Bit {
    int id, d, v;
    Bit operator-() const { return {-id,d,v^255}; }
};
using W = vector<Bit>;
const Bit T{1,0,255}, F{-1,0,0};
struct Stats {
    I i=0,o=0,a=0,x=0,pins=0,d=0;
    I gates() const { return a+x; }
    I vars() const { return 1+i+o+gates(); }
    I clauses() const { return 1+3*a+4*x+2*o+pins; }
    I literals() const { return 1+7*a+12*x+4*o+pins; }
    void header(bool packed) const {
        if(packed) printf("RG1 %lld %lld %lld %lld %lld\n",(long long)i,
            (long long)o,(long long)a,(long long)x,(long long)pins);
        else printf("p cnf %lld %lld\n1 0\n",(long long)vars(),(long long)clauses());
    }
};
struct Net {
    Stats m;
    Sink sink;
    bool small, put, packed;
    array<Bit,256> table{};
    W input,out;
    vector<int> pin;
    Net(int active,int inert,bool tiny,bool write,bool binary)
        : small(tiny),put(write),packed(binary) {
        m.i=tiny?3:active+inert;
        table[0]=F; table[255]=T;
        for(int j=0;j<active;j++) {
            // Full mode keeps every active bit symbolic even on zero tests.
            int v=j==0?170:j==1?204:j==2?240:0;
            Bit b{2+j,0,v};
            input.push_back(tiny && j>=3 ? F:b);
            if(j<3) { table[v]=b; table[v^255]=-b; }
        }
    }
    Bit gate(bool x,Bit a,Bit b) {
        if(abs(a.id)==1) {
            if(x) return a.id>0?-b:b;
            return a.id>0?b:F;
        }
        if(abs(b.id)==1) {
            if(x) return b.id>0?-a:a;
            return b.id>0?a:F;
        }
        if(a.id==b.id) return x?F:a;
        if(a.id==-b.id) return x?T:F;
        int v=x?(a.v^b.v):(a.v&b.v);
        if(small && table[v].id) return table[v];
        (x?m.x:m.a)++;
        assert(m.i+1+m.gates() < (1LL<<30));
        int z=int(m.i+1+m.gates());
        Bit r{z,1+max(a.d,b.d),v};
        if(small) { table[v]=r; table[255^v]=-r; }
        if(put && packed) {
            sink.word(4u*(z-abs(a.id))+2*(a.id<0)+x);
            sink.word(2u*(z-abs(b.id))+(b.id<0));
        } else if(put) sink.gate(x,z,a.id,b.id);
        return r;
    }
    void bind(Bit tap,int target) {
        out.push_back(tap); pin.push_back(target);
        m.d=max(m.d,I(tap.d)); m.o++; m.pins+=target!=2;
    }
    void finish() {
        if(!put) return;
        for(int j=0;j<int(out.size());j++) {
            int y=int(m.i+2+m.gates()+j),t=out[j].id;
            if(packed) {
                sink.word(2u*abs(t)+(t<0)); sink.word(pin[j]);
            } else sink.port(y,t,pin[j]);
        }
        sink.end();
    }
};
inline Net* c;
inline Bit X(Bit a,Bit b) { return c->gate(true,a,b); }
inline Bit A(Bit a,Bit b) { return c->gate(false,a,b); }
inline Bit pick(Bit s,Bit a,Bit b) { return X(b,A(s,X(a,b))); }
inline W cat(W a,const W& b) { a.insert(a.end(),b.begin(),b.end()); return a; }
inline W slice(const W& a,int start,int length) {
    assert(start>=0 && start+length<=int(a.size()));
    return W(a.begin()+start,a.begin()+start+length);
}
inline W fixedbits(int k,int w) {
    W out; for(int j=0;j<w;j++) out.push_back((k>>j)&1?T:F); return out;
}
inline W bytes(const Bytes& b) {
    W out; for(int t:b) out=cat(move(out),fixedbits(t,8)); return out;
}
inline int get(const Bytes& v,int j) { return v.at(j/8)>>(j%8)&1; }
inline W choose(Bit e,W a,const W& b) {
    for(int i=0;i<int(a.size());i++) a[i]=pick(e,a[i],b[i]);
    return a;
}
inline W add(W a,const W& b,bool sub=false,bool keep=false) {
    Bit carry=sub?T:F;
    for(int j=0;j<int(a.size());j++) {
        Bit u=a[j],v=sub?-b[j]:b[j],p=X(u,v);
        a[j]=X(p,carry);
        if(keep || j+1<int(a.size())) {
            Bit gen=A(u,v),prop=A(p,carry); carry=X(gen,prop);
        }
    }
    if(keep) a.push_back(carry);
    return a;
}
