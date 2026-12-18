"""İki aşamalı tarama motoru: bellek parçası -> Aşama 1 adayları -> Aşama 2 doğrulanmış anahtarlar.

Tam dökümler (.elf, .elf.zst, ham) akış halinde okunur: tüm döküm diske açılmaz ve belleğe alınmaz.
Tamamen sıfır pencereler modele verilmez, tamamen sıfır parçalar hiç işlenmez. Ardışık bellek en çok
CHUNK baytlık parçalar halinde işlenir; parçalar 2 sayfa örtüşür ve her pencere tam olarak bir parçaya
"ait" olur (Aşama 2'nin pencere dışındaki 240 bayta kadar bağlama ihtiyacı için).
"""
from __future__ import annotations

import io
import struct
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .decay import fast as fdecay
from .stage1 import features as feat
from .stage2.verify import Finding, merge_chacha, verify_region

PAGE = 4096
CHUNK = 8 << 20
OVERLAP = 2 * PAGE
MARGIN = 512            # sağ bağlam (Aşama 2: pencere sonundan 176 B + güvenlik payı)


# ---------------------------------------------------------------- Aşama 1 modeli
class Stage1:
    def __init__(self, bundle: dict):
        self.model = bundle["model"]
        self.thr = float(bundle["threshold"])
        self.bundle = bundle

    @classmethod
    def load(cls, path: str | Path) -> "Stage1":
        import joblib
        return cls(joblib.load(path))

    def proba(self, F: np.ndarray) -> np.ndarray:
        if F.shape[0] == 0:
            return np.zeros(0, np.float32)
        return self.model.predict_proba(F)[:, 1].astype(np.float32)


@dataclass
class BufResult:
    cand_phys: np.ndarray                # aday pencerelerin fiziksel başlangıçları
    cand_score: np.ndarray
    n_windows: int
    findings: list[Finding] = field(default_factory=list)


def process_buffer(buf: np.ndarray, phys0: int, s1: Stage1, own_lo: int | None = None,
                   own_hi: int | None = None, verify: bool = True) -> BufResult:
    """buf[0] fiziksel phys0'da (128'e hizalı). Yalnızca [own_lo, own_hi] aralığında başlayan pencereler
    sayılır ve doğrulanır (fiziksel adres)."""
    starts, F = feat.extract(buf)
    ph = phys0 + starts
    keep = np.ones(starts.size, bool)
    if own_lo is not None:
        keep &= ph >= own_lo
    if own_hi is not None:
        keep &= ph <= own_hi
    # tamamen sıfır pencereler: model gerekmez
    keep_idx = np.nonzero(keep & (F[:, feat.FEATURE_NAMES.index("zero_frac")] < 1.0))[0]
    p = s1.proba(F[keep_idx])
    sel = p >= s1.thr
    cand = keep_idx[sel]
    res = BufResult(ph[cand], p[sel], int(keep.sum()))
    if verify and cand.size:
        res.findings = verify_region(buf, phys0, starts[cand])
    return res


# ---------------------------------------------------------------- döküm okuma (akış)
def _open_stream(path: Path):
    if path.suffix == ".zst":
        from compression import zstd       # Python 3.14+
        return zstd.open(path, "rb")
    if path.suffix == ".gz":
        import gzip
        return gzip.open(path, "rb")
    return open(path, "rb")


def _read_exact(f, n: int) -> bytes:
    out = bytearray()
    while len(out) < n:
        b = f.read(n - len(out))
        if not b:
            break
        out += b
    return bytes(out)


