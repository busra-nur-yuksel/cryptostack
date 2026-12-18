import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
import e8_openssh as E  # noqa: E402


def test_poly1305_rfc8439():
    key = bytes.fromhex("85d6be7857556d337f4452fe42d506a80103808afb0db2fd4abff6af4149f51b")
    msg = b"Cryptographic Forum Research Group"
    assert E.poly1305(key, msg).hex() == "a8061dc1305136c6c22b8baf0c0127a9"


def test_vector_chacha_matches_scalar():
    rng = np.random.default_rng(0)
    K = rng.integers(0, 256, (7, 32), dtype=np.uint8)
    w = E.chacha_first_words(K, 1, struct.pack(">Q", 12345), 2)
    for i in range(7):
        assert w[i].astype("<u4").tobytes() == E.ks(K[i].tobytes(), 1, 12345, 8)


def test_len_from():
    w = np.array([0x11223344], np.uint32)
    L = E._len_from(w, 0x0)
    assert int(L[0]) == 0x44332211
