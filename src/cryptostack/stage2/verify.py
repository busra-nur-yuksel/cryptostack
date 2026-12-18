"""Aşama 2: deterministik doğrulama ve anahtar kurtarma (hata yayılımsız yerel kontroller).

Aşama 1'in işaretlediği her 256 B pencere için, pencereyle en az 64 bayt örtüşen her 4 bayt hizalı
başlangıç ve her yapı tipi (AES-128/256 x şifreleme/çözme çizelgesi x bayt sırası, ChaCha20 durumu)
bir hipotezdir.

AES (3 adım):
  1. Ön eleme: yalnızca gözlenen baytlardan hesaplanan doğrusal FIPS-197 bağıntıları
     (bkz. stage1.features). Her bağıntı 3 kelime kullanır; bir bit hatası en çok 3 bağıntıyı bozar,
     hiçbir hata zincirleme yayılmaz. Bit başına ortalama artık <= PRE_MAX olmalı (rastgele veride 0.5).
  2. Anahtar kurtarma: çizelgenin her Nk kelimelik penceresi tersine çevrilerek aday anahtarlar
     (FIPS-197 çizelgesi tersinirdir), en iyisinden tek bit çevirmeli açgözlü arama.
  3. Kabul: aday anahtarın TAM çizelgesi (S-kutusu ve Rcon dahil) gözlenenle bit bazında
     karşılaştırılır; uzaklık / bit <= ACCEPT_MAX (0.25) olmalı.
     Kanıtlanabilir yanlış alarm sınırı: rastgele (anahtar çizelgesi olmayan) n bitlik veri için
     2^k olası anahtarın HERHANGİ birinin bu eşiği geçme olasılığı <= 2^k * 2^(-n(1-H(0.25))).
     AES-128: 2^128 * 2^-265.7 = 2^-137,  AES-256: 2^256 * 2^-362.3 = 2^-106 (konum başına).
     Yani kabul edilen her AES anahtarı gerçek bir anahtar çizelgesinden gelir. Gerçek bir çizelgenin
     kaydırılmış / ters sıralı "takma ad" okumalarını elemek için ayrıca her tur anahtarında uzaklık
     <= BLOCK_MAX (0.35) istenir (takma adlarda en az bir tur ~0.5, ölçülen en düşük 0.47).
  4. Tutarlılık: uzaklık, bağıntı artıklarından anahtardan bağımsız tahmin edilen çürüme oranı f
     ile uyumlu olmalı (<= 1.15 f + 0.008; ayrıca hiçbir bit sütununda beklenenden fazla uyuşmazlık olmamalı). Gerçek anahtarın birkaç bit farklı "komşuları" elenir.
ChaCha20:
  "expand 32-byte k" sabitine (128 bit) Hamming uzaklığı <= CHACHA_MAX (24) ve anahtar kısmı dejenere
  değil. Sınır: konum başına P(Bin(128, .5) <= 24) ~ 2^-39. Anahtarın kendisinde fazlalık yoktur;
  bit hataları düzeltilemez, yalnızca aynı anahtarın birden çok kopyası varsa çoğunluk oyu kullanılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..crypto.aes import INV_SBOX, NK, NR, RCON, SBOX

PRE_MAX = 0.30
PRE_RATIO = 0.6
RADIUS_MAX_FLIP = 0.05
ACCEPT_MAX = 0.25
BLOCK_MAX = 0.35
CONSIST_A, CONSIST_B = 1.15, 0.008
COL_Z, COL_C = 3.0, 2.0
CHACHA_MAX = 24
CHACHA_TEXT_FILTER = True     # v12: metin/yapılı veri süzgeci (bkz. text_like); final test (v9) bu süzgeç olmadan yapıldı
MIN_OVERLAP = 64

_S = SBOX.astype(np.uint8)
_IS = INV_SBOX.astype(np.uint8)
_RC = RCON.astype(np.uint8)


def _xt(a):
    return (((a.astype(np.uint16) << 1) ^ np.where(a & 0x80, 0x1B, 0)) & 0xFF).astype(np.uint8)


def _mul_table(c: int) -> np.ndarray:
    a = np.arange(256, dtype=np.uint8)
    r = np.zeros(256, np.uint8)
    p = a.copy()
    while c:
        if c & 1:
            r ^= p
        p = _xt(p)
        c >>= 1
    return r


M2, M3, M9, M11, M13, M14 = (_mul_table(c) for c in (2, 3, 9, 11, 13, 14))


# ---------------------------------------------------------------- toplu (vektörel) AES çizelgeleri
def expand_batch(keys: np.ndarray) -> np.ndarray:
    """keys (N, 16|32) uint8 -> şifreleme çizelgeleri (N, 4*(Nr+1), 4) uint8."""
    n, kl = keys.shape
    nk, nr = NK[kl], NR[kl]
    w = np.zeros((n, 4 * (nr + 1), 4), np.uint8)
    w[:, :nk] = keys.reshape(n, nk, 4)
    for i in range(nk, 4 * (nr + 1)):
        t = w[:, i - 1]
        if i % nk == 0:
            t = _S[t[:, [1, 2, 3, 0]]]
            t[:, 0] ^= _RC[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = _S[t]
        w[:, i] = w[:, i - nk] ^ t
    return w


def _inv_mix(b: np.ndarray) -> np.ndarray:
    """b (..., 4) sütunlar -> InvMixColumns."""
    a0, a1, a2, a3 = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([M14[a0] ^ M11[a1] ^ M13[a2] ^ M9[a3], M9[a0] ^ M14[a1] ^ M11[a2] ^ M13[a3],
                     M13[a0] ^ M9[a1] ^ M14[a2] ^ M11[a3], M11[a0] ^ M13[a1] ^ M9[a2] ^ M14[a3]], -1)


def _mix(b: np.ndarray) -> np.ndarray:
    a0, a1, a2, a3 = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([M2[a0] ^ M3[a1] ^ a2 ^ a3, a0 ^ M2[a1] ^ M3[a2] ^ a3,
                     a0 ^ a1 ^ M2[a2] ^ M3[a3], M3[a0] ^ a1 ^ a2 ^ M2[a3]], -1)


def dec_batch(enc: np.ndarray) -> np.ndarray:
    """Şifreleme çizelgesinden eşdeğer ters çizelge (FIPS-197 5.3.5, OpenSSL/Linux key_dec)."""
    n, words, _ = enc.shape
    blocks = enc.reshape(n, words // 4, 4, 4)[:, ::-1].copy()
    blocks[:, 1:-1] = _inv_mix(blocks[:, 1:-1])
    return blocks.reshape(n, words, 4)


def dec_to_enc(dec: np.ndarray) -> np.ndarray:
    n, words, _ = dec.shape
    blocks = dec.reshape(n, words // 4, 4, 4).copy()
    blocks[:, 1:-1] = _mix(blocks[:, 1:-1])
    return blocks[:, ::-1].reshape(n, words, 4)


def invert_batch(w: np.ndarray, start: int, nk: int) -> np.ndarray:
    """w (N, nk, 4): çizelgenin `start` kelime indeksindeki nk kelime -> anahtarlar (N, 4*nk)."""
    n = w.shape[0]
    full = {start + j: w[:, j] for j in range(nk)}
    for i in range(start + nk - 1, nk - 1, -1):
        t = full[i - 1]
        if i % nk == 0:
            t = _S[t[:, [1, 2, 3, 0]]]
            t[:, 0] ^= _RC[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = _S[t]
        full[i - nk] = full[i] ^ t
    return np.concatenate([full[j] for j in range(nk)], 1).reshape(n, 4 * nk)


# ---------------------------------------------------------------- hipotez tipleri
@dataclass(frozen=True)
class AesType:
    name: str           # aes128_enc, aes256_dec ...
    key_len: int
    dec: bool

    @property
    def words(self) -> int:
        return 4 * (NR[self.key_len] + 1)

    @property
    def length(self) -> int:
        return 4 * self.words

    @property
    def algo(self) -> str:
        return f"aes{self.key_len * 8}"

    def lin_relations(self) -> tuple[np.ndarray, int, int]:
        """(göreli k indeksleri, a, b): W[k]^W[k-a]^W[k-b] = 0 olması gereken kelimeler."""
        nk = NK[self.key_len]
        if not self.dec:
            ks = [k for k in range(nk, self.words) if k % 4]
            return np.array(ks), nk, 1
        nr = NR[self.key_len]
        if nk == 4:     # bloklar p ve p-1 ikisi de InvMixColumns'lu (1..nr-1)
            ks = [4 * p + j for p in range(2, nr) for j in (1, 2, 3)]
            return np.array(ks), 4, 5
        ks = [4 * p + j for p in range(3, nr) for j in (1, 2, 3)]     # bloklar p ve p-2
        return np.array(ks), 8, 9


AES_TYPES = [AesType(f"aes{8 * kl}_{'dec' if d else 'enc'}", kl, d) for kl in (16, 32) for d in (False, True)]

CHACHA_CONST = np.frombuffer(b"expand 32-byte k", np.uint8)


@dataclass
class Finding:
    algo: str
    key: str                    # hex
    variant: str                # enc, enc_bswap, dec, dec_bswap, state
    phys_addr: int
    length: int
    dist_frac: float            # gözlenen ile kurtarılan anahtarın yapısı arasındaki bit uzaklığı / bit
    checked_bits: int
    extra: dict = field(default_factory=dict)


def _bswap(b: np.ndarray) -> np.ndarray:
    return b.reshape(-1, 4)[:, ::-1].reshape(b.shape)


def _model_layout(keys: np.ndarray, t: AesType) -> np.ndarray:
    enc = expand_batch(keys)
    return (dec_batch(enc) if t.dec else enc).reshape(keys.shape[0], -1)


def _dist(keys: np.ndarray, t: AesType, obs: np.ndarray) -> np.ndarray:
    return np.bitwise_count(_model_layout(keys, t) ^ obs[None, :]).sum(1, dtype=np.int64)


def invert_all(words: np.ndarray, nk: int) -> np.ndarray:
    """words (n, 4): tam çizelge tahmini. Her başlangıç s = 0..n-nk için words[s:s+nk]'dan geri
    çözülen anahtar; tek döngüde, tüm başlangıçlar birlikte (vektörel). (n-nk+1, 4*nk) döndürür."""
    n = words.shape[0]
    S = n - nk + 1
    full = np.broadcast_to(words, (S, n, 4)).copy()
    s_idx = np.arange(S)
    for i in range(n - 1, nk - 1, -1):
        act = s_idx >= i - nk + 1          # bu satırlarda w[i-nk] henüz gözlemden değil, türetilecek
        if not act.any():
            continue
        t = full[act, i - 1]
        if i % nk == 0:
            t = _S[t[:, [1, 2, 3, 0]]]
            t[:, 0] ^= _RC[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = _S[t]
        full[act, i - nk] = full[act, i] ^ t
    return full[:, :nk].reshape(S, 4 * nk)


def _checks(t: AesType) -> list[tuple[int, int, int, int]]:
    """(k, k-a, k-b, tip) üçlüleri; tip 0 doğrusal, 1 SubWord, 2+r RotSub + Rcon[r] (yalnız şifreleme)."""
    nk = NK[t.key_len]
    if t.dec:
        rel, a, b = t.lin_relations()
        return [(int(k), int(k) - a, int(k) - b, 0) for k in rel]
    out = []
    for k in range(nk, t.words):
        if k % nk == 0:
            out.append((k, k - nk, k - 1, 2 + k // nk - 1))
        elif nk > 6 and k % nk == 4:
            out.append((k, k - nk, k - 1, 1))
        else:
            out.append((k, k - nk, k - 1, 0))
    return out


def _rotr8(x):
    return (x >> np.uint32(8)) | (x << np.uint32(24))


def _subword(x: np.ndarray) -> np.ndarray:
    return _S[x.view(np.uint8)].view("<u4")


def bitflip_decode(words: np.ndarray, t: AesType, rounds: int = 12) -> np.ndarray:
    """Gallager tipi bit çevirmeli kod çözme: her bit için içinde yer aldığı (doğrusal) kontrollerin kaçının
    sağlanmadığı sayılır; çoğunluğu bozuk olan bitler çevrilir. S-kutusu kontrollerinde yalnızca doğrusal
    giren iki kelime (W[k], W[k-Nk]) suçlanır. Gözlem domeninde çalışır, hata yaymaz."""
    W = words.astype("<u4").copy()
    ck = _checks(t)
    K = np.array([c[0] for c in ck]); A = np.array([c[1] for c in ck]); B = np.array([c[2] for c in ck])
    typ = np.array([c[3] for c in ck])
    rc = np.where(typ >= 2, _RC[np.clip(typ - 2, 0, 9)], 0).astype(np.uint32)
    lin = typ == 0
    blame_b = lin                                   # W[k-b] yalnızca doğrusal kontrolde suçlanır
    deg = np.zeros(W.size, np.int32)
    np.add.at(deg, K, 1); np.add.at(deg, A, 1); np.add.at(deg, B[blame_b], 1)
    for _ in range(rounds):
        x = W[B]
        f = np.where(lin, x, np.where(typ == 1, _subword(x.copy()), _rotr8(_subword(x.copy()))))
        res = W[K] ^ W[A] ^ f ^ rc
        bits = np.unpackbits(res.view(np.uint8).reshape(-1, 4), axis=1, bitorder="little").astype(np.int16)
        cnt = np.zeros((W.size, 32), np.int16)
        np.add.at(cnt, K, bits); np.add.at(cnt, A, bits); np.add.at(cnt, B[blame_b], bits[blame_b])
        thr = np.maximum(2, (deg[:, None] + 1) // 2 + (deg[:, None] % 2 == 0))
        flip = (cnt >= thr) & (deg[:, None] >= 2)
        if not flip.any():
            break
        m = np.packbits(flip.astype(np.uint8), axis=1, bitorder="little").reshape(-1).view("<u4")
        W ^= m
    return W


def recover_aes(obs: np.ndarray, t: AesType, radius: bool = True) -> tuple[bytes, int]:
    """obs: doğal bayt sırasında gözlenen çizelge (t.length bayt). (anahtar, bit uzaklığı) döndürür."""
    nk = NK[t.key_len]
    nbits_total = obs.size * 8
    good = 0.30 * nbits_total
    cleaned = bitflip_decode(obs.view("<u4"), t).view(np.uint8)
    cands = []
    for src in (cleaned, obs):
        words = src.reshape(1, t.words, 4)
        enc_est = dec_to_enc(words) if t.dec else words
        cands.append(invert_all(enc_est[0], nk))
    cands = np.unique(np.concatenate(cands, 0), axis=0)
    d = _dist(cands, t, obs)
    order = np.argsort(d)
    best_key, best_d = cands[order[0]].copy(), int(d[order[0]])
    if best_d <= good or not radius:
        return best_key.tobytes(), best_d
    # yarıçap <= 2 arama: en iyi 2 aday için tüm tek ve çift bit çevirmeleri
    nbits = 8 * t.key_len
    eye = np.zeros((nbits, t.key_len), np.uint8)
    eye[np.arange(nbits), np.arange(nbits) // 8] = (1 << (np.arange(nbits) % 8)).astype(np.uint8)
    i, j = np.triu_indices(nbits, 1)
    flips = np.concatenate([eye, eye[i] ^ eye[j]], 0)
    for c in order[:2]:
        base = cands[c]
        for lo in range(0, flips.shape[0], 4096):
            dd = _dist(base[None, :] ^ flips[lo:lo + 4096], t, obs)
            m = int(np.argmin(dd))
            if dd[m] < best_d:
                best_key, best_d = base ^ flips[lo + m], int(dd[m])
        if best_d <= good:
            break
    return best_key.tobytes(), best_d


def _lin_residual_words(W: np.ndarray, a: int, b: int) -> np.ndarray:
    n = W.size
    r = np.full(n, 32, np.int32)
    m = max(a, b)
    if n > m:
        r[m:] = np.bitwise_count(W[m:] ^ W[m - a:n - a] ^ W[m - b:n - b])
    return r


def _degenerate(seg: np.ndarray) -> bool:
    w = seg.view("<u4")
    return (np.count_nonzero(w == 0) > 0.25 * w.size) or (np.unique(seg).size < seg.size // 4)


def _flip_table(key_len: int, pairs: bool) -> np.ndarray:
    nbits = 8 * key_len
    eye = np.zeros((nbits, key_len), np.uint8)
    eye[np.arange(nbits), np.arange(nbits) // 8] = (1 << (np.arange(nbits) % 8)).astype(np.uint8)
    if not pairs:
        return eye
    i, j = np.triu_indices(nbits, 1)
    return eye[i] ^ eye[j]


_MOVES: dict[int, np.ndarray] = {}


def lane_moves(key_len: int) -> np.ndarray:
    """Anahtar farkı "hamleleri": her 16 baytlık anahtar bloğunda, 4 kelimenin boş olmayan her alt kümesine
    aynı bayt şeridinde aynı delta (1..255). Tek bit çevirme bunların özel halidir. Neden: (0,2) gibi
    kelime çiftlerine aynı delta eklenince fark S-kutusu girdilerine hiç ulaşmadan doğrusal yayılır;
    böyle "komşu" anahtarların çizelgesi gözleme gerçek anahtarınki kadar yakın olabilir ve tek bit
    adımlarla aşılamayan yerel minimumlar oluşturur."""
    if key_len in _MOVES:
        return _MOVES[key_len]
    out = []
    deltas = np.arange(1, 256, dtype=np.uint8)
    for blk in range(key_len // 16):
        for sub in range(1, 16):
            words = [blk * 4 + i for i in range(4) if sub >> i & 1]
            for lane in range(4):
                m = np.zeros((255, key_len), np.uint8)
                for wi in words:
                    m[:, 4 * wi + lane] = deltas
                out.append(m)
    _MOVES[key_len] = np.concatenate(out)
    return _MOVES[key_len]


def polish(key: np.ndarray, t: AesType, obs: np.ndarray) -> tuple[np.ndarray, int]:
    """Kabul edilen anahtarı yerel olarak iyileştirir: şerit hamleleriyle (tek bit çevirmeyi de içerir)
    açgözlü iniş, sonra bir çift-bit turu; iyileşme olursa tekrar."""
    cur = key.copy()
    cd = int(_dist(cur[None, :], t, obs)[0])
    moves = lane_moves(t.key_len)
    pairs = _flip_table(t.key_len, True)
    for _ in range(8):
        improved = False
        while True:
            best_j, best_d = -1, cd
            for lo in range(0, moves.shape[0], 4096):
                dd = _dist(cur[None, :] ^ moves[lo:lo + 4096], t, obs)
                j = int(np.argmin(dd))
                if dd[j] < best_d:
                    best_j, best_d = lo + j, int(dd[j])
            if best_j < 0:
                break
            cur, cd, improved = cur ^ moves[best_j], best_d, True
        for lo in range(0, pairs.shape[0], 4096):
            dd = _dist(cur[None, :] ^ pairs[lo:lo + 4096], t, obs)
            j = int(np.argmin(dd))
            if dd[j] < cd:
                cur, cd, improved = cur ^ pairs[lo + j], int(dd[j]), True
        if not improved:
            break
    return cur, cd


def flip_rate_from_relations(q: float) -> float:
    """Doğrusal bağıntı artığından (bit başına q) bit çevrilme oranı tahmini: 3 bağımsız bitin XOR'u
    f olasılıkla bozuluyorsa q = (1 - (1-2f)^3) / 2."""
    q = min(max(q, 0.0), 0.499)
    return (1 - (1 - 2 * q) ** (1 / 3)) / 2


def suspicious_columns(key: np.ndarray, t: AesType, obs: np.ndarray, f_hat: float) -> np.ndarray:
    """32 bitlik kelime içindeki her bit konumu (sütun) için, tüm çizelge kelimelerinde uyuşmazlık sayısı.
    Gerçek anahtarda çürüme sütunlara düzgün dağılır (~Bin(kelime, f)). "Komşu" anahtarda fark tek bir
    bayt şeridinde doğrusal yayıldığı için birkaç sütun kelimelerin yarısında birden uyuşmaz.
    Beklenenden belirgin fazla uyuşmazlık olan sütunların maskesini (32 bool) döndürür."""
    m = _model_layout(key[None, :], t)[0]
    bits = np.unpackbits((m ^ obs).reshape(-1, 4), axis=1)          # (kelime, 32)
    cnt = bits.sum(0)
    W = bits.shape[0]
    f = max(f_hat, 0.005)
    lim = f * W + COL_Z * np.sqrt(W * f * (1 - f)) + COL_C
    return cnt > lim


def lane_repair(key: np.ndarray, t: AesType, obs: np.ndarray, bad: np.ndarray) -> tuple[np.ndarray, int]:
    """Şüpheli sütunlardan farkın şeridini ve bitlerini (U) bulur; her anahtar bloğunda 4 kelimenin her alt
    kümesine U'nun her alt kümesi delta olarak eklenir, bloklar birlikte (AES-256: iki blok aynı anda)
    denenir. Sonra polish. Yalnızca şifreleme çizelgesinde (çözme düzeninde sütunlar InvMixColumns ile
    karışır)."""
    best_k, best_d = key.copy(), int(_dist(key[None, :], t, obs)[0])
    nblk = t.key_len // 16
    for lane in range(4):
        U = 0
        for b in range(8):
            if bad[lane * 8 + b]:
                U |= 0x80 >> b                                          # unpackbits: büyük bit önce
        if not U:
            continue
        nb = bin(U).count("1")
        if nb > 5:
            continue
        deltas = [d for d in range(1, 256) if d & ~U == 0] + [0]
        per_block = []
        for blk in range(nblk):
            opts = []
            for sub in range(16):
                for dl in deltas:
                    if (sub == 0) != (dl == 0):
                        continue
                    v = np.zeros(t.key_len, np.uint8)
                    for i in range(4):
                        if sub >> i & 1:
                            v[16 * blk + 4 * i + lane] = dl
                    opts.append(v)
            per_block.append(np.stack(opts))
        cand = per_block[0]
        for pb in per_block[1:]:
            cand = (cand[:, None, :] ^ pb[None, :, :]).reshape(-1, t.key_len)
        for lo in range(0, cand.shape[0], 4096):
            dd = _dist(best_k[None, :] ^ cand[lo:lo + 4096], t, obs)
            j = int(np.argmin(dd))
            if dd[j] < best_d:
                best_k, best_d = best_k ^ cand[lo + j], int(dd[j])
    if best_d < int(_dist(key[None, :], t, obs)[0]):
        best_k, best_d = polish(best_k, t, obs)
    return best_k, best_d


def _try_aes(seg: np.ndarray, t: AesType, phys: int, radius: bool, q: float = 0.0) -> Finding | None:
    """Her iki bayt sırasını dener; kabul: toplam uzaklık <= ACCEPT_MAX VE her 16 baytlık tur anahtarında
    uzaklık <= BLOCK_MAX. İkinci koşul "kaymış/yanlış sıralı takma ad" çözümlerini eler: gerçek bir
    çizelgenin bir tur kaydırılmış ya da ters bayt sırasında okunmuş hali de başka bir anahtarın çizelgesine
    toplamda benzeyebilir, ama en az bir turda ~%50 uyuşmazlık gösterir; gerçek çürüme ise turlara düzgün dağılır."""
    L = t.length
    best = None
    for order in ("", "_bswap"):
        obs = _bswap(seg.copy()) if order else seg.copy()
        k, d = recover_aes(obs, t, radius)
        if d <= ACCEPT_MAX * L * 8:
            m = _model_layout(np.frombuffer(k, np.uint8)[None, :], t)[0]
            blk = np.bitwise_count(m ^ obs).reshape(-1, 16).sum(1, dtype=np.int64).max() / 128
            if blk <= BLOCK_MAX and (best is None or d < best[1]):
                best = (k, d, order, blk)
    if best is None:
        return None
    k, d, order, blk = best
    obs = _bswap(seg.copy()) if order else seg.copy()
    k2, d2 = polish(np.frombuffer(k, np.uint8), t, obs)
    if d2 < d:
        k, d = k2.tobytes(), d2
        m = _model_layout(k2[None, :], t)[0]
        blk = np.bitwise_count(m ^ obs).reshape(-1, 16).sum(1, dtype=np.int64).max() / 128
    # tutarlılık: doğru anahtarın uzaklığı bölgedeki çürüme oranı kadardır. Çürüme oranı, anahtardan
    # bağımsız olarak doğrusal bağıntı artıklarından tahmin edilir. Uzaklık bundan belirgin büyükse bulunan
    # anahtar gerçek anahtarın "komşusu"dur (birkaç bit farklı, çizelgesi gözleme yine de yakın): reddet.
    f_hat = flip_rate_from_relations(q)
    kb = np.frombuffer(k, np.uint8)
    bad = suspicious_columns(kb, t, obs, f_hat)
    if bad.any() and not t.dec:
        kb2, d2 = lane_repair(kb, t, obs, bad)
        if d2 < d:
            kb, d = kb2, d2
            k = kb.tobytes()
            bad = suspicious_columns(kb, t, obs, f_hat)
    if bad.any():
        return None
    if d / (L * 8) > CONSIST_A * f_hat + CONSIST_B:
        return None
    return Finding(t.algo, k.hex(), ("dec" if t.dec else "enc") + order, phys, L, round(d / (L * 8), 4), L * 8,
                   {"max_round_dist": round(float(blk), 4), "est_flip_rate": round(f_hat, 4)})


def verify_region(buf: np.ndarray, base_phys: int, windows: np.ndarray, win: int = 256) -> list[Finding]:
    """buf: 4'e hizalı bellek parçası (uint8), base_phys: buf[0]'ın fiziksel adresi.
    windows: aday pencerelerin buf içindeki bayt ofsetleri. Kabul edilen bulguları döndürür.
    Yakın adaylar kümelenir; artıklar yalnızca küme çevresindeki küçük bölgede hesaplanır."""
    w = np.unique(np.asarray(windows, np.int64))
    if w.size == 0:
        return []
    out: list[Finding] = []
    ctx = 256 + 64
    i = 0
    while i < w.size:
        j = i
        while j + 1 < w.size and w[j + 1] - w[j] <= 2 * ctx:
            j += 1
        lo = max(0, int(w[i]) - ctx)
        lo -= lo % 4
        hi = min(buf.size, int(w[j]) + win + ctx)
        out += _verify_local(buf[lo:hi], base_phys + lo, w[i:j + 1] - lo, win)
        i = j + 1
    return _dedupe(out)


def _verify_local(buf: np.ndarray, base_phys: int, windows: np.ndarray, win: int) -> list[Finding]:
    buf = np.ascontiguousarray(buf, np.uint8)
    n = buf.size - buf.size % 4
    W = buf[:n].view("<u4")
    lin_cache: dict[tuple[int, int], np.ndarray] = {}
    tried: set[tuple[str, int]] = set()
    out: list[Finding] = []
    for ws in np.unique(np.asarray(windows, np.int64)):
        we = ws + win
        for t in AES_TYPES:
            L = t.length
            lo = max(0, ws + MIN_OVERLAP - L)
            hi = min(n - L, we - MIN_OVERLAP)
            lo += (-lo) % 4
            if hi < lo:
                continue
            starts = np.arange(lo, hi + 1, 4)
            rel, a, b = t.lin_relations()
            key = (a, b)
            if key not in lin_cache:
                lin_cache[key] = _lin_residual_words(W, a, b)
            R = lin_cache[key]
            nkey = (a, b + 2)                 # boş (null) bağıntı: aynı veride yapısız karşılaştırma
            if nkey not in lin_cache:
                lin_cache[nkey] = _lin_residual_words(W, a, b + 2)
            idx = (starts // 4)[:, None] + rel[None, :]
            sc = R[idx].sum(1) / (32 * rel.size)
            sn = lin_cache[nkey][idx].sum(1) / (32 * rel.size)
            # düşük entropili veri (metin, küçük tamsayılar) her XOR'da az bit verir: mutlak eşik yetmez,
            # gerçek bağıntı aynı verideki yapısız karşılaştırmadan belirgin düşük olmalı
            ok = (sc <= PRE_MAX) & (sc <= PRE_RATIO * sn)
            if not ok.any():
                continue
            # yerel minimumlar (non-max suppression): gerçek başlangıç tüm bağıntıları sağladığı için en düşük
            # artığı verir; 16/32 bayt kaydırılmış hipotezler de ön elemeyi geçebilir ama denenmez.
            # Birbirinden en az L/2 uzak iki yapı (ör. key_enc ardından key_dec) ayrı ayrı denenir.
            cand_s, cand_q = starts[ok], sc[ok]
            chosen: list[tuple[int, float]] = []
            for i in np.argsort(cand_q, kind="stable"):
                s0 = int(cand_s[i])
                if all(abs(s0 - c) >= L // 2 for c, _ in chosen):
                    chosen.append((s0, float(cand_q[i])))
            for s0, q in chosen:
                if (t.name, s0) in tried:
                    continue
                tried.add((t.name, s0))
                seg = buf[s0:s0 + L]
                if _degenerate(seg):
                    continue
                f = _try_aes(seg, t, base_phys + s0, radius=False, q=q)
                if f is None and flip_rate_from_relations(q) <= RADIUS_MAX_FLIP:
                    f = _try_aes(seg, t, base_phys + s0, radius=True, q=q)
                if f:
                    out.append(f)
        # ChaCha20 durumu (64 B): pencerede tamamen bulunmalı
        hi_s = min(we, n) - 64
        if hi_s >= ws:
            ss = np.arange(ws, hi_s + 1, 4)
            dc = np.bitwise_count(buf[ss[:, None] + np.arange(16)[None, :]] ^ CHACHA_CONST[None, :]).sum(1)
            for s, d0 in zip(ss[dc <= CHACHA_MAX], dc[dc <= CHACHA_MAX]):
                s = int(s)
                if ("chacha", s) in tried:
                    continue
                tried.add(("chacha", s))
                keyb = buf[s + 16:s + 48]
                if np.unique(keyb).size < 16 or np.count_nonzero(keyb == 0) > 8:
                    continue
                if int(np.bitwise_count(keyb[:16] ^ CHACHA_CONST).sum()) <= 40:
                    continue
                if CHACHA_TEXT_FILTER and text_like(keyb):
                    continue
                ctr = int.from_bytes(buf[s + 48:s + 52].tobytes(), "little")
                out.append(Finding("chacha20", keyb.tobytes().hex(), "state", base_phys + s, 64,
                                   round(int(d0) / 128, 4), 128,
                                   {"counter": ctr, "nonce": buf[s + 52:s + 64].tobytes().hex(),
                                    "state": buf[s:s + 64].tobytes().hex()}))
    return out


def text_like(keyb) -> bool:
    """ChaCha20 anahtar alanı metin ya da yapılı veri mi? Konum başına 2^-39 yanlış alarm sınırı rastgele veri
    varsayar; metinde (ör. "append(" ~ "expand", OpenSSL'in "ChaCha20 for x86_64, CRYPTOGAMS" bilgisi) bu
    varsayım geçmez. Ölçüt: yazdırılabilir ASCII oranı >= 0.75 ya da 8+ aynı bayt arka arkaya. Rastgele 32
    baytta ilk olasılığı < 1e-6 (beklenen oran 0.38), ikincisi ~2^-56; %10 asimetrik çürümede de değişmez."""
    k = np.asarray(keyb, np.uint8)
    pr = ((k >= 0x20) & (k < 0x7F)) | (k == 9) | (k == 10) | (k == 13)
    if pr.mean() >= 0.75:
        return True
    run, best = 1, 1
    for a, b in zip(k[:-1], k[1:]):
        run = run + 1 if a == b else 1
        best = max(best, run)
    return best >= 8


def _dedupe(fs: list[Finding]) -> list[Finding]:
    """Aynı konumda birden çok tip kabul edilirse en düşük uzaklıklıyı tut (ör. AES-128 hipotezi AES-256
    çizelgesinin başına da uyabilir: o durumda daha uzun yapı önceliklidir)."""
    fs = sorted(fs, key=lambda f: (f.phys_addr, -f.length, f.dist_frac))
    kept: list[Finding] = []
    for f in fs:
        clash = [k for k in kept if k.algo != "chacha20" and f.algo != "chacha20"
                 and k.phys_addr < f.phys_addr + f.length and f.phys_addr < k.phys_addr + k.length]
        if clash:
            k = clash[0]
            if (f.length > k.length) or (f.length == k.length and f.dist_frac < k.dist_frac):
                kept.remove(k)
                kept.append(f)
            continue
        if any(k.algo == f.algo == "chacha20" and k.phys_addr == f.phys_addr for k in kept):
            continue
        kept.append(f)
    return sorted(kept, key=lambda f: f.phys_addr)


def merge_chacha(findings: list[Finding], max_bits: int = 64) -> list[Finding]:
    """Aynı ChaCha20 anahtarının çürümüş kopyalarını (anahtar Hamming uzaklığı <= max_bits) bit bazında
    çoğunluk oyuyla birleştirir; her kopyaya birleşik anahtarı `extra['voted_key']` olarak ekler."""
    ch = [f for f in findings if f.algo == "chacha20"]
    keys = [np.frombuffer(bytes.fromhex(f.key), np.uint8) for f in ch]
    used = [False] * len(ch)
    for i in range(len(ch)):
        if used[i]:
            continue
        grp = [j for j in range(i, len(ch)) if not used[j]
               and int(np.bitwise_count(keys[i] ^ keys[j]).sum()) <= max_bits]
        for j in grp:
            used[j] = True
        if len(grp) >= 3:
            bits = np.unpackbits(np.stack([keys[j] for j in grp]), axis=1).mean(0) > 0.5
            v = np.packbits(bits.astype(np.uint8)).tobytes().hex()
            for j in grp:
                ch[j].extra["voted_key"] = v
                ch[j].extra["copies"] = len(grp)
    return findings


def classify(findings: list[Finding], keys) -> tuple[list[Finding], list[Finding]]:
    """Bilinen (manifest) anahtarlarla eşleşmeyen bulguları ikiye ayırır:
    yakın: bilinen bir anahtara <= 64 bit uzaklıkta. ChaCha20 için bu, çürümüş kopyadır (fazlalık yok,
    bitler düzeltilemez) ve hata sayılmaz. AES için bu bir YANLIŞ ANAHTAR'dır: gerçek anahtarın birkaç bit
    farklı bir komşusu (bkz. polish) kabul edilmiştir; raporlarda yanlış pozitif olarak sayılır.
    etiketsiz: hiçbir bilinen anahtara yakın değil (misafirin kendi anahtarları: çekirdek, sshd ...)."""
    known = {(k["algo"], k["key"]) for k in keys}
    kb = {}
    for k in keys:
        kb.setdefault(k["algo"], []).append(np.frombuffer(bytes.fromhex(k["key"]), np.uint8))
    near, far = [], []
    for f in findings:
        if (f.algo, f.key) in known:
            continue
        b = np.frombuffer(bytes.fromhex(f.key), np.uint8)
        dmin = min((int(np.bitwise_count(b ^ c).sum()) for c in kb.get(f.algo, []) if c.size == b.size),
                   default=999)
        (near if dmin <= 64 else far).append(f)
    return near, far


def unlabeled(findings: list[Finding], keys) -> list[Finding]:
    return classify(findings, list(keys))[1]


def wrong_aes(findings: list[Finding], keys) -> list[Finding]:
    return [f for f in classify(findings, list(keys))[0] if f.algo != "chacha20"]
