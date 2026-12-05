// Decode relative gate records into ordinary pinned DIMACS. No crypto library.
#include "emit.hpp"
uint32_t word() {
    unsigned char b[4]; if(fread(b,1,4,stdin)!=4) throw runtime_error("truncated");
    return b[0]+256u*b[1]+65536u*b[2]+16777216u*b[3];
}
int signed_id(int id,int neg,int last) {
    if(id<1 || id>last) throw runtime_error("invalid edge");
    return neg?-id:id;
}
int main() {
    long long i,o,a,x,h;
    if(scanf("RG1 %lld %lld %lld %lld %lld",&i,&o,&a,&x,&h)!=5 ||
       getchar()!='\n') return 1;
    for(auto t:{i,o,a,x,h}) if(t<0 || t>=(1LL<<30)) return 1;
    Stats m{i,o,a,x,h};
    if(m.vars()>=(1LL<<30) || h>o) return 1;
    m.header(false); Sink sink; int z=int(i+1);
    for(I j=0;j<m.gates();j++) {
        ++z;
        uint32_t u=word(),v=word();
        int lhs=signed_id(z-int(u>>2),u&2,z-1);
        int rhs=signed_id(z-int(v>>1),v&1,z-1);
        if(u&1) --x; else --a;
        sink.gate(u&1,z,lhs,rhs);
    }
    for(int j=1;j<=o;j++) {
        uint32_t u=word(),v=word();
        int t=signed_id(int(u>>1),u&1,z);
        if(v>2) return 1;
        h-=v!=2; sink.port(z+j,t,int(v));
    }
    if(a || x || h || getchar()!=EOF || ferror(stdin)) return 1;
    sink.end();
}
