import os

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from cryptostack.crypto import (SBOX, INV_SBOX, expand_key, decryption_schedule, encrypt_block,
                                invert_schedule, chacha20_block, chacha20_state)

H = bytes.fromhex


def test_sbox_known_values():
    assert SBOX[0x00] == 0x63 and SBOX[0x53] == 0xED and SBOX[0xFF] == 0x16
    assert all(INV_SBOX[SBOX[i]] == i for i in range(256))


def test_fips197_appendix_a1_aes128_schedule():
    ks = expand_key(H("2b7e151628aed2a6abf7158809cf4f3c"))
    assert len(ks) == 176
    assert ks[16:20] == H("a0fafe17")          # w4
    assert ks[-16:] == H("d014f9a8c9ee2589e13f0cc8b6630ca6")  # w40..w43


def test_fips197_appendix_a3_aes256_schedule():
    ks = expand_key(H("603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4"))
    assert len(ks) == 240
    assert ks[32:36] == H("9ba35411")          # w8
    assert ks[-4:] == H("706c631e")            # w59


@pytest.mark.parametrize("key,pt,ct", [
    ("000102030405060708090a0b0c0d0e0f", "00112233445566778899aabbccddeeff", "69c4e0d86a7b0430d8cdb78070b4c55a"),
    ("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
     "00112233445566778899aabbccddeeff", "8ea2b7ca516745bfeafc49904b496089"),
])
def test_fips197_appendix_c_encrypt(key, pt, ct):
    assert encrypt_block(H(key), H(pt)) == H(ct)


@pytest.mark.parametrize("klen", [16, 32])
def test_random_keys_match_openssl(klen):
    for _ in range(20):
        key, blk = os.urandom(klen), os.urandom(16)
        ref = Cipher(algorithms.AES(key), modes.ECB()).encryptor().update(blk)
        assert encrypt_block(key, blk) == ref


@pytest.mark.parametrize("klen", [16, 32])
def test_schedule_inversion_from_every_position(klen):
    key = os.urandom(klen)
    ks = expand_key(key)
    nk = klen // 4
    for start in range(0, len(ks) // 4 - nk + 1):
        assert invert_schedule(ks[4 * start:4 * (start + nk)], start, klen) == key


def test_decryption_schedule_shape():
    key = os.urandom(16)
    enc, dec = expand_key(key), decryption_schedule(key)
    assert len(dec) == 176 and dec[:16] == enc[-16:] and dec[-16:] == enc[:16]


def test_rfc8439_2_3_2_block():
    key = bytes(range(32))
    nonce = H("000000090000004a00000000")
    st = chacha20_state(key, 1, nonce)
    assert st[:16] == b"expand 32-byte k" and len(st) == 64
    out = chacha20_block(key, 1, nonce)
    assert out[:16] == H("10f1e7e4d13b5915500fdd1fa32071c4")


def test_chacha_matches_library():
    key, nonce = os.urandom(32), os.urandom(12)
    # cryptography's ChaCha20 takes a 16-byte nonce = 4-byte LE counter || 12-byte nonce
    ks = Cipher(algorithms.ChaCha20(key, (7).to_bytes(4, "little") + nonce), None).encryptor().update(bytes(64))
    assert chacha20_block(key, 7, nonce) == ks
