"""Karşılaştırma (H6) için mevcut araçların yazarların tanımına göre yeniden uygulanması + bağımsız referans tarama.

Bütün tarayıcılar aynı uint8 tamponu alır (CryptoStack'in gördüğü aynı çürümüş bellek parçası) ve
(ofset, algoritma, anahtar_hex) listesi döndürür. Döngüler NumPy ile vektörel yazılmıştır; karar kuralları
orijinal C kodlarıyla bire bir aynıdır (tests/test_baselines.py ve scripts/dogrula_portlar.py orijinal
ikili dosyalarla karşılaştırır).

1. aeskeyfind 1.0 (Halderman vd. 2008; N. Heninger, A. Feldman). Her BAYT ofsetinde:
     - entropi testi: 176 baytlık pencerede herhangi bir bayt 8'den fazla tekrarlıyorsa atla;
     - AES-256: 7 satır x 8 sütun çizelge bağıntısının (son satırda 4) popcount toplamı <= eşik ise anahtar;
     - AES-128: 10 satır x 4 sütun bağıntı toplamı < eşik (orijinalde katı küçüktür) ise anahtar.
   Varsayılan eşik 10 bit. Bit düzeltmesi YAPMAZ: bulunan konumdaki (çürümüş) ilk 16/32 bayt anahtar olarak
   yazılır. Yalnızca FIPS bayt sırasındaki şifreleme çizelgesini tanır.
   variant="makomk": A. Thornton'ın 2017 çatalı (github.com/makomk/aeskeyfind); AES-128 için ek olarak ters
   sıralı ve InvMixColumns uygulanmış (çözme) çizelgeleri de dener.
2. findaes 1.2 (J. Kornblum, 2011-2012). Her bayt ofsetinde aynı entropi testi; AES-128/256 şifreleme
   çizelgesinin TAM (hatasız) eşleşmesi. (AES-192 test kümesinde olmadığı için atlanır.)
3. McLaren vd. (2019), "Deriving ChaCha20 key streams from targeted memory analysis", Algoritma 3:
   ofset 16'şar ilerletilir; "expand 32-byte k" sabiti BİREBİR eşleşir ve ardındaki 32 baytın Shannon
   entropisi (bit/bayt, 32 bayt üzerinde) > 4.5 ise anahtar; bulunca 64, bulunmazsa 16 bayt ilerlenir.
   Yazarların kodu yayımlanmadığı için makaledeki tanıma göre yeniden uygulanmıştır.

Referans (H5 çapraz kontrol / kesinlik ölçümü için, araç DEĞİL): bozulmasız bellekte 4 bayt hizalı, TAM
(0 bit hata) AES çizelgeleri (şifreleme/çözme x iki bayt sırası x 128/256) ve sabiti birebir eşleşen,
anahtar alanı rastgele görünen (Shannon entropisi >= 4.0 bit/bayt) ChaCha20 durum matrisleri. Tam bir çizelgenin rastgele veride oluşma olasılığı AES-128 için
2^-1280'dir (40 bağıntı kelimesi); bulunan her yapı gerçek bir anahtardır. Manifestte olmayanlar misafirin kendi
anahtarlarıdır (çekirdek, sshd ...).
"""
from __future__ import annotations

import numpy as np

from .crypto.aes import SBOX
from .stage2.verify import text_like

_S = SBOX.astype(np.uint32)
# aeskeyfind'in rcon tablosu: rcon[1] = 0x01
_RCON = np.array([0x8D, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D, 0x9A],
                 np.uint32)
_XT = np.array([((x << 1) ^ 0x1B) & 0xFF if x & 0x80 else (x << 1) for x in range(256)], np.uint32)
CHACHA_CONST = b"expand 32-byte k"
# Referans ChaCha20 durumu: anahtar alanı rastgele görünmeli. 32 rastgele baytın Shannon entropisi ort. ~4.87
# bit/bayt (sd ~0.07); 4.0'ın altı rastgele anahtarda pratikte görülmez, sıfırlanmış/yapılı alanları eler.
REF_MIN_ENTROPY = 4.0


# ---------------------------------------------------------------- kelime işlemleri (vektörel)
def _sbox_bytes(w: np.ndarray) -> np.ndarray:
    return (_S[w & 0xFF] | (_S[(w >> 8) & 0xFF] << 8) | (_S[(w >> 16) & 0xFF] << 16) | (_S[w >> 24] << 24))


