"""Generate DIMACS and test its forced outputs on specified public inputs."""
import argparse
import csv
import gzip
import io
import itertools
import tempfile
from contextlib import contextmanager
from hashlib import shake_256
from pathlib import Path
from circuit import Circuit
from models import MODELS, build, cyclic, reference


def write_csv(path, rows):
    """Write portable CSV with field names and Unix newlines."""
    with path.open("w", newline="", encoding="ascii") as f:
        table = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


@contextmanager
def writer(path):
    """DIMACS text stream, with deterministic gzip metadata if requested."""
    with path.open("wb") as raw:
        if path.suffix == ".gz":
            with gzip.GzipFile(filename="", fileobj=raw, mode="wb",
                               compresslevel=3, mtime=0) as gz:
                with io.TextIOWrapper(gz, encoding="ascii", newline="\n") as f:
                    yield f
        else:
            with io.TextIOWrapper(raw, encoding="ascii", newline="\n") as f:
                yield f


def samples(slug, n):
    """Exhaust up to 8 bits; select nine public cases for the full hash node."""
    if n <= 8:
        return list(range(1 << n))
    mask = (1 << n)-1
    spread = int.from_bytes(shake_256(slug.encode()).digest(33), "little")
    return [0, 1, 1 << 127, 1 << 128, 1 << 255, 1 << 256, mask,
            spread & mask, (spread & mask) ^ (1 << 256)]


def verify_dimacs(path, model, m, inputs=None, oracle=None):
    """Read clauses only. Derive the two legal-value masks for each new bit."""
    _, slug, n, _ = model
    inputs = samples(slug, n) if inputs is None else inputs
    full = (1 << len(inputs))-1
    columns = [0, full] + [sum(((t >> j) & 1) << k
                               for k, t in enumerate(inputs)) for j in range(n)]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="ascii") as f:
        header = f.readline()
        if header.startswith("c "):
            header = f.readline()
        assert header.split() == ["p", "cnf", str(m["variables"]), str(m["clauses"])]
        assert f.readline().split() == ["1", "0"]
        clauses, literals = 1, 1
        rows = (tuple(map(int, line.split())) for line in f)
        for z, block in itertools.groupby(rows, lambda row: max(map(abs, row))):
            assert z == len(columns)
            legal = [full, full]
            for row in block:
                assert row[-1] == 0 and 0 not in row[:-1]
                clauses += 1
                literals += len(row)-1
                old, pos, neg = 0, False, False
                for lit in row[:-1]:
                    if abs(lit) == z:
                        pos |= lit > 0
                        neg |= lit < 0
                    else:
                        v = columns[abs(lit)]
                        old |= v if lit > 0 else full ^ v
                legal[0] &= full if neg else old
                legal[1] &= full if pos else old
            assert legal[0] ^ legal[1] == full, (slug, z, "uniqueness")
            columns.append(legal[1])
    assert (clauses, literals, len(columns)-1) == (
        m["clauses"], m["literals"], m["variables"])
    expected = [reference(slug, t) if oracle is None else oracle(t) for t in inputs]
    for j, col in enumerate(columns[-m["outputs"]:]):
        truth = sum(((v >> j) & 1) << k for k, v in enumerate(expected))
        assert col == truth, (slug, j, "mathematical reference")
    return len(inputs)


def scaling():
    """Build four cyclic layouts on each tested ring length."""
    rows = []
    for n in (4, 8, 16, 32, 64):
        for kind in ("two taps", "dense fixed", "dense factored", "variable taps"):
            c = Circuit(3*n if kind == "variable taps" else 2*n, "fold")
            if kind == "dense factored":
                shared = c.parity(c.x[n:])
                out = [c.xor(v, shared) for v in c.x[:n]]
            elif kind != "variable taps":
                taps = (0, 1) if kind == "two taps" else range(n)
                out = cyclic(c, taps)
            else:
                a, b, h = c.x[:n], c.x[n:2*n], c.x[2*n:]
                out = [c.parity([a[i]] + [
                    c.land(h[j], b[(i-j)%n]) for j in range(n)]) for i in range(n)]
            rows.append(dict(kind=kind, n=n, **c.stats(out)))
    return rows


def parities():
    """Compare flat forbidden rows, serial XOR, and a balanced XOR tree."""
    rows = []
    for k in range(1, 13):
        flat = [tuple(-(j+1) if r >> j & 1 else j+1 for j in range(k+1))
                for r in range(1 << (k+1)) if r.bit_count() % 2]
        assert len(flat) == 2**k and all(len(c) == k+1 for c in flat)
        if k <= 6:
            for r in range(1 << (k+1)):
                sat = all(any(bool(r >> (abs(t)-1) & 1) == (t > 0) for t in cl)
                          for cl in flat)
                assert sat == (r.bit_count() % 2 == 0)
        graph = Circuit(k)
        balanced = graph.stats([graph.parity(graph.x)])
        serial = Circuit(k)
        out = serial.x[0]
        for v in serial.x[1:]:
            out = serial.xor(out, v)
        chain = serial.stats([out])
        assert balanced["clauses"] == chain["clauses"] == 4*k-1
        rows.append(dict(k=k, direct=len(flat), literals=(k+1)*len(flat),
                         tseitin=balanced["clauses"], balanced=balanced["depth"],
                         serial=chain["depth"]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("."))
    outdir = parser.parse_args().out
    dst, data = outdir/"dimacs", outdir/"data"
    dst.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    main_rows, variants = [], []
    with tempfile.TemporaryDirectory() as temp:
        for model in MODELS:
            family, slug, n, _ = model
            for mode in ("raw", "fold", "share"):
                c, out = build(model, mode)
                counts = c.stats(out)
                base = dst if mode == "share" else Path(temp)
                name = slug + (".cnf.gz" if slug.startswith("tree_") else ".cnf")
                with writer(base / name) as stream:
                    c.dimacs(out, stream)
                cases = verify_dimacs(base / name, model, counts)
                row = dict(family=family, model=slug, mode=mode, **counts,
                           cases=cases, coverage="exhaustive" if n <= 8 else "vectors")
                variants.append(row)
                if mode == "share":
                    main_rows.append(row)
            print(f"{slug}: passed for {cases} inputs in all three modes", flush=True)
    write_csv(data / "models.csv", main_rows)
    write_csv(data / "variants.csv", variants)
    write_csv(data / "growth.csv", scaling())
    write_csv(data / "parity.csv", parities())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
