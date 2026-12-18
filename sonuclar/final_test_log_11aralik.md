Windows PowerShell 5.1
Copyright (C) Microsoft Corporation. All rights reserved.

PS C:\Users\BÜŞRA> $zip = (Get-ChildItem "$HOME\Downloads\cryptostack-kod*.zip" | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
PS C:\Users\BÜŞRA> Expand-Archive $zip -DestinationPath E:\ -Force
PS C:\Users\BÜŞRA> cd E:\cryptostack
PS E:\cryptostack> $env:Path += ";C:\Program Files\Oracle\VirtualBox"
PS E:\cryptostack> $iso  = (Get-ChildItem E:\ISO\Fedora-Server-netinst-x86_64-*.iso | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
PS E:\cryptostack> $vdir = "E:\VMs\cs-fedora"
PS E:\cryptostack> VBoxManage createvm --name cs-fedora --ostype Fedora_64 --register --basefolder E:\VMs
Virtual machine 'cs-fedora' is created and registered.
UUID: eeb85510-d387-4882-b81a-7ed16a5d068f
Settings file: 'E:\VMs\cs-fedora\cs-fedora.vbox'
PS E:\cryptostack> VBoxManage modifyvm cs-fedora --memory 2048 --cpus 2 --nic1 nat --graphicscontroller vmsvga --ioapic on --boot1 disk --boot2 dvd --boot3 none --boot4 none
PS E:\cryptostack> VBoxManage modifyvm cs-fedora --natpf1 "ssh,tcp,,2224,,22"
PS E:\cryptostack> VBoxManage createmedium disk --filename "$vdir\cs-fedora.vdi" --size 15360
0%...10%...20%...30%...40%...50%...60%...70%...80%...90%...100%
Medium created. UUID: 9c7edbf9-765b-4095-a82a-208065c3e25a
PS E:\cryptostack> VBoxManage storagectl cs-fedora --name SATA --add sata --controller IntelAhci
PS E:\cryptostack> VBoxManage storageattach cs-fedora --storagectl SATA --port 0 --type hdd --medium "$vdir\cs-fedora.vdi"
PS E:\cryptostack> VBoxManage storageattach cs-fedora --storagectl SATA --port 1 --type dvddrive --medium $iso
PS E:\cryptostack> VBoxManage startvm cs-fedora
Waiting for VM "cs-fedora" to power on...
VM "cs-fedora" has been successfully started.
PS E:\cryptostack> $env:Path += ";C:\Program Files\Oracle\VirtualBox"
PS E:\cryptostack> type $HOME\.ssh\id_ed25519.pub | ssh -p 2224 csc@127.0.0.1 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && restorecon -R ~/.ssh"
The authenticity of host '[127.0.0.1]:2224 ([127.0.0.1]:2224)' can't be established.
ED25519 key fingerprint is SHA256:BzgmF3hRhKnmWvgeYx4Zj/a/4i7YJPU4km80o4DYeJU.
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? y
Please type 'yes', 'no' or the fingerprint: yes
Warning: Permanently added '[127.0.0.1]:2224' (ED25519) to the list of known hosts.
csc@127.0.0.1's password:
PS E:\cryptostack> ssh -t -p 2224 csc@127.0.0.1 "sudo dnf install -y python3 python3-cryptography cryptsetup e2fsprogs && echo 'csc ALL=(ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/cs-lab && sudo chmod 440 /etc/sudoers.d/cs-lab && sudo touch /etc/systemd/zram-generator.conf && sudo swapoff -a"

We trust you have received the usual lecture from the local System
Administrator. It usually boils down to these three things:

    #1) Respect the privacy of others.
    #2) Think before you type.
    #3) With great power comes great responsibility.

For security reasons, the password you type will not be visible.

[sudo] password for csc:
Updating and loading repositories:
 Fedora 45 openh264 (From Cisco) - x86_64                                       100% |   1.2 KiB/s |   5.3 KiB |  00m04s
 Fedora 45 - x86_64 - Updates                                                   100% |   1.1 MiB/s |   7.0 MiB |  00m06s
 Fedora 45 - x86_64                                                             100% |   2.6 MiB/s |  36.8 MiB |  00m14s
Repositories loaded.
Package "python3-3.15.2-1.fc45.x86_64" is already installed.
Package "cryptsetup-2.8.9-1.fc45.x86_64" is already installed.
Package "e2fsprogs-1.47.4-2.fc45.x86_64" is already installed.

Package                                 Arch       Version                                 Repository               Size
Installing:
 python3-cryptography                   x86_64     0:50.0.0-1.fc45                         fedora                7.0 MiB
Installing dependencies:
 python3-cffi                           x86_64     0:2.1.1-1.fc45                          fedora                1.4 MiB
 python3-pycparser                      noarch     0:3.00-4.fc45                           fedora              685.5 KiB

Transaction Summary:
 Installing:         3 packages

Total size of inbound packages is 2 MiB. Need to download 2 MiB.
After this operation, 9 MiB extra will be used (install 9 MiB, remove 0 B).
[1/3] python3-pycparser-0:3.00-4.fc45.noarch                                    100% | 366.5 KiB/s | 143.3 KiB |  00m00s
[2/3] python3-cffi-0:2.1.1-1.fc45.x86_64                                        100% | 488.6 KiB/s | 329.8 KiB |  00m01s
[3/3] python3-cryptography-0:50.0.0-1.fc45.x86_64                               100% |   1.0 MiB/s |   1.9 MiB |  00m02s
------------------------------------------------------------------------------------------------------------------------
[3/3] Total                                                                     100% |   1.3 MiB/s |   2.3 MiB |  00m02s
Running transaction
[1/5] Verify package files                                                      100% |  76.0   B/s |   3.0   B |  00m00s
[2/5] Prepare transaction                                                       100% |  15.0   B/s |   3.0   B |  00m00s
[3/5] Installing python3-pycparser-0:3.00-4.fc45.noarch                         100% |  11.3 MiB/s | 695.3 KiB |  00m00s
[4/5] Installing python3-cffi-0:2.1.1-1.fc45.x86_64                             100% |  11.0 MiB/s |   1.4 MiB |  00m00s
[5/5] Installing python3-cryptography-0:50.0.0-1.fc45.x86_64                    100% |   6.6 MiB/s |   7.1 MiB |  00m01s
Complete!
csc ALL=(ALL) NOPASSWD: ALL
Connection to 127.0.0.1 closed.
PS E:\cryptostack> ssh -p 2224 csc@127.0.0.1 "sudo -n cryptsetup --version; python3 -c 'import cryptography; print(cryptography.__version__)'; echo takas:; swapon --show"
cryptsetup 2.8.9 flags: UDEV BLKID KEYRING FIPS KERNEL_CAPI PWQUALITY HW_OPAL
50.0.0
takas:
PS E:\cryptostack> scp -P 2224 E:\cryptostack\vm\guest_agent.py csc@127.0.0.1:
guest_agent.py                                                                        100%   17KB   1.3MB/s   00:00
PS E:\cryptostack> ssh -p 2224 csc@127.0.0.1 "python3 guest_agent.py --aes128 0 --aes256 0 --chacha 1 --luks-xts 1 --hold 1 | head -c 600"
MANIFEST {"run_id": "manual", "time": 1796905357.4915683, "pid": 1301, "guest": {"system": "Linux", "release": "7.3.8-300.fc45.x86_64", "version": "#1 SMP PREEMPT_DYNAMIC Sun Dec  6 18:01:07 UTC 2026", "python": "3.15.2", "openssl": true}, "params": {"aes128": 0, "aes256": 0, "chacha": 1, "luks_xts": 1, "luks_cbc": 0, "impl": "mixed", "free_frac": 0.0, "noise_mb": 0, "cpu": 0, "warmup": 2.0, "run_id": "manual", "ready_timeout": 150, "max_life": 1800, "wait_go": false, "burn": false}, "keys": [{"id": "manual-k0", "algo": "chacha20", "impl": "openssl", "key": "9ffbb57af7bdd7ce1e5a50ea935084fe6f3Traceback (most recent call last):
  File "/home/csc/guest_agent.py", line 397, in <module>
    sys.exit(main())
             ~~~~^^
  File "/home/csc/guest_agent.py", line 372, in main
    print("READY", flush=True)
    ~~~~~^^^^^^^^^^^^^^^^^^^^^
BrokenPipeError: [Errno 32] Broken pipe
Exception ignored while flushing sys.stdout:
BrokenPipeError: [Errno 32] Broken pipe
PS E:\cryptostack> ssh -p 2224 csc@127.0.0.1 "sudo -n poweroff"

Connection to 127.0.0.1 closed by remote host.
PS E:\cryptostack> do { Start-Sleep 5 } until ((VBoxManage showvminfo cs-fedora --machinereadable | Select-String '^VMState=') -match 'poweroff')
PS E:\cryptostack> VBoxManage storageattach cs-fedora --storagectl SATA --port 1 --type dvddrive --medium emptydrive
PS E:\cryptostack> VBoxManage snapshot cs-fedora take temiz-kurulum
0%...10%...20%...30%...40%...50%...60%...70%...80%...90%...100%
Snapshot taken. UUID: 3aa34967-e716-4b54-96e6-65922a69a8cc
PS E:\cryptostack> Gömülü sistem yazılımıPython, YOLO11nRaspberry Pi 4
Gömülü : The term 'Gömülü' is not recognized as the name of a cmdlet, function, script file, or operable program. Check
 the spelling of the name, or if a path was included, verify that the path is correct and try again.
At line:1 char:1
+ Gömülü sistem yazılımıPython, YOLO11nRaspberry Pi 4
+ ~~~~~~
    + CategoryInfo          : ObjectNotFound: (Gömülü:String) [], CommandNotFoundException
    + FullyQualifiedErrorId : CommandNotFoundException

PS E:\cryptostack> cd E:\cryptostack
PS E:\cryptostack> powercfg /change standby-timeout-ac 0
PS E:\cryptostack> powercfg /change hibernate-timeout-ac 0
PS E:\cryptostack> powercfg /change monitor-timeout-ac 0
PS E:\cryptostack> powershell -ExecutionPolicy Bypass -File vm\gece_test.ps1
E: bos alan 73 GB (yeni test dokumu basina ~0.5 GB)
===== 00:02 cs-debian test dokumu: 20 / 35 =====
Waiting for VM "cs-debian" to power on...
VM "cs-debian" has been successfully started.
00:03:02 virtualbox 7.2.20r175154, VM=cs-debian, seed=1796936582, 1x10 döküm
00:03:02 misafirin açılması bekleniyor (SSH, deneme 1/3, en çok 200 sn)
00:03:07   SSH bekleniyor (5 sn): Connection to 127.0.0.1 port 2223 timed out
00:03:17   SSH bekleniyor (15 sn): Connection to 127.0.0.1 port 2223 timed out
00:03:27   SSH bekleniyor (25 sn): Connection to 127.0.0.1 port 2223 timed out
00:03:38   SSH bekleniyor (36 sn): Connection to 127.0.0.1 port 2223 timed out
00:03:48   SSH bekleniyor (46 sn): Connection to 127.0.0.1 port 2223 timed out
00:03:54 SSH hazır (52 sn)
00:03:54 [cs-debian_20261211-000302_s00_r00] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0.5, 'noise_mb': 64, 'cpu': 0, 'warmup': 60, 'wait': 120, 'exit_before': False}
00:05:00 [cs-debian_20261211-000302_s00_r00] 120 sn bekleniyor
00:07:06 [cs-debian_20261211-000302_s00_r00] döküm alındı: 2062 MiB, 6 sn
00:08:16 [cs-debian_20261211-000302_s00_r00] saklandı (zst): 2062 -> 203 MiB, 14 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r00.elf: 2062 MiB RAM, 18 artık, 51.7 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  freed   bulunan=1   raw
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       freed   bulunan=3   enc,raw
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  live    bulunan=3   raw
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:08:16 [cs-debian_20261211-000302_s00_r01] ajan: {'aes128': 1, 'aes256': 0, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 256, 'cpu': 2, 'warmup': 1, 'wait': 120, 'exit_before': False}
00:08:24 [cs-debian_20261211-000302_s00_r01] 120 sn bekleniyor
00:10:29 [cs-debian_20261211-000302_s00_r01] döküm alındı: 2062 MiB, 5 sn
00:12:14 [cs-debian_20261211-000302_s00_r01] saklandı (zst): 2062 -> 407 MiB, 21 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r01.elf: 2062 MiB RAM, 21 artık, 80.0 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r01-k1           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-000302_s00_r01-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r01-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r01-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r01-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r01-luks2-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r01-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:12:14 [cs-debian_20261211-000302_s00_r02] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 2, 'warmup': 60, 'wait': 5, 'exit_before': False}
00:13:22 [cs-debian_20261211-000302_s00_r02] 5 sn bekleniyor
00:13:33 [cs-debian_20261211-000302_s00_r02] döküm alındı: 2062 MiB, 6 sn
00:14:35 [cs-debian_20261211-000302_s00_r02] saklandı (zst): 2062 -> 423 MiB, 11 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r02.elf: 2062 MiB RAM, 18 artık, 47.9 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r02-k1           aes256    py       freed   bulunan=1   raw
  cs-debian_20261211-000302_s00_r02-k2           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-000302_s00_r02-k3           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-000302_s00_r02-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r02-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r02-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r02-luks1-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:14:35 [cs-debian_20261211-000302_s00_r03] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 1, 'warmup': 1, 'wait': 0, 'exit_before': False}
00:16:41 [cs-debian_20261211-000302_s00_r03] HATA: ajan 120 sn içinde READY demedi.
    misafir durumu:
      00:13:35 [1389] çıktı
      00:14:36 [1554] başladı: --aes128=0 --aes256=0 --chacha=3 --free-frac=0.25 --noise-mb=0 --cpu=1 --warmup=0 --wait-go --run-id=cs-debian_20261211-000302_s00_r03 --ready-timeout=401 --max-life=901 --luks-xts=2 --luks-cbc=1
      00:14:36 [1554] 3 işçi başladı
      00:14:40 [1554] 3 LUKS birimi açıldı
      00:14:40 [1554] gürültü belleği 0 MB
      00:14:40 [1554] 1 CPU yük süreci
      00:14:40 [1554] UP, GO bekleniyor
      00:14:40 [1554] ısınma bitti
      ---
       00:16:42 up 13 min,  1 user,  load average: 3.69, 2.93, 1.82
                     total        used        free      shared  buff/cache   available
      Mem:            1973         268        1690           0         151        1705
      clocksource=tsc
00:16:42 [cs-debian_20261211-000302_s00_r04] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 128, 'cpu': 1, 'warmup': 60, 'wait': 120, 'exit_before': False}
00:18:23 [cs-debian_20261211-000302_s00_r04] 120 sn bekleniyor
00:20:29 [cs-debian_20261211-000302_s00_r04] döküm alındı: 2062 MiB, 5 sn
00:22:17 [cs-debian_20261211-000302_s00_r04] saklandı (zst): 2062 -> 429 MiB, 25 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r04.elf: 2062 MiB RAM, 10 artık, 61.7 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r04-k1           aes256    py       freed   bulunan=1   raw
  cs-debian_20261211-000302_s00_r04-k2           chacha20  openssl  freed   bulunan=1   raw
  cs-debian_20261211-000302_s00_r04-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r04-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
00:22:17 [cs-debian_20261211-000302_s00_r05] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 1, 'warmup': 10, 'wait': 5, 'exit_before': False}
00:22:34 [cs-debian_20261211-000302_s00_r05] 5 sn bekleniyor
00:22:44 [cs-debian_20261211-000302_s00_r05] döküm alındı: 2062 MiB, 6 sn
00:24:16 [cs-debian_20261211-000302_s00_r05] saklandı (zst): 2062 -> 411 MiB, 18 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r05.elf: 2062 MiB RAM, 11 artık, 70.4 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r05-k1           aes256    py       live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r05-k2           chacha20  openssl  freed   bulunan=1   raw
  cs-debian_20261211-000302_s00_r05-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r05-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
