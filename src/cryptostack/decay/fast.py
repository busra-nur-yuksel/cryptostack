"""Büyük bellek parçalarına (MB-GB) hızlı, yerinde bit çürümesi.

`cryptostack.decay` içindeki başvuru modelleri tüm tampon için bit başına float64 üretir (2 GB'lık
dökümde 128 GB). Burada aynı modeller 1 MB'lık dilimlerde, float32 ve bit maskeleriyle uygulanır
(çok küçük p için yalnızca çevrilecek bit konumları üretilir).

Model tanımı metin olarak verilir (komut satırında kullanmak için):
    none                 çürüme yok
    sym:P                M1 simetrik, her bit P olasılıkla döner
    asym0:P / asym1:P    M2 asimetrik, bitler P olasılıkla 0'a (1'e) düşer, ters yönde 0.001
    striped:P[:S]        M3 şeritli, taban durumu S baytlık şeritlerde 0/1 değişir (varsayılan 512)
"""
from __future__ import annotations

import numpy as np

DELTA = 0.001


def parse(spec: str) -> tuple[str, float, int]:
    spec = spec.strip().lower()
    if spec in ("", "none", "0"):
        return "none", 0.0, 0
    parts = spec.split(":")
    kind, p = parts[0], float(parts[1])
    stripe = int(parts[2]) if len(parts) > 2 else 512
    if kind not in ("sym", "asym0", "asym1", "striped"):
        raise ValueError(f"bilinmeyen çürüme modeli: {spec}")
    return kind, p, stripe


SLICE = 1 << 20


def _mask(n: int, p: float, rng: np.random.Generator) -> np.ndarray:
    """n baytlık maske: her bit bağımsız olarak p olasılıkla 1."""
    if p <= 0:
        return np.zeros(n, np.uint8)
    if p < 0.01:                                       # seyrek: yalnızca konum üret
        m = np.zeros(n, np.uint8)
        pos = rng.integers(0, n * 8, int(rng.binomial(n * 8, p)), dtype=np.int64)
        np.bitwise_or.at(m, pos >> 3, (1 << (pos & 7)).astype(np.uint8))
        return m
    return np.packbits(rng.random(n * 8, dtype=np.float32) < p)


def apply(a: np.ndarray, spec: str | tuple, rng: np.random.Generator, phys0: int = 0) -> None:
    """`a` (uint8, yazılabilir) dizisine yerinde çürüme uygular. `phys0`: a[0]'ın fiziksel adresi
    (şeritli modelde şerit fazı adrese bağlıdır, parçalara bölünmüş dökümde tutarlı kalır)."""
    kind, p, stripe = parse(spec) if isinstance(spec, str) else spec
    if kind == "none" or p <= 0 or a.size == 0:
        return
    for lo in range(0, a.size, SLICE):
        x = a[lo:lo + SLICE]
        if kind == "sym":
            x ^= _mask(x.size, p, rng)
            continue
        if kind == "asym0":
            g = np.zeros(x.size, np.uint8)
        elif kind == "asym1":
            g = np.full(x.size, 0xFF, np.uint8)
        else:
            g = ((((np.arange(x.size, dtype=np.int64) + phys0 + lo) // stripe) & 1) * 0xFF).astype(np.uint8)
        back = _mask(x.size, DELTA, rng) & ~(x ^ g)      # taban durumundaki bitler nadiren geri döner
        m = _mask(x.size, p, rng)                        # p olasılıkla bit taban durumuna düşer
        x[:] = ((x & ~m) | (g & m)) ^ back


def random_spec(rng: np.random.Generator) -> str:
    """Eğitim için rastgele çürüme koşulu (soğuk önyüklemede gözlenen aralıkları kapsar)."""
    u = rng.random()
    if u < 0.15:
        return "none"
    if u < 0.45:
        return f"sym:{rng.uniform(0.002, 0.15):.4f}"
    if u < 0.80:
        return f"asym{int(rng.integers(0, 2))}:{rng.uniform(0.01, 0.30):.4f}"
    return f"striped:{rng.uniform(0.01, 0.30):.4f}:{int(rng.choice([256, 512, 1024, 4096]))}"
