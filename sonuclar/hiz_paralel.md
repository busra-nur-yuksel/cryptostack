# Çok çekirdekli tarama hızı (E4) — Büşra'nın PC'si, 17.12.2026 20:40, 16 mantıksal çekirdek

| Boyut | Bozulma | İşçi | Süre (dk) | MB/s (sıfır olmayan) | MB/s (döküm) | Hızlanma | Bulunan anahtar |
|---|---|---|---|---|---|---|---|
| 4 GB | none | 1 | 3.2 | 2.87 | 21.65 | 1.00× | 18 |
| 4 GB | none | 2 | 1.7 | 5.45 | 41.19 | 1.90× | 18 |
| 4 GB | none | 4 | 1.5 | 5.95 | 44.91 | 2.07× | 18 |
| 4 GB | sym:0.03 | 1 | 3.3 | 2.71 | 20.43 | 1.00× | 18 |
| 4 GB | sym:0.03 | 2 | 2.2 | 4.05 | 30.6 | 1.50× | 18 |
| 4 GB | sym:0.03 | 4 | 1.8 | 5.03 | 37.98 | 1.86× | 18 |

## Final rapor için yorum
- 2 işçide hızlanma neredeyse doğrusal (1,90×, bozulmasız). 4 işçide ~2× civarında doyuyor.
- Doyumun nedeni: okuma + zstd açma + 8 MB parçaların işçilere aktarılması tek ana süreçte (hiz_paralel.py tasarımı). Aşama 1/2 paralelleşiyor, okuma paralelleşmiyor (Amdahl).
- Bozulmalı koşulda hızlanma daha düşük, çünkü çürütme de ana süreçten aktarılan veride yapılıyor ve aday sayısı artıyor.
- Tüm işçi sayılarında aynı 18 anahtar bulundu: paralel tarama sonucu değiştirmiyor.
- Pratikte: döküm düzeyinde paralellik (her işçi ayrı döküm okur; final testte kullanılan yöntem) birden çok dökümde daha iyi ölçeklenir. Tek büyük dökümde okumanın paralelleştirilmesi gelecek çalışma.
