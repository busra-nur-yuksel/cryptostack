# CryptoStack: VM RAM dökümü ortamı kurulumu (Windows + VirtualBox)

Amaç: içinde şifreleme programları çalışan bir sanal makinenin (VM) RAM'ini **host'tan** döküp `cryptostack`
için özgün veri seti üretmek. Bu belge ortamı kurar ve döküm zincirinin uçtan uca çalıştığını doğrular.
Anahtar yerleştiren programlar, etiketleme ve bit çürümesi sonraki adımlardır.

Bütün host komutları **PowerShell** içindir. Sanal makine adı her yerde `cs-ubuntu`.

## Durum ve sonraki oturum (1 Aralık 2026 itibarıyla)

**Tamamlandı:** cs-ubuntu (Ubuntu 24.04.3, 1 GB RAM → 3 Aralık'ta 2 GB'a çıkarıldı, kullanıcı `csc`, E:\VMs) kuruldu, `temiz-kurulum`
snapshot'ı alındı, ilk gerçek döküm uçtan uca çalıştı: 1038 MiB döküm 4 sn'de alındı, 10 sn'de etiketlendi,
3 anahtarın 3'ü de bulundu (AES-128 OpenSSL `enc,raw`; AES-256 py `enc,raw`; serbest bırakılmış ChaCha20 `raw`),
eğitim için saklanan sayfalar 6 MiB.

Bu makinede Python: `E:\Tools\Python314\python.exe` (aşağıda `$py`). Her yeni PowerShell penceresinde önce:
```powershell
$env:Path += ";C:\Program Files\Oracle\VirtualBox"
$py = "E:\Tools\Python314\python.exe"
cd E:\cryptostack
```

**RAM'i 2 GB'a çıkarma (3 Aralık):** toplama bittikten/durdurulduktan sonra
```powershell
VBoxManage controlvm cs-ubuntu poweroff            # VM kapalıysa hata verir, önemsiz
VBoxManage snapshot cs-ubuntu restore temiz-kurulum
VBoxManage modifyvm cs-ubuntu --memory 2048
VBoxManage snapshot cs-ubuntu delete temiz-kurulum
VBoxManage snapshot cs-ubuntu take temiz-kurulum
```
1 GB ile alınmış dökümler saklanır: her etiket dosyasında `ram_bytes`, `runs.jsonl`'da `dump_bytes` var; makalede
iki RAM boyutu ayrıca raporlanabilir. Aşama 1 256 B pencerelerle çalıştığı için RAM boyutu özniteliği etkilemez.

**En güvenilir yöntem (4 Aralık):** Bu dizüstünde VM'in snapshot'tan otomatik yeniden açılışı ara sıra takılıyor.
VM'i bir kez elle açıp (`snapshot restore` + `startvm`, login'i görün) tek oturumda toplayın:
`& $py vm\collect.py --vm cs-ubuntu --user csc --out E:\cs-data --no-restore --sessions 1 --runs 16 --split train`
Etiketler doğru kalır: toplayıcı o açılışta yerleştirdiği tüm anahtarları her dökümde arar.

**Sonraki oturum:**
1. **Eğitim dökümleri (cs-ubuntu, ~40-60 dk, ~200 MB):**
   `& $py vm\collect.py --vm cs-ubuntu --user csc --out E:\cs-data --sessions 5 --runs 4 --split train`
   Bilgisayar bu sırada kullanılabilir; VM arka planda (headless) çalışır. Yarıda kesilirse sorun yok,
   tamamlanan dökümler `runs.jsonl`'da kalır, komut tekrar çalıştırılabilir.
2. **Bağımsız test VM'i (hoca raporu VM-2): Debian + LUKS2 + ChaCha20**, hepsi E:'de. Kurulum: 7. bölüm.
   Ajan her çalıştırmada dosya üzerinde LUKS2 birimleri (aes-xts-plain64 512 bit, aes-cbc-essiv:sha256 256 bit)
   açar, ext4 bağlayıp sürekli yazar ve birim anahtarını `cryptsetup luksDump --dump-volume-key` ile kaydeder;
   ayrıca ChaCha20 ağırlıklı süreçler çalıştırır (`--profile luks`).