00:24:16 [cs-debian_20261211-000302_s00_r06] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 64, 'cpu': 0, 'warmup': 60, 'wait': 120, 'exit_before': False}
00:25:20 [cs-debian_20261211-000302_s00_r06] 120 sn bekleniyor
00:27:26 [cs-debian_20261211-000302_s00_r06] döküm alındı: 2062 MiB, 7 sn
00:28:35 [cs-debian_20261211-000302_s00_r06] saklandı (zst): 2062 -> 424 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-000302_s00_r06.elf: 2062 MiB RAM, 15 artık, 56.3 sn
  cs-debian_20261211-000302_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-000302_s00_r06-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-000302_s00_r06-k1           aes256    py       live    bulunan=3   enc,raw
  cs-debian_20261211-000302_s00_r06-k2           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-000302_s00_r06-k3           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-000302_s00_r06-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-000302_s00_r06-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
00:28:35 [cs-debian_20261211-000302_s00_r07] ajan: {'aes128': 0, 'aes256': 1, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 2, 'warmup': 60, 'wait': 5, 'exit_before': False}
00:31:38 [cs-debian_20261211-000302_s00_r07] HATA: ajan 120 sn içinde READY demedi.
00:31:48 [cs-debian_20261211-000302_s00_r08] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 1, 'warmup': 10, 'wait': 30, 'exit_before': True}
00:31:59 [cs-debian_20261211-000302_s00_r08] HATA: ajan 5 sn içinde kapandı (çıkış kodu 255). Connection timed out during banner exchange
Connection to 127.0.0.1 port 2223 timed out
00:32:09 [cs-debian_20261211-000302_s00_r09] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 256, 'cpu': 0, 'warmup': 1, 'wait': 120, 'exit_before': False}
00:32:19 [cs-debian_20261211-000302_s00_r09] HATA: ajan 180 sn içinde UP demedi. Connection timed out during banner exchange
Connection to 127.0.0.1 port 2223 timed out
00:32:29 3 hata üst üste: bu oturum bırakılıyor, VM temiz snapshot'tan yeniden açılacak
00:32:29 bitti
cs-debian 3 dakikada kapanmadi, zorla kapatiliyor
===== 00:36 cs-debian test dokumu: 26 / 35 =====
Waiting for VM "cs-debian" to power on...
VM "cs-debian" has been successfully started.
00:36:34 virtualbox 7.2.20r175154, VM=cs-debian, seed=1796938594, 1x9 döküm
00:36:34 misafirin açılması bekleniyor (SSH, deneme 1/3, en çok 200 sn)
00:36:39   SSH bekleniyor (5 sn): Connection to 127.0.0.1 port 2223 timed out
00:36:49   SSH bekleniyor (15 sn): Connection to 127.0.0.1 port 2223 timed out
00:37:00   SSH bekleniyor (25 sn): Connection to 127.0.0.1 port 2223 timed out
00:37:10   SSH bekleniyor (35 sn): Connection to 127.0.0.1 port 2223 timed out
00:37:20   SSH bekleniyor (45 sn): Connection to 127.0.0.1 port 2223 timed out
00:37:26 SSH hazır (52 sn)
00:37:27 [cs-debian_20261211-003634_s00_r00] ajan: {'aes128': 1, 'aes256': 0, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 2, 'warmup': 60, 'wait': 120, 'exit_before': False}
00:38:32 [cs-debian_20261211-003634_s00_r00] 120 sn bekleniyor
00:40:38 [cs-debian_20261211-003634_s00_r00] döküm alındı: 2062 MiB, 6 sn
00:41:29 [cs-debian_20261211-003634_s00_r00] saklandı (zst): 2062 -> 132 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r00.elf: 2062 MiB RAM, 24 artık, 38.7 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  live    bulunan=3   enc,raw
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       live    bulunan=4   raw,state
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:41:29 [cs-debian_20261211-003634_s00_r01] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 1, 'warmup': 1, 'wait': 5, 'exit_before': False}
00:41:37 [cs-debian_20261211-003634_s00_r01] 5 sn bekleniyor
00:41:47 [cs-debian_20261211-003634_s00_r01] döküm alındı: 2062 MiB, 5 sn
00:42:23 [cs-debian_20261211-003634_s00_r01] saklandı (zst): 2062 -> 135 MiB, 8 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r01.elf: 2062 MiB RAM, 21 artık, 25.2 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:42:23 [cs-debian_20261211-003634_s00_r02] ajan: {'aes128': 1, 'aes256': 0, 'chacha': 3, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 256, 'cpu': 1, 'warmup': 10, 'wait': 0, 'exit_before': False}
00:42:46 [cs-debian_20261211-003634_s00_r02] döküm alındı: 2062 MiB, 6 sn
00:43:21 [cs-debian_20261211-003634_s00_r02] saklandı (zst): 2062 -> 391 MiB, 9 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r02.elf: 2062 MiB RAM, 17 artık, 23.4 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  freed   bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:43:21 [cs-debian_20261211-003634_s00_r03] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 1, 'warmup': 60, 'wait': 30, 'exit_before': False}
00:44:24 [cs-debian_20261211-003634_s00_r03] 30 sn bekleniyor
00:45:00 [cs-debian_20261211-003634_s00_r03] döküm alındı: 2062 MiB, 6 sn
00:45:37 [cs-debian_20261211-003634_s00_r03] saklandı (zst): 2062 -> 402 MiB, 11 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r03.elf: 2062 MiB RAM, 12 artık, 24.0 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       live    bulunan=3   enc,raw
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  freed   bulunan=1   raw
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
00:45:37 [cs-debian_20261211-003634_s00_r04] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 2, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 0, 'cpu': 2, 'warmup': 1, 'wait': 0, 'exit_before': False}
00:45:46 [cs-debian_20261211-003634_s00_r04] döküm alındı: 2062 MiB, 6 sn
00:46:28 [cs-debian_20261211-003634_s00_r04] saklandı (zst): 2062 -> 389 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r04.elf: 2062 MiB RAM, 14 artık, 29.3 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k0           chacha20  openssl  freed   bulunan=0
  cs-debian_20261211-003634_s00_r04-k1           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-003634_s00_r04-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r04-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r04-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r04-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
