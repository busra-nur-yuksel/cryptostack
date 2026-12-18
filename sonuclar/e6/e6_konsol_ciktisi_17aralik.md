(Büşra'nın PowerShell çıktısı, 17.12.2026, olduğu gibi)
19:39:59 öznitelikler yükleniyor: eğitim 78, doğrulama 22 döküm
19:40:13 kayıtlı model: gerçek iz duyarlılığı 99.57%, sentetik 99.75%
19:42:54 [1/9] veri/hepsi: 2.2 dk, gerçek iz 99.57%, AP(gerçek) 0.9231, aday/MB 5.34
19:44:41 [2/9] veri/sadece_sentetik: 1.8 dk, gerçek iz 100.00%, AP(gerçek) 0.9141, aday/MB 5.14
19:45:03 [3/9] veri/sadece_gercek: 0.4 dk, gerçek iz 99.13%, AP(gerçek) 0.9470, aday/MB 0.07
19:46:26 [4/9] ablasyon/tam: 1.4 dk, gerçek iz 99.57%, AP(gerçek) 0.9231, aday/MB 5.34
19:48:08 [5/9] ablasyon/-dogrusal: 1.7 dk, gerçek iz 100.00%, AP(gerçek) 0.7312, aday/MB 1752.42
19:49:34 [6/9] ablasyon/-sbox: 1.4 dk, gerçek iz 99.57%, AP(gerçek) 0.9302, aday/MB 4.72
19:51:40 [7/9] ablasyon/-chacha: 2.1 dk, gerçek iz 100.00%, AP(gerçek) 0.8032, aday/MB 1678.64
19:54:14 [8/9] ablasyon/-genel: 2.6 dk, gerçek iz 98.27%, AP(gerçek) 0.7818, aday/MB 14.54
19:55:33 [9/9] ablasyon/yalniz_genel: 1.3 dk, gerçek iz 99.57%, AP(gerçek) 0.0820, aday/MB 3057.06

## 1. Kayıtlı model (eşik 0.900, aday/MB 5.34)
| İzler | İz sayısı | İz duyarlılığı % | Bozulmasız kopyada % | Bozulmuş kopyada % | Pencere duyarlılığı % | AP | ROC AUC |
| Tümü | 1814 | 99.72 | 100.00 | 99.59 | 95.93 | 0.9533 | 0.9995 |
| Yalnızca gerçek | 231 | 99.57 | 100.00 | 99.35 | 95.96 | 0.9231 | 0.9994 |
| Yalnızca sentetik | 1583 | 99.75 | 100.00 | 99.62 | 95.92 | 0.9515 | 0.9996 |
Final test: none 404/404, 232/232, 456 · sym:0.01 404/404, 204/232, 456 · sym:0.03 404/404, 191/232, 447 · asym0:0.10 404/404, 98/232, 297
Doğrulama pencereleri 532,082; gerçek iz 231, sentetik 1583.

## 2. Eğitim verisi ablasyonu
| Gerçek + sentetik | 99.57 | 99.35 | 0.9231 | 0.9994 | 5.34 | 130 |
| Yalnızca sentetik | 100.00 | 100.00 | 0.9141 | 0.9994 | 5.14 | 116 |
| Yalnızca gerçek | 99.13 | 98.70 | 0.9470 | 0.9982 | 0.07 | 149 |

## 3. Öznitelik grubu ablasyonu
| Tam model | 29 | 99.57 | 99.72 | 0.9231 | 0.9533 | 5.34 |
| -doğrusal (L1–L4) | 21 | 100.00 | 99.01 | 0.7312 | 0.5996 | 1752.42 |
| -S-kutusu (S1, S3) | 19 | 99.57 | 99.78 | 0.9302 | 0.9553 | 4.72 |
| -ChaCha20 sabiti | 27 | 100.00 | 99.01 | 0.8032 | 0.8290 | 1678.64 |
| -genel | 20 | 98.27 | 99.01 | 0.7818 | 0.8761 | 14.54 |
| Yalnızca genel | 9 | 99.57 | 99.01 | 0.0820 | 0.0872 | 3057.06 |
Grup permütasyon önemi (AP düşüşü): doğrusal 0.8698, genel 0.6420, ChaCha20 0.5429, S-kutusu 0.0980
Süre 16 dk.
