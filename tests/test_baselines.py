"""Karşılaştırma araçlarının yeniden uygulamaları: C kaynağının satır satır (yavaş) Python çevirisiyle
vektörel sürümün aynı çıktıyı verdiği ve tanımdaki davranışlar."""
import numpy as np

from cryptostack import baselines as bl
from cryptostack.crypto import chacha20_state, decryption_schedule, expand_key
from cryptostack.crypto.aes import SBOX

RCON = [0x8D, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


# ---- aeskeyfind.c'nin birebir (skaler) çevirisi
def _w(b, i, k):
    return int.from_bytes(bytes(b[i + 4 * k:i + 4 * k + 4]), "little")


def _gb(w, n):
    return (w >> (8 * n)) & 0xFF


def _key_core(k, i):
    t = 0
    for j in range(4):
        n = (j - 1) % 4
        t = (t & ~(0xFF << (8 * n))) | (int(SBOX[_gb(k, j)]) << (8 * n))
    return t ^ RCON[i]


def _sbox_bytes(k):
    return sum(int(SBOX[_gb(k, j)]) << (8 * j) for j in range(4))


def _pc(x):
    return bin(x & 0xFFFFFFFF).count("1")


def akf_scalar(b, thr=10):
    out = []
    last = len(b) - 240
    for i in range(last):
        if np.bincount(b[i:i + 176], minlength=256).max() > 8:
            continue
        m = lambda k: _w(b, i, k)  # noqa: E731
        x = 0
        for row in range(1, 8):
            for col in range(8):
                if row == 7 and col == 4:
                    break
                if col == 0:
                    x += _pc(_key_core(m(8 * row - 1), row) ^ m(8 * (row - 1)) ^ m(8 * row))
                elif col == 4:
                    x += _pc(_sbox_bytes(m(8 * row + 3)) ^ m(8 * (row - 1) + 4) ^ m(8 * row + 4))
                else:
                    x += _pc(m(8 * row + col - 1) ^ m(8 * (row - 1) + col) ^ m(8 * row + col))
            if x > thr:
                break
        if x <= thr:
            out.append((i, "aes256", bytes(b[i:i + 32]).hex()))
        x = 0
        for row in range(1, 11):
            for col in range(4):
                if col == 0:
                    x += _pc(_key_core(m(4 * row - 1), row) ^ m(4 * (row - 1)) ^ m(4 * row))
                else:
                    x += _pc(m(4 * row + col - 1) ^ m(4 * (row - 1) + col) ^ m(4 * row + col))
            if x > thr:
                break
        if x < thr:
            out.append((i, "aes128", bytes(b[i:i + 16]).hex()))
    return out


def _flip(s: bytes, n: int, rng) -> bytes:
    a = np.frombuffer(s, np.uint8).copy()
    for p in rng.choice(a.size * 8, n, replace=False):
        a[p >> 3] ^= 1 << (p & 7)
    return a.tobytes()


def _img(rng, size=6000):
    b = rng.integers(0, 256, size, dtype=np.uint8)
    b[:600] = 0
    return b


def test_aeskeyfind_matches_scalar_translation():
    rng = np.random.default_rng(1)
    b = _img(rng)
    k1, k2, k3 = (bytes(rng.integers(0, 256, n, dtype=np.uint8)) for n in (16, 32, 16))
    for off, s in ((701, _flip(expand_key(k1), 2, rng)), (1503, _flip(expand_key(k2), 2, rng)),
                   (2222, _flip(expand_key(k3), 12, rng)), (3001, expand_key(k1)), (4100, expand_key(k2))):
        b[off:off + len(s)] = np.frombuffer(s, np.uint8)
    ref = akf_scalar(b)
    assert bl.aeskeyfind(b) == ref
    offs = {o for o, _, _ in ref}
    assert {701, 1503, 3001, 4100} <= offs and 2222 not in offs     # her bit hatası 3 bağıntıya kadar bozar: eşik 10 ~3 bit hataya karşılık gelir


def test_aeskeyfind_variants_and_findaes():
    rng = np.random.default_rng(2)
    b = _img(rng, 4000)
    k = bytes(rng.integers(0, 256, 16, dtype=np.uint8))
    b[1000:1176] = np.frombuffer(decryption_schedule(k), np.uint8)
    b[2000:2176] = np.frombuffer(_flip(expand_key(k), 1, rng), np.uint8)
    assert not [h for h in bl.aeskeyfind(b) if h[0] == 1000]                # 1.0 çözme çizelgesini tanımaz
    assert (1000, "aes128", k.hex()) in bl.aeskeyfind(b, variant="makomk")
    f = bl.findaes(b)
    assert not f                                                           # findaes yalnızca hatasız şifreleme çizelgesi
    b[3000:3176] = np.frombuffer(expand_key(k), np.uint8)
    assert bl.findaes(b) == [(3000, "aes128", k.hex())]


def test_mclaren_definition():
    rng = np.random.default_rng(3)
    b = _img(rng, 8192)
    keys = [bytes(rng.integers(0, 256, 32, dtype=np.uint8)) for _ in range(4)]
    b[1024:1088] = np.frombuffer(chacha20_state(keys[0], 1, bytes(12)), np.uint8)            # bulunur
    b[2052:2116] = np.frombuffer(chacha20_state(keys[1], 1, bytes(12)), np.uint8)            # 16'ya hizalı değil
    s = bytearray(chacha20_state(keys[2], 1, bytes(12)))
    s[3] ^= 1
    b[3072:3136] = np.frombuffer(bytes(s), np.uint8)                                          # sabitte 1 bit hata
    b[4096:4160] = np.frombuffer(chacha20_state(bytes(32), 1, bytes(12)), np.uint8)           # düşük entropi
    assert bl.mclaren(b) == [(1024, "chacha20", keys[0].hex())]


def test_reference_finds_all_variants():
    rng = np.random.default_rng(4)
    b = _img(rng, 1 << 14)
    want = set()
    pos = 1024
    for algo, n in (("aes128", 16), ("aes256", 32)):
        k = bytes(rng.integers(0, 256, n, dtype=np.uint8))
        for var, s in (("enc", expand_key(k)), ("enc_bswap", np.frombuffer(expand_key(k), "<u4").byteswap().tobytes()),
                       ("dec", decryption_schedule(k)),
                       ("dec_bswap", np.frombuffer(decryption_schedule(k), "<u4").byteswap().tobytes())):
            b[pos:pos + len(s)] = np.frombuffer(s, np.uint8)
            want.add((pos, algo, k.hex(), var))
            pos += 512
    k = bytes(rng.integers(0, 256, 32, dtype=np.uint8))
    b[pos:pos + 64] = np.frombuffer(chacha20_state(k, 0, bytes(12)), np.uint8)
    want.add((pos, "chacha20", k.hex(), "state"))
    assert set(bl.reference_structures(b)) == want


def test_aeskeyfind_fuzz_against_scalar():
    """Eşik çevresinde (0-6 bit hata) rastgele ekimlerle vektörel == skaler çeviri."""
    for seed in range(6):
        rng = np.random.default_rng(100 + seed)
        b = _img(rng, 5000)
        for t in range(6):
            n = 16 if t % 2 else 32
            k = bytes(rng.integers(0, 256, n, dtype=np.uint8))
            s = _flip(expand_key(k), int(rng.integers(0, 7)), rng)
            off = int(rng.integers(0, b.size - 240))
            b[off:off + len(s)] = np.frombuffer(s, np.uint8)
        assert bl.aeskeyfind(b) == akf_scalar(b)


def test_text_like_filter():
    from cryptostack.stage2.verify import text_like
    rng = np.random.default_rng(9)
    assert not any(text_like(rng.integers(0, 256, 32, dtype=np.uint8)) for _ in range(2000))
    assert text_like(np.frombuffer(b"\x00ChaCha20 for x86_64, CRYPTOGAMS", np.uint8))
    assert text_like(np.frombuffer(b"\xff" * 12 + bytes(4) + bytes(range(16)), np.uint8))
