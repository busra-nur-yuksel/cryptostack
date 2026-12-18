import os
import struct

import numpy as np

from cryptostack.crypto import chacha20_state, decryption_schedule, expand_key
from cryptostack.data.label import _bswap32, label_dump


def _elf(path, segs):
    """segs: [(phys_addr, bytes)] -> minimal ELF64 core."""
    n = len(segs)
    off = 4096
    eh = b"\x7fELF" + bytes([2, 1, 1]) + b"\0" * 9 + struct.pack("<HHIQQQIHHHHHH", 4, 62, 1, 0, 64, 0, 0, 64, 56, n, 0, 0, 0)
    ph, body = b"", b""
    for pa, d in segs:
        ph += struct.pack("<IIQQQQQQ", 1, 6, off + len(body), 0, pa, len(d), len(d), 0)
        body += d
    with open(path, "wb") as f:
        f.write(eh + ph + b"\0" * (off - len(eh) - len(ph)) + body)


def test_label_finds_all_variants(tmp_path):
    rng = np.random.default_rng(1)
    mem = bytearray(rng.integers(0, 256, 1 << 20, dtype=np.uint8).tobytes())
    k128, k256, kc, nonce = os.urandom(16), os.urandom(32), os.urandom(32), os.urandom(12)
    plants = {
        0x1000: expand_key(k128), 0x2004: _bswap32(expand_key(k256)), 0x3008: decryption_schedule(k128),
        0x4000: k256, 0x5010: chacha20_state(kc, 7, nonce), 0x6000: kc,
        0x7001: k128,                                  # hizasız: yalnızca exhaustive bulur
    }
    for off, b in plants.items():
        mem[off:off + len(b)] = b
    # ikinci segment fiziksel adresi 0x100002 (4'e hizasız başlangıç) -> hizalama fiziksel adrese göre
    seg2 = bytearray(os.urandom(8192))
    seg2[2:2 + 16] = k128                              # fiziksel 0x100004
    dump = tmp_path / "d.elf"
    _elf(dump, [(0, bytes(mem)), (0x100002, bytes(seg2))])
    keys = [{"id": "a", "algo": "aes128", "key": k128.hex(), "nonce": "", "state": "live"},
            {"id": "b", "algo": "aes256", "key": k256.hex(), "nonce": "", "state": "freed"},
            {"id": "c", "algo": "chacha20", "key": kc.hex(), "nonce": nonce.hex(), "counter": 7, "state": "live"}]
    res = label_dump(str(dump), keys)
    got = {(h["key_id"], h["variant"], h["phys_addr"]) for h in res["hits"]}
    assert got == {("a", "enc", 0x1000), ("b", "enc_bswap", 0x2004), ("a", "dec", 0x3008), ("b", "raw", 0x4000),
                   ("c", "state", 0x5010), ("c", "raw", 0x6000), ("a", "raw", 0x100004)}
    ex = label_dump(str(dump), keys, exhaustive=True)
    assert {(h["key_id"], h["variant"], h["phys_addr"]) for h in ex["hits"]} == got | {("a", "raw", 0x7001)}
