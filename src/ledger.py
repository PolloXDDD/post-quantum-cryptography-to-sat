"""Join the primary measurements, mathematical bounds and source entry points."""
import argparse
import csv
from pathlib import Path
from experiment import write_csv


# ID, operation, actual parameters, gate-construction bound, entry point
INFO = {
    "butterfly": ("B","modular butterfly","q=5;twist=2","w","models.butterfly"),
    "residual": ("R","challenge residual","q=5;A=3;d=t1=1","w","models.residual"),
    "falcon": ("F","centered norm predicate","q=5;h=2;c=1;bound=2","w^2","models.falcon"),
    "frodo": ("D","matrix dot product","w=3;column=(1,3)","w","models.frodo"),
    "ntru": ("N","cyclic difference","n=3;w=2;h=1-X","nw","models.ntru"),
    "syndrome": ("S","syndrome and weight","r=2;n=5;t=2","D_H+n log(n+1)","models.syndrome"),
    "hqc": ("H","first encryption component","n=3;h=1+X","n(1+d_h)","models.cyclic"),
    "bike": ("I","first ciphertext component","n=3;h=1+X","n(1+d_h)","models.cyclic"),
    "tree_node": ("T","SHAKE tree node","free child bits=1;direction=1","R b_lane","sponge.tree_node"),
    "tree_full": ("W","SHAKE tree node","free child bits=128;direction=1","R b_lane","sponge.tree_node"),
    "quadratic": ("Q","public quadratic","GF(16);variables=2;outputs=1","m^2","models.quadratic"),
    "control2": ("C1","forward NTT control","N=2;q=5;s=1","N p w^2","ntt.transform"),
    "control4": ("C2","forward NTT control","N=4;q=5;s=2","N p w^2","ntt.transform"),
    "ntt203": ("K","full forward NTT","N=256;q=3329;s=2","N p w^2","ntt.transform"),
    "ntt204": ("A","full forward NTT","N=256;q=8380417;s=1","N p w^2","ntt.transform")}


def read(path):
    """Read a generated CSV into a list of dictionaries."""
    with path.open(newline="", encoding="ascii") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("."))
    data = p.parse_args().out/"data"
    rows = []
    for r in read(data/"models.csv") + read(data/"ntt.csv"):
        slug = r["model"]
        idx, operation, params, order, code = INFO[slug]
        family = r.get("family") or {"control2":"NTT control","control4":"NTT control",
                                      "ntt203":"ML-KEM","ntt204":"ML-DSA"}[slug]
        scope = r.get("coverage") or ("exhaustive" if slug.startswith("control") else "vectors")
        core = {k:r[k] for k in ("inputs","outputs","original","auxiliary","variables",
                                 "clauses","literals","AND","XOR","gates","depth","cases")}
        rows.append(dict(id=idx, family=family, model=slug, operation=operation,
                         parameters=params, **core, coverage=scope, time_upper=order,
                         stored_space_upper=order, code=code,
                         proof="semantics; soundness; completeness; unique extension; count"))
    write_csv(data/"consolidated.csv", rows)


if __name__ == "__main__":
    main()