00:46:28 [cs-debian_20261211-003634_s00_r05] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 0, 'cpu': 1, 'warmup': 10, 'wait': 30, 'exit_before': True}
00:46:43 [cs-debian_20261211-003634_s00_r05] 30 sn bekleniyor
00:47:19 [cs-debian_20261211-003634_s00_r05] döküm alındı: 2062 MiB, 6 sn
00:47:56 [cs-debian_20261211-003634_s00_r05] saklandı (zst): 2062 -> 379 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r05.elf: 2062 MiB RAM, 2 artık, 27.0 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k1           aes256    py       exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r05-k2           chacha20  openssl  exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
00:47:56 [cs-debian_20261211-003634_s00_r06] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 64, 'cpu': 2, 'warmup': 10, 'wait': 30, 'exit_before': False}
00:48:12 [cs-debian_20261211-003634_s00_r06] 30 sn bekleniyor
00:48:48 [cs-debian_20261211-003634_s00_r06] döküm alındı: 2062 MiB, 5 sn
00:49:27 [cs-debian_20261211-003634_s00_r06] saklandı (zst): 2062 -> 393 MiB, 9 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r06.elf: 2062 MiB RAM, 28 artık, 26.7 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-debian_20261211-003634_s00_r06-k1           aes256    py       live    bulunan=3   enc,raw
  cs-debian_20261211-003634_s00_r06-k2           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-003634_s00_r06-k3           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-003634_s00_r06-k4           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-003634_s00_r06-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r06-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r06-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r06-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r06-luks2-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r06-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:49:27 [cs-debian_20261211-003634_s00_r07] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 128, 'cpu': 2, 'warmup': 1, 'wait': 120, 'exit_before': False}
