# Eğitim ve final test (Windows, PowerShell)

Her yeni PowerShell penceresinde önce:
```powershell
cd E:\cryptostack
$py = "E:\Tools\Python314\python.exe"
```

## 0. Bir kerelik kurulum
```powershell
& $py -m pip install --upgrade scikit-learn
```

## 1. Duman testi (2-3 dk, sahte veriyle, gerçek veriye dokunmaz)
```powershell
& $py scripts\make_demo_data.py --out E:\cs-demo --train 6 --test 2 --mb 16
& $py scripts\train.py --data E:\cs-demo
& $py scripts\evaluate_test.py --data E:\cs-demo
```
Son satırlarda bir tablo görmelisiniz. Bittikten sonra `E:\cs-demo` silinebilir.

## 2. Eğitim (gece)
```powershell
& $py scripts\train.py --data E:\cs-data --wait 2>&1 | Tee-Object -Append E:\cs-data\egitim-log.txt
```
`--wait`: 100 Ubuntu eğitim dökümü olunca ya da `runs.jsonl` 45 dakika değişmeyince başlar.
Ne yapar:
1. Her eğitim dökümünden öznitelik çıkarır (`E:\cs-data\features\`, tekrar çalıştırınca atlanır).
   Her döküm 3 kez işlenir: 1 çürümesiz + 2 rastgele çürüme (M1 simetrik / M2 asimetrik / M3 şeritli),
   her kopyaya 24 sentetik anahtar yapısı ekilir.
2. Oturum bazlı ayrım: aynı VM açılışındaki dökümler hep aynı tarafta (yaklaşık %20 doğrulama).
   cs-debian test dökümlerine dokunulmaz.
3. HistGradientBoosting eğitir; Aşama 1 eşiğini doğrulamada artıkların %99'u yakalanacak şekilde seçer.
4. Doğrulama dökümlerinde uçtan uca (Aşama 1 + Aşama 2) anahtar kurtarmayı 4 çürüme koşulunda ölçer.
Çıktı: `E:\cs-data\model\stage1.joblib`, `egitim_raporu.md`, `egitim_raporu.json`.

## 3. Final test (bir kez)
```powershell
& $py scripts\evaluate_test.py --data E:\cs-data 2>&1 | Tee-Object -Append E:\cs-data\test-log.txt
```
20 Debian dökümünü akışla okur (açmaya gerek yok), 4 çürüme koşulunda (none, sym:0.01, sym:0.03,
asym0:0.10) iki aşamayı çalıştırır. Test BAŞARIYLA bitince `model\TEST_YAPILDI.txt` yazılır (çöken/yarım bir deneme bir-kez hakkını
yemez); ikinci kez çalıştırmak için `--force` gerekir ya da işaret dosyasını silin (test kümesi ayar
için kullanılmamalı).
Çıktı: `E:\cs-data\model\test_sonuclari\test_raporu.md`, `ozet.json`, döküm başına JSON.
Final test ayrıca ChaCha20 için simüle doğrulayıcıyı çalıştırır: her ChaCha20 anahtarı için gerçek anahtarla (açık sayaç/nonce + 32 baytlık bilinen başlık) kısa bir şifreli blok üretilir; kurtarma yalnızca evet/hayır görür, anahtarı görmez. Rapordaki ChaCha20 tablosunda 'Oracle ile kurtarılan' sütunu, anahtarın 2^16 aday bütçesinde bulunup bulunmadığını ortalama aday sayısıyla verir.

## 3b. Test kümesini büyütmek (aynı model)
cs-ubuntu dökümlerinin hepsi eğitimde kullanıldı; test kümesi yalnızca eğitimde görülmemiş VM'lerden
(cs-debian, cs-fedora) büyütülür. Gece betiği dökümleri toplar ve testi genişletir:
```powershell
powershell -ExecutionPolicy Bypass -File vm\gece_test.ps1
```
Elle: `& $py scripts\evaluate_test.py --data E:\cs-data --extend`. `--extend` yalnızca model önceki testteki
modelle aynıysa çalışır; önceki dökümlerin sonuçlarını yeniden kullanır, yalnızca yenileri tarar. Rapora
dağıtıma göre tablo ve "anahtarsız dökümler" listesi eklenir (ajan dökümden önce kapatıldığında, yani
`exit_before`, ekilen anahtarlar silinir; bu dökümler kurtarma paydasına girmez ama yanlış pozitif sayımına
girer). Önceki rapor `test_raporu_onceki.md` olarak saklanır.

## Sunum arayüzü (tarayıcıda canlı tanıtım)
Ek paket gerekmez; yalnızca bu bilgisayardan erişilir (127.0.0.1). Tarayıcı kendiliğinden açılır.
```powershell
& $py scripts\arayuz.py --model E:\cs-data\model\stage1.joblib --data E:\cs-data
```
- **Demo dökümü**: 16-128 MB sahte RAM üretilir, içine bilinen AES-128/256 ve ChaCha20 yapıları ekilir; sonuç
  bilinen anahtarlarla karşılaştırılır. Sunumda en hızlı ve güvenli seçenek (32 MB, birkaç saniye).
- **Dosyadan**: `dumps\` altındaki bir döküm seçilir ya da yol yazılır; `labels\<ad>.json` varsa bilinen
  anahtarlarla karşılaştırılır. Gerçek bir test dökümü (GB boyutunda) dakikalar sürebilir.
- Çürüme modeli (M1/M2/M3) ve tohumu seçilir. Ekranda: taranan bellek → pencere → Aşama 1 adayı →
  doğrulanmış anahtar, bellek haritası, bulunan anahtarlar tablosu ve seçili bulguda çürümüş bellekte
  düzeltilen baytlar.
- Aynı anda tek tarama çalışır. Kapatmak için PowerShell penceresinde Ctrl+C.

## 4. Tek kopyadan ChaCha20 kurtarma ölçümü (tezin katkısı)
Çoklu kopya birleştirme literatürde var (Halderman 2008'de Loop-AES'in iki kopyası; Paterson ve ark.
2012'de tekrarlama kodu). Asıl boşluk, TEK kopyadan bozulmuş ChaCha20 anahtarını kurtarmak. Bu,
durum matrisindeki 128 bitlik sabitten kanal tahmini + olasılık sıralı aday sayımı + bir dış
doğrulayıcı (bilinen düz metin / yakalanmış trafik, McLaren 2019'daki gibi) ile yapılır.

Sentetik, kontrollü bozulma oranıyla ölçüm (dökümlere dokunmaz):
```powershell
& $py scripts\chacha_tek_kopya.py --n 20 --budget-log 18
```
`oracle-free k`: dış bilgi olmadan, gerçek anahtarın ilk 2^k aday içinde olması için gereken k
(arama uzayının büyüklüğü). `bulundu`: 32 baytlık bilinen düz metinle anahtarın 2^bütçe aday
içinde kaç denemede bulunduğu. Gerçekçi soğuk önyükleme oranlarında (asimetrik, ~%0.1-0.5) tek
kopyadan tam kurtarma küçük aday bütçesinde mümkün; ~%1'den sonra aday uzayı hızla büyür.

## 5. H5/H6 testleri ve grafikler (danışman geri bildirimi, Hafta 1)
Tek komut (önce kısa deneme, sonra gece tamamı):
```powershell
powershell -ExecutionPolicy Bypass -File vm\h5_h6_test.ps1 -Limit 1
powershell -ExecutionPolicy Bypass -File vm\h5_h6_test.ps1
```
Sırasıyla:
1. **E7, kopya sayısı** (`experiments\e7_kopya_sayisi.py`): 1, 2, 4, 8 kopyada ChaCha20 kurtarma; 5 bozulma
   koşulu x 300 anahtar. Kopyalar final testteki kodla (find_copies + EM) bulunur ve birleştirilir.
   Çıktı: `model\e7\e7_tablo.md`, `e7_kopya_sayisi.png`.
2. **H6 karşılaştırma + H5 çapraz kontrol** (`scripts\karsilastirma.py`): aeskeyfind 1.0, findaes 1.2 ve
   McLaren vd. (2019) yöntemi, CryptoStack'in final testte gördüğü AYNI bozulmuş bellek üzerinde (aynı kod, aynı
   tohum). Kesinlik / duyarlılık / F1, konum tespiti ve MB/s. Kesinlik için doğruluk kümesi: manifest anahtarları
   + bozulmasız bellekte tam (0 hata) çizelge / durum matrisi olarak bulunan anahtarlar. Bozulmasız koşulda
   CryptoStack'in etiketsiz bulgularının kaçının bellekte tam yapı olarak bulunduğu ve diğer araçlarca da
   bulunduğu raporlanır (H5). Final test yeniden çalıştırılmaz. Çıktı: `model\karsilastirma\`.
   McLaren vd. kodu yayımlanmadığından makaledeki tanıma (Algoritma 3) göre yeniden uygulanmıştır; tabloda not
   vardır. aeskeyfind ve findaes de orijinal C koduna göre yeniden uygulanmıştır (`src\cryptostack\baselines.py`,
   testler: C döngüsünün satır satır çevirisiyle aynı çıktı). Orijinal ikili dosyalarla karşılaştırma isteğe bağlı:
   `scripts\dogrula_portlar.py` (WSL'de derlenmiş aeskeyfind ve findaes.exe ile).
3. **Tarama hızı** (`scripts\hiz_olcumu.py`): test dökümleri art arda eklenerek 1, 4, 16 GB; süre, MB/s, aday/MB,
   veri azaltma oranı. `-Esik` ile Aşama 1 eşiğine göre hız-duyarlılık eğrisi.
4. **Grafikler** (`scripts\grafikler.py`): `model\grafikler\*.png`.
