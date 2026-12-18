"""CryptoStack veri toplayıcı (host üzerinde çalışır).

Her "oturum" için VM'i temiz snapshot'a döndürür ve başlatır; oturum içindeki her "çalıştırma" için:
  1. guest_agent.py'yi SSH ile başlatır (rastgele anahtar sayısı, yük, bekleme süresi),
  2. ajanın manifestini (bilinen anahtarlar) alır,
  3. bekler ve RAM dökümünü alır (VirtualBox dumpvmcore veya virsh dump),
  4. dökümü o oturumda o ana kadar yerleştirilmiş TÜM anahtarlarla etiketler
     (önceki çalıştırmalardan kalan artıklar da etiketlenir),
  5. runs.jsonl dizinine bir satır ekler.

Çıktı klasörü:
  dumps/<ad>.pages.npz | <ad>.elf.zst | <ad>.elf (bkz. --store)   labels/<ad>.json   manifests/<ad>.json   runs.jsonl

Örnek (Windows, PowerShell, proje klasöründen). Not: betiklerde shebang yok; py başlatıcısı
varsayılan Python'u kullanır (numpy'ın kurulu olduğu yorumlayıcı).
  py vm\\collect.py --vm cs-ubuntu --out C:\\cs-data --sessions 1 --runs 1 --profile quick
  py vm\\collect.py --vm cs-ubuntu --out C:\\cs-data --sessions 5 --runs 4
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))           # pip install gerekmeden cryptostack'i bul
from cryptostack.data.label import format_summary, label_dump  # noqa: E402
from cryptostack.data.store import compress, extract_pages  # noqa: E402

PROFILES = {
    # her çalıştırmada bu listelerden rastgele seçilir (misafir RAM'i 2 GB varsayılır; 1 GB'ta 256 MB gürültü
    # + 5 anahtar ajanı bellek yetmezliğine itebilir)
    "default": dict(aes128=[0, 1, 2, 3], aes256=[0, 1, 2, 3], chacha=[0, 1, 2, 3], free_frac=[0, 0.25, 0.5],
                    noise_mb=[0, 64, 128, 256], cpu=[0, 1, 2], warmup=[1, 10, 60], wait=[0, 5, 30, 120],
                    exit_before=[False, False, False, True]),
    # bağımsız test VM'i (hoca raporu VM-2): LUKS2 aes-xts / aes-cbc birimleri + ChaCha20 ağırlıklı süreçler
    "luks": dict(aes128=[0, 1], aes256=[0, 1], chacha=[1, 2, 3], luks_xts=[1, 2], luks_cbc=[0, 1],
                 free_frac=[0, 0.25, 0.5], noise_mb=[0, 64, 128, 256], cpu=[0, 1, 2], warmup=[1, 10, 60],
                 wait=[0, 5, 30, 120], exit_before=[False, False, False, True]),
    "quick": dict(aes128=[1], aes256=[1], chacha=[1], free_frac=[0.34], noise_mb=[0], cpu=[0], warmup=[2],
                  wait=[0], exit_before=[False]),
}


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ---------------------------------------------------------------- hipervizör
class Hypervisor:
    def __init__(self, kind: str, vm: str, snapshot: str, window: str = "gui"):
        self.kind, self.vm, self.snapshot, self.window = kind, vm, snapshot, window
        if kind == "virtualbox":
            exe = shutil.which("VBoxManage")
            for cand in (r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe",
                         "/usr/bin/VBoxManage", "/Applications/VirtualBox.app/Contents/MacOS/VBoxManage"):
                if not exe and os.path.exists(cand):
                    exe = cand
            if not exe:
                sys.exit("VBoxManage bulunamadı. VirtualBox kurulu mu?")
            self.exe = exe
        elif not shutil.which("virsh"):
            sys.exit("virsh bulunamadı (libvirt kurulu mu?)")

    def _run(self, *args, check=True) -> subprocess.CompletedProcess:
        cmd = [self.exe, *args] if self.kind == "virtualbox" else ["virsh", *args]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=check)

    def version(self) -> str:
        r = self._run("--version") if self.kind == "virtualbox" else self._run("version", "--daemon")
        return r.stdout.strip().splitlines()[0] if r.stdout.strip() else "?"

    def running(self) -> bool:
        if self.kind == "virtualbox":
            out = self._run("showvminfo", self.vm, "--machinereadable").stdout
            return 'VMState="running"' in out
        return self._run("domstate", self.vm).stdout.strip() == "running"

    def restore_and_start(self) -> None:
        if self.running():
            log("VM kapatılıyor")
            self._run("controlvm", self.vm, "poweroff") if self.kind == "virtualbox" else self._run("destroy", self.vm)
            for _ in range(30):                      # VM süreci tamamen kapanana kadar bekle
                if not self.running():
                    break
                time.sleep(1)
            time.sleep(10)
        log(f"snapshot '{self.snapshot}' geri yükleniyor")
        if self.kind == "virtualbox":
            self._run("snapshot", self.vm, "restore", self.snapshot)
            state = self._run("showvminfo", self.vm, "--machinereadable").stdout
            if 'VMState="saved"' in state:
                log("UYARI: snapshot VM çalışırken alınmış (bellek durumu içeriyor). Açılış yarıda donmuş olabilir; "
                    "VM'i düzgün kapatıp (VMState=poweroff) snapshot'ı yeniden alın.")
            self._run("startvm", self.vm, "--type", self.window)
        else:
            self._run("snapshot-revert", self.vm, self.snapshot)
            if not self.running():
                self._run("start", self.vm)

    def reset(self) -> None:
        """Açılışta takılan misafiri donanımsal olarak yeniden başlat."""
        if self.kind == "virtualbox":
            self._run("controlvm", self.vm, "reset", check=False)
        else:
            self._run("reset", self.vm, check=False)

    def dump(self, path: Path) -> None:
        if self.kind == "virtualbox":
            r = self._run("debugvm", self.vm, "dumpvmcore", f"--filename={path}", check=False)
        else:
            r = self._run("dump", self.vm, str(path), "--memory-only", "--format", "elf", check=False)
        if r.returncode != 0 or not path.exists():
            raise RuntimeError(f"döküm alınamadı:\n{r.stdout}\n{r.stderr}")


# ---------------------------------------------------------------- SSH
class Guest:
    def __init__(self, user: str, host: str, port: int, python: str):
        self.target, self.port, self.python = f"{user}@{host}", port, python
        self.opts = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=5",
                     "-o", "ServerAliveInterval=15"]

    def ssh_cmd(self, remote: str) -> list[str]:
        return ["ssh", *self.opts, "-p", str(self.port), self.target, remote]

    def run(self, remote: str, timeout: float = 30) -> subprocess.CompletedProcess:
        return subprocess.run(self.ssh_cmd(remote), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)

    def wait_ready(self, timeout: float) -> None:
        t0, last = time.time(), ""
        while time.time() - t0 < timeout:
            try:
                r = self.run("echo ok", timeout=20)
                if r.stdout.strip() == "ok":
                    log(f"SSH hazır ({time.time() - t0:.0f} sn)")
                    return
                last = (r.stderr or r.stdout).strip().splitlines()[-1:] or [f"çıkış kodu {r.returncode}"]
                last = last[0]
            except subprocess.TimeoutExpired:
                last = "zaman aşımı (misafir henüz açılmamış olabilir)"
            log(f"  SSH bekleniyor ({time.time() - t0:.0f} sn): {last}")
            time.sleep(5)
        raise RuntimeError(f"Misafire {timeout:.0f} sn içinde SSH ile bağlanılamadı. Son hata: {last}")

    def push(self, local: Path) -> None:
        r = subprocess.run(["scp", *self.opts, "-P", str(self.port), str(local), f"{self.target}:{local.name}"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError(f"scp başarısız: {r.stderr}")

    @property
    def linux(self) -> bool:
        return self.python.startswith("python3")

    def cleanup(self) -> None:
        """Önceki çalıştırmalardan kalmış ajan/CPU yük süreçlerini öldür ([g] hilesi: bu kabuğu eşleştirmez)."""
        if self.linux:
            try:
                self.run("pkill -9 -f '[g]uest_agent.py' ; true", timeout=30)
            except subprocess.TimeoutExpired:
                log("  uyarı: temizlik komutu zaman aşımına uğradı")

    def diagnose(self) -> str:
        if not self.linux:
            return ""
        try:
            r = self.run("tail -n 8 /tmp/cs-agent.log; echo ---; uptime; free -m | head -2; "
                         "pgrep -fa '[g]uest_agent.py' | cut -c1-80; "
                         "echo clocksource=$(cat /sys/devices/system/clocksource/clocksource0/current_clocksource)",
                         timeout=30)
            return r.stdout.strip()
        except subprocess.TimeoutExpired:
            return "(misafir SSH'a da cevap vermiyor)"

    def start_agent(self, args: list[str]) -> subprocess.Popen:
        remote = " ".join([self.python, "guest_agent.py", *args])
        return subprocess.Popen(self.ssh_cmd(remote), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")


def _line_queue(p: subprocess.Popen) -> "queue.Queue[str | None]":
    """Ajanın stdout satırlarını bir kuyruğa aktarır (None = bağlantı kapandı)."""
    q: "queue.Queue[str | None]" = queue.Queue()

    def reader():
        try:
            for line in p.stdout:
                q.put(line.rstrip("\n"))
        except (ValueError, OSError):
            pass
        q.put(None)

    threading.Thread(target=reader, daemon=True).start()
    return q


def _wait_for(p: subprocess.Popen, q, word: str, timeout: float, box: dict) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            line = q.get(timeout=1)
        except queue.Empty:
            continue
        if line is None:
            break
        if line.startswith("MANIFEST "):
            box["m"] = json.loads(line[9:])
        elif line.strip() == word:
            return
    code = p.poll()
    if code is None:
        p.kill()
    try:
        err = p.communicate(timeout=10)[1] or ""
    except Exception:
        err = ""
    why = (f"ajan {time.time() - t0:.0f} sn içinde kapandı (çıkış kodu {code})" if code is not None
           else f"ajan {timeout:.0f} sn içinde {word} demedi")
    raise RuntimeError(f"{why}. {err.strip()[-1500:]}")


def read_manifest(p: subprocess.Popen, warmup: float) -> dict:
    """Ajan kurulumu bitirince UP der. Isınma süresini HOST saatiyle bekleriz (misafirin saati yük altında
    güvenilmez: time.sleep(60) misafirde 200+ sn sürebiliyordu), sonra GO göndeririz; ajan serbest bırakma
    adımını yapıp MANIFEST + READY yazar."""
    q, box = _line_queue(p), {}
    _wait_for(p, q, "UP", 180, box)
    time.sleep(warmup)
    try:
        p.stdin.write("GO\n")
        p.stdin.flush()
    except OSError as e:
        raise RuntimeError(f"ajana GO gönderilemedi: {e}")
    _wait_for(p, q, "READY", 120, box)
    if "m" not in box:
        raise RuntimeError("ajan manifest göndermedi")
    return box["m"]


def stop_agent(p: subprocess.Popen) -> None:
    try:
        p.stdin.close()
        p.wait(timeout=20)
    except Exception:
        p.kill()


# ---------------------------------------------------------------- ana döngü
def sample(profile: dict, rng: random.Random) -> dict:
    s = {k: rng.choice(v) for k, v in profile.items()}
    s.setdefault("luks_xts", 0)
    s.setdefault("luks_cbc", 0)
    if s["aes128"] + s["aes256"] + s["chacha"] == 0:
        s[rng.choice(["aes128", "aes256", "chacha"])] = 1
    return s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vm", required=True, help="VM adı (ör. cs-ubuntu)")
    ap.add_argument("--out", required=True, help="çıktı klasörü (ör. C:\\cs-data)")
    ap.add_argument("--sessions", type=int, default=1, help="kaç kez temiz snapshot'tan başlanacak")
    ap.add_argument("--runs", type=int, default=3, help="oturum başına döküm sayısı")
    ap.add_argument("--profile", choices=PROFILES, default="default")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--hypervisor", choices=["virtualbox", "libvirt"], default="virtualbox")
    ap.add_argument("--snapshot", default="temiz-kurulum")
    ap.add_argument("--vm-window", choices=["gui", "headless"], default="gui",
                    help="gui: VM penceresi açılır (Windows'ta penceresiz VM'ler düşük güç modunda çok yavaşlayabiliyor)")
    ap.add_argument("--no-restore", action="store_true", help="snapshot'a dönme, çalışan VM'i kullan")
    ap.add_argument("--user", default="cs")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ssh-port", type=int, default=2222)
    ap.add_argument("--guest-python", default="python3", help="Windows misafir için: python")
    ap.add_argument("--boot-timeout", type=float, default=600, help="oturum başına toplam açılış bekleme süresi")
    ap.add_argument("--boot-tries", type=int, default=3, help="açılmazsa VM bu kadar kez reset edilerek denenir")
    ap.add_argument("--store", choices=["auto", "pages", "zst", "raw"], default="auto",
                    help="pages: yalnızca gerekli 4 KB sayfaları sakla (~10 MB/döküm); zst: tüm dökümü sıkıştır; "
                         "raw: ham döküm (≈ VM RAM). auto: --split test ise zst, değilse pages")
    ap.add_argument("--neg-pages", type=int, default=4096, help="pages modunda saklanacak rastgele negatif sayfa")
    ap.add_argument("--min-free-gb", type=float, default=4, help="diskte bundan az yer kalırsa dur")
    ap.add_argument("--split", default="", help="bu dökümlerin veri seti etiketi (ör. train / test)")
    a = ap.parse_args(argv)

    out = Path(a.out)
    for sub in ("dumps", "labels", "manifests"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    seed = a.seed if a.seed is not None else int(time.time())
    rng = random.Random(seed)
    hv = Hypervisor(a.hypervisor, a.vm, a.snapshot, a.vm_window)
    guest = Guest(a.user, a.host, a.ssh_port, a.guest_python)
    hv_version = hv.version()
    log(f"{a.hypervisor} {hv_version}, VM={a.vm}, seed={seed}, {a.sessions}x{a.runs} döküm")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    bad_sessions = 0
    per_try = max(120.0, a.boot_timeout / a.boot_tries)
    for s in range(a.sessions):
        booted = False
        try:
            if not a.no_restore:
                hv.restore_and_start()
            for t in range(a.boot_tries):
                log(f"misafirin açılması bekleniyor (SSH, deneme {t + 1}/{a.boot_tries}, en çok {per_try:.0f} sn)")
                try:
                    guest.wait_ready(per_try)
                    booted = True
                    break
                except RuntimeError as e:
                    log(f"açılmadı: {e}")
                    if t + 1 < a.boot_tries and not a.no_restore:
                        log("VM yeniden başlatılıyor (reset)")
                        hv.reset()
            if booted:
                guest.push(HERE / "guest_agent.py")
        except Exception as e:
            log(f"oturum {s} başlatılamadı: {e}")
            booted = False
        if not booted:
            bad_sessions += 1
            with open(out / "runs.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"name": f"{a.vm}_{stamp}_s{s:02d}", "vm": a.vm, "split": a.split, "session": s,
                                    "error": "misafir açılmadı", "time": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
            if bad_sessions >= 2:
                log("DUR: üst üste 2 oturumda misafir açılmadı. VM penceresine bakın.")
                return 1
            continue
        bad_sessions = 0
        session_keys: list[dict] = []
        fails = 0
        for r in range(a.runs):
            name = f"{a.vm}_{stamp}_s{s:02d}_r{r:02d}"
            prm = sample(PROFILES[a.profile], rng)
            free = shutil.disk_usage(out).free
            if free < a.min_free_gb * 2**30:
                log(f"DUR: diskte {free / 2**30:.1f} GB kaldı")
                return 1
            agent, diag = None, ""
            try:
                log(f"[{name}] ajan: {prm}")
                guest.cleanup()
                agent = guest.start_agent([
                    f"--aes128={prm['aes128']}", f"--aes256={prm['aes256']}", f"--chacha={prm['chacha']}",
                    f"--free-frac={prm['free_frac']}", f"--noise-mb={prm['noise_mb']}", f"--cpu={prm['cpu']}",
                    "--warmup=0", "--wait-go", f"--run-id={name}", f"--ready-timeout={prm['warmup'] + 400}",
                    f"--max-life={prm['warmup'] + prm['wait'] + 900}",
                    *([f"--luks-xts={prm['luks_xts']}", f"--luks-cbc={prm['luks_cbc']}"]
                      if prm["luks_xts"] or prm["luks_cbc"] else [])])
                manifest = read_manifest(agent, prm["warmup"])
                manifest["params"]["warmup"] = prm["warmup"]          # ısınma host tarafında beklendi
                if prm["exit_before"]:
                    stop_agent(agent)
                    for k in manifest["keys"]:
                        k["state"] = "exited"
                for k in manifest["keys"]:
                    k["run_id"] = name
                session_keys += [dict(k) for k in manifest["keys"]]
                manifest.update(collector={"session": s, "run": r, "sampled": prm, "seed": seed, "vm": a.vm,
                                           "hypervisor": f"{a.hypervisor} {hv_version}", "split": a.split})
                (out / "manifests" / f"{name}.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

                at_dump = {k["id"]: k["state"] for k in manifest["keys"]}   # döküm anındaki durum
                if prm["wait"]:
                    log(f"[{name}] {prm['wait']} sn bekleniyor")
                    time.sleep(prm["wait"])
                dump_path = out / "dumps" / f"{name}.elf"
                t0 = time.time()
                hv.dump(dump_path)
                log(f"[{name}] döküm alındı: {dump_path.stat().st_size / 2**20:.0f} MiB, {time.time() - t0:.0f} sn")
                if not prm["exit_before"]:
                    stop_agent(agent)

                # etiket: bu çalıştırmanın anahtarları döküm anındaki durumla, önceki çalıştırmalarınkiler "exited"
                keys_now = [{**k, "state": at_dump.get(k["id"], "exited")} for k in session_keys]
                res = label_dump(str(dump_path), keys_now)
                raw_bytes = dump_path.stat().st_size
                store = a.store if a.store != "auto" else ("zst" if a.split == "test" else "pages")
                t0 = time.time()
                if store == "pages":
                    npz = out / "dumps" / f"{name}.pages.npz"
                    res["pages"] = extract_pages(str(dump_path), res["hits"], npz, a.neg_pages, seed=rng.randrange(2**31))
                    dump_path.unlink()
                    dump_path = npz
                elif store == "zst":
                    dump_path = compress(dump_path)
                res["stored_as"] = dump_path.name
                log(f"[{name}] saklandı ({store}): {raw_bytes / 2**20:.0f} -> {dump_path.stat().st_size / 2**20:.0f} MiB, "
                    f"{time.time() - t0:.0f} sn")
                res.update(vm=a.vm, split=a.split, session=s, run=r, params=prm, guest=manifest.get("guest"))
                (out / "labels" / f"{name}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
                print(format_summary(res), flush=True)

                cur = [v for k, v in res["summary"].items() if v["run_id"] == name]
                row = {"name": name, "vm": a.vm, "split": a.split, "session": s, "run": r, **prm,
                       "dump_bytes": raw_bytes, "stored_bytes": dump_path.stat().st_size,
                       "stored_as": dump_path.name, "keys_planted": len(cur),
                       "keys_found": sum(1 for v in cur if v["hits"]), "artifacts": len(res["hits"]),
                       "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
                with open(out / "runs.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                fails = 0
            except Exception as e:                       # bir çalıştırma bozulursa tüm geceyi kaybetme
                fails += 1
                log(f"[{name}] HATA: {e}")
                if agent is not None:
                    stop_agent(agent)
                diag = guest.diagnose()
                if diag:
                    print("    misafir durumu:\n      " + diag.replace("\n", "\n      "), flush=True)
                guest.cleanup()
                for leftover in (out / "dumps").glob(f"{name}.elf"):
                    leftover.unlink(missing_ok=True)
                with open(out / "runs.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"name": name, "vm": a.vm, "split": a.split, "session": s, "run": r,
                                        **prm, "error": str(e)[-2000:], "guest_diag": diag[-2000:],
                                        "time": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
                if fails >= 3:
                    log("3 hata üst üste: bu oturum bırakılıyor, VM temiz snapshot'tan yeniden açılacak")
                    break
    log("bitti")
    return 0


if __name__ == "__main__":
    sys.exit(main())
