import numpy as np
import pytest

from cryptostack import decay


@pytest.mark.parametrize("p", [0.0, 0.1, 0.3])
def test_symmetric_rate(p):
    rng = np.random.default_rng(0)
    buf = rng.integers(0, 256, 100_000, dtype=np.uint8).tobytes()
    assert abs(decay.bit_error_rate(buf, decay.symmetric(buf, p, rng)) - p) < 0.005


def test_asymmetric_only_decays_towards_ground():
    rng = np.random.default_rng(1)
    buf = b"\x00" * 50_000
    out = decay.asymmetric(buf, 0.5, rng, ground=0, delta=0.0)
    assert out == buf                      # nothing to decay
    ones = b"\xff" * 50_000
    out = decay.asymmetric(ones, 0.2, rng, ground=0, delta=0.0)
    assert abs(decay.bit_error_rate(ones, out) - 0.2) < 0.01


def test_overwrite_fraction():
    rng = np.random.default_rng(2)
    buf = bytes(10_000)
    out = decay.overwrite(buf, 0.25, rng)
    changed = sum(x != y for x, y in zip(buf, out))
    assert 0.2 * len(buf) < changed <= 0.25 * len(buf)


def test_reproducible():
    buf = bytes(range(256)) * 10
    a = decay.striped(buf, 0.2, np.random.default_rng(42))
    b = decay.striped(buf, 0.2, np.random.default_rng(42))
    assert a == b
