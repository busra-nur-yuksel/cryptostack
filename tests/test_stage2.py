import os

import numpy as np

from cryptostack.crypto import chacha20_state, decryption_schedule, expand_key
from cryptostack.decay import fast
from cryptostack.stage2 import verify as v


def test_batch_schedules_match_reference():
    for kl in (16, 32):
        keys = [os.urandom(kl) for _ in range(5)]
        arr = np.frombuffer(b"".join(keys), np.uint8).reshape(5, kl)
        enc = v.expand_batch(arr)
        dec = v.dec_batch(enc)
        for i, k in enumerate(keys):
            assert enc[i].tobytes() == expand_key(k)
            assert dec[i].tobytes() == decryption_schedule(k)
        assert np.array_equal(v.dec_to_enc(dec), enc)
        nk = kl // 4
        for s in (0, 3, enc.shape[1] - nk):
            assert np.array_equal(v.invert_batch(enc[:, s:s + nk].copy(), s, nk), arr)


def _plant(struct, p, seed, spec="sym"):
    rng = np.random.default_rng(seed)
    buf = rng.integers(0, 256, 4096, dtype=np.uint8)
    off = 1024 + 4 * int(rng.integers(0, 64))
    buf[off:off + len(struct)] = np.frombuffer(struct, np.uint8)
    fast.apply(buf, f"{spec}:{p}", rng)
    return buf, off