def _key_core(w: np.ndarray, i: int) -> np.ndarray:
    """aeskeyfind key_core: bayt j -> konum (j-1)%4 (RotWord), S-kutusu, bayt 0'a rcon[i]."""
    t = (_S[(w >> 8) & 0xFF] | (_S[(w >> 16) & 0xFF] << 8) | (_S[w >> 24] << 16) | (_S[w & 0xFF] << 24))
    return t ^ _RCON[i]


def _mixcol(w: np.ndarray) -> np.ndarray:
    """aeskeyfind-makomk unconvert_key: tek kelimeye MixColumn (bayt 0 = en düşük bayt)."""
    a0, a1, a2, a3 = w & 0xFF, (w >> 8) & 0xFF, (w >> 16) & 0xFF, w >> 24
    t = a0 ^ a1 ^ a2 ^ a3
    b0 = a0 ^ t ^ _XT[a0 ^ a1]
    b1 = a1 ^ t ^ _XT[a1 ^ a2]
    b2 = a2 ^ t ^ _XT[a2 ^ a3]
    b3 = a3 ^ t ^ _XT[a3 ^ a0]
    return (b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)).astype(np.uint32)


def _pc(x: np.ndarray) -> np.ndarray:
    return np.bitwise_count(x).astype(np.int32)


class _Words:
    """Konum dizisi idx için 'mantıksal' çizelge kelimesi k'yı verir. reverse: R satırlık çizelge ters sıralı
    (çözme çizelgesi düzeni); mix: iç satırlara MixColumn (InvMixColumns'u geri alır)."""

    def __init__(self, W: np.ndarray, rows: int, reverse: bool = False, mix: bool = False):
        self.W, self.R, self.rev, self.mix = W, rows, reverse, mix

    def __call__(self, k: int, idx) -> np.ndarray:
        """idx: konum dizisi ya da ilk n konum için int (bitişik dilim, hızlı)."""
        row, col = divmod(k, 4)
        src = 4 * (self.R - 1 - row) + col if self.rev else k
        w = self.W[src:src + idx] if isinstance(idx, int) else self.W[idx + src]
        if self.mix and 1 <= row <= self.R - 2:
            w = _mixcol(w)
        return w


def _constraints(nk: int):
    """(satır, sütun) sırası; aeskeyfind'deki döngü sırasıyla aynı."""
    if nk == 4:
        return [[(r, c) for c in range(4)] for r in range(1, 11)]
    return [[(r, c) for c in range(8) if not (r == 7 and c >= 4)] for r in range(1, 8)]


def _residual(get: _Words, nk: int, r: int, c: int, idx: np.ndarray) -> np.ndarray:
    if c == 0:
        return _pc(_key_core(get(nk * r - 1, idx), r) ^ get(nk * (r - 1), idx) ^ get(nk * r, idx))
    if nk == 8 and c == 4:
        return _pc(_sbox_bytes(get(nk * r + 3, idx)) ^ get(nk * (r - 1) + 4, idx) ^ get(nk * r + 4, idx))
    return _pc(get(nk * r + c - 1, idx) ^ get(nk * (r - 1) + c, idx) ^ get(nk * r + c, idx))


