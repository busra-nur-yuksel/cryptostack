"""FIPS-197 AES reference: S-box, key expansion and the derived schedules
that real implementations keep in memory.

Everything here is a plain, readable reference. Fast (Numba) code in other
modules is tested against it.
"""
from __future__ import annotations

import numpy as np


def _build_sbox() -> tuple[np.ndarray, np.ndarray]:
    # Multiplicative inverse in GF(2^8) followed by the affine transform (FIPS-197 5.1.1).
    sbox = np.zeros(256, dtype=np.uint8)
    p = q = 1
    while True:
        # p *= 3, q /= 3 in GF(2^8)
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        rot = lambda x, s: ((x << s) | (x >> (8 - s))) & 0xFF  # noqa: E731
        sbox[p] = q ^ rot(q, 1) ^ rot(q, 2) ^ rot(q, 3) ^ rot(q, 4) ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63
    inv = np.zeros(256, dtype=np.uint8)
    inv[sbox] = np.arange(256, dtype=np.uint8)
    return sbox, inv


SBOX, INV_SBOX = _build_sbox()
RCON = np.array([0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36], dtype=np.uint8)

NK = {16: 4, 24: 6, 32: 8}
NR = {16: 10, 24: 12, 32: 14}


def expand_key(key: bytes) -> bytes:
    """Return the full encryption key schedule (176 B for AES-128, 240 B for AES-256)."""
    nk = NK[len(key)]
    nr = NR[len(key)]
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [int(SBOX[b]) for b in t]
            t[0] ^= int(RCON[i // nk - 1])
        elif nk > 6 and i % nk == 4:
            t = [int(SBOX[b]) for b in t]
        w.append([a ^ b for a, b in zip(w[i - nk], t)])
    return bytes(b for word in w for b in word)


def invert_schedule(round_key_words: bytes, start_word: int, key_len: int) -> bytes:
    """Rebuild the original cipher key from any Nk consecutive schedule words.

    ``round_key_words`` holds Nk words (4*Nk bytes) that sit at word index
    ``start_word`` of the schedule. The AES key schedule is invertible, so
    any window of Nk words determines the whole schedule. Stage 2 uses this
    to get one key estimate per round and vote across them.
    """
    nk = NK[key_len]
    assert len(round_key_words) == 4 * nk
    w: dict[int, list[int]] = {start_word + j: list(round_key_words[4 * j:4 * j + 4]) for j in range(nk)}
    for i in range(start_word + nk - 1, nk - 1, -1):
        # w[i] = w[i-nk] ^ f(w[i-1])  =>  w[i-nk] = w[i] ^ f(w[i-1])
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [int(SBOX[b]) for b in t]
            t[0] ^= int(RCON[i // nk - 1])
        elif nk > 6 and i % nk == 4:
            t = [int(SBOX[b]) for b in t]
        w[i - nk] = [a ^ b for a, b in zip(w[i], t)]
    return bytes(b for j in range(nk) for b in w[j])


def _xtime(b: int) -> int:
    return ((b << 1) ^ (0x1B if b & 0x80 else 0)) & 0xFF


def _gmul(a: int, b: int) -> int:
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


def _inv_mix_column(col: list[int]) -> list[int]:
    a0, a1, a2, a3 = col
    return [
        _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9),
        _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13),
        _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11),
        _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14),
    ]


def decryption_schedule(key: bytes) -> bytes:
    """Equivalent inverse cipher schedule (FIPS-197 5.3.5), as kept by
    OpenSSL / Linux ``crypto_aes_ctx.key_dec``: round keys in reverse order,
    InvMixColumns applied to all but the first and last.
    """
    enc = expand_key(key)
    nr = NR[len(key)]
    rks = [enc[16 * r:16 * r + 16] for r in range(nr + 1)]
    out = [rks[nr]]
    for r in range(nr - 1, 0, -1):
        rk = rks[r]
        out.append(bytes(b for c in range(4) for b in _inv_mix_column(list(rk[4 * c:4 * c + 4]))))
    out.append(rks[0])
    return b"".join(out)


def encrypt_block(key: bytes, block: bytes) -> bytes:
    """Single-block AES encryption; used only to validate the schedule against FIPS-197 vectors."""
    nr = NR[len(key)]
    rk = expand_key(key)
    s = [b ^ k for b, k in zip(block, rk[:16])]
    for r in range(1, nr + 1):
        s = [int(SBOX[b]) for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]  # ShiftRows (column-major state)
        if r != nr:
            ns = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                t = a[0] ^ a[1] ^ a[2] ^ a[3]
                ns += [a[j] ^ t ^ _xtime(a[j] ^ a[(j + 1) % 4]) for j in range(4)]
            s = ns
        s = [b ^ k for b, k in zip(s, rk[16 * r:16 * r + 16])]
    return bytes(s)
