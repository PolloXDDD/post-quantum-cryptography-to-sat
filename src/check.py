"""Check printed sources, published DIMACS and optional regenerated outputs."""
import argparse
import gzip
import hashlib
import lzma
from pathlib import Path
from ledger import read

ROOT = Path(__file__).resolve().parents[1]


def stream(folder, model):
    """Return an open binary stream. Parts belong to a single XZ archive."""
    base = folder / "dimacs" / (model+".cnf")
    if base.exists():
        return base.open("rb")
    xz = Path(str(base)+".xz")
    if xz.exists():
        return lzma.open(xz, "rb")
    parts = sorted(xz.parent.glob(xz.name+".part*"))
    if parts:
        import io
        assert [p.name for p in parts] == [xz.name+f".part{i}" for i in range(1,5)]
        return lzma.open(io.BytesIO(b"".join(p.read_bytes() for p in parts)), "rb")
    return gzip.open(str(base)+".gz", "rb")


def digest(folder, model):
    """Return byte count and SHA-256 of uncompressed DIMACS, header included."""
    check, size = hashlib.sha256(), 0
    with stream(folder, model) as source:
        while block := source.read(1 << 20):
            check.update(block)
            size += len(block)
    return size, check.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerun", type=Path)
    fresh = parser.parse_args().rerun
    # Check exact listing bodies, including the final source newline.
    article = (ROOT/"Reducing_Post_Quantum_Cryptography_to_SAT.tex").read_text("utf8")
    files = ["circuit", "models", "sponge", "experiment", "ntt", "ledger",
             "stages", "figures", "check"]
    sources = [ROOT/"src"/(s+".py") for s in files] + [ROOT/"formal"/"Graph.lean"]
    for path in sources:
        body = path.read_text("utf8")
        assert article.count("\n"+body+"\\end"+"{lstlisting}") == 1, path
    for row in read(ROOT/"data"/"ntt_audit.csv"):
        assert digest(ROOT,row["model"]) == (int(row["bytes"]),row["sha256"])
    print("All source listings and both large text digests match.")
    if fresh:
        assert fresh.resolve() != ROOT
        for path in sorted((ROOT/"data").glob("*.csv")):
            assert path.read_bytes() == (fresh/"data"/path.name).read_bytes(), path
        for path in sorted((ROOT/"figures").glob("*.tex")):
            assert path.read_bytes() == (fresh/"figures"/path.name).read_bytes(), path
        for r in read(ROOT/"data"/"consolidated.csv"):
            assert digest(ROOT,r["model"]) == digest(fresh,r["model"]), r["model"]
        print("CSV tables, vector plot sources and all DIMACS streams match.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    main()
