"""Bilinen anahtarlardan türetilen bellek artıklarını bir dökümde arayıp etiket dosyası üretir.

Her anahtar için aranan "varyantlar" (bellekte gerçekte bulunabilecek biçimler):

  AES-128 / AES-256
    raw          ham anahtar (16 / 32 B)
    enc          FIPS-197 şifreleme çizelgesi (176 / 240 B), bayt sırası (AES-NI, Linux crypto, py)
    enc_bswap    aynı çizelge, 32-bit kelimeler ters bayt sırasında (OpenSSL genel C kodu, little-endian u32)
    dec          eşdeğer ters şifre çizelgesi (OpenSSL / Linux key_dec)
    dec_bswap    ters çizelge, kelimeler ters bayt sırasında
  ChaCha20
    raw          ham anahtar (32 B)
    state        RFC 8439 64 B başlangıç durumu: sabitler|anahtar|sayaç|nonce
    key_ctr_nonce sabitsiz 48 B durum (OpenSSL EVP_CHACHA_KEY yerleşimi)

Arama 4 bayt hizalı yapılır (fiziksel adrese göre): derleyiciler ve bellek ayırıcılar bu yapıları en az
4 bayt hizalar. `exhaustive=True` her bayt ofsetinde tam arama yapar (yavaş, doğrulama için).
Bir artık başka bir artığın içinde kalıyorsa (ör. ham anahtar = enc çizelgesinin ilk 16 baytı)
yalnızca büyük olan raporlanır.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from dataclasses import asdict, dataclass

import numpy as np

from ..crypto import chacha20_state, decryption_schedule, expand_key
from .memimage import MemImage

CHUNK = 64 << 20


def _bswap32(b: bytes) -> bytes:
    return np.frombuffer(b, dtype="<u4").byteswap().tobytes()


def variants(k: dict) -> dict[str, bytes]:
    key = bytes.fromhex(k["key"])
    if k["algo"] in ("aes128", "aes256"):
        enc, dec = expand_key(key), decryption_schedule(key)
        return {"raw": key, "enc": enc, "enc_bswap": _bswap32(enc), "dec": dec, "dec_bswap": _bswap32(dec)}
    if k["algo"] == "chacha20":
        st = chacha20_state(key, int(k.get("counter", 0)), bytes.fromhex(k["nonce"]))
        return {"raw": key, "state": st, "key_ctr_nonce": st[16:]}
    raise ValueError(f"bilinmeyen algoritma: {k['algo']}")


@dataclass
class Hit:
    key_id: str
    algo: str
    variant: str
    length: int
    file_offset: int
    phys_addr: int
    key_state: str          # live / freed (anahtarın ait olduğu çalıştırmadaki durum)
    run_id: str


def _scan_aligned(img: MemImage, needles: list[bytes]) -> list[tuple[int, int]]:
    """(needle_index, file_offset) listesi. 8 baytlık önek ile vektörel ön eleme + tam doğrulama."""
    pref = np.array([struct.unpack("<Q", n[:8])[0] for n in needles], dtype=np.uint64)
    order = np.argsort(pref)
    spref = pref[order]
    mm, out = img.mm, []
    for seg in img.segments:
        first = seg.file_offset + ((-seg.phys_addr) % 4)
        end = seg.file_offset + seg.size
        for phase in (0, 4):
            pos = first + phase
            while pos + 8 <= end:
                cnt = min(CHUNK // 8, (end - pos) // 8)
                vals = np.frombuffer(mm, dtype="<u8", count=cnt, offset=pos)
                idx = np.searchsorted(spref, vals)
                np.minimum(idx, len(spref) - 1, out=idx)
                for j in np.nonzero(spref[idx] == vals)[0]:
                    off = pos + 8 * int(j)
                    v = vals[j]
                    for t in range(int(idx[j]), len(spref)):          # aynı öneke sahip tüm iğneler
                        if spref[t] != v:
                            break
                        ni = int(order[t])
                        n = needles[ni]
                        if mm[off:off + len(n)] == n:
                            out.append((ni, off))
                pos += 8 * cnt
    return out


def _scan_exhaustive(img: MemImage, needles: list[bytes]) -> list[tuple[int, int]]:
    out = []
    for ni, n in enumerate(needles):
        p = img.mm.find(n)
        while p != -1:
            out.append((ni, p))
            p = img.mm.find(n, p + 1)
    return out


def label_dump(dump: str, keys: list[dict], exhaustive: bool = False) -> dict:
    t0 = time.time()
    needles, meta = [], []
    for k in keys:
        for vname, b in variants(k).items():
            needles.append(b)
            meta.append((k, vname))
    with MemImage(dump) as img:
        raw = (_scan_exhaustive if exhaustive else _scan_aligned)(img, needles) if needles else []
        hits = []
        for ni, off in raw:
            k, vname = meta[ni]
            pa = img.phys(off)
            if pa is None:                         # ELF başlık / not alanı: RAM değil
                continue
            hits.append(Hit(k["id"], k["algo"], vname, len(needles[ni]), off, pa, k.get("state", "?"),
                            k.get("run_id", "?")))
        # iç içe artıkları ayıkla
        hits.sort(key=lambda h: (h.file_offset, -h.length))
        kept: list[Hit] = []
        for h in hits:
            if any(o.key_id == h.key_id and o.file_offset <= h.file_offset
                   and h.file_offset + h.length <= o.file_offset + o.length for o in kept[-8:]):
                continue
            kept.append(h)
        summary = {}
        for k in keys:
            hs = [h for h in kept if h.key_id == k["id"]]
            summary[k["id"]] = {"algo": k["algo"], "state": k.get("state"), "impl": k.get("impl"),
                                "run_id": k.get("run_id"), "hits": len(hs),
                                "variants": sorted({h.variant for h in hs})}
        return {
            "dump": dump, "format": "elf" if img.is_elf else "raw", "ram_bytes": img.ram_bytes,
            "segments": [asdict(s) for s in img.segments], "search": "exhaustive" if exhaustive else "aligned4",
            "keys": keys, "summary": summary, "hits": [asdict(h) for h in kept],
            "label_seconds": round(time.time() - t0, 1),
        }


def keys_from_manifests(paths: list[str]) -> list[dict]:
    keys = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        for k in m["keys"]:
            keys.append({**k, "run_id": m["run_id"]})
    return keys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Dökümü bilinen anahtarlarla etiketle")
    ap.add_argument("dump")
    ap.add_argument("manifests", nargs="+", help="guest_agent manifest JSON dosyaları")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--exhaustive", action="store_true", help="her bayt ofsetinde ara (yavaş)")
    a = ap.parse_args(argv)
    res = label_dump(a.dump, keys_from_manifests(a.manifests), a.exhaustive)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(format_summary(res))
    return 0


def format_summary(res: dict) -> str:
    lines = [f"{res['dump']}: {res['ram_bytes'] / 2**20:.0f} MiB RAM, {len(res['hits'])} artık, "
             f"{res['label_seconds']} sn"]
    w = max((len(k) for k in res["summary"]), default=0) + 2
    for kid, s in res["summary"].items():
        lines.append(f"  {kid:<{w}}{s['algo']:<10}{s['impl'] or '':<9}{s['state'] or '':<8}"
                     f"bulunan={s['hits']:<3} {','.join(s['variants'])}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
