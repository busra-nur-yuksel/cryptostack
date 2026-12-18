"""aeskeyfind / findaes yeniden uygulamalarının (cryptostack.baselines) orijinal C programlarıyla bire bir aynı
çıktı verdiğini gösterir. Sentetik bellek görüntüleri üretir (rastgele + sıfır + düşük entropili bölgeler,
ekilmiş AES çizelgeleri: FIPS sırası, ters bayt sırası, çözme çizelgesi; farklı bit hatası düzeyleri),
orijinal programları çalıştırır ve (ofset, anahtar) listelerini karşılaştırır.

Orijinal kaynaklar: aeskeyfind (github.com/makomk/aeskeyfind; 1.0 davranışı için MAX_TWEAKS=1 ile derlenir),
findaes 1.2 (sourceforge.net/projects/findaes). Linux/WSL'de:
    gcc -O2 -std=gnu99 -o aeskeyfind10 akf10.c aes.c util.c      (akf10.c: MAX_TWEAKS 0x1)
Kullanım:
    python scripts/dogrula_portlar.py --aeskeyfind10 ./aeskeyfind10 --aeskeyfind-makomk ./aeskeyfind \
        --findaes ./findaes --n 20 --out sonuclar/port_dogrulama.md
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cryptostack import baselines as bl  # noqa: E402
from cryptostack.crypto import chacha20_state, decryption_schedule, expand_key  # noqa: E402


def _bswap(b: bytes) -> bytes:
    return np.frombuffer(b, "<u4").byteswap().tobytes()


def make_image(seed: int, mb: float = 4.0) -> tuple[np.ndarray, list]:
    rng = np.random.default_rng(seed)
    n = int(mb * (1 << 20))
    img = rng.integers(0, 256, n, dtype=np.uint8)
    pg = img[: n // 4096 * 4096].reshape(-1, 4096)
    kind = rng.random(pg.shape[0])
    pg[kind < 0.3] = 0                                                  # sıfır sayfalar
    low = (kind >= 0.3) & (kind < 0.45)                                 # düşük entropili (metin benzeri)
    pg[low] = rng.integers(0x20, 0x60, (int(low.sum()), 4096), dtype=np.uint8)
    planted = []
    for t in range(40):
        algo = ["aes128", "aes256"][t % 2]
        key = bytes(rng.integers(0, 256, 16 if algo == "aes128" else 32, dtype=np.uint8))
        var = ["enc", "enc", "enc_bswap", "dec"][(t // 2) % 4]
        s = {"enc": expand_key(key), "enc_bswap": _bswap(expand_key(key)), "dec": decryption_schedule(key)}[var]
        off = int(rng.integers(0, n - 512))                             # her bayt ofseti
        sb = np.frombuffer(s, np.uint8).copy()
        nerr = int(rng.choice([0, 0, 2, 5, 8, 9, 10, 11, 14, 25]))       # eşik çevresinde hata sayısı
        if nerr:
            pos = rng.choice(sb.size * 8, nerr, replace=False)
            for p in pos:
                sb[p >> 3] ^= 1 << (p & 7)
        img[off:off + sb.size] = sb
        planted.append((off, algo, var, nerr, key.hex()))
    for t in range(10):                                                 # ChaCha20 (yalnızca McLaren testi)
        key = bytes(rng.integers(0, 256, 32, dtype=np.uint8))
        off = int(rng.integers(0, (n - 128) // 16)) * 16 + (0 if t % 3 else 4)
        img[off:off + 64] = np.frombuffer(chacha20_state(key, t, bytes(12)), np.uint8)
    return img, planted


def run_akf(binary: str, path: str) -> list[tuple[int, str, str]]:
    out = subprocess.run([binary, "-v", "-q", path], capture_output=True, text=True).stdout
    res = []
    for m in re.finditer(r"FOUND POSSIBLE (\d+)-BIT KEY AT BYTE ([0-9a-f]+)\s+KEY: ([0-9a-f]+)", out):
        res.append((int(m.group(2), 16), f"aes{m.group(1)}", m.group(3)))
    return res


def run_findaes(binary: str, path: str) -> list[tuple[int, str, str]]:
    out = subprocess.run([binary, path], capture_output=True, text=True).stdout
    res = []
    for m in re.finditer(r"Found AES-(\d+) key schedule at offset 0x([0-9a-f]+): \n([0-9a-f ]+)\n", out):
        if m.group(1) == "192":
            continue
        res.append((int(m.group(2), 16), f"aes{m.group(1)}", m.group(3).replace(" ", "")))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aeskeyfind10")
    ap.add_argument("--aeskeyfind-makomk")
    ap.add_argument("--findaes")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--mb", type=float, default=4.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    tools = [("aeskeyfind 1.0", a.aeskeyfind10, run_akf, lambda b: bl.aeskeyfind(b, 10, "1.0")),
             ("aeskeyfind makomk", a.aeskeyfind_makomk, run_akf, lambda b: bl.aeskeyfind(b, 10, "makomk")),
             ("findaes 1.2", a.findaes, run_findaes, bl.findaes)]
    stats = {t[0]: [0, 0, 0, 0.0, 0.0] for t in tools if t[1]}   # aynı görüntü, toplam bulgu, fark, sn C, sn port
    with tempfile.TemporaryDirectory() as td:
        for s in range(a.n):
            img, _ = make_image(1000 + s, a.mb)
            p = str(Path(td) / f"img{s}.raw")
            img.tofile(p)
            for name, binary, runner, port in tools:
                if not binary:
                    continue
                t0 = time.time()
                ref = runner(binary, p)
                t1 = time.time()
                mine = port(img)
                t2 = time.time()
                if name.startswith("findaes"):        # findaes çıktı sırası: ofset, sonra 128/256
                    ref, mine = sorted(ref), sorted(mine)
                st = stats[name]
                st[0] += int(ref == mine)
                st[1] += len(ref)
                st[2] += len(set(ref) ^ set(mine))
                st[3] += t1 - t0
                st[4] += t2 - t1
                if ref != mine:
                    print(f"FARK {name} görüntü {s}: yalnız C {sorted(set(ref) - set(mine))[:3]} "
                          f"yalnız port {sorted(set(mine) - set(ref))[:3]}")
    L = ["# Yeniden uygulama doğrulaması (orijinal C programlarıyla)", "",
         f"{a.n} sentetik görüntü x {a.mb} MB; ekilmiş AES çizelgeleri (her bayt ofseti, 0-25 bit hata, FIPS / ters bayt "
         "sırası / çözme çizelgesi), sıfır ve düşük entropili sayfalar.", "",
         "| Araç | Bire bir aynı görüntü | Toplam bulgu (C) | Farklı bulgu | C süre (sn) | Port süre (sn) |",
         "|---|---|---|---|---|---|"]
    for name, st in stats.items():
        L.append(f"| {name} | {st[0]} / {a.n} | {st[1]} | {st[2]} | {st[3]:.1f} | {st[4]:.1f} |")
    md = "\n".join(L) + "\n"
    print(md)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md, encoding="utf-8")
    return 0 if all(st[0] == a.n for st in stats.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
