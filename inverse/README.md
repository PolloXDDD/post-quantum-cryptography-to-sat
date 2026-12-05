# Public-data SAT instances

The small `.cnf` files are directly readable DIMACS. Each `.rg.xz` archive contains relative gate records, including the output taps and public observation pins. The byte-for-byte expanded DIMACS counts and SHA-256 digests are in [results.csv](results.csv). The separate degree-two Falcon control is in [basis.csv](basis.csv).

| File stem | Fixed synthetic public data | Candidate or exposed value |
| --- | --- | --- |
| kem_enc | ML-KEM-512 encapsulation key and ciphertext | 32-byte encapsulation input and corresponding 32-byte shared key |
| kem_key | ML-KEM-512 encapsulation key | Key-generation seeds d and z. The public key leaves z unconstrained |
| dsa_key | ML-DSA-44 public key | Key-generation seed for a successful execution with 512 XOF bytes per polynomial |
| slh_key | SLH-DSA-SHAKE-128f public seed and root | SK.seed and SK.prf. The public root leaves SK.prf unconstrained |
| slh_r | Deterministic synthetic SLH-DSA signature prefix, message, context and public seed | SK.prf compatible with the randomizer |
| falcon512 | Synthetic Falcon-512 public polynomial | A bounded algebraic basis satisfying the determinant, public-key, invertibility and norm tests |

Export the stored ML-KEM encapsulation instance using a C++17 compiler and XZ. The decompressed file requires 1,215,419,879 bytes.

```sh
g++ -O3 -std=c++17 src/unpack.cpp -o unpack
xz -dc inverse/kem_enc.rg.xz | ./unpack > kem_enc.cnf
sha256sum kem_enc.cnf
```

The expected SHA-256 is `62186788f7218b6811d22697ea74880e0c5ea342ec9ba8a1dceeca813982b004`. The 256 free input IDs begin at 2. ID 1 is true. The last 256 variables expose the shared key. The 6,144 preceding port variables are pinned to the ciphertext. The `tiny` rows have a restricted three-bit input domain. Only the rows marked `full` or `basis` give the large-instance sizes.

The archive decoder has a fixed mapping from each retained gate or port to clauses. Construction, numerical checks and decoding use [the included source](../src/).