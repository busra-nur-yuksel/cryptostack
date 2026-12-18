"""Döküm sıkıştırma: etiketledikten sonra ham dökümü sıkıştırıp yer kazanmak için.

Python 3.14+ ise zstd (hızlı, iyi oran), değilse gzip kullanılır. Etiket dosyalarındaki ofsetler
sıkıştırılmamış döküme göredir; `decompress` ile birebir geri açılır.
"""
from __future__ import annotations

import gzip
import shutil
from pathlib import Path

try:
    from compression import zstd as _zstd          # Python 3.14+
except ImportError:                                # pragma: no cover
    _zstd = None

SUFFIX = ".zst" if _zstd else ".gz"


def compress(src: Path, delete: bool = True) -> Path:
    src = Path(src)
    dst = src.with_name(src.name + SUFFIX)
    opener = (lambda p: _zstd.open(p, "wb", level=3)) if _zstd else (lambda p: gzip.open(p, "wb", compresslevel=1))
    with open(src, "rb") as fi, opener(dst) as fo:
        shutil.copyfileobj(fi, fo, 16 << 20)
    if delete:
        src.unlink()
    return dst


def decompress(src: Path, dst: Path | None = None) -> Path:
    src = Path(src)
    if src.suffix == ".zst":
        if _zstd is None:
            raise RuntimeError(".zst dosyası için Python 3.14+ gerekli")
        opener = lambda p: _zstd.open(p, "rb")      # noqa: E731
    elif src.suffix == ".gz":
        opener = gzip.open
    else:
        return src
    dst = Path(dst) if dst else src.with_suffix("")
    with opener(src) as fi, open(dst, "wb") as fo:
        shutil.copyfileobj(fi, fo, 16 << 20)
    return dst


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Sıkıştırılmış dökümü geri aç")
    ap.add_argument("src")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    print(decompress(Path(a.src), Path(a.out) if a.out else None))


# ---------------------------------------------------------------- sayfa özütleme (eğitim dökümleri için)
PAGE = 4096


def extract_pages(dump: str, hits: list[dict], out: Path, n_neg: int = 4096, neighbors: int = 1,
                  seed: int = 0) -> dict:
    """Dökümden yalnızca eğitimde gereken 4 KB fiziksel sayfaları saklar (.npz, sıkıştırılmış).

    pozitif : etiketli her artığın kapladığı sayfalar ± `neighbors` komşu sayfa
              (sayfa sınırına denk gelen pencereler için)
    negatif : rastgele `n_neg` sayfa (pozitiflerle çakışmayan, tamamı sıfır olmayan)
    Sayfa içi ofsetler fiziksel adrese göredir: phys[i] + j, i. sayfanın j. baytıdır.
    """
    import numpy as np

    from .memimage import MemImage

    rng = np.random.default_rng(seed)
    with MemImage(dump) as img:
        mm = img.mm
        # her segmentteki tam sayfalar: (dosya_ofseti, fiziksel_adres)
        seg_pages = []
        for s in img.segments:
            first = (-s.phys_addr) % PAGE
            n = (s.size - first) // PAGE
            seg_pages.append((s.file_offset + first, s.phys_addr + first, n))
        total = sum(n for *_, n in seg_pages)

        def page_of(pa: int):
            for fo, pa0, n in seg_pages:
                if pa0 <= pa < pa0 + n * PAGE:
                    k = (pa - pa0) // PAGE
                    return fo + k * PAGE, pa0 + k * PAGE
            return None

        pos = {}
        for h in hits:
            a, b = h["phys_addr"], h["phys_addr"] + h["length"] - 1
            for pa in range((a // PAGE - neighbors) * PAGE, (b // PAGE + neighbors + 1) * PAGE, PAGE):
                p = page_of(pa)
                if p:
                    pos[p[1]] = p[0]
        neg, zero, tries = {}, 0, 0
        cum = np.cumsum([n for *_, n in seg_pages])
        while len(neg) < n_neg and tries < 20 * n_neg and total:
            tries += 1
            g = int(rng.integers(0, total))
            si = int(np.searchsorted(cum, g, side="right"))
            k = g - (int(cum[si - 1]) if si else 0)
            fo, pa0, _ = seg_pages[si]
            fo, pa = fo + k * PAGE, pa0 + k * PAGE
            if pa in pos or pa in neg:
                continue
            if not any(mm[fo:fo + PAGE]):
                zero += 1
                continue
            neg[pa] = fo
        items = [(pa, fo, True) for pa, fo in sorted(pos.items())] + [(pa, fo, False) for pa, fo in sorted(neg.items())]
        pages = np.frombuffer(b"".join(mm[fo:fo + PAGE] for _, fo, _ in items), dtype=np.uint8).reshape(-1, PAGE) \
            if items else np.zeros((0, PAGE), np.uint8)
        np.savez_compressed(out, pages=pages, phys=np.array([i[0] for i in items], dtype=np.uint64),
                            file_offset=np.array([i[1] for i in items], dtype=np.uint64),
                            positive=np.array([i[2] for i in items], dtype=bool))
    return {"pages_positive": len(pos), "pages_negative": len(neg), "pages_total_in_dump": total,
            "zero_page_rate": round(zero / max(1, tries), 3)}
