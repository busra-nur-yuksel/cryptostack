"""CryptoStack misafir ajanı: bilinen anahtarlarla gerçek şifreleme yapar ve anahtarları RAM'de tutar.

Misafir VM içinde çalışır (Linux veya Windows). Sadece standart kütüphane + isteğe bağlı `cryptography`.
Host'taki collect.py bu betiği SSH üzerinden başlatır:

  1. Anahtarları üretir, her biri için bir "işçi" kurar:
       openssl : cryptography/OpenSSL ile sürekli şifreleme (OpenSSL kendi anahtar çizelgesini tutar)
       py      : saf Python tutucu; AES genişletilmiş anahtar çizelgesini veya ChaCha20 64 B durum
                 matrisini bir bytearray içinde açıkça tutar (özel/gömülü uygulamaları taklit eder)
  2. --free-frac oranındaki işçileri durdurup serbest bırakır (program kapandıktan sonra RAM'de kalan
     artıkları, yani remanence durumunu taklit eder).
  2b. İsteğe bağlı LUKS2 birimleri (--luks-xts / --luks-cbc, şifresiz sudo + cryptsetup gerekir):
     dosya üzerinde birim oluşturur, açar, ext4 bağlar ve sürekli yazar; birim anahtarı
     `cryptsetup luksDump --dump-volume-key` ile alınır, AES-256 anahtarları olarak etiketlenir
     (xts: veri + tweak; cbc-essiv: veri + SHA-256 tuzu). Çekirdek (dm-crypt) bu anahtarları tutar.
  3. İsteğe bağlı yük: --noise-mb yüksek entropili rastgele bellek (zor negatifler), --cpu meşgul süreç.
  4. stdout'a tek satır JSON manifest + "READY" yazar, stdin kapanana (SSH bağlantısı kopana) kadar çalışır.

Elle deneme:  python3 guest_agent.py --aes128 2 --aes256 2 --chacha 2
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import platform
import hashlib
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    HAVE_OPENSSL = True
except Exception:                                   # pragma: no cover - misafirde kurulu değilse
    HAVE_OPENSSL = False

# ---------------------------------------------------------------- saf Python AES / ChaCha20 yardımcıları
def _sbox() -> list[int]:
    s, p, q = [0] * 256, 1, 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1 | q >> 7) & 0xFF) ^ ((q << 2 | q >> 6) & 0xFF) ^ ((q << 3 | q >> 5) & 0xFF) \
            ^ ((q << 4 | q >> 4) & 0xFF)
        s[p] = x ^ 0x63
        if p == 1:
            break
    s[0] = 0x63
    return s


SBOX = _sbox()
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def expand_key(key: bytes) -> bytes:
    nk = len(key) // 4
    nr = {4: 10, 6: 12, 8: 14}[nk]
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [SBOX[b] for b in t]
        w.append([a ^ b for a, b in zip(w[i - nk], t)])
    return bytes(b for word in w for b in word)


def chacha_state(key: bytes, counter: int, nonce: bytes) -> bytes:
    return b"expand 32-byte k" + key + struct.pack("<I", counter) + nonce


# ---------------------------------------------------------------- işçiler
class Worker:
    def __init__(self, kid: str, algo: str, impl: str):
        self.kid, self.algo, self.impl = kid, algo, impl
        self.key = os.urandom(32 if algo in ("aes256", "chacha20") else 16)
        self.nonce = os.urandom(12) if algo == "chacha20" else os.urandom(16)  # chacha: 12 B, AES-CTR: 16 B IV
        self.counter = random.randrange(0, 1 << 16) if algo == "chacha20" else 0
        self.stop = threading.Event()
        self.held = None
        self.bytes_done = 0
        self.thread = threading.Thread(target=self._run, daemon=True)

    def info(self) -> dict:
        return {"id": self.kid, "algo": self.algo, "impl": self.impl, "key": self.key.hex(),
                "nonce": self.nonce.hex(), "counter": self.counter}

    def _run(self) -> None:
        buf = os.urandom(4096)
        if self.impl == "openssl":
            if self.algo == "chacha20":
                full_nonce = struct.pack("<I", self.counter) + self.nonce     # cryptography: 16 B = sayaç|nonce
                enc = Cipher(algorithms.ChaCha20(self.key, full_nonce), mode=None).encryptor()
            else:
                enc = Cipher(algorithms.AES(self.key), modes.CTR(self.nonce)).encryptor()
            while not self.stop.is_set():
                enc.update(buf)
                self.bytes_done += len(buf)
                time.sleep(0.01)
            del enc
        else:
            if self.algo == "chacha20":
                self.held = bytearray(chacha_state(self.key, self.counter, self.nonce))
            else:
                self.held = bytearray(expand_key(self.key))
            while not self.stop.is_set():
                self.held[0] = self.held[0]           # sayfayı canlı tut
                time.sleep(0.05)
        self.held = None


# ---------------------------------------------------------------- LUKS2 (dm-crypt) birimleri
LUKS_DIR = "/var/tmp/cs-luks"
LUKS_CIPHERS = {
    "xts": ("aes-xts-plain64", 512),        # 512 bit = iki AES-256 anahtarı (veri + tweak)
    "cbc": ("aes-cbc-essiv:sha256", 256),   # AES-256 + ESSIV tuzu (SHA-256(anahtar) ile AES-256)
}


def _sudo(*cmd: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["sudo", "-n", *cmd], capture_output=True, text=True, check=check)


def parse_volume_key(dump_out: str) -> str:
    """`cryptsetup luksDump --dump-volume-key` çıktısından anahtarı hex olarak döndürür."""
    m = re.search(r"(?:MK|Volume key)\s*bits:\s*(\d+)", dump_out, re.I)
    i = re.search(r"(?:MK|key) dump:", dump_out, re.I)
    if not m or not i:
        raise RuntimeError("luksDump çıktısı tanınmadı:\n" + dump_out)
    nbytes = int(m.group(1)) // 8
    toks = re.findall(r"\b[0-9a-fA-F]{2}\b", dump_out[i.end():])[:nbytes]
    if len(toks) != nbytes:
        raise RuntimeError(f"luksDump: {nbytes} bayt beklendi, {len(toks)} bulundu")
    return "".join(toks).lower()


class LuksVolume:
    """Dosya üzerinde LUKS2 birimi: oluştur, aç, ext4 bağla, sürekli yaz. Anahtar luksDump ile kaydedilir."""

    def __init__(self, kid: str, kind: str, size_mb: int = 32):
        self.kid, self.kind = kid, kind
        self.cipher, self.bits = LUKS_CIPHERS[kind]
        self.name = kid.replace("_", "-")[-40:]
        self.img = os.path.join(LUKS_DIR, f"{self.name}.img")
        self.mnt = os.path.join(LUKS_DIR, f"mnt-{self.name}")
        self.passfile = os.path.join(LUKS_DIR, "passphrase")
        self.size_mb = size_mb
        self.stop = threading.Event()
        self.bytes_done = 0
        self.key_hex = ""
        self.thread = threading.Thread(target=self._writer, daemon=True)

    def setup(self) -> None:
        _sudo("mkdir", "-p", LUKS_DIR)
        _sudo("sh", "-c", f"[ -f {self.passfile} ] || printf cs-lab > {self.passfile}")
        _sudo("truncate", "-s", f"{self.size_mb}M", self.img)
        # pbkdf2 + düşük iterasyon: yalnızca parola türetmeyi hızlandırır, birim anahtarı rastgele kalır
        _sudo("cryptsetup", "luksFormat", "--type", "luks2", "--cipher", self.cipher, "--key-size", str(self.bits),
              "--pbkdf", "pbkdf2", "--pbkdf-force-iterations", "1000", "--batch-mode", "--key-file", self.passfile,
              self.img)
        out = _sudo("cryptsetup", "luksDump", "--dump-volume-key", "--batch-mode", "--key-file", self.passfile,
                    self.img).stdout
        self.key_hex = parse_volume_key(out)
        _sudo("cryptsetup", "open", "--key-file", self.passfile, self.img, self.name)
        _sudo("mkfs.ext4", "-q", f"/dev/mapper/{self.name}")
        _sudo("mkdir", "-p", self.mnt)
        _sudo("mount", f"/dev/mapper/{self.name}", self.mnt)
        _sudo("chmod", "777", self.mnt)
        self.thread.start()

    def _writer(self) -> None:
        path = os.path.join(self.mnt, "data.bin")
        while not self.stop.is_set():
            with open(path, "wb") as f:
                f.write(os.urandom(1 << 20))
                f.flush()
                os.fsync(f.fileno())
            self.bytes_done += 1 << 20
            time.sleep(0.5)

    def teardown(self) -> None:
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join(5)
        _sudo("umount", self.mnt, check=False)
        _sudo("cryptsetup", "close", self.name, check=False)
        _sudo("rm", "-rf", self.img, self.mnt, check=False)

    def key_entries(self, run_id: str) -> list[dict]:
        """Etiketleyici için: LUKS anahtarını AES anahtarlarına böler."""
        k = bytes.fromhex(self.key_hex)
        base = {"impl": "dm-crypt", "nonce": "", "counter": 0, "luks_cipher": self.cipher, "volume": self.kid}
        if self.kind == "xts":
            return [{**base, "id": f"{self.kid}-data", "algo": "aes256", "key": k[:32].hex(), "role": "xts-data"},
                    {**base, "id": f"{self.kid}-tweak", "algo": "aes256", "key": k[32:].hex(), "role": "xts-tweak"}]
        return [{**base, "id": f"{self.kid}-data", "algo": "aes256", "key": k.hex(), "role": "cbc-data"},
                {**base, "id": f"{self.kid}-essiv", "algo": "aes256", "key": hashlib.sha256(k).hexdigest(),
                 "role": "essiv-salt"}]


def burn_forever() -> None:
    """--burn modu: ayrı süreçte CPU yükü. Ana ajan ölünce (ebeveyn değişince) kendini kapatır."""
    if hasattr(os, "nice"):
        os.nice(19)          # en düşük öncelik: boşta CPU'yu doldurur ama sshd/ajanı aç bırakmaz
    parent, x, t = os.getppid(), 0, time.time()
    while True:
        for i in range(200000):
            x = (x * 1103515245 + i) & 0xFFFFFFFF
        if time.time() - t > 1:
            t = time.time()
            if os.getppid() != parent:
                return


LOG_PATH = os.path.join(os.environ.get("TMPDIR") or ("/tmp" if os.name != "nt" else os.environ.get("TEMP", ".")),
                        "cs-agent.log")


def log(msg: str) -> None:
    """Misafirde ilerleme günlüğü: takılırsa toplayıcı son satırları gösterir."""
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} [{os.getpid()}] {msg}\n")
    except OSError:
        pass


def watchdog(ready: threading.Event, ready_timeout: float, max_life: float) -> None:
    """Ajan asla sonsuza dek kalmasın: READY gecikirse veya ömür dolarsa süreci zorla bitir."""
    t0 = time.time()
    while True:
        time.sleep(1)
        el = time.time() - t0
        if not ready.is_set() and el > ready_timeout:
            log(f"WATCHDOG: {ready_timeout:.0f} sn içinde READY olmadı, çıkılıyor")
            os._exit(4)
        if el > max_life:
            log(f"WATCHDOG: azami ömür ({max_life:.0f} sn) doldu, çıkılıyor")
            os._exit(5)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aes128", type=int, default=1)
    ap.add_argument("--aes256", type=int, default=1)
    ap.add_argument("--chacha", type=int, default=1)
    ap.add_argument("--luks-xts", type=int, default=0, help="LUKS2 aes-xts-plain64 (512 bit) birim sayısı")
    ap.add_argument("--luks-cbc", type=int, default=0, help="LUKS2 aes-cbc-essiv:sha256 (256 bit) birim sayısı")
    ap.add_argument("--impl", choices=["mixed", "openssl", "py"], default="mixed")
    ap.add_argument("--free-frac", type=float, default=0.0, help="dökümden önce serbest bırakılacak işçi oranı")
    ap.add_argument("--noise-mb", type=int, default=0, help="yüksek entropili gürültü belleği (MB)")
    ap.add_argument("--cpu", type=int, default=0, help="meşgul CPU iş parçacığı sayısı")
    ap.add_argument("--warmup", type=float, default=2.0, help="READY öncesi şifreleme süresi (sn)")
    ap.add_argument("--run-id", default="manual")
    ap.add_argument("--hold", type=float, default=0, help="stdin yerine bu kadar saniye bekle (elle deneme)")
    ap.add_argument("--ready-timeout", type=float, default=150, help="READY bu sürede olmazsa ajan kendini kapatır")
    ap.add_argument("--max-life", type=float, default=1800, help="ajanın azami çalışma süresi (sn)")
    ap.add_argument("--wait-go", action="store_true",
                    help="kurulumdan sonra UP yaz, ısınmayı host beklesin; stdin'den GO gelince devam et")
    ap.add_argument("--burn", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.burn:
        burn_forever()
        return 0

    ready = threading.Event()
    threading.Thread(target=watchdog, args=(ready, a.ready_timeout, a.max_life), daemon=True).start()
    log(f"başladı: {' '.join(sys.argv[1:])}")

    impls = ["openssl", "py"] if HAVE_OPENSSL else ["py"]
    if a.impl != "mixed":
        if a.impl == "openssl" and not HAVE_OPENSSL:
            print("HATA: cryptography kurulu degil (Debian: sudo apt install python3-cryptography, Fedora: sudo dnf install python3-cryptography)", file=sys.stderr)
            return 2
        impls = [a.impl]

    workers, n = [], 0
    for algo, cnt in (("aes128", a.aes128), ("aes256", a.aes256), ("chacha20", a.chacha)):
        for _ in range(cnt):
            workers.append(Worker(f"{a.run_id}-k{n}", algo, impls[n % len(impls)]))
            n += 1
    for w in workers:
        w.thread.start()
    log(f"{len(workers)} işçi başladı")

    volumes = []
    if a.luks_xts or a.luks_cbc:
        if not shutil.which("cryptsetup") and not os.path.exists("/usr/sbin/cryptsetup"):
            print("HATA: cryptsetup yok (Debian: apt, Fedora: dnf install cryptsetup)", file=sys.stderr)
            return 2
        if _sudo("true", check=False).returncode:
            print("HATA: şifresiz sudo gerekli (KURULUM: sudoers adımı)", file=sys.stderr)
            return 2
        for kind, cnt in (("xts", a.luks_xts), ("cbc", a.luks_cbc)):
            for _ in range(cnt):
                v = LuksVolume(f"{a.run_id}-luks{len(volumes)}", kind)
                volumes.append(v)
                try:
                    v.setup()
                except subprocess.CalledProcessError as e:
                    for x in volumes:
                        x.teardown()
                    print(f"HATA: {' '.join(e.cmd)}\n{e.stderr}", file=sys.stderr)
                    return 2

    if volumes:
        log(f"{len(volumes)} LUKS birimi açıldı")
    noise = [bytearray(os.urandom(1 << 20)) for _ in range(a.noise_mb)]
    log(f"gürültü belleği {a.noise_mb} MB")
    # CPU yükü ayrı süreçlerde: aynı süreçteki iş parçacıkları GIL'i tutup ajanı yavaşlatabiliyordu
    burners = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--burn"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
               for _ in range(a.cpu)]
    log(f"{len(burners)} CPU yük süreci")

    if a.wait_go:
        print("UP", flush=True)
        log("UP, GO bekleniyor")
        cmd = sys.stdin.readline()
        if cmd.strip() != "GO":
            log(f"GO yerine {cmd!r} geldi, çıkılıyor")
            for b in burners:
                b.kill()
            return 0
    else:
        time.sleep(a.warmup)
    log("ısınma bitti")

    freed = set(random.sample(range(len(workers)), round(a.free_frac * len(workers)))) if workers else set()
    for i in freed:
        workers[i].stop.set()
    for i in freed:
        workers[i].thread.join()
    gc.collect()

    keys = []
    for i, w in enumerate(workers):
        d = w.info()
        d["state"] = "freed" if i in freed else "live"
        d["bytes_encrypted"] = w.bytes_done
        keys.append(d)
    for v in volumes:
        for d in v.key_entries(a.run_id):
            d["state"] = "live"
            d["bytes_encrypted"] = v.bytes_done
            keys.append(d)
        v.key_hex = ""                             # yalnızca manifestte (hex metin) kalsın
    for i in sorted(freed, reverse=True):
        del workers[i]
    gc.collect()

    manifest = {
        "run_id": a.run_id, "time": time.time(), "pid": os.getpid(),
        "guest": {"system": platform.system(), "release": platform.release(), "version": platform.version(),
                  "python": platform.python_version(), "openssl": HAVE_OPENSSL},
        "params": {k: v for k, v in vars(a).items() if k not in ("hold",)},
        "keys": keys,
    }
    print("MANIFEST " + json.dumps(manifest), flush=True)
    print("READY", flush=True)
    ready.set()
    log("READY")

    if a.hold:
        time.sleep(a.hold)
    else:
        try:
            sys.stdin.read()                       # SSH bağlantısı kapanınca EOF gelir
        except Exception:
            pass
    log("kapanıyor")
    for b in burners:
        b.kill()
    for w in workers:
        w.stop.set()
    for v in volumes:
        v.teardown()
    del noise
    log("çıktı")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        log("HATA: " + traceback.format_exc().replace("\n", " | "))
        sys.exit(3)