00:49:33 [cs-debian_20261211-003634_s00_r07] 120 sn bekleniyor
00:51:39 [cs-debian_20261211-003634_s00_r07] döküm alındı: 2062 MiB, 6 sn
00:52:17 [cs-debian_20261211-003634_s00_r07] saklandı (zst): 2062 -> 396 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r07.elf: 2062 MiB RAM, 15 artık, 26.4 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k4           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-k0           chacha20  openssl  live    bulunan=2   raw
  cs-debian_20261211-003634_s00_r07-k1           chacha20  py       live    bulunan=2   raw,state
  cs-debian_20261211-003634_s00_r07-luks0-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r07-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r07-luks1-data   aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-debian_20261211-003634_s00_r07-luks1-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:52:17 [cs-debian_20261211-003634_s00_r08] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 3, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 0, 'cpu': 0, 'warmup': 60, 'wait': 120, 'exit_before': True}
00:53:20 [cs-debian_20261211-003634_s00_r08] 120 sn bekleniyor
00:55:26 [cs-debian_20261211-003634_s00_r08] döküm alındı: 2062 MiB, 6 sn
00:56:06 [cs-debian_20261211-003634_s00_r08] saklandı (zst): 2062 -> 391 MiB, 10 sn
E:\cs-data\dumps\cs-debian_20261211-003634_s00_r08.elf: 2062 MiB RAM, 2 artık, 30.0 sn
  cs-debian_20261211-003634_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r01-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k0           aes128    openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k1           aes256    py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k3           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-k4           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r06-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-k0           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-k1           chacha20  py       exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r07-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r08-k0           chacha20  openssl  exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r08-k1           chacha20  py       exited  bulunan=1   raw
  cs-debian_20261211-003634_s00_r08-k2           chacha20  openssl  exited  bulunan=0
  cs-debian_20261211-003634_s00_r08-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-debian_20261211-003634_s00_r08-luks0-tweak  aes256    dm-crypt exited  bulunan=0
00:56:06 bitti
===== 00:56 cs-debian test dokumu: 35 / 35 =====
===== 00:56 cs-fedora test dokumu: 0 / 15 =====
Waiting for VM "cs-fedora" to power on...
VM "cs-fedora" has been successfully started.
00:56:56 virtualbox 7.2.20r175154, VM=cs-fedora, seed=1796939816, 1x10 döküm
00:56:56 misafirin açılması bekleniyor (SSH, deneme 1/3, en çok 200 sn)
00:57:01   SSH bekleniyor (5 sn): Connection to 127.0.0.1 port 2224 timed out
00:57:11   SSH bekleniyor (15 sn): Connection to 127.0.0.1 port 2224 timed out
00:57:21   SSH bekleniyor (25 sn): Connection to 127.0.0.1 port 2224 timed out
00:57:32   SSH bekleniyor (35 sn): Connection to 127.0.0.1 port 2224 timed out
00:57:42   SSH bekleniyor (46 sn): Connection to 127.0.0.1 port 2224 timed out
00:57:52   SSH bekleniyor (56 sn): Connection to 127.0.0.1 port 2224 timed out
00:58:02   SSH bekleniyor (66 sn): Connection to 127.0.0.1 port 2224 timed out
00:58:12   SSH bekleniyor (76 sn): Connection to 127.0.0.1 port 2224 timed out
00:58:22 SSH hazır (86 sn)
00:58:24 [cs-fedora_20261211-005656_s00_r00] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 256, 'cpu': 1, 'warmup': 1, 'wait': 0, 'exit_before': False}
00:59:02 [cs-fedora_20261211-005656_s00_r00] döküm alındı: 2062 MiB, 6 sn
00:59:54 [cs-fedora_20261211-005656_s00_r00] saklandı (zst): 2062 -> 472 MiB, 15 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r00.elf: 2062 MiB RAM, 17 artık, 31.8 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  freed   bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
00:59:54 [cs-fedora_20261211-005656_s00_r01] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 2, 'warmup': 1, 'wait': 120, 'exit_before': False}
01:01:59 [cs-fedora_20261211-005656_s00_r01] HATA: ajan 120 sn içinde READY demedi.
    misafir durumu:
      00:59:07 [1105] çıktı
      00:59:56 [1410] başladı: --aes128=1 --aes256=1 --chacha=1 --free-frac=0.25 --noise-mb=0 --cpu=2 --warmup=0 --wait-go --run-id=cs-fedora_20261211-005656_s00_r01 --ready-timeout=401 --max-life=1021 --luks-xts=1 --luks-cbc=0
      00:59:56 [1410] 3 işçi başladı
      00:59:58 [1410] 1 LUKS birimi açıldı
      00:59:58 [1410] gürültü belleği 0 MB
      00:59:58 [1410] 2 CPU yük süreci
      00:59:58 [1410] UP, GO bekleniyor
      00:59:58 [1410] ısınma bitti
      ---
       01:02:19 up 5 min,  1 user,  load average: 7.12, 3.31, 1.43
                     total        used        free      shared  buff/cache   available
      Mem:            1951         408        1453           0         228        1542
      clocksource=tsc
01:02:20 [cs-fedora_20261211-005656_s00_r02] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 0, 'cpu': 1, 'warmup': 60, 'wait': 5, 'exit_before': True}
01:03:26 [cs-fedora_20261211-005656_s00_r02] 5 sn bekleniyor
01:03:37 [cs-fedora_20261211-005656_s00_r02] döküm alındı: 2062 MiB, 6 sn
01:04:03 [cs-fedora_20261211-005656_s00_r02] saklandı (zst): 2062 -> 466 MiB, 7 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r02.elf: 2062 MiB RAM, 4 artık, 19.7 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=1   raw
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=1   raw
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
01:04:03 [cs-fedora_20261211-005656_s00_r03] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 128, 'cpu': 1, 'warmup': 1, 'wait': 120, 'exit_before': False}
01:04:10 [cs-fedora_20261211-005656_s00_r03] 120 sn bekleniyor
01:06:15 [cs-fedora_20261211-005656_s00_r03] döküm alındı: 2062 MiB, 5 sn
01:06:44 [cs-fedora_20261211-005656_s00_r03] saklandı (zst): 2062 -> 479 MiB, 9 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r03.elf: 2062 MiB RAM, 19 artık, 15.6 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
01:06:44 [cs-fedora_20261211-005656_s00_r04] ajan: {'aes128': 1, 'aes256': 0, 'chacha': 2, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 128, 'cpu': 1, 'warmup': 1, 'wait': 30, 'exit_before': False}
01:06:58 [cs-fedora_20261211-005656_s00_r04] 30 sn bekleniyor
01:07:33 [cs-fedora_20261211-005656_s00_r04] döküm alındı: 2062 MiB, 5 sn
01:08:05 [cs-fedora_20261211-005656_s00_r04] saklandı (zst): 2062 -> 479 MiB, 11 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r04.elf: 2062 MiB RAM, 18 artık, 16.6 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r04-k1           chacha20  py       live    bulunan=1   state
  cs-fedora_20261211-005656_s00_r04-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r04-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r04-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r04-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r04-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-005656_s00_r04-luks2-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r04-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
