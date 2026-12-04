"""Public SLH-DSA-SHAKE-128 tree node with fixed seed and parent address."""
from circuit import ZERO, const

ROT = ((0, 36, 3, 41, 18), (1, 44, 10, 45, 2),
       (62, 6, 43, 15, 61), (28, 55, 25, 21, 56), (27, 20, 39, 8, 14))
RC = (
    0x1, 0x8082, 0x800000000000808a, 0x8000000080008000,
    0x808b, 0x80000001, 0x8000000080008081, 0x8000000000008009,
    0x8a, 0x88, 0x80008009, 0x8000000a, 0x8000808b,
    0x800000000000008b, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x800a,
    0x800000008000000a, 0x8000000080008081, 0x8000000000008080,
    0x80000001, 0x8000000080008008)

# A 16-byte seed, then the 32-byte TREE address, height 1 and index 0.
PREFIX = bytes(16) + bytes(16) + (2).to_bytes(4, "big") + bytes(4)
PREFIX += (1).to_bytes(4, "big") + bytes(4)


def rot(lane, shift):
    """Rotate a 64-bit lane left by renaming wires."""
    return [lane[(i-shift) % 64] for i in range(64)]


def keccak(c, flat):
    """Keccak-f[1600] with bit order z + 64*(x + 5*y)."""
    a = {(x, y): flat[64*(x+5*y):64*(x+5*y+1)]
         for x in range(5) for y in range(5)}
    for rc in RC:
        col = [[c.parity(a[x, y][z] for y in range(5)) for z in range(64)]
               for x in range(5)]
        b = {}
        for x in range(5):
            d = [c.xor(u, v) for u, v in
                 zip(col[(x-1)%5], rot(col[(x+1)%5], 1))]
            for y in range(5):
                t = [c.xor(u, v) for u, v in zip(a[x, y], d)]
                b[y, (2*x+3*y)%5] = rot(t, ROT[x][y])
        for x, y in a:
            a[x, y] = [c.xor(u, c.land(-v, w)) for u, v, w in zip(
                b[x, y], b[(x+1)%5, y], b[(x+2)%5, y])]
        a[0, 0] = [-v if rc >> z & 1 else v for z, v in enumerate(a[0, 0])]
    return [v for y in range(5) for x in range(5) for v in a[x, y]]


def tree_node(c):
    """Two children each with 1 or 128 free low bits, then one direction bit."""
    n = (len(c.x)-1)//2
    assert n in (1, 128) and len(c.x) == 2*n + 1
    u, v, side = c.x[:n], c.x[n:2*n], c.x[-1]
    left = [c.mux(side, b, a) for a, b in zip(u, v)]
    right = [c.mux(side, a, b) for a, b in zip(u, v)]
    msg = const(int.from_bytes(PREFIX, "little"), 384)
    msg += left + [ZERO]*(128-n) + right + [ZERO]*(128-n)
    pad = bytes([31]) + bytes(54) + bytes([128])
    rate = msg + const(int.from_bytes(pad, "little"), 448)
    return keccak(c, rate + [ZERO]*512)[:128]
