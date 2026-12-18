"""Tek kopyadan çürümüş ChaCha20 kurtarma ölçümü (sentetik, kontrollü bozulma oranı).

Her deneme: rastgele anahtar/nonce/sayaç -> RFC 8439 durum matrisi -> asimetrik bit bozulması
(taban durumu 0; b=P(1->0), a=P(0->1)). TEK durum kopyasından:
  - oracle-free k: sabitten tahmin edilen kanalla sonsal; gerçek anahtarın ilk 2^k aday içinde olması
    için gereken en küçük k (dış bilgi gerektirmez, yalnızca arama uzayının büyüklüğünü ölçer).
  - oracle: 32 baytlık bilinen düz metin (ör. protokol başlığı) varsa adaylar olasılık sırasıyla
    denenir; kaç adayda bulunduğu.
Kullanım: python scripts/chacha_tek_kopya.py [--n 20] [--budget-log 18]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cryptostack.crypto.chacha20 import chacha20_block, chacha20_state  # noqa: E402
from cryptostack.stage2 import chacha as cc  # noqa: E402


def decay_state(state64: bytes, a: float, b: float, rng) -> bytes:
    bitsarr = np.unpackbits(np.frombuffer(state64, np.uint8))
    ones = bitsarr == 1
    flip = np.where(ones, rng.random(bitsarr.size) < b, rng.random(bitsarr.size) < a)
    return np.packbits(bitsarr ^ flip).tobytes()


def trial(b: float, a: float, budget: int, seed: int):
    r = np.random.default_rng(seed)
    key = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    nonce = bytes(r.integers(0, 256, 12, dtype=np.uint8))
    ctr = int(r.integers(0, 2 ** 31))
    state = np.frombuffer(decay_state(chacha20_state(key, ctr, nonce), a, b, r), np.uint8)
    _, post = cc.single_copy_posterior(state)
    k = cc.rank_bits_needed(post, np.frombuffer(key, np.uint8))
    plain = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    ct = bytes(x ^ y for x, y in zip(plain, chacha20_block(key, ctr, nonce)[:32]))
    verify = cc.known_plaintext_oracle(ctr, nonce, plain, ct)
    res = cc.oracle_search(post, verify, max_candidates=budget)
    return k, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--budget-log", type=int, default=18, help="oracle aday bütçesi = 2^bu")
    ap.add_argument("--a", type=float, default=0.001, help="P(0->1), ters yön bozulması")
    ap.add_argument("--rates", default="0.001,0.005,0.01,0.02,0.03,0.05")
    args = ap.parse_args()
    budget = 1 << args.budget_log

    print(f"Asimetrik bozulma (taban=0, a=P(0->1)={args.a}), tek durum kopyası, 32 baytlık bilinen düz metin")
    print(f"oracle bütçesi 2^{args.budget_log}={budget}, {args.n} deneme/oran\n")
    print(f"{'b':>6} | {'k medyan':>8} {'k maks':>7} | {'bulundu':>8} | {'ort aday':>9} | {'süre':>6}")
    print("-" * 56)
    for b in [float(x) for x in args.rates.split(",")]:
        ks, found, cands, t0 = [], 0, [], time.time()
        for s in range(args.n):
            k, res = trial(b, args.a, budget, 1000 + s)
            ks.append(k)
            if res["found"]:
                found += 1
                cands.append(res["candidates"])
        dt = time.time() - t0
        print(f"{b:6.3f} | {int(np.median(ks)):8d} {max(ks):7d} | {found:3d}/{args.n:<4d} | "
              f"{int(np.mean(cands)) if cands else '-':>9} | {dt:5.1f}s")


if __name__ == "__main__":
    main()