def _sched_scan(get: _Words, n: int, nk: int, thr: int, strict: bool,
                idx: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """n konumda (ya da verilen idx konumlarında) çizelge bağıntı toplamı <= eşik (strict: < eşik).
    Toplam monoton arttığı için her bağıntıdan sonra budanır; sonuç orijinal döngüyle aynıdır (orijinal de
    satır toplamı eşiği aşınca durur). Ucuz (S-kutusuz) bağıntılar önce hesaplanır."""
    lim = thr - 1 if strict else thr
    cons = [rc for row in _constraints(nk) for rc in row]
    # ilk bağıntı S-kutulu (c=0): sıfır ve sabit bellek onu sağlamaz (S(0)=0x63); sonra ucuz bağıntılar
    cons.sort(key=lambda rc: (rc != (1, 0), rc[1] in (0, 4) if nk == 8 else rc[1] == 0))
    if idx is None:                       # ilk bağıntı bitişik dilimlerle, tüm konumlarda
        r, c = cons[0]
        res = _residual(get, nk, r, c, n)
        idx = np.nonzero(res <= lim)[0]
        tot = res[idx]
        cons = cons[1:]
    else:
        idx = idx.astype(np.int64)
        tot = np.zeros(idx.size, np.int32)
    for r, c in cons:
        if idx.size == 0:
            break
        tot += _residual(get, nk, r, c, idx)
        keep = tot <= lim
        if not keep.all():
            idx, tot = idx[keep], tot[keep]
    return idx, tot


def _low_entropy(buf: np.ndarray, pos: np.ndarray, win: int = 176) -> np.ndarray:
    """aeskeyfind / findaes entropi testi: pencerede herhangi bir bayt > 8 kez."""
    out = np.zeros(pos.size, bool)
    for t, p in enumerate(pos):
        out[t] = np.bincount(buf[p:p + win], minlength=256).max() > 8
    return out


def _aligned_words(buf: np.ndarray, r: int) -> np.ndarray:
    m = (buf.size - r) // 4
    return buf[r:r + 4 * m].view("<u4")


# ---------------------------------------------------------------- aeskeyfind / findaes
def aeskeyfind(buf: np.ndarray, threshold: int = 10, variant: str = "1.0") -> list[tuple[int, str, str]]:
    """aeskeyfind 1.0 (variant='makomk' için 2017 çatalı). [(ofset, 'aes128'|'aes256', anahtar_hex)],
    orijinal programın yazdırdığı sırayla (ofset artan, aynı ofsette önce 256 sonra 128 / tweak sırası)."""
    buf = np.ascontiguousarray(buf, np.uint8)
    last = buf.size - 240                      # find_keys(image, len - 240): i < last
    if last <= 0:
        return []
    hits = []                                  # (ofset, sıra, algo)
    for r in range(4):
        n = (last - r + 3) // 4                # i = r + 4j < last
        if n <= 0:
            continue
        W = _aligned_words(buf, r)
        j, _ = _sched_scan(_Words(W, 15), n, 8, threshold, strict=False)
        hits += [(r + 4 * int(x), 0, "aes256") for x in j]
        tweaks = [(False, False)] if variant == "1.0" else [(False, False), (False, True), (True, False), (True, True)]
        for ti, (rev, mix) in enumerate(tweaks):
            j, _ = _sched_scan(_Words(W, 11, reverse=rev, mix=mix), n, 4, threshold, strict=True)
            hits += [(r + 4 * int(x), 1 + ti, ("aes128", rev, mix)) for x in j]
    if not hits:
        return []
    pos = np.array(sorted({h[0] for h in hits}), np.int64)
    bad = dict(zip(pos.tolist(), _low_entropy(buf, pos).tolist()))
    out = []
    for off, _o, algo in sorted(hits, key=lambda h: (h[0], h[1])):
        if bad[off]:
            continue
        if algo == "aes256":
            out.append((off, "aes256", buf[off:off + 32].tobytes().hex()))
        else:
            _, rev, mix = algo
            out.append((off, "aes128", _tweaked_key(buf, off, rev, mix)))
    return out


def _tweaked_key(buf: np.ndarray, off: int, rev: bool, mix: bool) -> str:
    W = buf[off:off + 176].view("<u4")
    g = _Words(W, 11, reverse=rev, mix=mix)
    z = np.zeros(1, np.int64)
    return np.concatenate([g(k, z) for k in range(4)]).astype("<u4").tobytes().hex()


def findaes(buf: np.ndarray) -> list[tuple[int, str, str]]:
    """findaes 1.2: entropi testi + TAM AES-128/256 şifreleme çizelgesi, her bayt ofseti."""
    buf = np.ascontiguousarray(buf, np.uint8)
    out = []
    for nk, sz, rows, algo in ((4, 176, 11, "aes128"), (8, 240, 15, "aes256")):
        last = buf.size - sz + 1
        for r in range(4):
            n = (last - r + 3) // 4
            if n <= 0:
                continue
            j, _ = _sched_scan(_Words(_aligned_words(buf, r), rows), n, nk, 0, strict=False)
            for x in j:
                off = r + 4 * int(x)
                out.append((off, algo, buf[off:off + 4 * nk].tobytes().hex()))
    if not out:
        return []
    pos = np.array([o[0] for o in out], np.int64)
    bad = _low_entropy(buf, pos)
    return sorted([o for o, b in zip(out, bad) if not b], key=lambda o: (o[0], o[1] == "aes128"))


# ---------------------------------------------------------------- McLaren vd. (2019)
def shannon_entropy(b: bytes | np.ndarray) -> float:
    c = np.bincount(np.frombuffer(bytes(b), np.uint8), minlength=256)
    p = c[c > 0] / c.sum()
    return float(-(p * np.log2(p)).sum())


def mclaren(buf: np.ndarray, threshold: float = 4.5, step: int = 16, hit_step: int = 64,
            start: int = 0) -> list[tuple[int, str, str]]:
    """McLaren vd. (2019) Algoritma 3: i += 16; sabit birebir ve entropy(extract[i+16:i+48]) > 4.5 ise anahtar,
    i += 64. start: tamponun ilk ofseti (parçalı taramada 16'ya hizalı fiziksel adres korunur)."""
    buf = np.ascontiguousarray(buf, np.uint8)
    assert step == 16, "McLaren Algoritma 3: 16 baytlık adım"
    m = (buf.size - start) // 16
    if m <= 0:
        return []
    q8 = buf[start:start + 16 * m].reshape(m, 16).view("<u8")
    c0, c1 = np.frombuffer(CHACHA_CONST, "<u8")
    cand = np.nonzero((q8[:, 0] == c0) & (q8[:, 1] == c1))[0]
    out, nxt = [], 0
    for t in cand:                              # sıralı geçiş: bulununca 64 atla
        i = start + int(t) * step
        if i < nxt or i + 48 > buf.size:
            continue
        key = buf[i + 16:i + 48]
        if shannon_entropy(key) > threshold:
            out.append((i, "chacha20", key.tobytes().hex()))
            nxt = i + hit_step
    return out


# ---------------------------------------------------------------- referans (bozulmasız bellek)
def reference_structures(buf: np.ndarray) -> list[tuple[int, str, str, str]]:
    """4 bayt hizalı TAM yapılar: [(ofset, algo, anahtar_hex, varyant)]. buf[0] 4'e hizalı olmalı."""
    buf = np.ascontiguousarray(buf, np.uint8)
    out = []
    W = _aligned_words(buf, 0)
    Wb = W.byteswap()
    # hızlı ön eleme: hatasız çizelgede doğrusal bağıntılar TAM sıfırdır (bayt sırası XOR'u etkilemez;
    # InvMixColumns doğrusal olduğu için çözme çizelgesinin iç satırlarında da geçerlidir).
    # Sabit/sıfır bellek bu bağıntıları da sağlar; iki kelimenin farklı olması istenir (gerçek çizelgede 2^-32).
    pre = {("aes128", False): (5, 4, 1), ("aes256", False): (9, 8, 1),
           ("aes128", True): (5, 4, 9), ("aes256", True): (5, 4, 13)}
    for nk, rows, algo in ((4, 11, "aes128"), (8, 15, "aes256")):
        n = W.size - 4 * rows + 1
        if n <= 0:
            continue
        for rev in (False, True):
            a, b, c = pre[(algo, rev)]
            ok = (W[a:a + n] ^ W[b:b + n] ^ W[c:c + n]) == 0
            ok &= W[a:a + n] != W[b:b + n]
            cand = np.nonzero(ok)[0]
            if cand.size == 0:
                continue
            for words, bs in ((W, False), (Wb, True)):
                g = _Words(words, rows, reverse=rev, mix=rev)
                j, _ = _sched_scan(g, n, nk, 0, strict=False, idx=cand)
                for x in j:
                    x = int(x)
                    z = np.array([x], np.int64)
                    key = np.concatenate([g(k, z) for k in range(nk)]).astype("<u4").tobytes()
                    if len(set(key)) < 4:
                        continue
                    var = ("dec" if rev else "enc") + ("_bswap" if bs else "")
                    out.append((4 * x, algo, key.hex(), var))
    c = np.frombuffer(CHACHA_CONST, "<u4")
    n = W.size - 16 + 1
    if n > 0:
        m = np.nonzero(W[:n] == c[0])[0]
        for t in m:
            t = int(t)
            if np.array_equal(W[t:t + 4], c):
                key = buf[4 * t + 16:4 * t + 48]
                if shannon_entropy(key) >= REF_MIN_ENTROPY and not text_like(key):
                    out.append((4 * t, "chacha20", key.tobytes().hex(), "state"))
    return out


def near(a_hex: str, b_hex: str, max_bits: int = 64) -> bool:
    a, b = bytes.fromhex(a_hex), bytes.fromhex(b_hex)
    if len(a) != len(b):
        return False
    return int(np.bitwise_count(np.frombuffer(a, np.uint8) ^ np.frombuffer(b, np.uint8)).sum()) <= max_bits
