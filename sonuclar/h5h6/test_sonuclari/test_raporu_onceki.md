# CryptoStack final test raporu (bağımsız cs-debian dökümleri)

- Tarih: 2026-12-07 01:36, model eğitim tarihi: 2026-12-06T16:51:17, Aşama 1 eşiği: 0.9000
- Test dökümü: 20, toplam süre: 226.6 dk

| Çürüme | Kurtarılan anahtar | Aşama 1'in yakaladığı artık | Aday pencere / MB | Yanlış AES anahtarı | Etiketsiz AES | Etiketsiz ChaCha20 |
|---|---|---|---|---|---|---|
| none | 92 / 92 | 162 / 162 | 1.507 | 0 | 162 | 57 |
| sym:0.01 | 80 / 92 | 162 / 162 | 2.144 | 0 | 162 | 92 |
| sym:0.03 | 74 / 92 | 162 / 162 | 3.335 | 0 | 159 | 142 |
| asym0:0.10 | 35 / 92 | 162 / 162 | 2.293 | 0 | 106 | 123 |

Algoritmaya göre kurtarma (yakalanan / bellekte yapısıyla bulunan):

- none: aes128 6/6, aes256 73/73, chacha20 13/13
- sym:0.01: aes128 6/6, aes256 73/73, chacha20 1/13
- sym:0.03: aes128 6/6, aes256 68/73, chacha20 0/13
- asym0:0.10: aes128 5/6, aes256 28/73, chacha20 2/13

ChaCha20 (kopya arama + olasılıksal birleştirme). k: gerçek anahtarın güven sıralı aday listesinde ilk 2^k aday içinde olması. 'Oracle ile kurtarılan': simüle doğrulayıcı (bilinen başlıklı kısa şifreli blok; kurtarma yalnızca evet/hayır görür) ile 2^16 aday bütçesinde bulunan; ortalama aday sayısıyla:

| Çürüme | Konumu bulunan | Tam kurtarılan | k<=16 | k<=24 | k<=32 | Oracle ile kurtarılan | Ort. aday | Ort. kopya |
|---|---|---|---|---|---|---|---|---|
| none | 13 / 13 | 13 | 13 | 13 | 13 | 13 / 13 | 1 | 2.0 |
| sym:0.01 | 13 / 13 | 1 | 12 | 12 | 12 | 13 / 13 | 170 | 2.0 |
| sym:0.03 | 13 / 13 | 0 | 8 | 10 | 10 | 7 / 13 | 4411 | 2.0 |
| asym0:0.10 | 13 / 13 | 2 | 3 | 3 | 4 | 8 / 13 | 2715 | 2.0 |

Uygulamaya göre (py / openssl / dm-crypt):

- none: dm-crypt 70/70, openssl 9/9, py 13/13
- sym:0.01: dm-crypt 70/70, openssl 9/9, py 1/13
- sym:0.03: dm-crypt 65/70, openssl 9/9, py 0/13
- asym0:0.10: dm-crypt 26/70, openssl 7/9, py 2/13

Notlar:
- Yanlış AES anahtarı: kabul edilen anahtar gerçek bir anahtardan farklı ama ona <= 64 bit yakın (çizelgesi gözleme gerçek anahtarınki kadar yakın bir komşu). Bunlar yanlış pozitif sayılır.
- Paydada yalnızca bellekte yapısıyla (AES çizelgesi ya da ChaCha20 durum matrisi) bulunan anahtarlar var. Bellekte yalnızca ham hali kalan anahtarlar yapısal olarak tespit edilemez; JSON'da `keys_only_raw_in_memory`.
- Etiketsiz bulgu: kabul edilen ama manifestte olmayan anahtar. AES kabul ölçütünün rastgele veride geçilme olasılığı < 2^-100'dür, bu yüzden bunlar misafirin kendi gerçek anahtarlarıdır (çekirdek, sshd). ChaCha20 için çekirdeğin RNG durumu ve sshd'nin chacha20-poly1305 anahtarları beklenir.
- ChaCha20 anahtarında fazlalık yoktur: tek kopyadaki çürümüş bitler düzeltilemez. Durum matrisi bulununca anahtarın dökümdeki diğer (ham) kopyaları aranır ve kanal (bozulma yönü/oranı) sabitten tahmin edilerek birleştirilir. Kurtarma kopya sayısına bağlıdır.
