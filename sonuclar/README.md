# Sonuç dosyaları

Raporlardaki her sayının kaynağı bu klasördeki ham çıktılardır. Kontrol: `python sonuclar/sayi_kontrol.py RAPOR.md sonuclar`

| Klasör / dosya | Deney | Üreten betik |
|---|---|---|
| `h5h6/test_sonuclari/` | Bağımsız final test: 50 döküm (35 Debian 13 + LUKS2, 15 Fedora), 4 bozulma koşulu | `scripts/evaluate_test.py` |
| `final_test_log_11aralik.md` | Final test konsol günlüğü | — |
| `h5h6/karsilastirma/` | H6: aeskeyfind 1.0, findaes 1.2, McLaren vd. (2019) ile aynı bozulmuş bellekte karşılaştırma | `scripts/karsilastirma.py` |
| `h5h6/hiz/` | E4: 1/4/16 GB tek çekirdek tarama hızı | `scripts/hiz_olcumu.py` |
| `hiz_paralel.md` | E4: çok çekirdekli hız (1/2/4 işçi) | `scripts/hiz_paralel.py` |
| `e6/` | E6: yalnızca gerçek anahtarlar, eğitim verisi ve öznitelik grubu ablasyonu | `experiments/e6_ablasyon.py` |
| `e7/` | E7: ChaCha20 kopya sayısı (1/2/4/8) | `experiments/e7_kopya_sayisi.py` |
| `egitim/` | Eğitim raporu (Aşama 2 düzeltmesinden önceki ilk sürüm) ve uçtan uca doğrulama `dogrulama_e2e.json` (son sürüm, raporda kullanılan) | `scripts/train.py` |
| `e1/` | E1: tam bozulma eğrisi, 4 model × 12 oran × 5 tohum | `experiments/e1_bozulma_egrisi.py` |
| `e8/` | E8: yakalanmış OpenSSH chacha20-poly1305 oturumu, gerçek trafik doğrulayıcısı | `experiments/e8_openssh.py` |
| `e2/` | E2: NIST CFReDS Windows bellek görüntülerinde yanlış pozitifler | `experiments/e2_harici.py` |
| `h5h6/grafikler/` | Grafikler | `scripts/grafikler.py` |

Bellek dökümleri (her biri 1–2 GB) boyut nedeniyle depoda yoktur.
