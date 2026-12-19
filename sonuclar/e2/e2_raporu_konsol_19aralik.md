# E2: Harici bellek görüntülerinde yanlış pozitifler

Görüntü sayısı: 5. Koşullar: none, sym:0.01, sym:0.03. Tohum: 0. ChaCha20 metin süzgeci tarama sırasında kapalı, sonradan uygulandı.

## Görüntüler

| Görüntü | Dosya (MB) | Sıfır olmayan (MB) | Süre (s) | Birebir AES çizelgesi | Birebir ChaCha durumu |
|---|---:|---:|---:|---:|---:|
| boomer-win2003-2006-03-17.img | 1,016 | 488 | 861 | 2 | 0 |
| boomer-win2k-2006-02-27-0824.img | 1,016 | 1,017 | 1241 | 0 | 0 |
| vista-beta2.img | 1,016 | 1,017 | 1286 | 4 | 0 |
| xp-laptop-2005-06-25.img | 512 | 512 | 1096 | 1 | 0 |
| xp-laptop-2005-07-04-1430.img | 512 | 512 | 1119 | 1 | 0 |

Toplam sıfır olmayan: 3,547 MB.

## AES (koşul başına, tüm görüntüler)

| Koşul | Aday/MB | AES bulgusu | Birebir çizelgeyle eşleşen | Doğrulanamayan | Yanlış AES (doğru küme dışı) | Kaçırılan birebir çizelge |
|---|---:|---:|---:|---:|---:|---:|
| none | 9.78 | 8 | 8 | 0 | - | 0 |
| sym:0.01 | 13.63 | 8 | 8 | 0 | 0 | 0 |
| sym:0.03 | 11.71 | 8 | 8 | 0 | 0 | 0 |

## aeskeyfind ile karşılaştırma (bozulmasız)

| aeskeyfind bulgusu | İkisinin ortak bulgusu | Yalnız aeskeyfind | Yalnız CryptoStack |
|---:|---:|---:|---:|
| 8 | 8 | 0 | 0 |

## ChaCha20 durum bulguları ve v12 metin süzgeci

| Koşul | Süzgeçsiz bulgu | Süzgecin elediği | Kalan | Kalanlardan birebir durum matrisi | Kalanlardan gerçek anahtarın bozulmuş hâli | Yanlış ChaCha (kalan, gerçek anahtara yakın değil) |
|---|---:|---:|---:|---:|---:|---:|
| none | 3 | 2 | 1 | 0 | 1 | - |
| sym:0.01 | 18 | 17 | 1 | 0 | 1 | 0 |
| sym:0.03 | 20 | 18 | 2 | 0 | 1 | 1 |

Süzgecin elediği örnekler (anahtar alanı, ilk 80 karakter):

- `s opening a key tagged as BREAK `
- `ries in search\r\n2005-04-26\t20:09`

## Görüntü başına (bozulmasız)

| Görüntü | Aday/MB | AES | Birebir | Doğrulanamayan | ChaCha süzgeçsiz | ChaCha kalan |
|---|---:|---:|---:|---:|---:|---:|
| boomer-win2003-2006-03-17.img | 2.83 | 2 | 2 | 0 | 1 | 0 |
| boomer-win2k-2006-02-27-0824.img | 1.54 | 0 | 0 | 0 | 0 | 0 |
| vista-beta2.img | 4.98 | 4 | 4 | 0 | 0 | 0 |
| xp-laptop-2005-06-25.img | 23.82 | 1 | 1 | 0 | 1 | 1 |
| xp-laptop-2005-07-04-1430.img | 28.23 | 1 | 1 | 0 | 1 | 0 |

Konsol: 23:52:42 başladı (18 Aralık), 00:14:12 bitti (19 Aralık), 5 işçi.