01:08:05 [cs-fedora_20261211-005656_s00_r05] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 128, 'cpu': 0, 'warmup': 60, 'wait': 5, 'exit_before': False}
01:09:16 [cs-fedora_20261211-005656_s00_r05] 5 sn bekleniyor
01:09:29 [cs-fedora_20261211-005656_s00_r05] döküm alındı: 2062 MiB, 8 sn
01:10:05 [cs-fedora_20261211-005656_s00_r05] saklandı (zst): 2062 -> 488 MiB, 12 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r05.elf: 2062 MiB RAM, 21 artık, 20.3 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r05-k1           aes256    py       freed   bulunan=0
  cs-fedora_20261211-005656_s00_r05-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r05-k3           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-005656_s00_r05-k4           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r05-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r05-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r05-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r05-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-005656_s00_r05-luks2-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r05-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
01:10:05 [cs-fedora_20261211-005656_s00_r06] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 3, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 128, 'cpu': 1, 'warmup': 60, 'wait': 120, 'exit_before': False}
01:11:11 [cs-fedora_20261211-005656_s00_r06] 120 sn bekleniyor
01:13:20 [cs-fedora_20261211-005656_s00_r06] döküm alındı: 2062 MiB, 9 sn
01:13:56 [cs-fedora_20261211-005656_s00_r06] saklandı (zst): 2062 -> 480 MiB, 12 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r06.elf: 2062 MiB RAM, 15 artık, 22.5 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k4           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k0           aes128    openssl  live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r06-k1           aes256    py       live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r06-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r06-k3           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-005656_s00_r06-k4           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r06-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r06-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
01:13:56 [cs-fedora_20261211-005656_s00_r07] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.5, 'noise_mb': 256, 'cpu': 2, 'warmup': 1, 'wait': 0, 'exit_before': False}
01:16:10 [cs-fedora_20261211-005656_s00_r07] HATA: ajan 120 sn içinde READY demedi. Timeout, server 127.0.0.1 not responding.
    misafir durumu:
      01:13:21 [2648] çıktı
      01:13:59 [2831] başladı: --aes128=1 --aes256=1 --chacha=1 --free-frac=0.5 --noise-mb=256 --cpu=2 --warmup=0 --wait-go --run-id=cs-fedora_20261211-005656_s00_r07 --ready-timeout=401 --max-life=901 --luks-xts=2 --luks-cbc=1
      01:13:59 [2831] 3 işçi başladı
      01:14:06 [2831] 3 LUKS birimi açıldı
      01:14:10 [2831] gürültü belleği 256 MB
      01:14:10 [2831] 2 CPU yük süreci
      01:14:10 [2831] UP, GO bekleniyor
      01:14:10 [2831] ısınma bitti
      ---
       01:16:13 up 18 min,  1 user,  load average: 0.14, 1.11, 1.66
                     total        used        free      shared  buff/cache   available
      Mem:            1951         518        1311           0         266        1433
      clocksource=tsc
01:16:13 [cs-fedora_20261211-005656_s00_r08] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 64, 'cpu': 2, 'warmup': 60, 'wait': 120, 'exit_before': False}
01:17:16 [cs-fedora_20261211-005656_s00_r08] 120 sn bekleniyor
01:19:23 [cs-fedora_20261211-005656_s00_r08] döküm alındı: 2062 MiB, 7 sn
01:19:59 [cs-fedora_20261211-005656_s00_r08] saklandı (zst): 2062 -> 474 MiB, 12 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r08.elf: 2062 MiB RAM, 7 artık, 22.5 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k4           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k4           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r08-k0           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-005656_s00_r08-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r08-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
01:19:59 [cs-fedora_20261211-005656_s00_r09] ajan: {'aes128': 0, 'aes256': 1, 'chacha': 1, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0, 'noise_mb': 256, 'cpu': 2, 'warmup': 60, 'wait': 30, 'exit_before': False}
01:21:09 [cs-fedora_20261211-005656_s00_r09] 30 sn bekleniyor
01:21:45 [cs-fedora_20261211-005656_s00_r09] döküm alındı: 2062 MiB, 6 sn
01:22:23 [cs-fedora_20261211-005656_s00_r09] saklandı (zst): 2062 -> 501 MiB, 12 sn
E:\cs-data\dumps\cs-fedora_20261211-005656_s00_r09.elf: 2062 MiB RAM, 17 artık, 23.0 sn
  cs-fedora_20261211-005656_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r00-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r02-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r03-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r04-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-k4           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r05-luks2-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-k4           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r06-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r08-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-005656_s00_r08-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r08-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-005656_s00_r09-k0           aes256    openssl  live    bulunan=2   enc,raw
  cs-fedora_20261211-005656_s00_r09-k1           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-005656_s00_r09-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r09-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r09-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r09-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-005656_s00_r09-luks2-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-005656_s00_r09-luks2-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
01:22:23 bitti
===== 01:22 cs-fedora test dokumu: 8 / 15 =====
Waiting for VM "cs-fedora" to power on...
VM "cs-fedora" has been successfully started.
01:23:16 virtualbox 7.2.20r175154, VM=cs-fedora, seed=1796941396, 1x7 döküm
01:23:16 misafirin açılması bekleniyor (SSH, deneme 1/3, en çok 200 sn)
01:23:22   SSH bekleniyor (5 sn): Connection to 127.0.0.1 port 2224 timed out
01:23:32   SSH bekleniyor (15 sn): Connection to 127.0.0.1 port 2224 timed out
01:23:42   SSH bekleniyor (25 sn): Connection to 127.0.0.1 port 2224 timed out
01:23:52   SSH bekleniyor (35 sn): Connection to 127.0.0.1 port 2224 timed out
01:24:02   SSH bekleniyor (45 sn): Connection to 127.0.0.1 port 2224 timed out
01:24:12   SSH bekleniyor (55 sn): Connection to 127.0.0.1 port 2224 timed out
01:24:22   SSH bekleniyor (66 sn): Connection to 127.0.0.1 port 2224 timed out
01:24:28 SSH hazır (72 sn)
01:24:29 [cs-fedora_20261211-012316_s00_r00] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 0, 'warmup': 10, 'wait': 30, 'exit_before': False}
01:24:43 [cs-fedora_20261211-012316_s00_r00] 30 sn bekleniyor
01:25:20 [cs-fedora_20261211-012316_s00_r00] döküm alındı: 2062 MiB, 7 sn
01:25:51 [cs-fedora_20261211-012316_s00_r00] saklandı (zst): 2062 -> 270 MiB, 11 sn
E:\cs-data\dumps\cs-fedora_20261211-012316_s00_r00.elf: 2062 MiB RAM, 13 artık, 17.5 sn
  cs-fedora_20261211-012316_s00_r00-k0           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-012316_s00_r00-k1           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-012316_s00_r00-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r00-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
  cs-fedora_20261211-012316_s00_r00-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r00-luks1-essiv  aes256    dm-crypt live    bulunan=2   dec,enc
