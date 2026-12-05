// Fixed public NTT matrices. Keep seed expansion, noise and rounding symbolic.
#pragma once
#include "fixtures.hpp"
#include "hashes.hpp"
using Poly=vector<W>;
inline int q,w,root,stride,p;
inline void setup(bool kem) {
    q=kem?3329:8380417; w=kem?12:23; root=kem?17:1753;
    stride=kem?2:1; p=kem?7:8;
}
inline int power(I a,int k) {
    I y=1;
    for(;k;k>>=1,a=a*a%q) if(k&1) y=y*a%q;
    return int(y);
}
inline int rev(int x) {
    int v=0; for(int j=0;j<p;j++) {v=2*v+(x&1); x>>=1;} return v;
}
inline W K(int a) {return fixedbits(a,w);}
// Conditional reduction; save the comparison when producing quotient digits.
inline W red(W a,Bit* flag=nullptr) {
    W d=add(a,fixedbits(q,int(a.size())),true,true);
    Bit b=d.back(); if(flag) *flag=b;
    d.resize(w); a.resize(w); return choose(b,d,a);
}
inline W sum(const W& a,const W& b) { return red(add(a,b,false,true)); }
inline W diff(const W& a,const W& b) { return sum(a,add(K(q),b,true)); }
inline W times(const W& y,int v) {
    W r=K(0);
    for(int j=w-1;j>=0;j--) {
        r=sum(r,r); if((v>>j)&1) r=sum(r,y);
    }
    return r;
}
// Halving is exact after adding q for odd residues.
inline W half(const W& t) {
    return slice(add(t,choose(t[0],K(q),K(0)),false,true),1,w);
}
inline Poly transform(Poly a,bool inverse=false) {
    for(int j=0;j<p;j++) {
        int h=1<<(inverse?p-1-j:j), r=int(a.size())/(2*h);
        for(int b=0;b<h;b++) {
            int twist=power(root,rev(h+b));
            if(inverse) twist=power(2*twist%q,q-2);
            for(int i=2*r*b;i<2*r*b+r;i++) {
                W x=a[i],y=a[i+r];
                if(inverse) {
                    a[i]=half(sum(x,y)); a[i+r]=times(diff(x,y),twist);
                } else {
                    W t=times(y,twist); a[i]=sum(x,t); a[i+r]=diff(x,t);
                }
            }
        }
    }
    return a;
}
inline Poly pluspoly(Poly a,const Poly& b) {
    for(int i=0;i<256;i++) a[i]=sum(a[i],b[i]);
    return a;
}
inline Poly mul(const vector<int>& a,const Poly& y) {
    Poly v(256);
    for(int i=0;i<256;i+=stride) {
        v[i]=times(y[i],a[i]);
        if(stride==2) {
            int r=power(root,2*rev(i/2)+1);
            W t=times(y[i+1],a[i+1]*r%q);
            v[i]=sum(v[i],t);
            W l=times(y[i],a[i+1]), h=times(y[i+1],a[i]);
            v[i+1]=sum(l,h);
        }
    }
    return v;
}
// FIPS 203 centered binomial samples. Each popcount fits in two bits.
inline Poly cbd(const W& seed,int nonce,int eta) {
    W b=hashbits(cat(seed,fixedbits(nonce,8)),64*eta); Poly out;
    for(int i=0;i<256;i++) {
        W pos(2,F),neg(2,F);
        for(int j=0;j<eta;j++) {
            pos=add(pos,{b[2*i*eta+j],F});
            neg=add(neg,{b[(2*i+1)*eta+j],F});
        }
        pos.resize(w,F); neg.resize(w,F); out.push_back(diff(pos,neg));
    }
    return out;
}
inline W flatten(const Poly& a) {
    W v; for(const auto& x:a) v=cat(move(v),x); return v;
}
inline W kem_key(const Bytes& pk) {
    setup(true); Bytes rho(pk.end()-32,pk.end());
    W g=hashbits(cat(c->input,fixedbits(2,8)),64,72,6);
    W sig=slice(g,256,256), out;
    Poly s[2];
    for(int i=0;i<2;i++) s[i]=transform(cbd(sig,i,3));
    for(int i=0;i<2;i++) {
        Poly t=transform(cbd(sig,i+2,3));
        for(int j=0;j<2;j++) t=pluspoly(t,mul(matrix(rho,i,j,true),s[j]));
        out=cat(move(out),flatten(t));
    }
    return cat(out,slice(g,0,256));  // rho is checked by the final pins
}
inline W compress(W x,int d) {
    W out(d,F);
    for(int j=d-1;j>=0;j--) x=red(cat(W{F},x),&out[j]);
    Bit high=add(x,K((q+1)/2),true,true).back();
    W round(d,F); round[0]=high; return add(out,round);
}
inline W kem_enc(const Bytes& pk,W& extra) {
    setup(true); Bytes rho(pk.end()-32,pk.end());
    W g=hashbits(cat(c->input,bytes(Hpk(pk))),64,72,6);
    W coins=slice(g,256,256),out; extra=slice(g,0,256);
    Poly y[2];
    for(int j=0;j<2;j++) y[j]=transform(cbd(coins,j,3));
    for(int i=0;i<=2;i++) {
        Poly u(256,K(0));
        for(int j=0;j<2;j++) {
            vector<int> a(256,0);
            if(i!=2) a=matrix(rho,j,i,true);
            else for(int k=0;k<256;k++) for(int b=0;b<12;b++)
                a[k]|=get(pk,(256*j+k)*12+b)<<b;
            u=pluspoly(u,mul(a,y[j]));
        }
        u=transform(u,true);
        u=pluspoly(u,cbd(coins,2+i,2));
        for(int k=0;k<256;k++) {
            if(i==2) u[k]=sum(u[k],choose(c->input[k],K((q+1)/2),K(0)));
            out=cat(move(out),compress(u[k],i==2?4:10));
        }
    }
    return out;
}

