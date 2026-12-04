"""Generate vector growth figures from CSV; optionally compile them to PDF."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from ledger import read


def series(rows, x, y, style, legend):
    """Render one named series from measured CSV columns."""
    coords = " ".join(f"({r[x]},{r[y]})" for r in rows)
    return (r"\addplot+[" + style + "] coordinates {" + coords + "};\n"
            + r"\addlegendentry{" + legend + "}\n")


def panel(options, curves):
    """Emit a PGFPlots axis with all curves."""
    return (r"\begin{tikzpicture}\begin{axis}[" + options + "]\n"
            + "".join(curves) + r"\end{axis}\end{tikzpicture}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("."))
    p.add_argument("--compile", action="store_true")
    args = p.parse_args()
    data, dst = args.out/"data", args.out/"figures"
    dst.mkdir(parents=True, exist_ok=True)
    base = (r"width=10.8cm,height=5.8cm,grid=major,grid style={gray!15},"
            r"tick label style={font=\small},legend style={font=\small,"
            r"draw=none,fill=white},legend pos=north west")
    growth, parity = read(data/"growth.csv"), read(data/"parity.csv")
    curves = [series([r for r in growth if r["kind"] == name], "n", "gates",
                     style, name) for name, style in [
                         ("variable taps","blue!70!black,mark=square*"),
                         ("dense fixed","orange!80!black,mark=triangle*"),
                         ("two taps","teal!80!black,mark=*")]]
    g = panel(base + r",xmode=log,ymode=log,log basis x=2,log basis y=2,"
              r"xtick={4,8,16,32,64},xticklabels={4,8,16,32,64},"
              r"xlabel={Cyclic ring length $n$},ylabel={Boolean gates}", curves)
    parity_plot = panel(base + r",ymode=log,log basis y=2,"
                  r"xtick={1,2,4,6,8,10,12},xlabel={Input bits $k$},ylabel={CNF clauses}",
                  [series(parity,"k","direct","orange!80!black,mark=triangle*",
                          "Flat parity graph"),
                   series(parity,"k","tseitin","blue!65!black,mark=*",
                          "Definitional XOR tree")])
    for name, figure in (("cyclic-growth",g),("parity-growth",parity_plot)):
        (dst/(name+".tex")).write_text(figure+"\n", encoding="ascii")
        if args.compile:
            with tempfile.TemporaryDirectory() as temp:
                tex = Path(temp)/(name+".tex")
                tex.write_text(r"\documentclass[tikz,border=4pt]{standalone}"
                               r"\usepackage{pgfplots}\pgfplotsset{compat=1.17}"
                               r"\begin{document}" + figure + r"\end{document}")
                subprocess.run(["tectonic","--outdir",str(dst.resolve()),str(tex)],
                               check=True)


if __name__ == "__main__":
    main()