01:25:51 [cs-fedora_20261211-012316_s00_r01] ajan: {'aes128': 0, 'aes256': 1, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 1, 'free_frac': 0.25, 'noise_mb': 64, 'cpu': 2, 'warmup': 10, 'wait': 30, 'exit_before': False}
01:28:06 [cs-fedora_20261211-012316_s00_r01] HATA: ajan 120 sn içinde READY demedi.
    misafir durumu:
      01:25:22 [1106] çıktı
      01:25:52 [1348] başladı: --aes128=0 --aes256=1 --chacha=3 --free-frac=0.25 --noise-mb=64 --cpu=2 --warmup=0 --wait-go --run-id=cs-fedora_20261211-012316_s00_r01 --ready-timeout=410 --max-life=940 --luks-xts=2 --luks-cbc=1
      01:25:52 [1348] 4 işçi başladı
      01:25:56 [1348] 3 LUKS birimi açıldı
      01:25:56 [1348] gürültü belleği 64 MB
      01:25:56 [1348] 2 CPU yük süreci
      01:25:56 [1348] UP, GO bekleniyor
      01:25:56 [1348] ısınma bitti
      ---
       01:28:07 up 4 min,  2 users,  load average: 4.14, 2.07, 0.92
                     total        used        free      shared  buff/cache   available
      Mem:            1951         456        1382           0         252        1494
      1515 /usr/bin/python3 /home/csc/guest_agent.py --burn
      clocksource=tsc
01:28:08 [cs-fedora_20261211-012316_s00_r02] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 2, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 64, 'cpu': 2, 'warmup': 1, 'wait': 120, 'exit_before': False}
01:28:12 [cs-fedora_20261211-012316_s00_r02] 120 sn bekleniyor
01:30:19 [cs-fedora_20261211-012316_s00_r02] döküm alındı: 2062 MiB, 6 sn
01:30:51 [cs-fedora_20261211-012316_s00_r02] saklandı (zst): 2062 -> 296 MiB, 11 sn
E:\cs-data\dumps\cs-fedora_20261211-012316_s00_r02.elf: 2062 MiB RAM, 13 artık, 19.5 sn
  cs-fedora_20261211-012316_s00_r00-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k0           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-012316_s00_r02-k1           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-012316_s00_r02-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r02-luks0-tweak  aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r02-luks1-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r02-luks1-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
01:30:51 [cs-fedora_20261211-012316_s00_r03] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 3, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 0, 'warmup': 60, 'wait': 120, 'exit_before': False}
01:31:55 [cs-fedora_20261211-012316_s00_r03] 120 sn bekleniyor
01:33:58 [cs-fedora_20261211-012316_s00_r03] döküm alındı: 2062 MiB, 3 sn
01:34:17 [cs-fedora_20261211-012316_s00_r03] saklandı (zst): 2062 -> 287 MiB, 6 sn
E:\cs-data\dumps\cs-fedora_20261211-012316_s00_r03.elf: 2062 MiB RAM, 12 artık, 11.5 sn
  cs-fedora_20261211-012316_s00_r00-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k0           chacha20  openssl  exited  bulunan=1   raw
  cs-fedora_20261211-012316_s00_r02-k1           chacha20  py       exited  bulunan=1   raw
  cs-fedora_20261211-012316_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k0           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-012316_s00_r03-k1           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-012316_s00_r03-k2           chacha20  openssl  freed   bulunan=1   raw
  cs-fedora_20261211-012316_s00_r03-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r03-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
01:34:17 [cs-fedora_20261211-012316_s00_r04] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 0, 'cpu': 0, 'warmup': 10, 'wait': 120, 'exit_before': False}
01:34:28 [cs-fedora_20261211-012316_s00_r04] 120 sn bekleniyor
01:36:31 [cs-fedora_20261211-012316_s00_r04] döküm alındı: 2062 MiB, 2 sn
01:36:51 [cs-fedora_20261211-012316_s00_r04] saklandı (zst): 2062 -> 278 MiB, 7 sn
E:\cs-data\dumps\cs-fedora_20261211-012316_s00_r04.elf: 2062 MiB RAM, 10 artık, 12.0 sn
  cs-fedora_20261211-012316_s00_r00-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-k0           aes128    openssl  freed   bulunan=0
  cs-fedora_20261211-012316_s00_r04-k1           aes256    py       freed   bulunan=1   enc
  cs-fedora_20261211-012316_s00_r04-k2           chacha20  openssl  live    bulunan=2   raw
  cs-fedora_20261211-012316_s00_r04-k3           chacha20  py       live    bulunan=2   raw,state
  cs-fedora_20261211-012316_s00_r04-luks0-data   aes256    dm-crypt live    bulunan=2   dec,enc
  cs-fedora_20261211-012316_s00_r04-luks0-tweak  aes256    dm-crypt live    bulunan=3   dec,enc,raw
01:36:51 [cs-fedora_20261211-012316_s00_r05] ajan: {'aes128': 0, 'aes256': 1, 'chacha': 3, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.25, 'noise_mb': 0, 'cpu': 1, 'warmup': 60, 'wait': 0, 'exit_before': False}
01:39:52 [cs-fedora_20261211-012316_s00_r05] HATA: ajan 120 sn içinde READY demedi.
    misafir durumu:
      01:36:32 [2033] çıktı
      01:36:52 [2262] başladı: --aes128=0 --aes256=1 --chacha=3 --free-frac=0.25 --noise-mb=0 --cpu=1 --warmup=0 --wait-go --run-id=cs-fedora_20261211-012316_s00_r05 --ready-timeout=460 --max-life=960 --luks-xts=1 --luks-cbc=0
      01:36:52 [2262] 4 işçi başladı
      01:36:52 [2262] 1 LUKS birimi açıldı
      01:36:52 [2262] gürültü belleği 0 MB
      01:36:52 [2262] 1 CPU yük süreci
      01:36:52 [2262] UP, GO bekleniyor
      01:36:53 [2262] ısınma bitti
      ---
       01:39:53 up 16 min,  1 user,  load average: 0.02, 0.42, 0.65
                     total        used        free      shared  buff/cache   available
      Mem:            1951         436        1329           1         324        1514
      clocksource=tsc
01:39:53 [cs-fedora_20261211-012316_s00_r06] ajan: {'aes128': 0, 'aes256': 0, 'chacha': 1, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 256, 'cpu': 0, 'warmup': 1, 'wait': 30, 'exit_before': True}
01:39:56 [cs-fedora_20261211-012316_s00_r06] 30 sn bekleniyor
01:40:29 [cs-fedora_20261211-012316_s00_r06] döküm alındı: 2062 MiB, 3 sn
01:40:49 [cs-fedora_20261211-012316_s00_r06] saklandı (zst): 2062 -> 518 MiB, 7 sn
E:\cs-data\dumps\cs-fedora_20261211-012316_s00_r06.elf: 2062 MiB RAM, 2 artık, 11.9 sn
  cs-fedora_20261211-012316_s00_r00-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r00-luks1-essiv  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r02-luks1-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k0           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k1           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r03-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r04-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r06-k0           chacha20  openssl  exited  bulunan=1   raw
  cs-fedora_20261211-012316_s00_r06-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-012316_s00_r06-luks0-tweak  aes256    dm-crypt exited  bulunan=1   raw
01:40:49 bitti
===== 01:41 cs-fedora test dokumu: 13 / 15 =====
Waiting for VM "cs-fedora" to power on...
VM "cs-fedora" has been successfully started.
01:41:32 virtualbox 7.2.20r175154, VM=cs-fedora, seed=1796942492, 1x2 döküm
01:41:32 misafirin açılması bekleniyor (SSH, deneme 1/3, en çok 200 sn)
01:41:37   SSH bekleniyor (5 sn): Connection to 127.0.0.1 port 2224 timed out
01:41:47   SSH bekleniyor (15 sn): Connection to 127.0.0.1 port 2224 timed out
01:41:57   SSH bekleniyor (25 sn): Connection to 127.0.0.1 port 2224 timed out
01:42:07   SSH bekleniyor (35 sn): Connection to 127.0.0.1 port 2224 timed out
01:42:17   SSH bekleniyor (45 sn): Connection to 127.0.0.1 port 2224 timed out
01:42:22 SSH hazır (51 sn)
01:42:23 [cs-fedora_20261211-014132_s00_r00] ajan: {'aes128': 1, 'aes256': 1, 'chacha': 2, 'luks_xts': 1, 'luks_cbc': 0, 'free_frac': 0, 'noise_mb': 0, 'cpu': 2, 'warmup': 60, 'wait': 5, 'exit_before': True}
01:43:24 [cs-fedora_20261211-014132_s00_r00] 5 sn bekleniyor
01:43:32 [cs-fedora_20261211-014132_s00_r00] döküm alındı: 2062 MiB, 3 sn
01:43:48 [cs-fedora_20261211-014132_s00_r00] saklandı (zst): 2062 -> 223 MiB, 6 sn
E:\cs-data\dumps\cs-fedora_20261211-014132_s00_r00.elf: 2062 MiB RAM, 5 artık, 9.9 sn
  cs-fedora_20261211-014132_s00_r00-k0           aes128    openssl  exited  bulunan=1   raw
  cs-fedora_20261211-014132_s00_r00-k1           aes256    py       exited  bulunan=1   enc
  cs-fedora_20261211-014132_s00_r00-k2           chacha20  openssl  exited  bulunan=1   raw
  cs-fedora_20261211-014132_s00_r00-k3           chacha20  py       exited  bulunan=1   raw
  cs-fedora_20261211-014132_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=1   raw
