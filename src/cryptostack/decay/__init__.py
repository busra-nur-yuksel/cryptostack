"""Bit-decay models applied to memory regions (all take an explicit numpy Generator for reproducibility).

M1 symmetric   : every bit flips with probability p.
M2 asymmetric  : bits decay towards a known ground state g (0 or 1) with prob. p;
                 the opposite direction flips with prob. delta (default 0.001).
M3 striped     : ground state alternates in stripes of `stripe` bytes (unknown to the scanner).
M4 overwrite   : random contiguous byte runs are replaced by unrelated bytes.
"""
from __future__ import annotations

import numpy as np


def _bits(buf: np.ndarray) -> np.ndarray:
    return np.unpackbits(buf)


def symmetric(buf: bytes, p: float, rng: np.random.Generator) -> bytes:
    a = np.frombuffer(buf, dtype=np.uint8)
    mask = np.packbits(rng.random(a.size * 8) < p)
    return (a ^ mask).tobytes()


def _towards(bits: np.ndarray, ground: np.ndarray, p: float, delta: float, rng) -> np.ndarray:
    r = rng.random(bits.size)
    away = bits != ground                     # bits that can decay to ground
    flip = np.where(away, r < p, r < delta)   # opposite direction is rare
    return bits ^ flip.astype(np.uint8)


def asymmetric(buf: bytes, p: float, rng: np.random.Generator, ground: int = 0, delta: float = 0.001) -> bytes:
    bits = _bits(np.frombuffer(buf, dtype=np.uint8))
    g = np.full(bits.size, ground, dtype=np.uint8)
    return np.packbits(_towards(bits, g, p, delta, rng)).tobytes()


def striped(buf: bytes, p: float, rng: np.random.Generator, stripe: int = 512,
            delta: float = 0.001, phase: int | None = None) -> bytes:
    a = np.frombuffer(buf, dtype=np.uint8)
    if phase is None:
        phase = int(rng.integers(0, 2 * stripe))
    g_bytes = (((np.arange(a.size) + phase) // stripe) % 2).astype(np.uint8)
    g = np.repeat(g_bytes, 8)
    return np.packbits(_towards(_bits(a), g, p, delta, rng)).tobytes()


def overwrite(buf: bytes, frac: float, rng: np.random.Generator, filler: bytes | None = None,
              min_run: int = 4, max_run: int = 64) -> bytes:
    a = np.frombuffer(buf, dtype=np.uint8).copy()
    target = int(round(frac * a.size))
    done = 0
    while done < target:
        run = int(rng.integers(min_run, max_run + 1))
        run = min(run, target - done)
        start = int(rng.integers(0, a.size - run + 1))
        if filler is None:
            a[start:start + run] = rng.integers(0, 256, run, dtype=np.uint8)
        else:
            off = int(rng.integers(0, max(1, len(filler) - run)))
            a[start:start + run] = np.frombuffer(filler[off:off + run], dtype=np.uint8)
        done += run
    return a.tobytes()


def bit_error_rate(a: bytes, b: bytes) -> float:
    x = np.frombuffer(a, dtype=np.uint8) ^ np.frombuffer(b, dtype=np.uint8)
    return float(np.unpackbits(x).mean())
