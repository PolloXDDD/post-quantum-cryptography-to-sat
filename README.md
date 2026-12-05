# Reducing Post-Quantum Cryptography to SAT

[Read the paper (PDF)](Reducing_Post_Quantum_Cryptography_to_SAT.pdf) · [LaTeX source](Reducing_Post_Quantum_Cryptography_to_SAT.tex) · [BibTeX](references.bib) · [Consolidated measurements](data/consolidated.csv)

This study encodes candidate key and encapsulation witnesses compatible with fixed synthetic public observations. The revised paper opens with the inverse relations and their exact sizes. It also includes the component study covering ten post-quantum schemes, the Lean 4 gate and trace proofs, and the executable listings.

[Public-data formulas and output guide](inverse/README.md) · [Exact inverse-instance counts and hashes](inverse/results.csv) · [A small, directly readable ML-KEM encapsulation CNF](inverse/kem_enc.small.cnf)

## Open the precomputed NTT graphs

The formulas in `dimacs/` expose all input and output bits. The larger XZ archive is split into four consecutive parts. Join them in numerical order before decompressing. On a Unix-like system with xz and sha256sum installed, run

```sh
xz -dc dimacs/ntt203.cnf.xz > ntt203.cnf
cat dimacs/ntt204.cnf.xz.part[1-4] | xz -dc > ntt204.cnf
sha256sum ntt203.cnf ntt204.cnf
```

Compare the two hashes with [data/ntt_audit.csv](data/ntt_audit.csv). The input is the decompressed ASCII file including the header and final newline. `tree_node.cnf.gz` and `tree_full.cnf.gz` use gzip. The eleven smaller DIMACS instances are ordinary text.

## Reproduce

Run from the repository root with Python 3.10 or newer and assertions enabled.

```sh
python3 src/experiment.py --out .
python3 src/ntt.py --out . --audit-large --emit all
python3 src/ledger.py --out .
python3 src/stages.py --out .
python3 src/figures.py --out . --compile
lean formal/Graph.lean
tectonic Reducing_Post_Quantum_Cryptography_to_SAT.tex
```

The circuit generators and checks use only the Python standard library. The figure PDFs use Tectonic and PGFPlots. The second command writes and verifies the two large standard NTT formulas as gzip-compressed DIMACS. Their combined uncompressed size is 638,261,016 bytes. The large streams can also be regenerated individually using `--emit ntt203` or `--emit ntt204`. File sizes and SHA-256 digests are in [the text audit](data/ntt_audit.csv).

- [Circuit construction and tests](src/)
- [Proof and verification record](formal/)
- [Example DIMACS formulas](dimacs/)
- [Growth figures](figures/)
- [Measured counts and verification coverage](data/)

A graph exposes its input bits and separate output ports. Counts include one pinned Boolean constant and one variable for each allocated AND or XOR gate. Counts for individual components are distinct from whole-KEM or whole-signature-verifier sizes.