// Compact a candidate interval into valid three-bit digits and trailing zeros.
struct Chunk { W count; vector<W> digits; };
inline Chunk compact(const W& data,int first,int len) {
    if(len==1) {
        W v=slice(data,4*first,4);
        Bit ok=-A(A(A(v[0],v[1]),v[2]),v[3]);
        // v mod 5: subtract 10 once and 5 once. Invalid 15 maps to 0.
        for(int j:{10,5}) {
            W d=add(v,fixedbits(j,4),true,true);
            v=choose(d.back(),slice(d,0,4),v);
        }
        return {{ok},{slice(v,0,3)}};
    }
    int h=len/2;
    Chunk l=compact(data,first,h),r=compact(data,first+h,h);
    r.digits.resize(len,W(3,F));
    // Shift the right sequence by the variable length of the left sequence.
    for(int b=0;b<int(l.count.size());b++)
        for(int i=len-1;i>=0;i--) {
            W s=i<(1<<b)?W(3,F):r.digits[i-(1<<b)];
            r.digits[i]=choose(l.count[b],s,r.digits[i]);
        }
    for(int i=0;i<h;i++) for(int j=0;j<3;j++)
        r.digits[i][j]=X(r.digits[i][j],l.digits[i][j]);
    r.count=add(l.count,r.count,false,true);
    return r;
}
inline Poly bounded(const W& seed,int nonce,Bit& ready) {
    // Exactly 1024 nibbles per polynomial, eta=2. Fail closed on exhaustion.
    W b=hashbits(cat(seed,fixedbits(nonce,16)),512);
    Chunk s=compact(b,0,1024);
    ready=A(ready,-A(A(-s.count[8],-s.count[9]),-s.count[10]));
    Poly out;
    for(int i=0;i<256;i++) {
        s.digits[i].resize(w,F);
        out.push_back(diff(K(2),s.digits[i]));
    }
    return out;
}
inline W dsa_key(const Bytes& pk,Bit& ready) {
    setup(false); Bytes rho(pk.begin(),pk.begin()+32);
    W g=hashbits(cat(c->input,bytes({4,4})),128);
    W sig=slice(g,256,512),out=slice(g,0,256);
    Poly s[4];
    for(int i=0;i<4;i++) s[i]=transform(bounded(sig,i,ready));
    for(int i=0;i<4;i++) {
        Poly t(256,K(0));
        for(int j=0;j<4;j++) t=pluspoly(t,mul(matrix(rho,i,j,false),s[j]));
        t=transform(t,true);
        t=pluspoly(t,bounded(sig,i+4,ready));
        for(auto u:t) out=cat(move(out),slice(add(u,K(4095)),13,10));
    }
    return out;
}
