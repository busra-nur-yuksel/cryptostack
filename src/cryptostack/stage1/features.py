"""Aşama 1 öznitelikleri: 256 baytlık pencereler (128 bayt adımla), tamamen vektörel numpy.

Girdi fiziksel olarak bitişik, 4 bayta hizalı bir bellek parçasıdır (eğitimde ardışık sayfa grupları,
testte dökümün 8 MB'lık parçaları). Önce her 32-bit kelime k için yerel "artık" (residual) hesaplanır:
bir AES anahtar çizelgesinde sıfır olması gereken bağıntının kaç biti tutmuyor (popcount). Bit çürümesi
bir kelimeyi bozarsa yalnızca o kelimeyi kullanan 2-3 bağıntı etkilenir (hata yayılmaz).

Doğrusal bağıntılar (bayt sırasından ve InvMixColumns'tan bağımsız, XOR doğrusal olduğu için):
    L1  W[k] ^ W[k-4] ^ W[k-1]     AES-128 şifreleme çizelgesi (k % 4 != 0)
    L2  W[k] ^ W[k-4] ^ W[k-5]     AES-128 çözme çizelgesi (bloklar ters sırada)
    L3  W[k] ^ W[k-8] ^ W[k-1]     AES-256 şifreleme
    L4  W[k] ^ W[k-8] ^ W[k-9]     AES-256 çözme
S-kutusu bağıntıları (FIPS-197 SubWord/RotWord; Rcon baytı maskelenir çünkü tur numarası bilinmez):
    S1n / S1b   W[k] ^ W[k-4] ^ RotSub(W[k-1])   AES-128, doğal / ters bayt sırası
    S3          W[k] ^ W[k-8] ^ Sub(W[k-1])      AES-256 (k % 8 == 4, sıra bağımsız)
    S3n / S3b   W[k] ^ W[k-8] ^ RotSub(W[k-1])   AES-256 (k % 8 == 0)
ChaCha20: "expand 32-byte k" sabitine en küçük Hamming uzaklığı (128 bit üzerinden).
Genel: bayt entropisi, farklı bayt sayısı, sıfır / 0xFF / yazdırılabilir oranı, bit yoğunluğu,
tekrar eden kelimeler, işaretçi benzeri kelimeler.
"""
from __future__ import annotations

import numpy as np

from ..crypto.aes import SBOX

WIN = 256
STRIDE = 128
WWORDS = WIN // 4          # 64 kelime / pencere
SWORDS = STRIDE // 4       # 32 kelime / adım

CHACHA_CONST = np.frombuffer(b"expand 32-byte k", dtype="<u4")

LIN = (("L1", 4, 1), ("L2", 4, 5), ("L3", 8, 1), ("L4", 8, 9))
LIN_T = (2, 10)            # 32 bit üzerinden eşikler: neredeyse tam, çürümüş
SB_T = (2, 7)              # 24 bit (maskeli) üzerinden
SB3_T = (2, 10)            # 32 bit

FEATURE_NAMES: list[str] = (
    [f"{n}_le{t}" for n, *_ in LIN for t in LIN_T]
    + [f"{n}_le{t}" for n in ("S1n", "S1b", "S3n", "S3b") for t in SB_T]
    + [f"S3_le{t}" for t in SB3_T]
    + ["chacha_min", "chacha_le24",
       "entropy", "distinct", "zero_frac", "ff_frac", "print_frac", "bit_density",
       "rep_words", "ptr_words", "small_words"]
)
N_FEATURES = len(FEATURE_NAMES)

_PRINT = np.zeros(256, bool)
_PRINT[0x20:0x7F] = True
_PRINT[[9, 10, 13]] = True
_SBOX = SBOX.astype(np.uint8)


def _rotr8(x: np.ndarray) -> np.ndarray:
    return (x >> np.uint32(8)) | (x << np.uint32(24))


def _rotl8(x: np.ndarray) -> np.ndarray:
    return (x << np.uint32(8)) | (x >> np.uint32(24))


def _pc(x: np.ndarray) -> np.ndarray:
    return np.bitwise_count(x)


def window_starts(nbytes: int) -> np.ndarray:
    """Parça içindeki pencere başlangıçları (bayt). Parça başı 128'e hizalı varsayılır."""
    if nbytes < WIN:
        return np.zeros(0, np.int64)
    return np.arange(0, nbytes - WIN + 1, STRIDE, dtype=np.int64)


def word_residuals(buf: np.ndarray) -> dict[str, np.ndarray]:
    """Her kelime için bağıntı artıkları (uint8, 0-32). İlk 9 kelime için tanımsız -> 32."""
    n = buf.size // 4
    W = buf[: 4 * n].view("<u4")
    SW = _SBOX[buf[: 4 * n]].view("<u4")
    out: dict[str, np.ndarray] = {}
    for name, a, b in LIN:
        r = np.full(n, 32, np.uint8)
        r[9:] = _pc(W[9:] ^ W[9 - a:n - a] ^ W[9 - b:n - b])
        out[name] = r
    m_n, m_b = np.uint32(0xFFFFFF00), np.uint32(0x00FFFFFF)
    for name, a, rot, m in (("S1n", 4, _rotr8, m_n), ("S1b", 4, _rotl8, m_b),
                            ("S3n", 8, _rotr8, m_n), ("S3b", 8, _rotl8, m_b)):
        r = np.full(n, 24, np.uint8)
        r[9:] = _pc((W[9:] ^ W[9 - a:n - a] ^ rot(SW[8:n - 1])) & m)
        out[name] = r
    r = np.full(n, 32, np.uint8)
    r[9:] = _pc(W[9:] ^ W[1:n - 8] ^ SW[8:n - 1])
    out["S3"] = r
    return out