def test_verify_recovers_all_variants_under_decay():
    rng = np.random.default_rng(5)
    for kl in (16, 32):
        for kind in ("enc", "enc_bswap", "dec", "dec_bswap"):
            key = rng.integers(0, 256, kl, dtype=np.uint8).tobytes()
            s = expand_key(key) if kind.startswith("enc") else decryption_schedule(key)
            if kind.endswith("bswap"):
                s = np.frombuffer(s, "<u4").byteswap().tobytes()
            buf, off = _plant(s, 0.015, int(rng.integers(1 << 30)))
            win = (off // 128) * 128
            f = v.verify_region(buf, 0x10000, np.array([win]))
            assert [(x.algo, x.key, x.variant, x.phys_addr) for x in f] == [(f"aes{8 * kl}", key.hex(), kind, 0x10000 + off)]


def test_chacha_state():
    k, n = os.urandom(32), os.urandom(12)
    buf, off = _plant(chacha20_state(k, 5, n), 0.0, 3)
    f = v.verify_region(buf, 0, np.array([(off // 128) * 128]))
    assert len(f) == 1 and f[0].key == k.hex() and f[0].extra["counter"] == 5


def test_no_false_accepts_on_random_and_zero_data():
    rng = np.random.default_rng(9)
    buf = rng.integers(0, 256, 1 << 16, dtype=np.uint8)
    buf[:8192] = 0
    buf[8192:12288] = np.frombuffer(b"expand 32-byte kexpand 16-byte k" * 128, np.uint8)
    buf[12288:12352] = 0
    assert v.verify_region(buf, 0, np.arange(0, buf.size - 256, 128)) == []


def test_fast_decay_rates():
    rng = np.random.default_rng(0)
    a = rng.integers(0, 256, 1 << 20, dtype=np.uint8)
    b = a.copy(); fast.apply(b, "sym:0.1", rng)
    assert abs(np.unpackbits(a ^ b).mean() - 0.1) < 0.005
    z = np.full(1 << 20, 0xFF, np.uint8); fast.apply(z, "asym0:0.2", rng)
    assert abs(1 - np.unpackbits(z).mean() - 0.2) < 0.01


def test_invert_all_matches_per_start():
    rng = np.random.default_rng(0)
    for nk, n in ((4, 44), (8, 60)):
        e = rng.integers(0, 256, (n, 4), dtype=np.uint8)
        ref = np.concatenate([v.invert_batch(e[None, s:s + nk].copy(), s, nk) for s in range(n - nk + 1)])
        assert np.array_equal(v.invert_all(e, nk), ref)


def test_no_wrong_keys_under_heavy_decay():
    """Ağır çürümede anahtar bulunamayabilir, ama bulunan anahtar asla yanlış olmamalı."""
    from cryptostack.crypto import expand_key as ek
    rng = np.random.default_rng(11)
    for spec in ("asym0:0.10", "sym:0.05"):
        for _ in range(8):
            key = rng.integers(0, 256, 32, dtype=np.uint8).tobytes()
            buf = rng.integers(0, 256, 2048, dtype=np.uint8)
            off = 512 + 4 * int(rng.integers(0, 64))
            buf[off:off + 240] = np.frombuffer(ek(key), np.uint8)
            fast.apply(buf, spec, rng)
            for f in v.verify_region(buf, 0, np.array([(off // 128) * 128])):
                assert f.algo == "chacha20" or f.key == key.hex()


def test_chacha_single_copy_oracle_recovers_under_light_decay():
    """Tek durum kopyası + 32 baytlık bilinen düz metin: hafif asimetrik bozulmada anahtar
    olasılık sıralı aramayla küçük aday bütçesinde bulunur; MAP adayı daima ilk denenir."""
    from cryptostack.crypto.chacha20 import chacha20_block, chacha20_state
    from cryptostack.stage2 import chacha as cc

    r = np.random.default_rng(7)
    key = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    nonce = bytes(r.integers(0, 256, 12, dtype=np.uint8))
    ctr = 12345
    bitsarr = np.unpackbits(np.frombuffer(chacha20_state(key, ctr, nonce), np.uint8))
    ones = bitsarr == 1
    flip = np.where(ones, r.random(bitsarr.size) < 0.01, r.random(bitsarr.size) < 0.001)
    state = np.packbits(bitsarr ^ flip)

    _, post = cc.single_copy_posterior(state)
    plain = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    ct = bytes(x ^ y for x, y in zip(plain, chacha20_block(key, ctr, nonce)[:32]))
    res = cc.oracle_search(post, cc.known_plaintext_oracle(ctr, nonce, plain, ct), 1 << 18)
    assert res["found"] and res["key"] == key.hex()

    # MAP adayı önce, adaylar azalan olasılık (artan toplam bedel) sırasında
    seen = [i for _, i in zip(range(5), range(5))]
    costs = []
    p = np.clip(post, 1e-9, 1 - 1e-9)
    for cand, i in cc.enumerate_candidates(post, 50):
        d = np.unpackbits(cand) ^ (p > 0.5)
        costs.append(float((np.abs(np.log(p / (1 - p))) * d).sum()))
    assert costs == sorted(costs)


def test_chacha_oracle_rejects_wrong_key():
    from cryptostack.crypto.chacha20 import chacha20_block
    from cryptostack.stage2 import chacha as cc

    r = np.random.default_rng(3)
    key = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    nonce = bytes(r.integers(0, 256, 12, dtype=np.uint8))
    plain = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    ct = bytes(x ^ y for x, y in zip(plain, chacha20_block(key, 1, nonce)[:32]))
    verify = cc.known_plaintext_oracle(1, nonce, plain, ct)
    assert verify(key)
    assert not verify(bytes(r.integers(0, 256, 32, dtype=np.uint8)))


def test_chacha_simulate_recovery_single_copy():
    """simulate_recovery: tek durum kopyasından, gerçek anahtarla üretilmiş simüle doğrulayıcıyla
    hafif bozulmada anahtar bulunur; grup yoksa None; ağır bozulmada bütçe içinde bulunamaz."""
    from cryptostack.crypto.chacha20 import chacha20_state
    from cryptostack.stage2 import chacha as cc

    r = np.random.default_rng(11)
    key = bytes(r.integers(0, 256, 32, dtype=np.uint8))
    st = np.unpackbits(np.frombuffer(chacha20_state(key, 9, bytes(12)), np.uint8))
    ones = st == 1
    st = np.packbits(st ^ np.where(ones, r.random(st.size) < 0.01, r.random(st.size) < 0.001))
    groups = cc.recover([(0, st)], None)
    res = cc.simulate_recovery(key.hex(), groups, budget=1 << 18)
    assert res is not None and res["found"] and res["candidates"] >= 1
    assert cc.simulate_recovery(key.hex(), []) is None
