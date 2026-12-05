"""Audit direct and reconstructed DIMACS streams without writing expanded files."""
import argparse
import csv
import hashlib
import io
import subprocess as sp
from pathlib import Path

LABELS = "kem_enc kem_key dsa_key slh_key slh_r".split()
COLUMNS = ("model scope inputs outputs pins original auxiliary variables AND XOR "
           "gates clauses literals depth bytes sha256").split()


def measure(stream):
    """Each literal in our syntax is followed by one space, each clause by LF."""
    h = stream.readline()
    p, kind, variables, clauses = h.split()
    assert (p, kind) == (b"p", b"cnf")
    digest = hashlib.sha256(h)
    size, lines, lits = len(h), 0, 0
    while chunk := stream.read(1 << 20):
        size += len(chunk)
        lines += chunk.count(b"\n")
        lits += chunk.count(b" ")
        digest.update(chunk)
    assert lines == int(clauses)
    return int(variables), lines, lits, size, digest.hexdigest()


def decode(path, exe):
    """Independently stream the archive through the relative-record decoder."""
    with sp.Popen(["xz", "-dc", str(path)], stdout=sp.PIPE) as z:
        with sp.Popen([exe], stdin=z.stdout, stdout=sp.PIPE) as p:
            z.stdout.close()
            info = measure(p.stdout)
            assert p.wait() == 0
        assert z.wait() == 0
    return info


def audit(source, exe, folder, label):
    """Check public data, restricted text and every byte of both full streams."""
    call = [source, label]
    pub = sp.check_output(call + ["full", "public"])
    assert pub == (folder/(label+".public")).read_bytes()
    for scope in ("tiny", "full"):
        with sp.Popen(call + [scope, "cnf"], stdout=sp.PIPE, stderr=sp.PIPE) as p:
            if scope == "tiny":
                raw = p.stdout.read()
                assert raw == (folder/(label+".small.cnf")).read_bytes()
                stat = measure(io.BytesIO(raw))
            else:
                stat = measure(p.stdout)
            message = p.stderr.read().decode("ascii")
            assert p.wait() == 0, message
        row = message.strip().split(",")
        assert tuple(map(int, (row[7], row[11], row[12]))) == stat[:3]
        if scope == "full":
            assert decode(folder/(label+".rg.xz"), exe) == stat
        print(label, scope, stat[3], "bytes checked", flush=True)
        yield row + list(stat[3:])


def basis512(generator, exe, folder):
    """Both commands consume only the fixed public Falcon polynomial."""
    with sp.Popen([generator,"cnf",str(folder)],stdout=sp.PIPE,stderr=sp.PIPE) as p:
        stat = measure(p.stdout)
        row = p.stderr.read().decode("ascii").strip().split(",")
        assert p.wait() == 0
    assert tuple(map(int,(row[7],row[11],row[12]))) == stat[:3]
    assert decode(folder/"falcon512.rg.xz",exe) == stat
    print("falcon512",stat[3],"bytes checked",flush=True)
    return row+list(stat[3:])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("generator")
    p.add_argument("unpack")
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--only", choices=LABELS+["falcon512"])
    p.add_argument("--falcon", help="path to the Falcon-512 predicate binary")
    a = p.parse_args()
    with a.out.open("w", newline="", encoding="ascii") as f:
        tab = csv.writer(f, lineterminator="\n")
        tab.writerow(COLUMNS)
        labels = [a.only] if a.only else LABELS+(["falcon512"] if a.falcon else [])
        for model in labels:
            if model=="falcon512":
                assert a.falcon
                tab.writerow(basis512(a.falcon,a.unpack,a.folder))
                continue
            tab.writerows(audit(a.generator,a.unpack,a.folder,model))
            f.flush()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