01:43:48 [cs-fedora_20261211-014132_s00_r01] ajan: {'aes128': 0, 'aes256': 1, 'chacha': 3, 'luks_xts': 2, 'luks_cbc': 0, 'free_frac': 0.5, 'noise_mb': 256, 'cpu': 1, 'warmup': 1, 'wait': 120, 'exit_before': True}
01:43:53 [cs-fedora_20261211-014132_s00_r01] 120 sn bekleniyor
01:45:55 [cs-fedora_20261211-014132_s00_r01] döküm alındı: 2062 MiB, 2 sn
01:46:14 [cs-fedora_20261211-014132_s00_r01] saklandı (zst): 2062 -> 472 MiB, 7 sn
E:\cs-data\dumps\cs-fedora_20261211-014132_s00_r01.elf: 2062 MiB RAM, 6 artık, 11.2 sn
  cs-fedora_20261211-014132_s00_r00-k0           aes128    openssl  exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-k1           aes256    py       exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-k2           chacha20  openssl  exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-k3           chacha20  py       exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r00-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r01-k0           aes256    openssl  exited  bulunan=0
  cs-fedora_20261211-014132_s00_r01-k1           chacha20  py       exited  bulunan=2   raw,state
  cs-fedora_20261211-014132_s00_r01-k2           chacha20  openssl  exited  bulunan=1   raw
  cs-fedora_20261211-014132_s00_r01-k3           chacha20  py       exited  bulunan=2   raw,state
  cs-fedora_20261211-014132_s00_r01-luks0-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r01-luks0-tweak  aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r01-luks1-data   aes256    dm-crypt exited  bulunan=0
  cs-fedora_20261211-014132_s00_r01-luks1-tweak  aes256    dm-crypt exited  bulunan=1   raw
