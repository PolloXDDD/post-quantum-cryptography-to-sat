// Falcon-512 algebraic basis predicate. This is not a key-generation circuit.
#include "lattices.hpp"
#include <iostream>
#ifdef TEST_FALCON
extern "C" void test_falcon(int8_t*,uint16_t*);
#endif
using Matrix=array<Poly,4>;
inline Bit all(W u) {
    while(u.size()>1) {
        W v; for(size_t i=1;i<u.size();i+=2) v.push_back(A(u[i-1],u[i]));
        if(u.size()%2) v.push_back(u.back());
        u=move(v);
    }
    return u.at(0);
}
inline Bit eq(const W& a,const W& b) {
    W v; for(size_t j=0;j<a.size();j++) v.push_back(-X(a[j],b[j]));
    return all(v);
}
// Evaluate each signed polynomial at the 512 roots of T^512+1.
inline Poly image(const Poly& f) {
    Poly x;
    for(W u:f) {
        int t=1<<(u.size()-1);
        W hi=choose(u.back(),K(q-t),K(0));
        u.pop_back(); u.resize(w,F); x.push_back(add(u,hi));
    }
    return transform(x);
}
inline W variable_product(const W& a,const W& b) {
    W r=K(0);
    for(int i=w-1;i>=0;i--) {
        r=sum(r,r);
        r=sum(r,choose(b[i],a,K(0)));
    }
    return r;
}
inline W square6(W a) {
    W u=choose(a[5],add(W(6,F),a,true),a),r(21,F);
    for(int i=0;i<6;i++) {
        W row(21,F); for(int j=0;j<6;j++) row[i+j]=A(u[i],u[j]);
        r=add(r,row);
    }
    return r;
}
inline void field(int modulus,int bits,int zeta) {
    q=modulus; w=bits; root=zeta; stride=1; p=9;
    assert(power(root,512)==q-1);
}
Bit relation(const vector<int>& h) {
    Matrix f; W checks; Poly norm; int offset=0;
    for(int j=0;j<4;j++) for(int i=0;i<512;i++) {
        int b=j<2?6:8;
        W v=slice(c->input,offset,b); offset+=b;
        checks.push_back(-eq(v,fixedbits(1<<(b-1),b)));
        if(j<2) norm.push_back(square6(v));
        f[j].push_back(v);
    }
    for(int n=1024;n>1;n/=2)
        for(int i=0;i<n/2;i++) norm[i]=add(norm[2*i],norm[2*i+1]);
    checks.push_back(add(fixedbits(16822,21),norm[0],true,true).back());
    field(12289,14,49);
    Poly a=image(f[0]),b=image(f[1]);
    for(int i=0;i<512;i++) {
        int z=power(root,2*rev(i)+1),t=0;
        for(int j=511;j>=0;j--) t=(t*z+h[j])%q;
        checks.push_back(-eq(a[i],K(0)));
        checks.push_back(eq(times(a[i],t),b[i]));
    }
    field(8380417,23,10730);
    for(auto& v:f) v=image(v);
    for(int i=0;i<512;i++) {
        W lhs=variable_product(f[0][i],f[3][i]);
        W rhs=variable_product(f[1][i],f[2][i]);
        checks.push_back(eq(lhs,sum(rhs,K(12289))));
    }
    return all(checks);
}
Stats run(const vector<int>& h,bool emit,bool packed) {
    Net net(512*(6+6+8+8),0,false,emit,packed); c=&net;
#ifdef TEST_FALCON
    // Four ring rotations preserve the equations. Flipping G[0] breaks them.
    int8_t t[2048]; uint16_t pub[512]; test_falcon(t,pub);
    assert(equal(h.begin(),h.end(),pub));
    for(auto& bit:c->input) bit.v=0;
    for(int j=0;j<8;j++) {
        int id=0;
        for(int k=0;k<4;k++) for(int i=0;i<512;i++) {
            int pos=i+(k<2?-(j%4):j%4);
            int u=t[512*k+(pos+512)%512]*((pos<0 || pos>=512)?-1:1);
            unsigned x=unsigned(u);
            if(j>=4 && k==3 && i==0) x^=1;
            for(int l=0;l<(k<2?6:8);l++) c->input[id++].v|=((x>>l)&1)<<j;
        }
    }
#endif
    Bit ok=relation(h);
#ifdef TEST_FALCON
    assert(ok.v==15);
#endif
    net.bind(ok,1); net.finish(); return net.m;
}
int main(int argc,char** argv) {
    if(argc!=3) return 2;
    string mode=argv[1];
#ifdef TEST_FALCON
    if(mode=="public") {
        int8_t t[2048]; uint16_t pub[512]; test_falcon(t,pub);
        for(int j:pub) cout<<j<<"\n";
        return 0;
    }
#endif
    if(mode!="cnf" && mode!="pack" && mode!="count") return 2;
    ifstream f(string(argv[2])+"/falcon512.public",ios::binary);
    string raw((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    string sum;
    for(int j:Hpk(Bytes(raw.begin(),raw.end()))) {
        char s[3]; snprintf(s,sizeof(s),"%02x",j); sum+=s;
    }
    assert(sum=="9200faa8f45d0f16211f6ba28a463c7197f8a749cdbbf685bdfdbf7c510c9758");
    vector<int> h(512); istringstream buf(raw);
    for(int& t:h) {buf>>t; assert(buf && t>=0 && t<12289);}
    bool pack=mode=="pack";
    Stats m=run(h,false,pack);
    cerr<<"falcon512,basis,"<<m.i<<",1,1,"<<m.i+1<<","<<1+m.gates()
        <<","<<m.vars()<<","<<m.a<<","<<m.x<<","<<m.gates()<<","<<m.clauses()
        <<","<<m.literals()<<","<<m.d<<"\n";
    if(mode!="count") {
        m.header(pack); Stats b=run(h,true,pack);
        assert(b.gates()==m.gates() && b.clauses()==m.clauses());
    }
}
