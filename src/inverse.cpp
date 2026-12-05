// Fixed synthetic observations. Full mode never specializes on the test bits.
#include "fixtures.hpp"
#include "hashes.hpp"
#include "lattices.hpp"
#include <iostream>
Stats build(string name,bool tiny,bool put,bool pack,const vector<Test>& tests) {
    int active=name.substr(0,3)=="slh"?128:256;
    int inert=name=="kem_key"?256:name=="slh_key"?128:0;
    Net net(active,inert,tiny,put,pack); c=&net;
    W observed,extra; Bit ready=T;
    auto pk=tests.at(0).pk;
    if(name=="slh_key") observed=slhroot();
    if(name=="slh_r") {
        Bytes tail(18,0); tail.push_back('Q');
        observed=hashbits(cat(c->input,bytes(tail)),16);
    }
    if(name=="kem_key") observed=kem_key(pk);
    if(name=="kem_enc") observed=kem_enc(pk,extra);
    if(name=="dsa_key") observed=dsa_key(pk,ready);
    assert(observed.size()==8*tests[0].observed.size());
    assert(extra.size()==(name=="kem_enc"?256u:0u));
    // Check all public output bits except those specialized on a different rho.
    for(int j=0;tests.size()==8 && j<8;j++) {
        const auto& t=tests[j];
        int begin=name=="kem_key"?768*8:0;
        bool lattice=name=="kem_key" || name=="dsa_key";
        bool same=!lattice || equal(pk.begin()+begin/8,pk.begin()+begin/8+32,
                                     t.pk.begin()+begin/8);
        assert((ready.v>>j)&1);
        for(int i=0;i<int(observed.size());i++)
            if(same || (i>=begin && i<begin+256))
                assert(((observed[i].v>>j)&1)==get(t.observed,i));
        for(int i=0;i<int(extra.size());i++)
            assert(((extra[i].v>>j)&1)==get(t.other,i));
    }
    for(int i=0;i<int(observed.size());i++) c->bind(observed[i],get(tests[0].observed,i));
    for(auto t:extra) c->bind(t,2);
    if(name=="dsa_key") c->bind(ready,1);
    c->finish(); return net.m;
}
int main(int argc,char** argv) {
    if(argc!=4 && argc!=5) {
        cerr<<"inverse {kem_key,kem_enc,dsa_key,slh_key,slh_r} "
              "{tiny,full} {count,cnf,pack,public} [public-folder]\n";
        return 2;
    }
    string name=argv[1],scope=argv[2],mode=argv[3];
    if(name!="kem_key" && name!="kem_enc" && name!="dsa_key" &&
       name!="slh_key" && name!="slh_r") return 2;
    if(scope!="tiny" && scope!="full") return 2;
    if(mode!="count" && mode!="cnf" && mode!="pack" && mode!="public") return 2;
    vector<Test> ts;
    if(argc==5) ts.push_back(published(argv[4],name));
    else for(int j=0;j<8;j++) ts.push_back(fixture(name,j));
    if(mode=="public") {
        printf("pk "); for(auto t:ts[0].pk) printf("%02x",int(t));
        printf("\nobserved "); for(auto t:ts[0].observed) printf("%02x",int(t));
        printf("\n"); return 0;
    }
    bool tiny=scope=="tiny",pack=mode=="pack";
    Stats m=build(name,tiny,false,pack,ts);
    cerr<<name<<","<<scope<<","<<m.i<<","<<m.o<<","<<m.pins<<","<<m.i+m.o
        <<","<<1+m.gates()<<","<<m.vars()<<","<<m.a<<","<<m.x<<","<<m.gates()
        <<","<<m.clauses()<<","<<m.literals()<<","<<m.d<<"\n";
    if(mode!="count") {
        m.header(pack);
        Stats t=build(name,tiny,true,pack,ts);
        assert(m.vars()==t.vars() && m.clauses()==t.clauses() && m.d==t.d);
    }
}
