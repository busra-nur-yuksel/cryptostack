# E8: Gerçek doğrulayıcı - yakalanmış OpenSSH chacha20-poly1305 oturumu

- Tarih: 2026-12-18 14:18; döküm ssh_dump.elf, pcap ssh.pcap
- Bağlantılar: SSH-2.0-OpenSSH_for_Windows_9.5 → SSH-2.0-OpenSSH_10.0p2 Debian-7+deb13u4, kex-strict True
- Bellek taraması: 0.64 GB, 11,673,543 rastgele görünen 32 baytlık pencere gerçek trafiğe karşı denendi, 1.0 dk.

## Bulunan anahtarlar (yalnızca trafik doğrulayıcısıyla, bozulmasız döküm)

| Anahtar | Bellekteki birebir kopya |
|---|---|
| c2s başlık (K_2) | 2 |
| c2s ana (K_1) | 2 |
| s2c başlık (K_2) | 2 |
| s2c ana (K_1) | 2 |

CryptoStack dedektörü (durum matrisi araması) aynı dökümde 0 ChaCha20 durumu buldu; bunlardan SSH oturum anahtarı olan: 0.

## Bozulmuş kopyalardan gerçek doğrulayıcıyla kurtarma

Kopyalar gerçek konumlarında bozuldu, EM ile birleştirildi, adaylar pcap'e karşı denendi (bütçe 65,536).

| Bozulma | Anahtar | Kullanılan kopya | Kurtarılan | Doğrulayıcısız tam | Ort. aday |
|---|---|---|---|---|---|
| sym:0.01 | c2s başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.01 | c2s başlık (K_2) | 2 / 2 | 5/5 | 0/5 | 244.8 |
| sym:0.01 | c2s ana (K_1) | 1 / 2 | 4/5 | 0/5 | 21468.8 |
| sym:0.01 | c2s ana (K_1) | 2 / 2 | 5/5 | 1/5 | 8.2 |
| sym:0.01 | s2c başlık (K_2) | 1 / 2 | 4/5 | 0/5 | 23914.4 |
| sym:0.01 | s2c başlık (K_2) | 2 / 2 | 5/5 | 0/5 | 17.8 |
| sym:0.01 | s2c ana (K_1) | 1 / 2 | 4/5 | 0/5 | 24340.4 |
| sym:0.01 | s2c ana (K_1) | 2 / 2 | 5/5 | 0/5 | 28.4 |
| sym:0.03 | c2s başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.03 | c2s başlık (K_2) | 2 / 2 | 4/5 | 0/5 | 19708.4 |
| sym:0.03 | c2s ana (K_1) | 1 / 2 | 1/5 | 0/5 | 53369.4 |
| sym:0.03 | c2s ana (K_1) | 2 / 2 | 3/5 | 0/5 | 37378.0 |
| sym:0.03 | s2c başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.03 | s2c başlık (K_2) | 2 / 2 | 4/5 | 0/5 | 28134.6 |
| sym:0.03 | s2c ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.03 | s2c ana (K_1) | 2 / 2 | 2/5 | 0/5 | 46018.8 |
| sym:0.05 | c2s başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | c2s başlık (K_2) | 2 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | c2s ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | c2s ana (K_1) | 2 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | s2c başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | s2c başlık (K_2) | 2 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | s2c ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| sym:0.05 | s2c ana (K_1) | 2 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.05 | c2s başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.05 | c2s başlık (K_2) | 2 / 2 | 5/5 | 3/5 | 831.0 |
| asym0:0.05 | c2s ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.05 | c2s ana (K_1) | 2 / 2 | 5/5 | 2/5 | 1208.6 |
| asym0:0.05 | s2c başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.05 | s2c başlık (K_2) | 2 / 2 | 4/5 | 2/5 | 14462.0 |
| asym0:0.05 | s2c ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.05 | s2c ana (K_1) | 2 / 2 | 4/5 | 0/5 | 32768.0 |
| asym0:0.10 | c2s başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.10 | c2s başlık (K_2) | 2 / 2 | 2/5 | 2/5 | 39322.0 |
| asym0:0.10 | c2s ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.10 | c2s ana (K_1) | 2 / 2 | 3/5 | 1/5 | 33490.8 |
| asym0:0.10 | s2c başlık (K_2) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.10 | s2c başlık (K_2) | 2 / 2 | 3/5 | 0/5 | 44441.4 |
| asym0:0.10 | s2c ana (K_1) | 1 / 2 | 0/5 | 0/5 | 65536.0 |
| asym0:0.10 | s2c ana (K_1) | 2 / 2 | 1/5 | 1/5 | 52429.0 |

Konsol: 13:55:24 başladı, 14:18:28 bitti. pcap: 1 SSH bağlantısı (istemci port 19497), iki yön de chacha20-poly1305@openssh.com, strict=True.
Tarama ilerlemesi: 0.25 GB 5,286,836 aday 22 sn; 0.50 GB 9,369,055 aday 40 sn; toplam 0.64 GB 11,673,543 aday 1.0 dk; başlık anahtarı 2, ana anahtar 2.
Dedektör (bozulmasız) 13:56:26–13:57:43: 0 ChaCha20 durumu; SSH anahtarlarından bulunan 0.
