# CryptoStack eğitim raporu

- Eğitim: 78 döküm, 1,887,216 pencere (15,108 pozitif)
- Doğrulama (ayrı oturumlar): 22 döküm, 532,082 pencere (4,418 pozitif)
- Süre: öznitelik 22.2 dk, eğitim 2.0 dk, toplam 41.1 dk

## Aşama 1 (doğrulama kümesi, pencere düzeyi)

- Eşik: 0.9000
- Artık düzeyinde duyarlılık (recall): 0.9972 (1814 artık)
- Pencere düzeyinde duyarlılık: 0.9593
- Yanlış pozitif oranı: 6.52e-04 (~5.3 aday pencere / MB)
- Ortalama kesinlik (AP): 0.953328860146528
- ROC AUC: 0.9995331689599667

| Pozitif türü | yakalanan / toplam |
|---|---|
| real:enc | 513 / 537 |
| real:state | 57 / 57 |
| synth:aes128:dec | 365 / 398 |
| synth:aes128:dec_bswap | 161 / 170 |
| synth:aes128:enc | 495 / 507 |
| synth:aes128:enc_bswap | 359 / 365 |
| synth:aes256:dec | 414 / 449 |
| synth:aes256:dec_bswap | 198 / 220 |
| synth:aes256:enc | 736 / 759 |
| synth:aes256:enc_bswap | 477 / 490 |
| synth:chacha20:state | 463 / 466 |

Çürüme kopyası (0 = çürümesiz, 1-2 = rastgele M1-M3):

- kopya 0: 1496 / 1498
- kopya 1: 1395 / 1468
- kopya 2: 1347 / 1452

## Uçtan uca (Aşama 1 + Aşama 2), doğrulama dökümleri

| Çürüme | Kurtarılan anahtar | Aday olan artık | Aday pencere | Yanlış AES anahtarı | Etiketsiz bulgu |
|---|---|---|---|---|---|
| none | 71 / 71 | 77 / 77 | 788 / 3,249,946 | 0 | 9 |
| sym:0.01 | 59 / 71 | 77 / 77 | 8,471 / 3,249,946 | 0 | 12 |
| sym:0.03 | 59 / 71 | 77 / 77 | 23,678 / 3,249,946 | 1 | 17 |
| asym0:0.10 | 30 / 71 | 77 / 77 | 6,465 / 3,249,946 | 9 | 5 |

Yanlış AES anahtarı: gerçek bir anahtarın birkaç bit farklı komşusu kabul edildi (yanlış pozitif).
Etiketsiz bulgu: Aşama 2'nin kabul ettiği ama manifestte olmayan anahtar. AES için kabul ölçütü kanıtlanabilir biçimde gerçek bir anahtar çizelgesi gerektirir; bunlar genelde misafirin kendi anahtarlarıdır (ör. çekirdeğin ChaCha20 RNG durumu, sshd oturum anahtarları).