def _wsum(x: np.ndarray, nwin: int, per: int = SWORDS) -> np.ndarray:
    """Pencere toplamları: pencere = ardışık 2 blok (blok = adım). x bool/uint8/küçük tamsayı."""
    nb = nwin + 1
    x = x[: nb * per]
    if x.dtype == bool:
        x = x.view(np.uint8)
    b = x.reshape(nb, per).sum(1, dtype=np.int32)
    return b[:-1] + b[1:]


def _block_hist_entropy(buf: np.ndarray, nwin: int) -> tuple[np.ndarray, np.ndarray]:
    # 128 B blok histogramları, 2 blok = 1 pencere. Bellek için 4096 bloklık dilimler halinde.
    ent = np.empty(nwin, np.float32)
    distinct = np.empty(nwin, np.float32)
    lut = np.zeros(WIN + 1, np.float32)
    q = np.arange(1, WIN + 1) / WIN
    lut[1:] = -q * np.log2(q)
    step = 4096
    for w0 in range(0, nwin, step):
        w1 = min(nwin, w0 + step)
        nb = w1 - w0 + 1
        b = buf[w0 * STRIDE: (w0 + nb) * STRIDE].astype(np.int32)
        idx = (np.arange(nb, dtype=np.int32).repeat(STRIDE) << 8) + b
        h = np.bincount(idx, minlength=nb * 256).reshape(nb, 256).astype(np.int16)
        hw = h[:-1] + h[1:]
        ent[w0:w1] = lut[hw].sum(1)
        distinct[w0:w1] = (hw > 0).sum(1)
    return ent, distinct


def extract(buf: np.ndarray, residuals: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(pencere_başlangıçları, öznitelik matrisi float32 [nwin, N_FEATURES]) döndürür."""
    buf = np.ascontiguousarray(buf, dtype=np.uint8)
    starts = window_starts(buf.size)
    nwin = starts.size
    F = np.zeros((nwin, N_FEATURES), np.float32)
    if nwin == 0:
        return starts, F
    n = buf.size // 4
    W = buf[: 4 * n].view("<u4")
    R = residuals if residuals is not None else word_residuals(buf)
    sw = starts // 4
    # dejenere kelimeler (0, 0xFFFFFFFF, bir öncekinin tekrarı) doğrusal bağıntıları kolayca sağlar: sayma
    nd = (W != 0) & (W != 0xFFFFFFFF)
    nd[1:] &= W[1:] != W[:-1]
    col = 0
    for name, *_ in LIN:
        for t in LIN_T:
            F[:, col] = _wsum((R[name] <= t) & nd, nwin)
            col += 1
    for name in ("S1n", "S1b", "S3n", "S3b"):
        for t in SB_T:
            F[:, col] = _wsum((R[name] <= t) & nd, nwin)
            col += 1
    for t in SB3_T:
        F[:, col] = _wsum((R["S3"] <= t) & nd, nwin)
        col += 1
    # ChaCha20 sabiti: her hizalı k için 4 kelimelik Hamming uzaklığı, pencere içi minimum
    ch = np.full(n, 128, np.int16)
    if n >= 4:
        d = (_pc(W[: n - 3] ^ CHACHA_CONST[0]).astype(np.int16) + _pc(W[1: n - 2] ^ CHACHA_CONST[1])
             + _pc(W[2: n - 1] ^ CHACHA_CONST[2]) + _pc(W[3:] ^ CHACHA_CONST[3]))
        ch[: n - 3] = d
    nblk = n // SWORDS
    bm = ch[: nblk * SWORDS].reshape(nblk, SWORDS).min(1)
    blk = sw // SWORDS
    F[:, col] = np.minimum(bm[blk], bm[np.minimum(blk + 1, nblk - 1)])
    col += 1
    F[:, col] = _wsum(ch <= 24, nwin)
    col += 1
    ent, distinct = _block_hist_entropy(buf, nwin)
    F[:, col] = ent; col += 1
    F[:, col] = distinct; col += 1
    for arr in ((buf == 0), (buf == 0xFF), _PRINT[buf]):
        F[:, col] = _wsum(arr, nwin, STRIDE) / WIN
        col += 1
    F[:, col] = _wsum(_pc(W), nwin) / (WWORDS * 32)
    col += 1
    rep = np.zeros(n, bool)
    rep[1:] = W[1:] == W[:-1]
    F[:, col] = _wsum(rep, nwin); col += 1
    top = W >> np.uint32(16)
    ptr = (top == 0xFFFF) | ((top >= 0x7F00) & (top <= 0x7FFF)) | ((top >= 0x5500) & (top <= 0x56FF))
    F[:, col] = _wsum(ptr, nwin); col += 1
    F[:, col] = _wsum(W < 0x10000, nwin); col += 1
    assert col == N_FEATURES
    return starts, F


