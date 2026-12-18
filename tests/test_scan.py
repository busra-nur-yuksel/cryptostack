"""decayed_chunks akış yolu: OVERLAP'tan küçük (tek sayfalık) devam parçasında çökmemeli,
örtüşme bitleri ileri taşınmalı ve ikinci geçiş bit bit aynı olmalı (çözümleme tekrarı için)."""
import numpy as np

from cryptostack import scan


def _patch_iter_ram(monkeypatch_segs):
    def fake(path, chunk=scan.CHUNK):
        yield from monkeypatch_segs
    scan.iter_ram = fake


def test_decayed_chunks_small_continuation_no_crash_and_deterministic():
    orig = scan.iter_ram
    try:
        rng = np.random.default_rng(0)
        seg0 = rng.integers(1, 256, scan.PAGE, dtype=np.uint8).tobytes()          # 1 sayfa
        seg1 = rng.integers(1, 256, 3 * scan.PAGE, dtype=np.uint8).tobytes()      # bitişik devam
        _patch_iter_ram([(0, seg0), (scan.PAGE, seg1)])

        def collect():
            return [(p, f, {c: b.tobytes() for c, (b, _) in bufs.items()})
                    for p, f, bufs, _ in scan.decayed_chunks("x", ["sym:0.01", "none"], seed=7)]

        a = collect()
        assert len(a) == 2 and a == collect()                                     # çökme yok + determinist

        # örtüşme: devam parçasının başı, önceki parçanın çürütülmüş kuyruğuyla birebir aynı
        (p0, _, b0), (p1, _, b1) = a
        for c in ("sym:0.01", "none"):
            ov = p0 + len(b0[c]) - p1                                             # gerçek örtüşme uzunluğu
            assert ov == scan.PAGE
            assert b1[c][:ov] == b0[c][-ov:]
    finally:
        scan.iter_ram = orig
