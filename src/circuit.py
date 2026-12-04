"""Boolean DAG, signed edges, full gate definitions and little-endian words."""
from collections import Counter

ONE, ZERO = 1, -1


def definition(op, a, b, z):
    """Local equivalence for an AND or XOR, returned as signed clauses."""
    if op == "A":
        return ((-a, -b, z), (a, -z), (b, -z))
    assert op == "X"
    return ((a, b, -z), (a, -b, z), (-a, b, z), (-a, -b, -z))


class Circuit:
    """Wire 1 is pinned true. Inputs start at 2. Negative wires complement."""

    def __init__(self, inputs, mode="share"):
        assert mode in ("raw", "fold", "share")
        self.inputs, self.mode = inputs, mode
        self.x = list(range(2, inputs + 2))
        self.gates, self.memo = [], {}
        self.depth = [0] * (inputs + 2)

    def gate(self, op, a, b):
        """Optionally fold logic identities and share identical expressions."""
        assert op in ("A", "X")
        if self.mode != "raw":
            if op == "A":
                if a == ZERO or b == ZERO or a == -b:
                    return ZERO
                if a == ONE or a == b:
                    return b
                if b == ONE:
                    return a
            else:
                if a == b or a == -b:
                    return ZERO if a == b else ONE
                if abs(a) == 1:
                    return -b if a == ONE else b
                if abs(b) == 1:
                    return -a if b == ONE else a
        key = (op, min(a, b), max(a, b))
        if self.mode == "share" and key in self.memo:
            return self.memo[key]
        z = len(self.depth)
        self.gates.append(key)
        self.depth.append(1 + max(self.depth[abs(a)], self.depth[abs(b)]))
        if self.mode == "share":
            self.memo[key] = z
        return z

    def xor(self, a, b):
        return self.gate("X", a, b)

    def land(self, a, b):
        return self.gate("A", a, b)

    def mux(self, s, yes, no):
        """Return yes when s is true, otherwise no."""
        return self.xor(no, self.land(s, self.xor(no, yes)))

    def parity(self, terms):
        """Balanced sum; an empty parity is zero."""
        row = list(terms)
        while len(row) > 1:
            pairs = [self.xor(a, b) for a, b in zip(row[::2], row[1::2])]
            row = pairs + (row[-1:] if len(row) % 2 else [])
        return row[0] if row else ZERO

    def stats(self, outputs):
        """Count all allocated gates and separate original from internal bits."""
        count = Counter(op for op, _, _ in self.gates)
        a, x, o = count["A"], count["X"], len(outputs)
        g = a + x
        return dict(inputs=self.inputs, outputs=o, original=self.inputs + o,
                    auxiliary=1 + g, variables=self.inputs + o + 1 + g,
                    AND=a, XOR=x, gates=g, clauses=1 + 3*a + 4*x + 2*o,
                    literals=1 + 7*a + 12*x + 4*o,
                    depth=max((self.depth[abs(v)] for v in outputs), default=0))

    def clauses(self, outputs):
        """Emit the constant constraint, gate definitions and output copies."""
        yield (ONE,)
        for z, (op, a, b) in enumerate(self.gates, self.inputs + 2):
            yield from definition(op, a, b, z)
        for y, v in enumerate(outputs, len(self.depth)):
            yield (-y, v)
            yield (y, -v)

    def dimacs(self, outputs, stream):
        """One standard DIMACS clause per line, with a port comment."""
        m = self.stats(outputs)
        stream.write(f"c true=1 inputs={self.inputs} outputs={len(outputs)}\n")
        stream.write(f"p cnf {m['variables']} {m['clauses']}\n")
        for clause in self.clauses(outputs):
            stream.write(" ".join(map(str, clause)) + " 0\n")


def const(value, width):
    """Unsigned little-endian constant, truncated to width bits."""
    return [ONE if (value >> i) & 1 else ZERO for i in range(width)]


def plus(c, a, b, carry=ZERO, keep=False):
    """Ripple add. Build the final carry only when requested."""
    assert len(a) == len(b) and len(a) > 0
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        t = c.xor(x, y)
        out.append(c.xor(t, carry))
        if keep or i + 1 < len(a):
            carry = c.xor(c.land(x, y), c.land(t, carry))
    return out + ([carry] if keep else [])


def minus(c, a, b, keep=False):
    """a + ~b + 1. The optional final carry means a >= b."""
    return plus(c, a, [-v for v in b], ONE, keep)


def select(c, s, yes, no):
    """Select equal-length words pointwise."""
    assert len(yes) == len(no)
    return [c.mux(s, t, f) for t, f in zip(yes, no)]


def reduce1(c, t, q):
    """Reduce t modulo q on w bits under 0 <= t < 2q."""
    d = minus(c, t, const(q, len(t)), keep=True)
    w = (q-1).bit_length()
    return select(c, d[-1], d[:w], t[:w])


def modadd(c, a, b, q):
    return reduce1(c, plus(c, a, b, keep=True), q)


def modsub(c, a, b, q):
    complement = minus(c, const(q, len(b)), b)
    return modadd(c, a, complement, q)


def product(c, a, b):
    """Exact unsigned product using shifted partial rows."""
    w = len(a) + len(b)
    total = [ZERO] * w
    for j, y in enumerate(b):
        row = [ZERO]*j + [c.land(x, y) for x in a]
        total = plus(c, total, row + [ZERO]*(w-len(row)))
    return total


def gfmul(c, a, b, polynomial):
    """Carryless multiplication, then descending reduction by the modulus."""
    m = len(a)
    assert len(b) == m and polynomial.bit_length() == m + 1
    t = [ZERO] * (2*m-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            t[i+j] = c.xor(t[i+j], c.land(x, y))
    for i in range(2*m-2, m-1, -1):
        for j in range(m):
            if polynomial >> j & 1:
                t[i-m+j] = c.xor(t[i-m+j], t[i])
    return t[:m]
