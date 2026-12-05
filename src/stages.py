"""Reconstruct the optimized NTT sizes by weighting each distinct template."""
import argparse
from pathlib import Path
from experiment import write_csv
from ledger import read
from ntt import SPECS, reverse, template


def counts(q, t=None):
    """Return a block's optimized AND/XOR counts, excluding its interface."""
    graph, taps = template(q, t)
    size = graph.stats(taps)
    return size["AND"], size["XOR"]


def breakdown(spec):
    """Yield the input normalization and the p butterfly layers in order."""
    name, n, q, root, stride, _ = spec
    w, p = (q - 1).bit_length(), (n // stride).bit_length() - 1
    a, x = counts(q)
    yield dict(model=name, level=0, distinct=1, copies=n, twiddle_adds=0,
               AND=n*a, XOR=n*x, gates=n*(a+x), raw=n*8*w)
    for level in range(1, p+1):
        h, r = 1 << (level-1), n >> level
        a = x = steps = 0
        for k in range(h, 2*h):
            t = pow(root, reverse(k, p), q)
            ca, cx = counts(q, t)
            a += r*ca
            x += r*cx
            steps += r*(t.bit_length() + t.bit_count() - 2)
        # Each multiplication step is a modular addition.
        raw = steps*(13*w+5) + h*r*(31*w+7)
        yield dict(model=name, level=level, distinct=h, copies=h*r,
                   twiddle_adds=steps, AND=a, XOR=x, gates=a+x, raw=raw)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("."))
    data = p.parse_args().out / "data"
    expected = {r["model"]: r for r in read(data/"ntt.csv")}
    result = []
    for spec in SPECS:
        rows = list(breakdown(spec))
        for key in ("AND", "XOR", "gates"):
            assert sum(r[key] for r in rows) == int(expected[spec[0]][key])
        assert all(r["gates"] <= r["raw"] for r in rows)
        result.extend(rows)
    write_csv(data/"ntt_stages.csv", result)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
