"""Public model builders and independent mathematical references."""
from hashlib import shake_256
from circuit import (Circuit, ONE, ZERO, const, gfmul, minus, modadd,
                     modsub, plus, product, reduce1, select)
from sponge import tree_node


def butterfly(c, q):
    """A fixed-twiddle butterfly on two residues."""
    w = (q-1).bit_length()
    x, y = reduce1(c, c.x[:w], q), reduce1(c, c.x[w:], q)
    t = modadd(c, y, y, q)
    return modadd(c, x, t, q) + modsub(c, x, t, q)


def residual(c, q):
    """Calculate 3z - c*(2^d t1) with d=t1=1 and c=+/-1."""
    z, sign = reduce1(c, c.x[:-1], q), c.x[-1]
    three = modadd(c, z, modadd(c, z, z, q), q)
    twoc = select(c, sign, const(q-2, len(z)), const(2, len(z)))
    return modsub(c, three, twoc, q)


def falcon(c, q):
    """Return the exact integer norm predicate for the scalar example."""
    s = reduce1(c, c.x, q)
    r = modsub(c, const(1, len(s)), modadd(c, s, s, q), q)
    squares = []
    for t in (r, s):
        neg = minus(c, const(q, len(t)), t)
        high = minus(c, t, const(q//2 + 1, len(t)), keep=True)[-1]
        mag = select(c, high, neg, t)
        squares.append(product(c, mag, mag))
    norm = plus(c, *squares, keep=True)
    return [minus(c, const(q//2, len(norm)), norm, keep=True)[-1]]


def frodo(c, w):
    """Dot product with public column (1,3) modulo 2^w."""
    a, b = c.x[:w], c.x[w:]
    return plus(c, a, plus(c, b, [ZERO] + b[:-1]))


def ntru(c, w):
    """Cyclic multiplication by 1-X with power-of-two modulus."""
    words = [c.x[j:j+w] for j in range(0, len(c.x), w)]
    return [v for i, a in enumerate(words) for v in minus(c, a, words[i-1])]


def syndrome(c):
    """Two systematic parity rows followed by the flag wt(e)=2."""
    x = c.x
    y = [c.parity(x[j] for j in row) for row in ((0, 2, 3), (1, 3, 4))]
    k = len(x).bit_length()
    count = const(0, k)
    for bit in x:
        count = plus(c, count, [bit] + [ZERO]*(k-1))
    accept = ONE
    for v, target in zip(count, const(2, k)):
        accept = c.land(accept, v if target == ONE else -v)
    return y + [accept]


def cyclic(c, taps):
    """a + h*b in the binary cyclic ring; taps list h's public support."""
    n = len(c.x)//2
    a, b = c.x[:n], c.x[n:]
    return [c.parity([a[i]] + [b[(i-j)%n] for j in taps]) for i in range(n)]


def quadratic(c):
    """One homogeneous quadratic coordinate over GF(16)."""
    a, b = c.x[:4], c.x[4:]
    terms = [gfmul(c, a, b, 19), gfmul(c, a, a, 19),
             gfmul(c, const(2, 4), gfmul(c, b, b, 19), 19)]
    return [c.parity(t) for t in zip(*terms)]


# Scheme, file stem, input width, construction on those inputs.
MODELS = [
    ("ML-KEM", "butterfly", 6, lambda c: butterfly(c, 5)),
    ("ML-DSA", "residual", 4, lambda c: residual(c, 5)),
    ("FN-DSA (Falcon)", "falcon", 3, lambda c: falcon(c, 5)),
    ("FrodoKEM", "frodo", 6, lambda c: frodo(c, 3)),
    ("NTRU", "ntru", 6, lambda c: ntru(c, 2)),
    ("Classic McEliece", "syndrome", 5, syndrome),
    ("HQC", "hqc", 6, lambda c: cyclic(c, (0, 1))),
    ("BIKE", "bike", 6, lambda c: cyclic(c, (0, 1))),
    ("SLH-DSA", "tree_node", 3, tree_node),
    ("SLH-DSA", "tree_full", 257, tree_node),
    ("UOV", "quadratic", 8, quadratic),
]


def build(model, mode="share"):
    """Instantiate a catalog entry. Return the DAG and the output taps."""
    c = Circuit(model[2], mode)
    return c, model[3](c)


def field(a, b):
    """Independent integer GF(16) shift-and-reduce multiplication."""
    out = 0
    while b:
        if b & 1:
            out ^= a
        a <<= 1
        if a & 16:
            a ^= 19
        b >>= 1
    return out


def reference(slug, t):
    """Return output as an integer for packed public input t."""
    a, b = t & 7, t >> 3
    if slug == "butterfly":
        return (a+2*b)%5 + (((a-2*b)%5) << 3)
    if slug == "residual":
        return (3*a - 2*(1-2*b)) % 5
    if slug == "falcon":
        def centered(v):
            return (v+2)%5 - 2
        return int(centered(1-2*t)**2 + centered(t)**2 <= 2)
    if slug == "frodo":
        return (a+3*b)%8
    if slug == "ntru":
        s = [(t >> (2*i)) & 3 for i in range(3)]
        return sum(((v-s[i-1])%4) << (2*i) for i, v in enumerate(s))
    if slug == "syndrome":
        p, r = (t & 13).bit_count()%2, (t & 26).bit_count()%2
        return p + 2*r + 4*int(t.bit_count() == 2)
    if slug in ("hqc", "bike"):
        return a ^ b ^ (((b << 1) | (b >> 2)) & 7)
    if slug in ("tree_node", "tree_full"):
        n = 1 if slug == "tree_node" else 128
        mask = (1 << n)-1
        u, v = t & mask, (t >> n) & mask
        if t >> (2*n):
            u, v = v, u
        # Independent byte construction and the Python SHAKE implementation.
        addr = b"".join(j.to_bytes(4, "big") for j in (0,0,0,0,2,0,1,0))
        msg = bytes(16) + addr + u.to_bytes(16, "little") + v.to_bytes(16, "little")
        return int.from_bytes(shake_256(msg).digest(16), "little")
    if slug == "quadratic":
        x, y = t & 15, t >> 4
        return field(x,y) ^ field(x,x) ^ field(2, field(y,y))
    raise ValueError(slug)
