"""Degree-two Falcon-lineage basis predicate, exclusively a small model."""
import argparse
import tempfile
from pathlib import Path
from circuit import Circuit, ONE, ZERO, const, plus, minus
from experiment import verify_dimacs, write_csv
from audit import measure, COLUMNS


def lift(x):
    """Integer represented by two two's-complement bits."""
    return (x & 1) - (x & 2)


def table(c, a, b, rule):
    """Shannon expansion on four wires of a public local predicate."""
    row = [ONE if rule(lift(j), lift(j >> 2)) else ZERO for j in range(16)]
    for t in a+b:
        row = [c.mux(t, r, l) for l, r in zip(row[::2], row[1::2])]
    return row[0]


def pair(c, u, v):
    """Product in Z[T]/(T^2+1), using 6-bit signed coefficient arithmetic."""
    def times(a,b):
        extended = a + [a[1]]*4
        lo = [c.land(x,b[0]) for x in extended]
        hi = [ZERO] + [c.land(x,b[1]) for x in extended[:5]]
        return minus(c,lo,hi)
    return [minus(c,times(u[0],v[0]),times(u[1],v[1])),
            plus(c,times(u[0],v[1]),times(u[1],v[0]))]


def construct():
    """Expose f,g,F,G in that order. All eight coefficients are unknown."""
    c = Circuit(16)
    f,g,F,G = [[c.x[j:j+2],c.x[j+2:j+4]] for j in range(0,16,4)]
    rules = [table(c,*f,lambda a,b: (a*a+b*b)%5 != 0)]
    for u,v in zip(f,g):
        rules.append(table(c,u,v,lambda a,b: (3*a-b)%5 == 0))
    for u,v,k in zip(pair(c,f,G),pair(c,g,F),(5,0)):
        rules += [b if t==ONE else -b for b,t in zip(minus(c,u,v),const(k,6))]
    ok = ONE
    for v in rules:
        ok = c.land(ok,v)
    return c,[ok]


def oracle(t):
    """Independent integer determinant and modular checks."""
    a,b,d,e,u,v,r,s = [lift(t>>(2*i)) for i in range(8)]
    unit = (a+2*b)%5 != 0 and (a-2*b)%5 != 0
    public = (3*a-d)%5 == (3*b-e)%5 == 0
    det = (a*r-b*s-d*u+e*v, a*s+b*r-d*v-e*u)
    return int(unit and public and det==(5,0))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("inverse"))
    d = p.parse_args().out
    d.mkdir(parents=True,exist_ok=True)
    c,out = construct()
    m = c.stats(out)
    assert oracle(2 + (3 << 4) + (1 << 8) + (2 << 12)) == 1
    # Exhaust the unpinned Boolean output. Pinning retains precisely true rows.
    with tempfile.TemporaryDirectory() as t:
        path = Path(t)/"test.cnf"
        with path.open("w",encoding="ascii") as f:
            c.dimacs(out,f)
        assert verify_dimacs(path,("Falcon","basis",16,None),m,range(65536),oracle)==65536
    m["clauses"] += 1
    m["literals"] += 1
    dst = d/"falcon_basis.cnf"
    with dst.open("w",encoding="ascii",newline="\n") as f:
        f.write(f"p cnf {m['variables']} {m['clauses']}\n")
        for cl in c.clauses(out):
            f.write(" ".join(map(str,cl))+" 0\n")
        f.write(f"{m['variables']} 0\n")
    with dst.open("rb") as f:
        v,clauses,lits,n,h = measure(f)
    assert (v,clauses,lits) == (m["variables"],m["clauses"],m["literals"])
    m.update(model="falcon_basis",scope="toy",pins=1,bytes=n,sha256=h)
    write_csv(d/"basis.csv",[{k:m[k] for k in COLUMNS}])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
