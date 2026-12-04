"""Boolean expansion of complete FIPS 203 and FIPS 204 forward transforms."""
import argparse
from hashlib import sha256
from pathlib import Path
from circuit import Circuit, definition, modadd, modsub, reduce1
from experiment import verify_dimacs, write_csv, writer


def reverse(i, bits):
    """Reverse exactly bits digits, respecting leading zeros."""
    return int(f"{i:0{bits}b}"[::-1], 2)


def template(q, twiddle=None):
    """Canonicalizer or constant-multiplier butterfly on canonical residues."""
    w = (q-1).bit_length()
    c = Circuit(w if twiddle is None else 2*w)
    if twiddle is None:
        return c, reduce1(c, c.x, q)
    x, y = c.x[:w], c.x[w:]
    t = y
    for digit in bin(twiddle)[3:]:
        t = modadd(c, t, t, q)
        if digit == "1":
            t = modadd(c, t, y, q)
    return c, modadd(c, x, t, q) + modsub(c, x, t, q)


def vectors(n, w, exhaust):
    """All tiny control inputs, or four fixed polynomials for a standard NTT."""
    if exhaust:
        return [[(v >> (j*w)) % (1 << w) for j in range(n)]
                for v in range(1 << (n*w))]
    return [[0]*n, [int(i == 1) for i in range(n)], [(1 << w)-1]*n,
            [(i*i+17*i+3) % (1 << w) for i in range(n)]]


def direct(f, q, root, stride):
    """Dense polynomial evaluation at odd root powers, without butterflies."""
    n = len(f)//stride
    out = []
    for i in range(n):
        r = pow(root, 2*reverse(i, n.bit_length()-1) + 1, q)
        weights = [pow(r, j, q) for j in range(n)]
        for k in range(stride):
            out.append(sum(x*y for x, y in zip(f[k::stride], weights)) % q)
    return out


def line(stream, clause):
    stream.write(" ".join(map(str, clause)) + " 0\n")


class TextAudit:
    """Count syntax and hash the independently serialized ASCII stream."""

    def __init__(self):
        self.clauses = self.literals = self.size = 0
        self.hash = sha256()

    def write(self, text):
        block = text.encode("ascii")
        self.size += len(block)
        self.hash.update(block)
        for row in text.splitlines():
            if not row.startswith("p "):
                assert row.endswith(" 0")
                self.clauses += 1
                self.literals += row.count(" ")


class Expansion:
    """Give each block fresh gate IDs. Connections use signed wire aliases."""

    def __init__(self, nbits, full, stream):
        self.last, self.full, self.stream = nbits+1, full, stream
        self.a, self.x = 0, 0

    def apply(self, c, out, incoming):
        # Per-wire tuple: signed global wire, arrival depth, parallel values.
        ids = [0, 1] + [v[0] for v in incoming]
        dep = [0, 0] + [v[1] for v in incoming]
        val = [0, self.full] + [v[2] for v in incoming]
        for op, a, b in c.gates:
            i, j = abs(a), abs(b)
            u = val[i] if a > 0 else self.full ^ val[i]
            v = val[j] if b > 0 else self.full ^ val[j]
            self.last += 1
            if self.stream:
                left = ids[i]*(1 if a > 0 else -1)
                right = ids[j]*(1 if b > 0 else -1)
                for cl in definition(op, left, right, self.last):
                    line(self.stream, cl)
            ids.append(self.last)
            dep.append(1+max(dep[i], dep[j]))
            if op == "A":
                val.append(u & v)
                self.a += 1
            else:
                val.append(u ^ v)
                self.x += 1
        return [(ids[abs(t)]*(1 if t > 0 else -1), dep[abs(t)],
                 val[abs(t)] if t > 0 else self.full ^ val[abs(t)]) for t in out]