def iter_ram(path: str | Path, chunk: int = CHUNK):
    """(fiziksel_adres, bytes) parçaları üretir; ELF çekirdek dökümünde yalnızca PT_LOAD segmentleri."""
    path = Path(path)
    with _open_stream(path) as f:
        head = _read_exact(f, 64)
        pos = len(head)
        segs = []
        if head[:4] == b"\x7fELF" and head[4] == 2:
            e = "<" if head[5] == 1 else ">"
            phoff, = struct.unpack_from(e + "Q", head, 0x20)
            phentsize, phnum = struct.unpack_from(e + "HH", head, 0x36)
            rest = _read_exact(f, phoff + phentsize * phnum - pos) if phoff + phentsize * phnum > pos else b""
            hdr = head + rest
            pos = len(hdr)
            for i in range(phnum):
                p_type, _fl, p_off, _va, p_pa, p_filesz = struct.unpack_from(e + "IIQQQQ", hdr, phoff + i * phentsize)
                if p_type == 1 and p_filesz:
                    segs.append((p_off, p_pa, p_filesz))
            segs.sort()
        else:
            # ham döküm: tek segment, fiziksel 0
            yield 0, head
            while True:
                b = _read_exact(f, chunk)
                if not b:
                    return
                yield None, b             # None: bir öncekinin devamı
            return
        for off, pa, size in segs:
            if off < pos:
                raise ValueError("ELF segmentleri örtüşüyor / sırasız")
            while pos < off:                                      # aradaki baytları atla
                n = len(_read_exact(f, min(chunk, off - pos)))
                if n == 0:
                    raise ValueError("dosya beklenenden kısa")
                pos += n
            done = 0
            while done < size:
                b = _read_exact(f, min(chunk, size - done))
                if not b:
                    raise ValueError("dosya beklenenden kısa")
                yield pa + done, b
                done += len(b)
                pos += len(b)


def iter_page_runs(path: str | Path, chunk: int = CHUNK):
    """Fiziksel olarak ardışık, sayfa hizalı parçalar: (phys0, uint8 dizi, son_mu). Bir parça <= chunk
    (+ örtüşme); tamamen sıfır parçalar atlanır. Aynı ardışık bölgenin devam parçası bir öncekiyle
    OVERLAP bayt örtüşür (phys0 = önceki bitiş - OVERLAP) ve önceki parça son_mu=False ile gelir."""
    prev = None              # (phys0, buf) henüz verilmemiş parça
    carry, carry_pa = b"", None
    expect = None
    for pa, b in iter_ram(path, chunk):
        if pa is None:
            pa = expect
        if carry and carry_pa + len(carry) == pa:
            b, pa = carry + b, carry_pa
        carry = b""
        expect = pa + len(b)
        lead = (-pa) % PAGE
        a = np.frombuffer(b, np.uint8)[lead:]
        pa0 = pa + lead
        npg = a.size // PAGE
        if a.size > npg * PAGE:
            carry, carry_pa = a[npg * PAGE:].tobytes(), pa0 + npg * PAGE
        if npg == 0:
            continue
        cur = a[: npg * PAGE]
        if prev is not None:
            p0, pb = prev
            if p0 + pb.size == pa0:                   # devam: önceki parçayı "devam ediyor" olarak ver
                if pb.any():
                    yield p0, pb, False
                ov = min(OVERLAP, pb.size)            # 1 sayfalık küçük parçada örtüşme < OVERLAP olabilir
                cur = np.concatenate([pb[-ov:], cur])
                pa0 -= ov
            elif pb.any():
                yield p0, pb, True
        prev = (pa0, cur)
    if prev is not None and prev[1].any():
        yield prev[0], prev[1], True


def decayed_chunks(path: str | Path, conditions: list[str], seed: int = 0):
    """Dökümü okuyup her koşul için çürütülmüş parçaları üretir: (phys0, son_mu, {koşul: (tampon, own_lo)}).
    Aynı (döküm, koşullar, seed) için her çağrıda bit bit aynı çıktıyı verir (ikinci geçiş için)."""
    state = {c: {"tail": None, "own_lo": None} for c in conditions}
    for phys0, raw, final in iter_page_runs(path):
        bufs = {}
        for ci, c in enumerate(conditions):
            st = state[c]
            buf = raw.copy()
            if st["tail"] is not None and st["tail"][0] == phys0:   # örtüşen kısım önceki parçada çürütüldü
                ov = st["tail"][1].size                             # gerçek örtüşme (küçük parçada < OVERLAP)
                buf[:ov] = st["tail"][1]
                fdecay.apply(buf[ov:], c, np.random.default_rng([seed, ci, phys0 + ov]), phys0 + ov)
            else:
                fdecay.apply(buf, c, np.random.default_rng([seed, ci, phys0]), phys0)
                st["own_lo"] = None
            bufs[c] = (buf, st["own_lo"])
            if not final:
                ov = min(OVERLAP, buf.size)
                st["tail"] = (phys0 + buf.size - ov, buf[-ov:].copy())
                own_hi = phys0 + buf.size - MARGIN - feat.WIN
                st["own_lo"] = own_hi - (own_hi - phys0) % feat.STRIDE + feat.STRIDE
            else:
                st["tail"] = None
        yield phys0, final, bufs, raw.size


