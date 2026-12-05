// Separate synthetic public data from independent forward-vector generation.
#pragma once
#include "emit.hpp"
#include <openssl/evp.h>
#include <openssl/params.h>
#include <openssl/err.h>
inline void must(bool ok) {
    if(!ok) { ERR_print_errors_fp(stderr); throw runtime_error("OpenSSL fixture"); }
}
struct Test { Bytes pk, observed, other; };
inline Test fixture(string name,int j) {
    bool kem=name=="kem_key" || name=="kem_enc";
    bool dsa=name=="dsa_key";
    const char* alg=kem?"ML-KEM-512":dsa?"ML-DSA-44":"SLH-DSA-SHAKE-128f";
    Bytes seed(kem?64:dsa?32:48,0);
    if(name!="kem_enc") seed[name=="slh_r"?16:0]=j;
    auto g=EVP_PKEY_CTX_new_from_name(nullptr,alg,nullptr);
    must(g && EVP_PKEY_keygen_init(g)>0);
    OSSL_PARAM test[]={OSSL_PARAM_construct_octet_string("seed",seed.data(),seed.size()),
                       OSSL_PARAM_construct_end()};
    must(EVP_PKEY_CTX_set_params(g,test)>0);
    EVP_PKEY* key=nullptr;
    must(EVP_PKEY_generate(g,&key)>0); EVP_PKEY_CTX_free(g);
    size_t n=kem?800:dsa?1312:32, got=0;
    Test t; t.pk.resize(n);
    must(EVP_PKEY_get_octet_string_param(key,"pub",t.pk.data(),n,&got)>0 && got==n);
    t.observed=t.pk;
    if(name=="kem_enc") {
        Bytes coin(32,0); coin[0]=j;
        OSSL_PARAM p[]={OSSL_PARAM_construct_octet_string("ikme",coin.data(),32),
                        OSSL_PARAM_construct_end()};
        auto e=EVP_PKEY_CTX_new_from_pkey(nullptr,key,nullptr);
        must(e && EVP_PKEY_encapsulate_init(e,p)>0);
        size_t a=768,b=32; t.observed.resize(a); t.other.resize(b);
        must(EVP_PKEY_encapsulate(e,t.observed.data(),&a,t.other.data(),&b)>0);
        must(a==768 && b==32); EVP_PKEY_CTX_free(e);
    }
    if(name=="slh_key") t.observed.erase(t.observed.begin(),t.observed.begin()+16);
    if(name=="slh_r") {
        int one=1;
        OSSL_PARAM p[]={OSSL_PARAM_construct_int("deterministic",&one),
                        OSSL_PARAM_construct_end()};
        auto e=EVP_MD_CTX_new(); must(e);
        must(EVP_DigestSignInit_ex(e,nullptr,nullptr,nullptr,nullptr,key,p)>0);
        size_t len=17088; Bytes sig(len); unsigned char msg='Q';
        must(EVP_DigestSign(e,sig.data(),&len,&msg,1)>0 && len==sig.size());
        EVP_MD_CTX_free(e);
        t.observed.assign(sig.begin(),sig.begin()+16);
    }
    EVP_PKEY_free(key); return t;
}
// Public constants are specialized from the observed public key.
inline Bytes Hpk(const Bytes& p) {
    Bytes h(32); unsigned int n;
    must(EVP_Digest(p.data(),p.size(),h.data(),&n,EVP_sha3_256(),nullptr)>0);
    assert(n==32); return h;
}
inline vector<int> matrix(const Bytes& rho,int row,int col,bool kem) {
    Bytes in=rho,bytes(4095); in.push_back(col); in.push_back(row);
    auto e=EVP_MD_CTX_new(); must(e);
    must(EVP_DigestInit_ex(e,EVP_shake128(),nullptr)>0);
    must(EVP_DigestUpdate(e,in.data(),in.size())>0);
    must(EVP_DigestFinalXOF(e,bytes.data(),bytes.size())>0); EVP_MD_CTX_free(e);
    vector<int> a;
    for(size_t j=0;j<bytes.size() && a.size()<256;j+=3) {
        int v=bytes[j]+256*bytes[j+1]+65536*bytes[j+2];
        if(kem) {
            if((v&4095)<3329) a.push_back(v&4095);
            if((v>>12)<3329) a.push_back(v>>12);
        } else if((v&8388607)<8380417) a.push_back(v&8388607);
    }
    assert(a.size()>=256); a.resize(256); return a;
}

// The public-only path reads a named synthetic fixture, with no seed or oracle.
#include <fstream>
#include <map>
#include <sstream>
inline Test published(string base,string name) {
    const map<string,string> sums={
        {"dsa_key",
         "04d58e9f5a83bc43c0144baa1153b8268fb5a740171207835509c9145ce8151a"},
        {"kem_enc",
         "ab0bc88ede07c1ef23649575e8296207d89a2c2cc35bacd6713ef9008ae833ec"},
        {"kem_key",
         "cdb53be1edbb437222459039a01a812c86220e0ab731f77c6bb03625c6cba0ed"},
        {"slh_key",
         "2e1db51647257aee376a2d92918c0ce524dbd29616a7e5ffa28dab4eb9546556"},
        {"slh_r",
         "4f22e32a334b4b0bd267db8c057e194abe00ebd6e8630755ce815c54d4655911"},
    };
    ifstream f(base+"/"+name+".public",ios::binary);
    if(!f) throw runtime_error("missing fixture");
    string raw((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    auto hex=[](string s) {
        Bytes v;
        for(size_t j=0;j<s.size();j+=2) v.push_back(stoi(s.substr(j,2),nullptr,16));
        return v;
    };
    if(Hpk(Bytes(raw.begin(),raw.end()))!=hex(sums.at(name)))
        throw runtime_error("not the published synthetic fixture");
    istringstream in(raw); string a,b,x,y;
    in>>a>>x>>b>>y; assert(a=="pk" && b=="observed");
    return {hex(x),hex(y),{}};
}
