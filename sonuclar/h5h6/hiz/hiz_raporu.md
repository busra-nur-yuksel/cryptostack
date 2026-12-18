# Tarama hızı (H6 / E4)

- Tarih: 2026-12-16 11:53, Aşama 1 eşiği 0.900, tek çekirdek, okuma dahil. ChaCha20 kopya araması (ikinci geçiş) hariç.

## Döküm boyutuna göre

| Boyut | Bozulma | Süre (dk) | MB/s (döküm) | MB/s (sıfır olmayan) | Okuma (dk) | Aşama 1 (dk) | Aşama 2 (dk) | Aday / MB | Veri azaltma (kat) | Bulunan anahtar |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 GB | none | 2.2 | 7.68 | 3.97 | 0.1 | 1.8 | 0.2 | 1.806 | 2268 | 18 |
| 1 GB | sym:0.03 | 3.3 | 5.12 | 2.62 | 0.1 | 2.7 | 0.3 | 3.492 | 1173.1 | 22 |
| 4 GB | none | 3.3 | 20.89 | 2.97 | 0.2 | 2.7 | 0.3 | 1.646 | 2487.8 | 18 |
| 4 GB | sym:0.03 | 3.4 | 19.8 | 2.91 | 0.3 | 2.8 | 0.3 | 3.177 | 1289.4 | 22 |
| 16 GB | none | 13.2 | 20.63 | 3.32 | 0.8 | 11.3 | 1.0 | 1.591 | 2573.9 | 55 |
| 16 GB | sym:0.03 | 14.7 | 18.58 | 2.97 | 0.8 | 12.8 | 1.0 | 3.208 | 1276.9 | 70 |

Döküm boyutu = sanal adres aralığı (sıfır sayfalar dahil); sıfır olmayan = gerçekten taranan bellek. Veri azaltma = taranan bayt / Aşama 2'ye giden bayt.

