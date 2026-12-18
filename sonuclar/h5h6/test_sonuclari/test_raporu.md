# CryptoStack final test raporu (bağımsız test VM dökümleri)

- Tarih: 2026-12-11 08:56, model eğitim tarihi: 2026-12-06T16:51:17, Aşama 1 eşiği: 0.9000
- Test dökümü: 50 (cs-debian 35, cs-fedora 15), bu çalıştırmada taranan: 30, süre: 430.1 dk

| Çürüme | Kurtarılan anahtar | Aşama 1'in yakaladığı artık | Aday pencere / MB | Yanlış AES anahtarı | Etiketsiz AES | Etiketsiz ChaCha20 |
|---|---|---|---|---|---|---|
| none | 232 / 232 | 404 / 404 | 1.707 | 0 | 456 | 300 |
| sym:0.01 | 204 / 232 | 404 / 404 | 2.468 | 0 | 456 | 449 |
| sym:0.03 | 191 / 232 | 404 / 404 | 3.831 | 0 | 447 | 535 |
| asym0:0.10 | 98 / 232 | 404 / 404 | 2.669 | 0 | 297 | 483 |

Algoritmaya göre kurtarma (yakalanan / bellekte yapısıyla bulunan):

- none: aes128 17/17, aes256 182/182, chacha20 33/33
- sym:0.01: aes128 17/17, aes256 182/182, chacha20 5/33
- sym:0.03: aes128 17/17, aes256 173/182, chacha20 1/33
- asym0:0.10: aes128 13/17, aes256 80/182, chacha20 5/33

ChaCha20 (kopya arama + olasılıksal birleştirme). k: gerçek anahtarın güven sıralı aday listesinde ilk 2^k aday içinde olması. 'Oracle ile kurtarılan': simüle doğrulayıcı (bilinen başlıklı kısa şifreli blok; kurtarma yalnızca evet/hayır görür) ile 2^16 aday bütçesinde bulunan; ortalama aday sayısıyla:

| Çürüme | Konumu bulunan | Tam kurtarılan | k<=16 | k<=24 | k<=32 | Oracle ile kurtarılan | Ort. aday | Ort. kopya |
|---|---|---|---|---|---|---|---|---|
| none | 33 / 33 | 33 | 33 | 33 | 33 | 33 / 33 | 1 | 2.1 |
| sym:0.01 | 33 / 33 | 2 | 31 | 31 | 31 | 33 / 33 | 834 | 2.1 |
| sym:0.03 | 33 / 33 | 1 | 22 | 28 | 28 | 18 / 33 | 10460 | 2.1 |
| asym0:0.10 | 33 / 33 | 5 | 9 | 9 | 11 | 18 / 33 | 4162 | 2.1 |

Uygulamaya göre (py / openssl / dm-crypt):

- none: dm-crypt 168/168, openssl 21/21, py 43/43
- sym:0.01: dm-crypt 168/168, openssl 21/21, py 15/43
- sym:0.03: dm-crypt 160/168, openssl 21/21, py 10/43
- asym0:0.10: dm-crypt 69/168, openssl 16/21, py 13/43

Dağıtıma göre (kurtarılan anahtar / yapısıyla bulunan; yanlış AES anahtarı parantez içinde). cs-ubuntu eğitimde kullanıldı; test VM'lerinin hiçbir dökümü eğitimde yok:

| VM | Döküm | none | sym:0.01 | sym:0.03 | asym0:0.10 |
|---|---|---|---|---|---|
| cs-debian | 35 | 166 / 166 (0) | 149 / 166 (0) | 140 / 166 (0) | 69 / 166 (0) |
| cs-fedora | 15 | 66 / 66 (0) | 55 / 66 (0) | 51 / 66 (0) | 29 / 66 (0) |

Anahtarsız dökümler (6): döküm anında bellekte yapısıyla bulunabilecek ekilmiş anahtar yok. Kurtarma oranının paydasına girmez, ama yanlış pozitif sayımına dahildir:

- cs-debian_20261205-193739_s00_r07: ekilen 7 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum
- cs-debian_20261205-201317_s00_r02: ekilen 8 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum
- cs-debian_20261205-201317_s00_r09: ekilen 10 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum
- cs-debian_20261211-003634_s00_r05: ekilen 7 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum
- cs-debian_20261211-003634_s00_r08: ekilen 5 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum
- cs-fedora_20261211-012316_s00_r06: ekilen 3 anahtar, ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum

Notlar:
- Yanlış AES anahtarı: kabul edilen anahtar gerçek bir anahtardan farklı ama ona <= 64 bit yakın (çizelgesi gözleme gerçek anahtarınki kadar yakın bir komşu). Bunlar yanlış pozitif sayılır.
- Paydada yalnızca bellekte yapısıyla (AES çizelgesi ya da ChaCha20 durum matrisi) bulunan anahtarlar var. Bellekte yalnızca ham hali kalan anahtarlar yapısal olarak tespit edilemez; JSON'da `keys_only_raw_in_memory`.
- Etiketsiz bulgu: kabul edilen ama manifestte olmayan anahtar. AES kabul ölçütünün rastgele veride geçilme olasılığı < 2^-100'dür, bu yüzden bunlar misafirin kendi gerçek anahtarlarıdır (çekirdek, sshd). ChaCha20 için çekirdeğin RNG durumu ve sshd'nin chacha20-poly1305 anahtarları beklenir.
- ChaCha20 anahtarında fazlalık yoktur: tek kopyadaki çürümüş bitler düzeltilemez. Durum matrisi bulununca anahtarın dökümdeki diğer (ham) kopyaları aranır ve kanal (bozulma yönü/oranı) sabitten tahmin edilerek birleştirilir. Kurtarma kopya sayısına bağlıdır.