def scan_dump(path: str | Path, s1: Stage1, conditions: list[str], seed: int = 0, verify: bool = True,
              progress=None, chacha_copies: bool = True) -> dict[str, dict]:
    """Dökümü her çürüme koşulu için tarar (döküm bir kez okunur). Koşul başına sonuç sözlüğü.
    chacha_copies: ChaCha20 durumu bulunduysa ikinci geçişte dökümün tamamında anahtarın ham kopyaları
    aranır ve kopyalar olasılıksal olarak birleştirilir (stage2.chacha)."""
    out = {c: {"findings": [], "cand_phys": [], "cand_score": [], "windows": 0, "seconds": 0.0,
               "chacha_groups": []} for c in conditions}
    nbytes = 0
    for phys0, final, bufs, n in decayed_chunks(path, conditions, seed):
        nbytes += n
        for c in conditions:
            t0 = time.time()
            buf, own_lo = bufs[c]
            own_hi = None if final else phys0 + buf.size - MARGIN - feat.WIN
            r = process_buffer(buf, phys0, s1, own_lo, own_hi, verify)
            o = out[c]
            o["windows"] += r.n_windows
            o["cand_phys"].append(r.cand_phys)
            o["cand_score"].append(r.cand_score)
            o["findings"] += r.findings
            o["seconds"] += time.time() - t0
        if progress:
            progress(nbytes)
    for c in conditions:
        o = out[c]
        o["cand_phys"] = np.concatenate(o["cand_phys"]) if o["cand_phys"] else np.zeros(0, np.int64)
        o["cand_score"] = np.concatenate(o["cand_score"]) if o["cand_score"] else np.zeros(0, np.float32)
        # aynı fiziksel konum iki parçada bulunduysa tekilleştir
        seen, fs = set(), []
        for f in sorted(o["findings"], key=lambda f: (f.phys_addr, f.dist_frac)):
            k = (f.algo, f.phys_addr, f.key)
            if k not in seen:
                seen.add(k)
                fs.append(f)
        o["findings"] = merge_chacha(fs)
        o["nonzero_bytes"] = nbytes
    if chacha_copies:
        _chacha_pass2(path, conditions, seed, out)
    return out


def _chacha_pass2(path, conditions, seed, out) -> None:
    from .stage2 import chacha as cc
    plan = {}
    for c in conditions:
        st = [(f.phys_addr, np.frombuffer(bytes.fromhex(f.extra["state"]), np.uint8))
              for f in out[c]["findings"] if f.algo == "chacha20" and "state" in f.extra]
        if st:
            groups = cc.cluster([x[1][16:48] for x in st])
            plan[c] = (st, groups, {gi: {} for gi in range(len(groups))})
    if not plan:
        return
    t0 = time.time()
    for phys0, final, bufs, n in decayed_chunks(path, list(plan), seed):
        for c, (st, groups, found) in plan.items():
            buf, _ = bufs[c]
            reps = [st[g[0]][1][16:48] for g in groups]
            for gi, offs in enumerate(cc.find_copies(buf, reps)):
                own = {st[j][0] + 16 for j in groups[gi]}
                for o in offs:
                    pa = phys0 + o
                    if any(abs(pa - x) < 32 for x in own):
                        continue
                    found[gi][pa] = buf[o:o + 32].copy()       # örtüşen parçalarda aynı konum tek sayılır
    for c, (st, groups, found) in plan.items():
        res = []
        for gi, g in enumerate(groups):
            # birbirine çok yakın konumlar (aynı kopyanın kaymış eşleşmesi değil, 32 B ayrı) zaten ayrı
            r = cc.combine_group([st[j][1] for j in g], list(found[gi].values()))
            r["state_phys"] = [st[j][0] for j in g]
            r["raw_phys"] = sorted(found[gi])
            res.append(r)
        out[c]["chacha_groups"] = res
        out[c]["seconds"] += (time.time() - t0) / len(plan)


def findings_json(fs: list[Finding]) -> list[dict]:
    return [asdict(f) for f in fs]