01:46:14 bitti
===== 01:46 cs-fedora test dokumu: 15 / 15 =====
Toplam test dokumu: cs-debian 35, cs-fedora 15
===== 01:46 final test genisletiliyor (yalnizca yeni dokumler taranir) =====
01:46:46 --extend: önceki testten 20 döküm sonucu kullanılıyor (model 2026-12-06T16:51:17)
01:46:46 50 test dökümü (cs-debian 35, cs-fedora 15), taranacak 30, koşullar: none, sym:0.01, sym:0.03, asym0:0.10, eşik 0.9000
01:46:47 başladı: cs-debian_20261211-000302_s00_r01 (407 MB sıkıştırılmış)
01:46:47 başladı: cs-debian_20261211-000302_s00_r00 (203 MB sıkıştırılmış)
01:58:20 başladı: cs-debian_20261211-000302_s00_r02 (423 MB sıkıştırılmış)
01:58:20 [1/30] cs-debian_20261211-000302_s00_r00: 11.6 dk. none: 5/5 anahtar; sym:0.01: 5/5 anahtar; sym:0.03: 5/5 anahtar; asym0:0.10: 4/5 anahtar. Kalan ~336 dk
02:06:02 başladı: cs-debian_20261211-000302_s00_r04 (429 MB sıkıştırılmış)
02:06:02 [2/30] cs-debian_20261211-000302_s00_r01: 19.2 dk. none: 8/8 anahtar; sym:0.01: 7/8 anahtar; sym:0.03: 7/8 anahtar; asym0:0.10: 4/8 anahtar. Kalan ~270 dk
02:17:01 başladı: cs-debian_20261211-000302_s00_r05 (411 MB sıkıştırılmış)
02:17:01 [3/30] cs-debian_20261211-000302_s00_r02: 18.7 dk. none: 6/6 anahtar; sym:0.01: 5/6 anahtar; sym:0.03: 5/6 anahtar; asym0:0.10: 3/6 anahtar. Kalan ~272 dk
02:25:11 başladı: cs-debian_20261211-000302_s00_r06 (424 MB sıkıştırılmış)
02:25:11 [4/30] cs-debian_20261211-000302_s00_r04: 19.1 dk. none: 3/3 anahtar; sym:0.01: 3/3 anahtar; sym:0.03: 3/3 anahtar; asym0:0.10: 1/3 anahtar. Kalan ~250 dk
02:38:28 başladı: cs-debian_20261211-003634_s00_r00 (132 MB sıkıştırılmış)
02:38:28 [5/30] cs-debian_20261211-000302_s00_r05: 21.5 dk. none: 4/4 anahtar; sym:0.01: 4/4 anahtar; sym:0.03: 4/4 anahtar; asym0:0.10: 4/4 anahtar. Kalan ~259 dk
02:43:30 başladı: cs-debian_20261211-003634_s00_r01 (135 MB sıkıştırılmış)
02:43:30 [6/30] cs-debian_20261211-000302_s00_r06: 18.3 dk. none: 5/5 anahtar; sym:0.01: 4/5 anahtar; sym:0.03: 4/5 anahtar; asym0:0.10: 2/5 anahtar. Kalan ~227 dk
02:50:32 başladı: cs-debian_20261211-003634_s00_r02 (391 MB sıkıştırılmış)
02:50:32 [7/30] cs-debian_20261211-003634_s00_r00: 12.1 dk. none: 8/8 anahtar; sym:0.01: 8/8 anahtar; sym:0.03: 8/8 anahtar; asym0:0.10: 2/8 anahtar. Kalan ~210 dk
02:55:23 başladı: cs-debian_20261211-003634_s00_r03 (402 MB sıkıştırılmış)
02:55:23 [8/30] cs-debian_20261211-003634_s00_r01: 11.9 dk. none: 6/6 anahtar; sym:0.01: 6/6 anahtar; sym:0.03: 6/6 anahtar; asym0:0.10: 2/6 anahtar. Kalan ~189 dk
03:14:30 başladı: cs-debian_20261211-003634_s00_r04 (389 MB sıkıştırılmış)
03:14:30 [9/30] cs-debian_20261211-003634_s00_r02: 24.0 dk. none: 6/6 anahtar; sym:0.01: 5/6 anahtar; sym:0.03: 4/6 anahtar; asym0:0.10: 2/6 anahtar. Kalan ~205 dk
03:18:15 başladı: cs-debian_20261211-003634_s00_r05 (379 MB sıkıştırılmış)
03:18:15 [10/30] cs-debian_20261211-003634_s00_r03: 22.9 dk. none: 4/4 anahtar; sym:0.01: 4/4 anahtar; sym:0.03: 4/4 anahtar; asym0:0.10: 2/4 anahtar. Kalan ~183 dk
03:36:36 başladı: cs-debian_20261211-003634_s00_r06 (393 MB sıkıştırılmış)
03:36:36 [11/30] cs-debian_20261211-003634_s00_r04: 22.1 dk. none: 5/5 anahtar; sym:0.01: 5/5 anahtar; sym:0.03: 4/5 anahtar; asym0:0.10: 4/5 anahtar. Kalan ~190 dk
03:39:25 başladı: cs-debian_20261211-003634_s00_r07 (396 MB sıkıştırılmış)
03:39:25 [12/30] cs-debian_20261211-003634_s00_r05: 21.2 dk. none: 0/0 anahtar; sym:0.01: 0/0 anahtar; sym:0.03: 0/0 anahtar; asym0:0.10: 0/0 anahtar. Kalan ~169 dk
03:56:12 başladı: cs-debian_20261211-003634_s00_r08 (391 MB sıkıştırılmış)
03:56:12 [13/30] cs-debian_20261211-003634_s00_r06: 19.6 dk. none: 9/9 anahtar; sym:0.01: 8/9 anahtar; sym:0.03: 8/9 anahtar; asym0:0.10: 4/9 anahtar. Kalan ~169 dk
03:57:48 başladı: cs-fedora_20261211-005656_s00_r00 (472 MB sıkıştırılmış)
03:57:48 [14/30] cs-debian_20261211-003634_s00_r07: 18.4 dk. none: 5/5 anahtar; sym:0.01: 5/5 anahtar; sym:0.03: 4/5 anahtar; asym0:0.10: 0/5 anahtar. Kalan ~150 dk
04:13:37 başladı: cs-fedora_20261211-005656_s00_r02 (466 MB sıkıştırılmış)
04:13:37 [15/30] cs-debian_20261211-003634_s00_r08: 17.4 dk. none: 0/0 anahtar; sym:0.01: 0/0 anahtar; sym:0.03: 0/0 anahtar; asym0:0.10: 0/0 anahtar. Kalan ~147 dk
04:31:09 başladı: cs-fedora_20261211-005656_s00_r03 (479 MB sıkıştırılmış)
04:31:09 [16/30] cs-fedora_20261211-005656_s00_r00: 33.4 dk. none: 7/7 anahtar; sym:0.01: 7/7 anahtar; sym:0.03: 7/7 anahtar; asym0:0.10: 2/7 anahtar. Kalan ~144 dk
04:53:57 başladı: cs-fedora_20261211-005656_s00_r04 (479 MB sıkıştırılmış)
04:53:57 [17/30] cs-fedora_20261211-005656_s00_r02: 40.3 dk. none: 1/1 anahtar; sym:0.01: 1/1 anahtar; sym:0.03: 0/1 anahtar; asym0:0.10: 1/1 anahtar. Kalan ~143 dk
05:09:01 [18/30] cs-fedora_20261211-005656_s00_r03: 37.9 dk. none: 7/7 anahtar; sym:0.01: 6/7 anahtar; sym:0.03: 6/7 anahtar; asym0:0.10: 2/7 anahtar. Kalan ~135 dk
05:09:01 başladı: cs-fedora_20261211-005656_s00_r05 (488 MB sıkıştırılmış)
05:28:01 başladı: cs-fedora_20261211-005656_s00_r06 (480 MB sıkıştırılmış)
05:28:01 [19/30] cs-fedora_20261211-005656_s00_r04: 34.1 dk. none: 8/8 anahtar; sym:0.01: 7/8 anahtar; sym:0.03: 7/8 anahtar; asym0:0.10: 3/8 anahtar. Kalan ~128 dk
05:43:27 başladı: cs-fedora_20261211-005656_s00_r08 (474 MB sıkıştırılmış)
05:43:27 [20/30] cs-fedora_20261211-005656_s00_r05: 34.4 dk. none: 8/8 anahtar; sym:0.01: 7/8 anahtar; sym:0.03: 6/8 anahtar; asym0:0.10: 5/8 anahtar. Kalan ~118 dk
06:07:14 başladı: cs-fedora_20261211-005656_s00_r09 (501 MB sıkıştırılmış)
06:07:14 [21/30] cs-fedora_20261211-005656_s00_r06: 39.2 dk. none: 5/5 anahtar; sym:0.01: 4/5 anahtar; sym:0.03: 4/5 anahtar; asym0:0.10: 3/5 anahtar. Kalan ~112 dk
06:20:50 başladı: cs-fedora_20261211-012316_s00_r00 (270 MB sıkıştırılmış)
06:20:50 [22/30] cs-fedora_20261211-005656_s00_r08: 37.4 dk. none: 2/2 anahtar; sym:0.01: 2/2 anahtar; sym:0.03: 2/2 anahtar; asym0:0.10: 1/2 anahtar. Kalan ~100 dk
06:45:19 başladı: cs-fedora_20261211-012316_s00_r02 (296 MB sıkıştırılmış)
06:45:19 [23/30] cs-fedora_20261211-005656_s00_r09: 38.1 dk. none: 8/8 anahtar; sym:0.01: 7/8 anahtar; sym:0.03: 7/8 anahtar; asym0:0.10: 3/8 anahtar. Kalan ~91 dk
06:45:52 başladı: cs-fedora_20261211-012316_s00_r03 (287 MB sıkıştırılmış)
06:45:52 [24/30] cs-fedora_20261211-012316_s00_r00: 25.0 dk. none: 5/5 anahtar; sym:0.01: 4/5 anahtar; sym:0.03: 3/5 anahtar; asym0:0.10: 1/5 anahtar. Kalan ~75 dk
07:15:02 başladı: cs-fedora_20261211-012316_s00_r04 (278 MB sıkıştırılmış)
07:15:02 [25/30] cs-fedora_20261211-012316_s00_r03: 29.2 dk. none: 3/3 anahtar; sym:0.01: 2/3 anahtar; sym:0.03: 2/3 anahtar; asym0:0.10: 1/3 anahtar. Kalan ~66 dk
07:17:57 başladı: cs-fedora_20261211-012316_s00_r06 (518 MB sıkıştırılmış)
07:17:57 [26/30] cs-fedora_20261211-012316_s00_r02: 32.6 dk. none: 5/5 anahtar; sym:0.01: 4/5 anahtar; sym:0.03: 4/5 anahtar; asym0:0.10: 3/5 anahtar. Kalan ~51 dk
07:54:50 başladı: cs-fedora_20261211-014132_s00_r00 (223 MB sıkıştırılmış)
07:54:50 [27/30] cs-fedora_20261211-012316_s00_r04: 39.8 dk. none: 4/4 anahtar; sym:0.01: 3/4 anahtar; sym:0.03: 2/4 anahtar; asym0:0.10: 2/4 anahtar. Kalan ~41 dk
08:05:58 başladı: cs-fedora_20261211-014132_s00_r01 (472 MB sıkıştırılmış)
08:05:58 [28/30] cs-fedora_20261211-012316_s00_r06: 48.0 dk. none: 0/0 anahtar; sym:0.01: 0/0 anahtar; sym:0.03: 0/0 anahtar; asym0:0.10: 0/0 anahtar. Kalan ~27 dk
08:37:08 [29/30] cs-fedora_20261211-014132_s00_r00: 42.3 dk. none: 1/1 anahtar; sym:0.01: 1/1 anahtar; sym:0.03: 1/1 anahtar; asym0:0.10: 1/1 anahtar. Kalan ~14 dk
08:56:53 [30/30] cs-fedora_20261211-014132_s00_r01: 50.9 dk. none: 2/2 anahtar; sym:0.01: 0/2 anahtar; sym:0.03: 0/2 anahtar; asym0:0.10: 1/2 anahtar. Kalan ~0 dk
08:56:53 BITTI. Rapor: E:\cs-data\model\test_sonuclari\test_raporu.md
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

BITTI 08:56. Rapor: E:\cs-data\model\test_sonuclari\test_raporu.md
PS E:\cryptostack>