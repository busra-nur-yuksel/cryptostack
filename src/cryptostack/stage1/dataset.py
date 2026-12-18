"""Eğitim veri seti: VM eğitim dökümlerinin saklanan sayfaları (.pages.npz) + etiketler + sentetik ekimler.

Her döküm için AUGS kez işlenir: 0. kopya çürümesiz, diğerleri rastgele çürüme modeliyle (M1-M3).
Her kopyada negatif sayfalara rastgele anahtar yapıları (sentetik pozitif) ekilir, sonra tüm bellek
(arka plan dahil) birlikte çürütülür: model "çürümüş = pozitif" gibi bir kestirme öğrenemez.

Pencere etiketi:
  1  tespit edilebilir bir artıkla (AES enc/dec çizelgesi, her iki bayt sırası; ChaCha20 durumu)
     en az min(64, uzunluk) bayt örtüşüyor
  0  hiçbir artıkla örtüşmüyor
  yok sayılır: kısmi örtüşme; ham anahtar / sabitsiz ChaCha artığı (yapısı yok, tespit edilemez);
     temiz veride etiketsiz ama gerçek görünen yapı (çekirdeğin kendi ChaCha20 RNG durumu, sshd
     anahtarları, .rodata'daki "expand 32-byte k" dizgesi): bunlar ne pozitif ne negatif sayılabilir.
Negatif pencereler alt örneklenir: döküm başına en çok HARD_CAP "zor" + RAND_CAP sıradan pencere,
ağırlık = 1 / seçilme olasılığı (model ve eşik gerçek dağılıma göre kalibre kalır).
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np

from ..crypto import chacha20_state, decryption_schedule, expand_key
from ..decay import fast as fdecay
from . import features as feat

CACHE_VERSION = 7
AUGS = 3
PLANTS_PER_AUG = 24
RAND_CAP = 12000      # döküm başına en çok bu kadar sıradan negatif pencere
HARD_CAP = 12000      # ve bu kadar "zor" negatif (ağırlık = 1 / seçilme olasılığı)
DETECTABLE = {"enc", "enc_bswap", "dec", "dec_bswap", "state"}
PAGE = 4096
ZERO_PAGES = 512

PLANT_TYPES = [  # (algo, variant, ağırlık)
    ("aes128", "enc", 3), ("aes128", "enc_bswap", 2), ("aes128", "dec", 2), ("aes128", "dec_bswap", 1),
    ("aes256", "enc", 3), ("aes256", "enc_bswap", 2), ("aes256", "dec", 2), ("aes256", "dec_bswap", 1),
    ("chacha20", "state", 4),
]


def _bswap32(b: bytes) -> bytes:
    return np.frombuffer(b, "<u4").byteswap().tobytes()


def make_struct(algo: str, variant: str, rng: np.random.Generator) -> tuple[bytes, bytes, dict]:
    if algo == "chacha20":
        key = rng.integers(0, 256, 32, dtype=np.uint8).tobytes()
        nonce = rng.integers(0, 256, 12, dtype=np.uint8).tobytes()
        ctr = int(rng.integers(0, 1 << 20))
        return key, chacha20_state(key, ctr, nonce), {"counter": ctr, "nonce": nonce.hex()}
    key = rng.integers(0, 256, 16 if algo == "aes128" else 32, dtype=np.uint8).tobytes()
    s = expand_key(key) if variant.startswith("enc") else decryption_schedule(key)
    if variant.endswith("bswap"):
        s = _bswap32(s)
    return key, s, {}


def session_of(name: str) -> str:
    return name.rsplit("_r", 1)[0]


def list_dumps(data: Path) -> list[dict]:
    """runs.jsonl içindeki başarılı dökümler; rol: train (sayfa dosyası) / test (tam döküm, cs-debian)."""
    rows = []
    seen = set()
    p = data / "runs.jsonl"
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in r or "stored_as" not in r or r["name"] in seen:
                continue
            seen.add(r["name"])
            sa = r["stored_as"]
            if sa.endswith(".pages.npz"):
                role = "train"
            elif sa.endswith((".elf.zst", ".elf", ".elf.gz")):
                role = "test"
            else:
                continue
            if r.get("split") == "test" or r.get("vm") == "cs-debian":
                role = "test" if role == "test" else "skip"
            r["role"] = role
            r["session_id"] = session_of(r["name"])
            if (data / "dumps" / sa).exists() and (data / "labels" / f"{r['name']}.json").exists():
                rows.append(r)
    return rows


def _runs(phys: np.ndarray) -> list[tuple[int, int]]:
    """Ardışık fiziksel sayfa grupları: (başlangıç indeksi, bitiş indeksi) — phys sıralı olmalı."""
    out, i = [], 0
    while i < phys.size:
        j = i + 1
        while j < phys.size and phys[j] == phys[j - 1] + PAGE:
            j += 1
        out.append((i, j))
        i = j
    return out


GAP = 512


def pack_runs(pages: np.ndarray, phys: np.ndarray, runs: list[tuple[int, int]]):
    """Sayfa gruplarını aralarında GAP sıfır bayt ile tek tampona koyar.
    (tampon, grup_ofsetleri, grup_fiziksel_adresleri, grup_uzunlukları)."""
    roff, rphys, rlen, off = [], [], [], 0
    for i0, i1 in runs:
        roff.append(off); rphys.append(int(phys[i0])); rlen.append((i1 - i0) * PAGE)
        off += (i1 - i0) * PAGE + GAP
    buf = np.zeros(max(off, 0), np.uint8)
    for (i0, i1), o, n in zip(runs, roff, rlen):
        buf[o:o + n] = pages[i0:i1].reshape(-1)
    return buf, np.array(roff, np.int64), np.array(rphys, np.int64), np.array(rlen, np.int64)


def window_phys(starts: np.ndarray, roff, rphys, rlen, win: int = feat.WIN) -> np.ndarray:
    """Tampon içi pencere başlangıcı -> fiziksel adres; pencere tamamen bir grubun içinde değilse -1."""
    r = np.searchsorted(roff, starts, side="right") - 1
    r = np.clip(r, 0, len(roff) - 1)
    ok = (starts >= roff[r]) & (starts + win <= roff[r] + rlen[r])
    return np.where(ok, rphys[r] + starts - roff[r], -1)


def buf_to_phys(off: np.ndarray, roff, rphys, rlen) -> np.ndarray:
    return window_phys(np.asarray(off, np.int64), roff, rphys, rlen, win=1)


def phys_to_buf(pa: int, roff, rphys, rlen) -> int:
    r = int(np.nonzero((rphys <= pa) & (pa < rphys + rlen))[0][0])
    return int(roff[r] + pa - rphys[r])


def _overlap(ws: np.ndarray, a0: int, alen: int) -> np.ndarray:
    return np.clip(np.minimum(ws + feat.WIN, a0 + alen) - np.maximum(ws, a0), 0, None)


def build_dump(data: Path, row: dict, seed: int = 0, augs: int = AUGS) -> dict:
    """Bir eğitim dökümünden (X, y, w, ...) dizileri. Ayrıca doğrulama için ekim kayıtları."""
    name = row["name"]
    z = np.load(data / "dumps" / row["stored_as"])
    pages, phys = z["pages"], z["phys"].astype(np.int64)
    order = np.argsort(phys)
    pages, phys = pages[order], phys[order]
    lab = json.loads((data / "labels" / f"{name}.json").read_text(encoding="utf-8"))
    hits = [(int(h["phys_addr"]), int(h["length"]), h["variant"], h["key_id"]) for h in lab["hits"]]
    det = [(a, n, v, k) for a, n, v, k in hits if v in DETECTABLE]
    ign = [(a, n) for a, n, v, _ in hits if v not in DETECTABLE]
    # sayfa dosyası tamamen sıfır sayfaları içermez (toplayıcı onları atlar), ama gerçek dökümlerin büyük
    # kısmı sıfırdır ve çürüyünce "seyrek bitli" veriye dönüşür. Modelin bunu görmesi için sahte fiziksel
    # adreslerde ZERO_PAGES sıfır sayfa eklenir (etiketleri yok, yalnızca negatif).
    zp = np.zeros((ZERO_PAGES, PAGE), np.uint8)
    pages = np.concatenate([pages, zp])
    phys = np.concatenate([phys, (1 << 44) + PAGE * np.arange(ZERO_PAGES, dtype=np.int64)])
    runs = _runs(phys)
    rs = np.random.default_rng([seed, zlib.crc32(name.encode())])
    pt_w = np.array([w for *_, w in PLANT_TYPES], float)
    pt_w /= pt_w.sum()
    Xs, ys, ws, kinds, augv, specs, arts = [], [], [], [], [], [], []
    stats = {"real_pos": 0, "synth_pos": 0, "neg_total": 0, "neg_kept": 0, "ignored": 0, "unlabeled_struct": 0}
    for aug in range(augs):
        spec = "none" if aug == 0 else fdecay.random_spec(rs)
        specs.append(spec)
        # ekim: rastgele grup, 4 bayt hizalı ofset, mevcut artıklarla çakışmasın
        plants: list[tuple[int, int, str, str]] = []
        occupied = [(a, n) for a, n, *_ in hits]
        for _ in range(PLANTS_PER_AUG):
            algo, variant, _w = PLANT_TYPES[int(rs.choice(len(PLANT_TYPES), p=pt_w))]
            key, s, _ = make_struct(algo, variant, rs)
            for _try in range(20):
                ri = int(rs.integers(len(runs)))
                i0, i1 = runs[ri]
                span = (i1 - i0) * PAGE
                if span < len(s):
                    continue
                off = 4 * int(rs.integers(0, (span - len(s)) // 4 + 1))
                pa = int(phys[i0]) + off
                if any(pa < a + n + 64 and a < pa + len(s) + 64 for a, n in occupied):
                    continue
                occupied.append((pa, len(s)))
                plants.append((pa, len(s), f"{algo}:{variant}", s))
                break
        # tüm sayfa grupları tek tampona, aralarına sıfır boşluk (pencereler grup sınırını aşmaz)
        clean, roff, rphys, rlen = pack_runs(pages, phys, runs)
        for a, n, v, st in plants:
            o = phys_to_buf(a, roff, rphys, rlen)
            clean[o:o + n] = np.frombuffer(st, np.uint8)
        starts, Fc = feat.extract(clean)
        wph = window_phys(starts, roff, rphys, rlen)
        inside = wph >= 0
        starts, Fc, wph = starts[inside], Fc[inside], wph[inside]
        if starts.size == 0:
            continue
        if aug == 0:
            F = Fc
        else:
            buf = clean.copy()
            fdecay.apply(buf, spec, np.random.default_rng([seed, aug, zlib.crc32(name.encode())]))
            _, F = feat.extract(buf)
            F = F[inside]
        if True:
            y = np.zeros(starts.size, np.int8)
            kind = np.full(starts.size, "", object)
            art = np.full(starts.size, -1, np.int32)
            ignore = np.zeros(starts.size, bool)
            for a, n, v, _k in det:
                ov = _overlap(wph, a, n)
                pos = ov >= min(64, n)
                y[pos] = 1
                kind[pos] = "real:" + v
                art[pos] = aug * 100000 + a % 49999
                ignore |= (ov > 0) & ~pos
            for a, n, v, _ in plants:
                ov = _overlap(wph, a, n)
                pos = ov >= min(64, n)
                y[pos] = 1
                kind[pos] = "synth:" + v
                art[pos] = aug * 100000 + 50000 + a % 49999
                ignore |= (ov > 0) & ~pos
            for a, n in ign:
                ignore |= _overlap(wph, a, n) > 0
            # temiz veride etiketsiz gerçek yapı -> yok say
            names = feat.FEATURE_NAMES
            unl = (Fc[:, names.index("chacha_min")] <= 8)
            for nm in ("L1_le2", "L2_le2", "L3_le2", "L4_le2"):
                unl |= Fc[:, names.index(nm)] >= 12
            unl &= y == 0
            stats["unlabeled_struct"] += int(unl.sum())
            ignore |= unl
            ignore &= y == 0
            stats["ignored"] += int(ignore.sum())
            neg = (y == 0) & ~ignore
            lmax2 = np.max([F[:, names.index(nm)] for nm in ("L1_le2", "L2_le2", "L3_le2", "L4_le2")], 0)
            lmax10 = np.max([F[:, names.index(nm)] for nm in ("L1_le10", "L2_le10", "L3_le10", "L4_le10")], 0)
            ent = F[:, names.index("entropy")]
            hard = ((F[:, names.index("chacha_min")] <= 40) | ((lmax2 >= 6) & (ent >= 4))
                    | ((lmax10 >= 16) & (ent >= 5)))
            sel = (y == 1) | neg
            stats["neg_total"] += int(neg.sum())
            stats["real_pos"] += int(((y == 1) & np.char.startswith(kind.astype(str), "real")).sum())
            stats["synth_pos"] += int(((y == 1) & np.char.startswith(kind.astype(str), "synth")).sum())
            Xs.append(F[sel]); ys.append(y[sel]); ws.append(hard[sel].astype(np.float32))
            kinds.append(kind[sel].astype(str)); arts.append(art[sel]); augv.append(np.full(int(sel.sum()), aug, np.int8))
    if not Xs:
        Xs = [np.zeros((0, feat.N_FEATURES), np.float32)]
        ys, ws, kinds, augv = [np.zeros(0, np.int8)], [np.zeros(0, np.float32)], [np.zeros(0, str)], [np.zeros(0, np.int8)]
        arts = [np.zeros(0, np.int32)]
    X, y, hard = np.concatenate(Xs), np.concatenate(ys), np.concatenate(ws) > 0
    neg = y == 0
    w = np.ones(y.size, np.float32)
    keep = y == 1
    for grp, cap in ((neg & hard, HARD_CAP), (neg & ~hard, RAND_CAP)):
        n = int(grp.sum())
        if n == 0:
            continue
        pk = min(1.0, cap / n)
        k = grp & (rs.random(y.size) < pk)
        keep |= k
        w[grp] = 1.0 / pk
    stats["neg_kept"] = int((keep & neg).sum())
    stats["neg_hard"] = int((neg & hard).sum())
    return {"X": X[keep], "y": y[keep], "w": w[keep],
            "kind": np.concatenate(kinds)[keep], "art": np.concatenate(arts)[keep],
            "aug": np.concatenate(augv)[keep], "specs": np.array(specs),
            "stats": json.dumps(stats), "version": CACHE_VERSION}


def cached_build(data: Path, row: dict, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / f"{row['name']}.npz"
    if out.exists():
        try:
            with np.load(out) as z:
                if int(z["version"]) == CACHE_VERSION:
                    return out
        except Exception:
            pass
    d = build_dump(data, row)
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **d)
    tmp.replace(out)
    return out