3. **Test dökümleri (cs-debian, tam döküm zstd ile sıkıştırılmış, ~0,3-0,6 GB/döküm):**
   `& $py vm\collect.py --vm cs-debian --user csc --ssh-port 2223 --profile luks --out E:\cs-data --sessions 3 --runs 2 --split test`

Windows 11 VM'i (8. bölüm) artık yalnızca "olanak olursa VM-3" senaryosu.

## 0. Ön kontroller (host, ~5 dk)

```powershell
# VBoxManage'i PATH'e ekle (bu oturum için)
$env:Path += ";C:\Program Files\Oracle\VirtualBox"
VBoxManage --version            # 7.x olmalı (ör. 7.2.20). Komut bulunamazsa VirtualBox kurulu değildir: kurulum dosyasını çalıştırın

# Python (check_dump.py için)
py --version                    # yoksa: winget install Python.Python.3.12

# Toplam RAM (GB)
[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
```

### Hyper-V nedir, neden önemli? (yeni başlayanlar için)

Bilgisayarda aynı anda **tek bir program** işlemcinin sanallaştırma özelliğini (Intel VT-x) tam yetkiyle kullanabilir.
Bu programa *hipervizör* denir. Windows'un kendi hipervizörü **Hyper-V**'dir ve şu özellikler onu arka planda açar:

