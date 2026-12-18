# H6 karşılaştırma ve H5 çapraz kontrol raporu

- Tarih: 2026-12-16 01:03, döküm: 50, taranan sıfır olmayan bellek: 39.9 GB (koşul başına), süre 47.5 dk
- Doğruluk kümesi T: manifestte yapısıyla bulunan 232 + bozulmasız bellekte tam yapı olarak bulunan (referans) 950 anahtar, birleşim 950. Manifest anahtarlarından referansta olmayan: 0.
- Tüm araçlar aynı bozulmuş belleği (aynı kod ve tohum) tarar. Kesinlik: çıktıların T'de olanı; duyarlılık: T'nin bulunanı; manifest duyarlılığı: önceki raporlarla aynı payda; konum: anahtar yanlış olsa da <= 64 bit yakın çıktı.
- (*) McLaren vd. (2019) yöntemi yazarların kodu yayımlanmadığı için makaledeki tanıma göre yeniden uygulanmıştır (Algoritma 3: 16 bayt adım, sabitin birebir eşleşmesi, ardındaki 32 baytta Shannon entropisi > 4.5). aeskeyfind ve findaes de orijinal C koduna göre NumPy ile yeniden uygulanmıştır (birim testlerde C döngüsünün satır satır çevirisiyle aynı çıktı). aeskeyfind bit düzeltmesi yapmaz: bulduğu konumdaki çürümüş baytları anahtar olarak verir.

## AES-128 / AES-256

| Bozulma | Araç | Kesinlik % | Duyarlılık % | F1 % | Manifest duyarlılığı % | Konum tespiti % | DP | YP |
|---|---|---|---|---|---|---|---|---|
| none | aeskeyfind 1.0 (eşik 10, varsayılan) | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 655 | 0 |
| none | findaes 1.2 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 655 | 0 |
| none | CryptoStack | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 655 | 0 |
| sym:0.01 | aeskeyfind 1.0 (eşik 10, varsayılan) | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| sym:0.01 | findaes 1.2 | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| sym:0.01 | CryptoStack | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 655 | 0 |
| sym:0.03 | aeskeyfind 1.0 (eşik 10, varsayılan) | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| sym:0.03 | findaes 1.2 | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| sym:0.03 | CryptoStack | 100.0 | 97.3 | 98.6 | 95.5 | 97.3 | 637 | 0 |
| asym0:0.10 | aeskeyfind 1.0 (eşik 10, varsayılan) | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| asym0:0.10 | findaes 1.2 | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| asym0:0.10 | CryptoStack | 100.0 | 59.5 | 74.6 | 46.7 | 59.5 | 390 | 0 |

## ChaCha20

| Bozulma | Araç | Kesinlik % | Duyarlılık % | F1 % | Manifest duyarlılığı % | Konum tespiti % | DP | YP |
|---|---|---|---|---|---|---|---|---|
| none | McLaren vd. (2019)* | 100.0 | 58.3 | 73.7 | 100.0 | 58.3 | 172 | 0 |
| none | CryptoStack | 73.3 | 82.7 | 77.7 | 100.0 | 82.7 | 244 | 89 |
| none | CryptoStack + doğrulayıcı | 100** | 82.7 | 90.5 | 100.0 | - | 244 | 0 |
| sym:0.01 | McLaren vd. (2019)* | 3.6 | 0.7 | 1.1 | 0.0 | 18.3 | 2 | 53 |
| sym:0.01 | CryptoStack | 12.6 | 18.6 | 15.0 | 15.2 | 94.6 | 55 | 382 |
| sym:0.01 | CryptoStack + doğrulayıcı | 100** | 52.5 | 68.9 | 100.0 | - | 155 | 0 |
| sym:0.03 | McLaren vd. (2019)* | 0.0 | 0.0 | 0.0 | 0.0 | 1.4 | 0 | 4 |
| sym:0.03 | CryptoStack | 3.8 | 6.8 | 4.9 | 3.0 | 97.6 | 20 | 504 |
| sym:0.03 | CryptoStack + doğrulayıcı | 100** | 21.7 | 35.7 | 54.5 | - | 64 | 0 |
| asym0:0.10 | McLaren vd. (2019)* | - | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 |
| asym0:0.10 | CryptoStack | 3.7 | 6.1 | 4.6 | 15.2 | 97.3 | 18 | 464 |
| asym0:0.10 | CryptoStack + doğrulayıcı | 100** | 20.3 | 33.8 | 54.5 | - | 60 | 0 |

(**) Doğrulayıcı (bilinen başlıklı şifreli blok, 2^16 aday bütçesi) yalnızca doğru anahtara 'evet' der; yanlış pozitif olamaz. Final testtekiyle aynı simülasyon, T'deki tüm ChaCha20 anahtarlarına uygulanır. McLaren vd. de anahtarı yakalanmış trafikle doğrular, ancak yalnızca bellekte birebir duran anahtarı dener; doğrulayıcılı McLaren duyarlılığı yukarıdaki McLaren duyarlılığına eşittir.
- CryptoStack ChaCha20 çıktısı: durum matrisinden başlayıp bellekteki ham kopyalarla EM ile birleştirilmiş anahtar (doğrulayıcısız). ChaCha20 anahtarında fazlalık olmadığından bozulmalı koşulda bu anahtar çoğu kez birkaç bit hatalıdır ve yanlış pozitif sayılır; asıl karşılaştırma doğrulayıcılı satırdır.

## Tarama hızı (MB/s, sıfır olmayan bellek, tek çekirdek)

| Bozulma | aeskeyfind 1.0 (eşik 10, varsayılan) | findaes 1.2 | McLaren vd. (2019)* | CryptoStack |
|---|---|---|---|---|
| none | 7.6 | 7.8 | 3060.3 | 2.5 |
| sym:0.01 | 7.7 | 7.8 | 3132.9 | 2.4 |
| sym:0.03 | 7.6 | 7.8 | 3081.0 | 2.3 |
| asym0:0.10 | 7.6 | 7.8 | 3085.7 | 2.3 |

Not: araçların süreleri NumPy yeniden uygulamalarına aittir (orijinal C programları farklı hızda çalışır); CryptoStack süresi final testteki ölçümdür (Aşama 1 + Aşama 2 + ChaCha20 kopya araması).

## H5: etiketsiz bulguların çapraz kontrolü (bozulmasız koşul)

- AES: CryptoStack'in etiketsiz bulgusu 456; bunların bozulmasız bellekte tam yapı olarak bulunan (referans): 456; aeskeyfind 1.0 (eşik 10, varsayılan) da buldu: 456, findaes 1.2 da buldu: 456. Referansta olup manifestte olmayan 456 anahtarın 456 tanesini CryptoStack buldu.
- ChaCha20: CryptoStack'in etiketsiz bulgusu 300; bunların bozulmasız bellekte tam yapı olarak bulunan (referans): 211; McLaren vd. (2019)* da buldu: 89. Referansta olup manifestte olmayan 262 anahtarın 211 tanesini CryptoStack buldu.

Bozulmasız bellekte tam yapısı olduğu halde CryptoStack'in bulmadığı anahtarlar (tanı; döküm başına JSON'da fiziksel adresleriyle): chacha20/state: 51 (anahtar entropisi ort. 4.51)

Manifestte olmayan referans anahtarların bellekteki biçimi (algoritma/varyant: sayı): aes256/dec: 70, aes256/enc: 456, chacha20/state: 262
