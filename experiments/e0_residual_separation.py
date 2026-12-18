"""E0 (sanity check for plan section 6): how well does a Hamming-tolerant local
key-schedule residual separate decayed AES-128 schedules from random data?

For each word i >= Nk, residual_i = popcount(w_i XOR w_{i-Nk} XOR f(w_{i-1})).
Exact matching (residual == 0 everywhere) is what the original design proposes.
"""
import sys

import numpy as np

from cryptostack import decay
from cryptostack.crypto import SBOX, RCON, expand_key

N = 2000
POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.int64)


def residual(sched: bytes, nk: int = 4) -> int:
    w = np.frombuffer(sched, dtype=np.uint8).reshape(-1, 4)
    tot = 0
    for i in range(nk, len(w)):
        t = w[i - 1]
        if i % nk == 0:
            t = SBOX[np.roll(t, -1)].copy()
            t[0] ^= RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = SBOX[t]
        tot += POP[w[i] ^ w[i - nk] ^ t].sum()
    return int(tot)


def main(seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    rand = np.array([residual(rng.integers(0, 256, 176, dtype=np.uint8).tobytes()) for _ in range(N)])
    mu, sd = rand.mean(), rand.std()
    print(f"random data: residual mean={mu:.1f} sd={sd:.1f} (40 relations x 32 bits)")
    print(f"{'model':<10}{'p':>5}{'exact-match %':>15}{'mean':>8}{'z-sep':>8}{'recall@z>=7':>13}")
    for name, fn in [("M1 sym", decay.symmetric), ("M2 asym", decay.asymmetric)]:
        for p in [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30]:
            r = []
            for _ in range(N):
                ks = expand_key(rng.integers(0, 256, 16, dtype=np.uint8).tobytes())
                r.append(residual(fn(ks, p, rng)))
            r = np.array(r)
            z = (mu - r) / sd
            print(f"{name:<10}{p:>5.2f}{100 * (r == 0).mean():>15.1f}{r.mean():>8.1f}"
                  f"{(mu - r.mean()) / sd:>8.1f}{100 * (z >= 7).mean():>12.1f}%")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