- **WSL2** (Windows içinde Linux çalıştırma),
- **Docker Desktop**,
- **Bellek bütünlüğü / Çekirdek yalıtımı** (Windows Güvenliği'ndeki bir koruma),
- Windows Sandbox, Hyper-V'nin kendisi.

Bunlardan biri açıksa VirtualBox işlemciye doğrudan erişemez, Windows'tan "ödünç" alır. VM çalışır ama yavaşlar
(VM penceresinin sağ altında mavi "V" yerine **yeşil kaplumbağa** simgesi görünür) ve RAM dökümü komutu hata verebilir.

**Kontrol (tek komut, PowerShell):**
```powershell
(Get-CimInstance Win32_ComputerSystem).HypervisorPresent
```
- `False` → her şey yolunda, bu bölümü atlayın.
- `True` → Hyper-V çalışıyor. Önce yine de 2–5. adımları deneyin; VM'de kaplumbağa görürseniz veya döküm
  komutu hata verirse aşağıdakini yapın.

**Kapatma (geri alınabilir):** PowerShell'i **yönetici olarak** açın (Başlat → "PowerShell" sağ tık → Yönetici olarak çalıştır):
```powershell
bcdedit /set hypervisorlaunchtype off
```
Bilgisayarı yeniden başlatın ve kontrol komutunu tekrar çalıştırın. Hâlâ `True` ise:
Windows Güvenliği → Cihaz güvenliği → Çekirdek yalıtımı ayrıntıları → **Bellek bütünlüğü: Kapalı** → yeniden başlatın.

**Geri alma:** WSL2/Docker'a tekrar ihtiyacınız olursa `bcdedit /set hypervisorlaunchtype auto` (+ yeniden başlatma)
ve Bellek bütünlüğünü tekrar açın. Bu proje bitene kadar kapalı kalması önerilir.

Ders için oluşturduğunuz eski VM'lere dokunmuyoruz; bu proje için ayrı, temiz bir VM kuracağız.

### Disk: her şey E: sürücüsünde

C: neredeyse dolu olduğu için VM'ler ve veriler E:'de tutulur (VM kapalıyken):
```powershell
VBoxManage setproperty machinefolder "E:\VMs"                     # yeni VM'ler artık E:\VMs'e kurulur
VBoxManage movevm cs-ubuntu --type basic --folder "E:\VMs"        # mevcut VM'i taşı
```
Yer bütçesi (E: ≈ 26 GB boş):
| Kalem | Yaklaşık |
|---|---|
| cs-ubuntu (kurulu, dinamik disk) + snapshot | 5–7 GB |
| cs-debian test VM | 3–4 GB |
| 20 eğitim dökümü, `pages` modunda (~10 MB/döküm) | 0,2 GB |
| 6 test dökümü, tam ama sıkıştırılmış (`zst`, ~250–500 MB/döküm) | 2–3 GB |
| Ham dökümün geçici yeri (her seferde 1 tane) | 1 GB |
| **Toplam** | **~12–15 GB** |

## 1. Misafir VM ayarları

Bütün dökümlerin aynı koşullarda alınması için bu değerleri sabit tutun ve rapora yazın.

| Ayar | Değer | Neden |
|---|---|---|
| Misafir OS | **Ubuntu Server 24.04 LTS** (GUI yok) | Küçük, tekrarlanabilir |
| RAM | **2048 MB** (3 Aralık'tan itibaren; ilk dökümler 1024 MB ile alındı) | Her döküm ≈ RAM boyutu; 1 GB'ta ajan + gürültü belleği sığmayabiliyor |
| vCPU | 2 | |
| Disk | 20 GB, dinamik | |
| Ağ | NAT + SSH port yönlendirme (2222→22) | Dosya kopyalamak için |
| Swap | **kapalı** | Anahtarlar diske taşınmasın, RAM'de kalsın |

## 2. VM'i oluşturma

1. Ubuntu Server 24.04 ISO'sunu ubuntu.com/download/server adresinden `Downloads` klasörüne indirin.
2. PowerShell'de (ISO dosya adını kendi indirdiğinizle eşleştirin):
```powershell
$iso  = "$HOME\Downloads\ubuntu-24.04.3-live-server-amd64.iso"
$vdir = "E:\VMs\cs-ubuntu"

VBoxManage createvm --name cs-ubuntu --ostype Ubuntu_64 --register
VBoxManage modifyvm cs-ubuntu --memory 1024 --cpus 2 --nic1 nat --graphicscontroller vmsvga --ioapic on
VBoxManage modifyvm cs-ubuntu --natpf1 "ssh,tcp,,2222,,22"
VBoxManage createmedium disk --filename "$vdir\cs-ubuntu.vdi" --size 20480
VBoxManage storagectl cs-ubuntu --name SATA --add sata --controller IntelAhci
VBoxManage storageattach cs-ubuntu --storagectl SATA --port 0 --type hdd --medium "$vdir\cs-ubuntu.vdi"
VBoxManage storageattach cs-ubuntu --storagectl SATA --port 1 --type dvddrive --medium $iso
VBoxManage startvm cs-ubuntu
```
(İsterseniz aynı ayarları VirtualBox arayüzünden "Yeni" ile de yapabilirsiniz; "Unattended install" seçeneğini kapatın.)

3. Kurulum ekranında: dil English, varsayılan disk düzeni, kullanıcı adı ör. `cs`,
   **"Install OpenSSH server" işaretli**. Kurulum bitince "Reboot Now".
4. Yeniden başlarken ISO'yu çıkarın (gerekirse VM'i kapatıp):
```powershell
VBoxManage storageattach cs-ubuntu --storagectl SATA --port 1 --type dvddrive --medium emptydrive
```

## 3. Misafir içi hazırlık

Host'tan SSH ile bağlanın (Windows 10/11'de ssh/scp hazır gelir):
```powershell
ssh -p 2222 cs@127.0.0.1
```
Misafirde:
```bash
sudo apt update && sudo apt install -y python3 python3-cryptography openssl
sudo swapoff -a && sudo sed -i '/swap/ s/^/#/' /etc/fstab     # swap'ı kalıcı kapat
free -m                                                        # Swap satırı 0 olmalı
echo 'GRUB_RECORDFAIL_TIMEOUT=3' | sudo tee -a /etc/default/grub && sudo update-grub   # düzensiz kapanıştan sonra GRUB menüsünde sonsuza dek beklemesin
exit
```
(`guest_agent.py`'yi toplayıcı her oturumda kendisi kopyalar.)

## 4. SSH anahtarı (şifresiz bağlantı, toplayıcı için gerekli)

Host'ta (PowerShell) bir kez:
```powershell
ssh-keygen -t ed25519            # tüm sorulara Enter
type $HOME\.ssh\id_ed25519.pub | ssh -p 2222 cs@127.0.0.1 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
ssh -p 2222 cs@127.0.0.1 echo tamam      # şifre SORMADAN "tamam" yazmalı
```

## 5. Temiz snapshot

Misafiri **düzgün** kapatın (`ssh -t -p 2222 <kullanıcı>@127.0.0.1 sudo poweroff`; `VBoxManage controlvm ... poweroff` KULLANMAYIN, fiş çekmek gibidir) ve host'ta:
```powershell
VBoxManage snapshot cs-ubuntu take temiz-kurulum
```
Snapshot almadan önce `VBoxManage showvminfo cs-ubuntu --machinereadable | findstr VMState=` çıktısı
`VMState="poweroff"` olmalı; VM açıkken alınan snapshot açılışın ortasını (ör. GRUB menüsü) dondurur.
Toplayıcı her oturumun başında VM'i bu noktaya döndürür; böylece oturumlar birbirinden bağımsız olur.

## 6. Veri toplama

Host'ta bir kez: `py -m pip install numpy`. Sonra proje klasöründen (eğitim dökümleri, cs-ubuntu):
```powershell
# 1) Deneme: 1 döküm, sabit küçük ayarlar (~2 dk)
& $py vm\collect.py --vm cs-ubuntu --user csc --out E:\cs-data --sessions 1 --runs 1 --profile quick --split deneme
# 2) Gerçek toplama: 5 oturum x 4 döküm = 20 döküm (~20 GB, ~1 saat)
& $py vm\collect.py --vm cs-ubuntu --user csc --out E:\cs-data --sessions 5 --runs 4 --split train
```
Her çalıştırmada rastgele seçilir: anahtar sayıları (AES-128/256, ChaCha20; 0-3), uygulama (OpenSSL veya
saf Python), serbest bırakılan anahtar oranı, gürültü belleği (0/64/256 MB), CPU yükü, ısınma süresi
(1/10/60 sn), döküm öncesi bekleme (0/5/30/120 sn), ve %25 olasılıkla program dökümden önce kapanır.

**Saklama (`--store`)**: Her döküm etiketlendikten hemen sonra küçültülür, ham 1 GB'lık dosya silinir.
- `pages` (eğitim için varsayılan): yalnızca anahtar artıklarının bulunduğu 4 KB sayfalar (± komşu sayfa) ve
  4096 rastgele sıfır-olmayan negatif sayfa saklanır (`--neg-pages`). ~10 MB/döküm.
- `zst` (`--split test` için varsayılan): döküm bütünüyle sıkıştırılır (Python 3.14 zstd). Final testte
  tüm döküm taranacağı için gerekli. Geri açma: `py -m cryptostack.data.store dosya.elf.zst` (src klasöründen).
- `raw`: ham döküm, sıkıştırma yok.

Çıktı (`E:\cs-data`):
| Dosya | İçerik |
|---|---|
| `dumps\*.pages.npz` / `*.elf.zst` | Saklanan sayfalar (`pages`, `phys`, `positive` dizileri) veya sıkıştırılmış döküm |
| `manifests\*.json` | Ajanın yerleştirdiği anahtarlar, nonce/sayaç, misafir bilgisi, seçilen parametreler |
| `labels\*.json` | Her artığın türü (raw/enc/enc_bswap/dec/dec_bswap/state/key_ctr_nonce), fiziksel adresi, dosya ofseti, anahtar durumu (live/freed/exited) |
| `runs.jsonl` | Her döküm için bir satır özet (yerleştirilen/bulunan anahtar sayısı vb.) |

Etiketler o oturumda daha önce yerleştirilmiş anahtarları da arar; önceki programlardan RAM'de kalan
artıklar da böylece "exited" olarak etiketlenir.

**Bilinen sınırlar (rapora yazılmalı):**
- Sanal bellekte bitişik olan bir çizelge fiziksel RAM'de iki farklı 4 KB sayfaya bölünmüş olabilir; o zaman
  etiketleyici onu bulamaz (çizelge boyu/4096 ≈ %4-6 olasılık). Bulunamayan anahtarlar `summary`'de `hits=0` görünür.
- Misafirdeki SSH oturumunun ve çekirdeğin kendi anahtarları (ör. SSH'nin ChaCha20/AES-GCM anahtarları) dökümde
  bulunur ama etiketlenmez; bunlar "negatif" bölgede gerçek anahtar olarak kalır. Aşama 2 doğrulayıcısı ile ayrıca
  denetlenmeli.
- Etiketleme 4 bayt hizalı arar (`python -m cryptostack.data.label ... --exhaustive` her ofseti dener).

## 7. Bağımsız test VM'i: Debian + LUKS2 + ChaCha20 (cs-debian)

Final doğrulama eğitimde hiç görülmemiş bir sistemden gelmeli: farklı dağıtım, çekirdek sürümü, glibc ve
OpenSSL derlemesi. Hoca raporundaki VM-2 tanımı: aktif LUKS2 birimleri (aes-xts, aes-cbc) ve ChaCha20 kullanan
süreçler; anahtarlar `cryptsetup luksDump --dump-volume-key` ile kaydedilir.

1. ISO: https://www.debian.org/download → **debian-13.x-amd64-netinst.iso** (~750 MB) → `E:\ISO\` klasörüne.
2. VM (PowerShell):
```powershell
$env:Path += ";C:\Program Files\Oracle\VirtualBox"
$iso  = (Get-ChildItem E:\ISO\debian-*-amd64-netinst.iso | Select-Object -First 1).FullName
$vdir = "E:\VMs\cs-debian"
VBoxManage createvm --name cs-debian --ostype Debian_64 --register --basefolder E:\VMs
VBoxManage modifyvm cs-debian --memory 2048 --cpus 2 --nic1 nat --graphicscontroller vmsvga --ioapic on
VBoxManage modifyvm cs-debian --natpf1 "ssh,tcp,,2223,,22"
VBoxManage createmedium disk --filename "$vdir\cs-debian.vdi" --size 12288
VBoxManage storagectl cs-debian --name SATA --add sata --controller IntelAhci
VBoxManage storageattach cs-debian --storagectl SATA --port 0 --type hdd --medium "$vdir\cs-debian.vdi"
VBoxManage storageattach cs-debian --storagectl SATA --port 1 --type dvddrive --medium $iso
VBoxManage startvm cs-debian
```
   (2 GB, eğitim VM'i cs-ubuntu ile aynı.)
3. Kurulum ekranları: **Install** (grafiksiz) · dil English · konum/klavye Turkish · hostname `cs-debian` ·
   **root şifresini BOŞ bırakın** (kullanıcı sudo yetkisi alır) · kullanıcı adı **`csc`** (Ubuntu ile aynı) ·
   disk: "Guided - use entire disk", tek bölüm · ayna: Türkiye / deb.debian.org · yazılım seçimi:
   **yalnızca "SSH server" ve "standard system utilities"** (masaüstü işaretlerini kaldırın) · GRUB: evet, /dev/sda.
4. Açılınca PowerShell'den (şifreyi birkaç kez sorar, son kez):
```powershell
type $HOME\.ssh\id_ed25519.pub | ssh -p 2223 csc@127.0.0.1 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
ssh -t -p 2223 csc@127.0.0.1 "sudo apt-get update && sudo apt-get install -y python3 python3-cryptography cryptsetup && echo 'csc ALL=(ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/cs-lab && sudo chmod 440 /etc/sudoers.d/cs-lab && sudo swapoff -a && sudo sed -i '/swap/ s/^/#/' /etc/fstab"
ssh -p 2223 csc@127.0.0.1 "sudo -n cryptsetup --version; python3 -c 'import cryptography; print(cryptography.__version__)'; free -m | grep -i swap"
```
   Son komut şifre sormadan cryptsetup sürümünü, cryptography sürümünü ve `Swap: 0 0 0` göstermeli.
   (Şifresiz sudo yalnızca bu izole laboratuvar VM'i içindir; ajan LUKS birimlerini açmak için kullanır.)
5. LUKS denemesi (1 birim açar, anahtarı yazar, kapatır):
```powershell
scp -P 2223 E:\cryptostack\vm\guest_agent.py csc@127.0.0.1:
ssh -p 2223 csc@127.0.0.1 "python3 guest_agent.py --aes128 0 --aes256 0 --chacha 1 --luks-xts 1 --hold 1 | head -c 600"
```
6. Düzgün kapatıp DVD'yi çıkarın ve snapshot alın:
```powershell
ssh -p 2223 csc@127.0.0.1 "sudo -n poweroff"
Start-Sleep 15
VBoxManage storageattach cs-debian --storagectl SATA --port 1 --type dvddrive --medium emptydrive
VBoxManage snapshot cs-debian take temiz-kurulum
```
7. Test dökümleri: yukarıdaki "Sonraki oturum" 3. madde (`--profile luks --split test`).

**Etiketleme:** aes-xts 512 bit anahtar iki AES-256 anahtarı olarak (veri + tweak), aes-cbc-essiv anahtarı
AES-256 veri anahtarı + SHA-256(anahtar) ESSIV anahtarı olarak etiketlenir (`impl=dm-crypt`, `role` alanı).
Çekirdek bu anahtarları genişletilmiş şifreleme ve çözme çizelgeleri olarak tutar; etiketleyici `enc`/`dec`
varyantlarını zaten arar. Not: LUKS birimleri hızlı açılsın diye parola türetme pbkdf2/1000 iterasyonla yapılır;
bu yalnızca parolayı etkiler, bellekteki birim anahtarı rastgele 512/256 bittir.

## 7b. İkinci test VM'i: Fedora Server + LUKS2 + ChaCha20 (cs-fedora)

cs-ubuntu dökümlerinin hepsi eğitimde kullanıldı (sayfa dosyası olarak saklandı, tam dökümleri yok), bu
yüzden test kümesi yalnızca eğitimde hiç görülmemiş VM'lerden büyütülür. Fedora; Debian ve Ubuntu'dan
farklı bir çekirdek yapılandırması, glibc, OpenSSL ve cryptsetup derlemesi getirir (dağıtıma göre genelleme).

1. ISO: https://fedoraproject.org/server/download → **Network Install** (netinst, x86_64, ~1 GB) → `E:\ISO\`.
2. VM (PowerShell). Önyükleme sırası önce disk: boş diskte DVD'den kurulur, kurulumdan sonra diskten açılır.
```powershell
$env:Path += ";C:\Program Files\Oracle\VirtualBox"
$iso  = (Get-ChildItem E:\ISO\Fedora-Server-netinst-x86_64-*.iso | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
$vdir = "E:\VMs\cs-fedora"
VBoxManage createvm --name cs-fedora --ostype Fedora_64 --register --basefolder E:\VMs
VBoxManage modifyvm cs-fedora --memory 2048 --cpus 2 --nic1 nat --graphicscontroller vmsvga --ioapic on --boot1 disk --boot2 dvd --boot3 none --boot4 none
VBoxManage modifyvm cs-fedora --natpf1 "ssh,tcp,,2224,,22"
VBoxManage createmedium disk --filename "$vdir\cs-fedora.vdi" --size 15360
VBoxManage storagectl cs-fedora --name SATA --add sata --controller IntelAhci
VBoxManage storageattach cs-fedora --storagectl SATA --port 0 --type hdd --medium "$vdir\cs-fedora.vdi"
VBoxManage storageattach cs-fedora --storagectl SATA --port 1 --type dvddrive --medium $iso
VBoxManage startvm cs-fedora
```
3. Kurulum (grafik kurulum, fareyle): açılış menüsünde **Install Fedora** · dil **English (United States)** ·
   *Installation Summary* ekranında:
   - **Installation Destination**: diski seç, **Automatic**, Done
   - **Network & Host Name**: Host Name `cs-fedora`, Apply, Done (Ethernet açık olmalı)
   - **Root Account**: **Disable root account**
   - **User Creation**: kullanıcı **`csc`**, **"Add administrative privileges to this user account" işaretli**,
     şifre; zayıf şifre uyarısında Done'a iki kez bas
   - **Software Selection**: varsayılan (Fedora Server Edition), ek seçim yok
   - **Begin Installation** → bitince **Reboot System**. `cs-fedora login:` ekranı gelir.
4. Hazırlık (şifreyi birkaç kez sorar, son kez). Fedora'da takas alanı zram'dır, kalıcı kapatılır:
```powershell
type $HOME\.ssh\id_ed25519.pub | ssh -p 2224 csc@127.0.0.1 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && restorecon -R ~/.ssh"
ssh -t -p 2224 csc@127.0.0.1 "sudo dnf install -y python3 python3-cryptography cryptsetup e2fsprogs && echo 'csc ALL=(ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/cs-lab && sudo chmod 440 /etc/sudoers.d/cs-lab && sudo touch /etc/systemd/zram-generator.conf && sudo swapoff -a"
ssh -p 2224 csc@127.0.0.1 "sudo -n cryptsetup --version; python3 -c 'import cryptography; print(cryptography.__version__)'; echo takas:; swapon --show"
```
   Son komut şifre sormadan iki sürüm göstermeli, `takas:` satırının altı boş olmalı.
5. LUKS denemesi, temiz kapatma, snapshot:
```powershell
scp -P 2224 E:\cryptostack\vm\guest_agent.py csc@127.0.0.1:
ssh -p 2224 csc@127.0.0.1 "python3 guest_agent.py --aes128 0 --aes256 0 --chacha 1 --luks-xts 1 --hold 1 | head -c 600"
ssh -p 2224 csc@127.0.0.1 "sudo -n poweroff"
do { Start-Sleep 5 } until ((VBoxManage showvminfo cs-fedora --machinereadable | Select-String '^VMState=') -match 'poweroff')
VBoxManage storageattach cs-fedora --storagectl SATA --port 1 --type dvddrive --medium emptydrive
VBoxManage snapshot cs-fedora take temiz-kurulum
```
   Çıktıda `MANIFEST` ve `luks` görünmeli.
6. Test dökümleri (gece, kendi kendine): `powershell -ExecutionPolicy Bypass -File vm\gece_test.ps1`
   cs-debian'ı 35'e, cs-fedora'yı 15'e tamamlar (toplam 50 test dökümü), sonunda `evaluate_test.py --extend`
   çalıştırır. Sayılar parametreyle değişir: `-Debian 35 -Fedora 15`. Yarıda kalırsa aynı komut kaldığı yerden sürer.

## 8. (Olanak olursa, VM-3) Windows misafir (cs-windows)

Windows 11 kurulumu ~25 GB yer ister; E:\VMs altına kurulur (E: ≈87 GB boş).

1. ISO: Microsoft Evaluation Center'dan **Windows 11 Enterprise Evaluation** (90 gün, ücretsiz) indirin.
2. VM (PowerShell, host):
```powershell
$iso  = "E:\ISO\<indirdiğiniz-dosya>.iso"
$vdir = "E:\VMs\cs-windows"
VBoxManage createvm --name cs-windows --ostype Windows11_64 --register
VBoxManage modifyvm cs-windows --memory 4096 --cpus 2 --firmware efi --tpm-type 2.0 --nic1 nat --graphicscontroller vboxsvga
VBoxManage modifyvm cs-windows --natpf1 "ssh,tcp,,2223,,22"
VBoxManage createmedium disk --filename "$vdir\cs-windows.vdi" --size 51200
VBoxManage storagectl cs-windows --name SATA --add sata --controller IntelAhci
VBoxManage storageattach cs-windows --storagectl SATA --port 0 --type hdd --medium "$vdir\cs-windows.vdi"
VBoxManage storageattach cs-windows --storagectl SATA --port 1 --type dvddrive --medium $iso
VBoxManage startvm cs-windows
```
3. Kurulumda yerel hesap: kullanıcı adı `cs`, basit bir şifre ("Domain join instead" seçeneği yerel hesap açar).
4. Misafirde **yönetici PowerShell**:
```powershell
winget install -e --id Python.Python.3.12 --scope machine
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service sshd -StartupType Automatic; Start-Service sshd
```
   Yeni bir PowerShell açıp: `py -m pip install cryptography`
5. SSH anahtarı. Host'ta: `scp -P 2223 $HOME\.ssh\id_ed25519.pub cs@127.0.0.1:key.pub` (şifre sorar).
   Misafirde **yönetici PowerShell** (`cs` yönetici olduğu için anahtar özel bir dosyaya gider):
```powershell
Get-Content $HOME\key.pub | Add-Content C:\ProgramData\ssh\administrators_authorized_keys
icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "*S-1-5-32-544:F" /grant "*S-1-5-18:F"
```
   Host'ta kontrol: `ssh -p 2223 cs@127.0.0.1 echo tamam` şifre sormadan "tamam" yazmalı.
6. Kurulum bittikten sonra RAM'i 2 GB'a indirin (dökümler küçük kalsın), kapatıp snapshot alın:
```powershell
VBoxManage modifyvm cs-windows --memory 2048
VBoxManage snapshot cs-windows take temiz-kurulum
```
7. Toplama:
```powershell
& $py vm\collect.py --vm cs-windows --user <Windows kullanıcı adı> --ssh-port 2223 --guest-python py --boot-timeout 900 --out E:\cs-data --sessions 3 --runs 2 --split test
```

## Sık sorunlar

| Belirti | Çözüm |
|---|---|
| `VBoxManage` tanınmıyor | 0. adımdaki `$env:Path` satırını çalıştırın |
| VM açılmıyor, "VT-x is not available" | BIOS/UEFI'de Intel VT-x / AMD SVM'yi açın; Hyper-V uyarısına bakın |
| `dumpvmcore` hata veriyor | VM çalışır durumda olmalı; Hyper-V'yi kapatıp tekrar deneyin |
| `ssh` bağlanmıyor | Misafirde `sudo systemctl status ssh`; port yönlendirmesi: `VBoxManage showvminfo cs-ubuntu \| findstr 2222` |

## Notlar

- Veriler `E:\cs-data\` altında; git'e girmez.
- Eğitim negatifleri ve final bağımsız test dökümü **farklı oturumlardan** gelmeli.
- Her döküm için kaydedin: VirtualBox sürümü, misafir OS sürümü, RAM boyutu, tarih, çalışan programlar.

## Ek: Linux host (KVM) kullanılırsa
`virt-install --name cs-ubuntu --memory 1024 --vcpus 2 --disk size=20 --os-variant ubuntu24.04 --cdrom <iso>`;
döküm: `virsh dump cs-ubuntu dump.elf --memory-only --format elf`; snapshot: `virsh snapshot-create-as cs-ubuntu temiz-kurulum`.