def transform(label, n, q, root, stride, exhaust=False, stream=None):
    """Compile the entire transform, evaluate test columns, and count gates."""
    w, stages = (q-1).bit_length(), (n//stride).bit_length()-1
    assert pow(root, n//stride, q) == q-1
    cases = vectors(n, w, exhaust)
    graph = Expansion(n*w, (1 << len(cases))-1, stream)
    normal, nout = template(q)
    words = []
    for i in range(n):
        bits = [(2+i*w+j, 0, sum(((f[i] >> j) & 1) << v
                                  for v, f in enumerate(cases))) for j in range(w)]
        words.append(graph.apply(normal, nout, bits))
    length, k, butterflies = n//2, 1, 0
    while length >= stride:
        for start in range(0, n, 2*length):
            twist = pow(root, reverse(k, stages), q)
            block, bout = template(q, twist)
            k += 1
            for j in range(start, start+length):
                joined = words[j] + words[j+length]
                pair = graph.apply(block, bout, joined)
                words[j], words[j+length] = pair[:w], pair[w:]
                butterflies += 1
        length //= 2
    expected = [direct(f, q, root, stride) for f in cases]
    for i, bits in enumerate(words):
        for j, (_, _, col) in enumerate(bits):
            assert col == sum(((f[i] >> j) & 1) << v for v, f in enumerate(expected))
    o, a, x = n*w, graph.a, graph.x
    if stream:
        for t, (wire, _, _) in enumerate((s for word in words for s in word), 1):
            line(stream, (-(graph.last+t), wire))
            line(stream, (graph.last+t, -wire))
    return dict(model=label, n=n, q=q, root=root, stride=stride, cases=len(cases),
                butterflies=butterflies, inputs=o, outputs=o, original=2*o,
                auxiliary=1+a+x, variables=2*o+1+a+x, AND=a, XOR=x, gates=a+x,
                clauses=1+3*a+4*x+2*o, literals=1+7*a+12*x+4*o,
                depth=max(d for word in words for _, d, _ in word))


SPECS = [("control2", 2, 5, 2, 1, True), ("control4", 4, 5, 2, 2, True),
         ("ntt203", 256, 3329, 17, 2, False),
         ("ntt204", 256, 8380417, 1753, 1, False)]


def verify_ntt_file(spec, row, path):
    """Read the written clauses and compare their forced outputs to evaluation."""
    name, n, q, root, stride, exhaust = spec
    w = (q-1).bit_length()
    def pack(words):
        return sum(a << (w*j) for j, a in enumerate(words))
    def oracle(t):
        inp = [(t >> (j*w)) % (1 << w) for j in range(n)]
        return pack(direct(inp, q, root, stride))
    inputs = [pack(f) for f in vectors(n,w,exhaust)]
    return verify_dimacs(path, (name,name,n*w,None), row, inputs, oracle)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("."))
    p.add_argument("--emit", choices=["all"] + [s[0] for s in SPECS])
    p.add_argument("--audit-large", action="store_true")
    args = p.parse_args()
    (args.out/"data").mkdir(parents=True, exist_ok=True)
    (args.out/"dimacs").mkdir(parents=True, exist_ok=True)
    rows, audits = [], []
    for spec in SPECS:
        row = transform(*spec)
        rows.append(row)
        if args.emit in ("all", spec[0]) or spec[-1]:
            suffix = ".cnf" if spec[-1] else ".cnf.gz"
            path = args.out/"dimacs"/(spec[0]+suffix)
            with writer(path) as f:
                f.write(f"p cnf {row['variables']} {row['clauses']}\n1 0\n")
                second = transform(*spec, stream=f)
                assert second == row
            verify_ntt_file(spec, row, path)
        if args.audit_large and not spec[-1]:
            audit = TextAudit()
            audit.write(f"p cnf {row['variables']} {row['clauses']}\n1 0\n")
            second = transform(*spec, stream=audit)
            assert second == row
            assert (audit.clauses, audit.literals) == (row["clauses"], row["literals"])
            audits.append(dict(model=spec[0], bytes=audit.size, clauses=audit.clauses,
                               literals=audit.literals, sha256=audit.hash.hexdigest()))
        print(spec[0], row["gates"], "gates; checks passed", flush=True)
    write_csv(args.out/"data"/"ntt.csv", rows)
    if audits:
        write_csv(args.out/"data"/"ntt_audit.csv", audits)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
