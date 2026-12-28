# CryptoStack

Two-stage hybrid recovery of AES-128, AES-256 and ChaCha20 keys from RAM images with partial bit decay.

- Stage 1: entropy and key-schedule features over 256-byte windows, HistGradientBoosting candidate detector.
- Stage 2: error-tolerant local FIPS-197 schedule checks and ChaCha20 state checks with a provable false-positive bound.

## Status
- [x] Crypto core: FIPS-197 key expansion, schedule inversion, decryption schedule, RFC 8439 ChaCha20 (tested against official vectors and OpenSSL)
- [x] Decay models M1-M4 (symmetric, asymmetric, striped ground state, overwrite)
- [x] E0 sanity experiment: `python experiments/e0_residual_separation.py`
- [x] VM data collection: guest key agent (OpenSSL + pure-Python holders), VirtualBox/libvirt dump collector, automatic labelling (`vm/`, `cryptostack.data`); see `vm/KURULUM.md`
- [x] Stage 1: 29 window features (`cryptostack.stage1.features`), training set from VM pages + synthetic decayed plants (`stage1.dataset`), HistGradientBoosting, session-level train/validation split (`scripts/train.py`)
- [x] Stage 2: zero-propagation local FIPS-197 checks, schedule inversion + bit-flip decoding + local search, provable false-accept bound, ChaCha20 state checks (`cryptostack.stage2.verify`)
- [x] Streaming two-stage scanner for full dumps (.elf / .elf.zst / raw) (`cryptostack.scan`), final test on independent VM dumps (`scripts/evaluate_test.py`)
- [x] H5/H6: baseline re-implementations (aeskeyfind 1.0, findaes 1.2, McLaren et al. 2019), comparison on identical decayed memory, independent reference for precision, throughput (1/4/16 GB), E7 copy-count experiment, plots (`vm/h5_h6_test.ps1`)
- [x] E6 "are the scores memorised?": real-only vs synthetic-only training, feature-group ablation (`experiments/e6_ablasyon.py`)
- [x] Multi-core throughput (`scripts/hiz_paralel.py`)
- [x] E1 full decay curve 0-35 %, M1-M4, 5 seeds (`experiments/e1_bozulma_egrisi.py`)
- [x] E8 real verifier: captured OpenSSH chacha20-poly1305 session (`experiments/e8_openssh.py`)
- [x] E2 false positives on external memory images, NIST CFReDS (`experiments/e2_harici.py`)
- Future work: E5 key reconstruction for heavy decay

Turkish run guide: `docs/EGITIM_VE_TEST.md`. Browser demo for presentations: `python scripts/arayuz.py --model <stage1.joblib> [--data <data dir>]`. Smoke test without real data: `scripts/make_demo_data.py`.

## Setup
    pip install -e '.[dev]'
    pytest

## Results
Raw result files of every experiment (final test on 50 independent Debian/Fedora dumps, H6 tool comparison,
throughput, E6, E7) are in [`sonuclar/`](sonuclar/README.md). Every number in the reports is checked against
these files with `sonuclar/sayi_kontrol.py`.
