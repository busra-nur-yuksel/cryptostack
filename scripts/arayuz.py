"""CryptoStack tanıtım arayüzü (sunum için, tarayıcıda çalışır).

Ek paket gerekmez: Python'un kendi web sunucusunu kullanır ve yalnızca bu bilgisayardan (127.0.0.1)
erişilebilir. Bir döküm seçilir (ya da bilinen anahtarlar ekilmiş küçük bir demo dökümü üretilir), bir
çürüme koşulu seçilir; iki aşamalı tarama çalışır ve sonuçlar adım adım gösterilir:
taranan bellek -> pencere -> Aşama 1 adayı -> Aşama 2'de doğrulanan anahtar, bellek haritası,
bulunan anahtarlar tablosu ve her bulguda çürümüş bellekte düzeltilen bitler.

    python scripts/arayuz.py --model E:\\cs-data\\model\\stage1.joblib --data E:\\cs-data

--data verilirse dumps\\ klasöründeki dökümler listede görünür; labels\\ ya da manifests\\ klasöründe
eşleşen dosya varsa bulunan anahtarlar bilinen (ekilmiş) anahtarlarla karşılaştırılır.
Aynı anda tek tarama çalışır (ağır işler sırayla).
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from cryptostack import scan as sc  # noqa: E402
from cryptostack.crypto import chacha20_state  # noqa: E402
from cryptostack.stage2 import verify as vf  # noqa: E402

CONDITIONS = [
    ("none", "Çürüme yok"),
    ("sym:0.01", "M1 simetrik, %1 bit"),
    ("sym:0.03", "M1 simetrik, %3 bit"),
    ("sym:0.05", "M1 simetrik, %5 bit"),
    ("asym0:0.10", "M2 asimetrik (1→0), %10 bit"),
    ("striped:0.05", "M3 şeritli, %5 bit"),
]
DUMP_EXT = (".elf", ".elf.zst", ".elf.gz", ".raw", ".bin", ".mem", ".lime")
MAP_BINS = 400

ARGS = None
S1_CACHE: dict[str, sc.Stage1] = {}
LOCK = threading.Lock()
JOB: dict = {"state": "idle"}


# ---------------------------------------------------------------- yardımcılar
def stem(p: Path) -> str:
    n = p.name
    for e in (".zst", ".gz"):
        if n.endswith(e):
            n = n[: -len(e)]
    for e in DUMP_EXT:
        if n.endswith(e):
            n = n[: -len(e)]
    return n


def known_keys_for(dump: Path) -> list[dict] | None:
    """Döküme ait bilinen anahtarlar: <veri>/labels/<ad>.json ya da <veri>/manifests/<ad>.json."""
    root = dump.parent.parent
    for sub in ("labels", "manifests"):
        f = root / sub / f"{stem(dump)}.json"
        if f.is_file():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                ks = d.get("keys")
                if ks:
                    out = [{"algo": k["algo"], "key": k["key"], "id": k.get("id", "")} for k in ks]
                    if "hits" in d:          # etiket dosyası: anahtarın bellekte tespit edilebilir yapıları
                        from cryptostack.stage1 import dataset as ds
                        for k in out:
                            k["hits"] = [(h["phys_addr"], h["length"]) for h in d["hits"]
                                         if h["key_id"] == k["id"] and h["variant"] in ds.DETECTABLE]
                    return out
            except Exception:
                pass
    return None


def ram_extent(path: Path) -> tuple[int, int]:
    """(fiziksel adres üst sınırı, toplam bayt) ELF başlıklarından; ham dökümde dosya boyu."""
    with sc._open_stream(path) as f:
        head = sc._read_exact(f, 64)
        if head[:4] == b"\x7fELF" and head[4] == 2:
            e = "<" if head[5] == 1 else ">"
            phoff, = struct.unpack_from(e + "Q", head, 0x20)
            phentsize, phnum = struct.unpack_from(e + "HH", head, 0x36)
            hdr = head + sc._read_exact(f, max(0, phoff + phentsize * phnum - 64))
            hi = tot = 0
            for i in range(phnum):
                p_type, _fl, _off, _va, p_pa, p_filesz = struct.unpack_from(e + "IIQQQQ", hdr, phoff + i * phentsize)
                if p_type == 1 and p_filesz:
                    hi, tot = max(hi, p_pa + p_filesz), tot + p_filesz
            return hi, tot
    n = path.stat().st_size if path.suffix not in (".zst", ".gz") else 0
    return n, n


def list_dumps() -> list[dict]:
    if not ARGS.data:
        return []
    d = Path(ARGS.data) / "dumps"
    if not d.is_dir():
        d = Path(ARGS.data)
    out = []
    for p in sorted(d.iterdir()):
        if p.is_file() and any(p.name.endswith(e) for e in DUMP_EXT):
            out.append({"path": str(p), "name": p.name, "mb": round(p.stat().st_size / 2**20, 1),
                        "known": known_keys_for(p) is not None})
    return out


def get_model(path: str) -> sc.Stage1:
    if path not in S1_CACHE:
        S1_CACHE[path] = sc.Stage1.load(path)
    return S1_CACHE[path]


def make_demo(mb: int, seed: int) -> tuple[Path, list[dict]]:
    import make_demo_data as md
    rng = np.random.default_rng(seed)
    ram = md.fake_ram(mb, rng)
    name = f"demo_{mb}mb_s{seed}"
    keys = md.plant_keys(ram, rng, name)
    out = Path(tempfile.gettempdir()) / "cryptostack-arayuz"
    out.mkdir(exist_ok=True)
    p = out / f"{name}.elf"
    md.elf(p, ram)
    return p, [{"algo": k["algo"], "key": k["key"], "id": k["id"]} for k in keys]


def expected_layout(f: dict) -> np.ndarray | None:
    """Kurtarılan anahtarın bellekte olması gereken bayt düzeni (bulgu adresinden itibaren)."""
    if f["algo"].startswith("aes"):
        dec = f["variant"].startswith("dec")
        t = next(t for t in vf.AES_TYPES if t.algo == f["algo"] and t.dec == dec)
        m = vf._model_layout(np.frombuffer(bytes.fromhex(f["key"]), np.uint8)[None, :], t)[0]
        return vf._bswap(m.copy()) if f["variant"].endswith("_bswap") else m
    if f["algo"] == "chacha20" and "nonce" in f["extra"]:
        key = bytes.fromhex(f["extra"].get("voted_key", f["key"]))
        return np.frombuffer(chacha20_state(key, int(f["extra"]["counter"]), bytes.fromhex(f["extra"]["nonce"])), np.uint8)
    return None


NEAR_MAX = 32


def bit_dist(a: str, b: str) -> int:
    x, y = bytes.fromhex(a), bytes.fromhex(b)
    if len(x) != len(y):
        return 1 << 30
    return int(np.bitwise_count(np.frombuffer(x, np.uint8) ^ np.frombuffer(y, np.uint8)).sum())


def histogram(addrs: np.ndarray, hi: int) -> list[int]:
    if addrs.size == 0 or hi <= 0:
        return [0] * MAP_BINS
    b = np.minimum((addrs.astype(np.float64) / hi * MAP_BINS).astype(np.int64), MAP_BINS - 1)
    return np.bincount(b, minlength=MAP_BINS).tolist()


# ---------------------------------------------------------------- tarama kancaları
# Tarama koduna dokunmadan: (1) Aşama 2 bulgularının çürümüş bellekteki baytları tarama sırasında alınır
# (ayrı bir okuma geçişi gerekmez); (2) ChaCha20 kopya geçişi (dökümün ikinci kez okunması) ilerleme verir.
_orig_verify_region = sc.verify_region
_orig_decayed_chunks = sc.decayed_chunks


def _verify_region_obs(buf, base_phys, windows, *a, **k):
    fs = _orig_verify_region(buf, base_phys, windows, *a, **k)
    for f in fs:
        o = f.phys_addr - base_phys
        if 0 <= o and o + f.length <= buf.size:
            f.extra["_observed"] = buf[o:o + f.length].tobytes().hex()
    return fs


def _decayed_chunks_prog(*a, **k):
    J = JOB
    J["pass"] = J.get("pass", 0) + 1
    if J["pass"] >= 2:
        J.update(done_bytes=0, phase="2/2 · ChaCha20 anahtar kopyaları aranıyor (döküm ikinci kez okunuyor)")
    n = 0
    limit = J.get("limit_bytes") or 0
    for item in _orig_decayed_chunks(*a, **k):
        if J["pass"] >= 2 and limit and item[0] >= J.get("phys_reached", 0):
            return
        yield item
        n += item[3]
        if J["pass"] == 1:
            J["phys_reached"] = item[0] + item[3]
            if limit and n >= limit:          # hızlı gösterim: yalnızca dökümün başı
                return
        else:
            J["done_bytes"] = n


_orig_iter_page_runs = sc.iter_page_runs
AROUND = 128 << 10           # hızlı gösterim: her bilinen yapının iki yanında taranan bellek
AROUND_CHUNK = 256 << 10


def _iter_page_runs_regions(path, chunk=sc.CHUNK):
    """Hızlı gösterim kipinde yalnızca JOB['regions'] ile kesişen parçalar verilir. Çürüme fiziksel adresle
    tohumlandığından bu bölgelerdeki bellek, tam taramadakiyle bit bit aynı çürür."""
    regs = JOB.get("regions")
    if not regs:
        yield from _orig_iter_page_runs(path, chunk)
        return
    for phys0, buf, final in _orig_iter_page_runs(path, AROUND_CHUNK):
        lo, hi = phys0, phys0 + buf.size
        JOB["done_bytes"] = hi
        if any(a < hi and lo < b for a, b in regs):
            yield phys0, buf, final


sc.iter_page_runs = _iter_page_runs_regions
sc.verify_region = _verify_region_obs
sc.decayed_chunks = _decayed_chunks_prog


# ---------------------------------------------------------------- tarama işi
def run_job(req: dict) -> None:
    J = JOB
    try:
        model = req.get("model") or ARGS.model
        J.update(phase="Aşama 1 modeli yükleniyor")
        s1 = get_model(model)
        cond = req.get("condition", "none")
        seed = int(req.get("seed", 0))
        if req.get("source") == "demo":
            mb = max(4, min(256, int(req.get("mb", 16))))
            J.update(phase=f"{mb} MB demo dökümü üretiliyor (bilinen anahtarlar ekiliyor)")
            path, known = make_demo(mb, int(req.get("demo_seed", 7)))
        else:
            path = Path(req["path"].strip().strip('"'))
            if not path.is_file():
                raise FileNotFoundError(f"Dosya bulunamadı: {path}")
            known = known_keys_for(path)
        hi, total = ram_extent(path)
        limit = max(0, int(req.get("limit_mb") or 0)) << 20
        if limit and total and limit >= total:
            limit = 0
        J["limit_bytes"] = limit
        if limit:
            total = limit
        regions = None
        if req.get("around") and known and any(k.get("hits") for k in known):
            hs = sorted((max(0, a - AROUND), a + n + AROUND) for k in known for a, n in k.get("hits", []))
            regions = [list(hs[0])]
            for a, b in hs[1:]:
                if a <= regions[-1][1]:
                    regions[-1][1] = max(regions[-1][1], b)
                else:
                    regions.append([a, b])
            J["limit_bytes"] = limit = 0
            total = hi                          # ilerleme: dökümde okunan fiziksel konum
        elif req.get("around"):
            raise ValueError("Bu döküm için bilinen anahtar konumları (labels\\<ad>.json) yok; 'İlk 64 MB' seçeneğini kullanın.")
        J["regions"] = regions
        J.update(dump=str(path), dump_name=path.name, total_bytes=total, phys_hi=hi, done_bytes=0,
                 phase="1/2 · Aşama 1 (HistGradientBoosting) + Aşama 2 (FIPS-197 / ChaCha20 doğrulama)", **{"pass": 0})
        t0 = time.time()

        def prog(n):
            if not regions:
                J["done_bytes"] = n
            J["elapsed"] = time.time() - t0

        r = sc.scan_dump(path, s1, [cond], seed=seed, progress=prog)[cond]
        scan_s = time.time() - t0
        if limit:
            hi = J.get("phys_reached", hi)
        fs = sc.findings_json(r["findings"])
        for g in r.get("chacha_groups", []):
            g.pop("post", None)
        for f in fs:
            f["observed"] = f["extra"].pop("_observed", None)
        for f in fs:
            exp = expected_layout(f)
            f["expected"] = exp.tobytes().hex() if exp is not None else None
        # bilinen anahtarlarla eşleştir
        found = {(f["algo"], f["key"]) for f in fs} | {(f["algo"], f["extra"]["voted_key"]) for f in fs if "voted_key" in f["extra"]}
        found |= {("chacha20", g["key"]) for g in r.get("chacha_groups", [])}
        known_out = 0
        if known and all("hits" in k for k in known):
            # yalnızca taranan bölgede tespit edilebilir yapısı olan anahtarlar paydaya girer
            lim = hi if limit else float("inf")
            keep = [k for k in known if any(a + n <= lim for a, n in k["hits"])]
            known_out = sum(1 for k in known if k["hits"]) - len(keep)
            known = keep
            for k in known:
                k.pop("hits", None)
        kset = {(k["algo"], k["key"]) for k in known} if known else set()
        for f in fs:
            f["match"] = ((f["algo"], f["key"]) in kset or (f["algo"], f["extra"].get("voted_key")) in kset) if known else None
            f["near_bits"] = None
            if known and not f["match"]:
                # tek kopyadan ChaCha20: anahtar bitleri düzeltilemez; bilinen anahtara bit uzaklığı gösterilir
                d = [bit_dist(f["extra"].get("voted_key", f["key"]), k["key"]) for k in known if k["algo"] == f["algo"]]
                if d and min(d) <= NEAR_MAX:
                    f["near_bits"] = min(d)
        if known:
            for k in known:
                k["recovered"] = (k["algo"], k["key"]) in found
                near = [f["near_bits"] for f in fs if f["near_bits"] is not None and f["algo"] == k["algo"]
                        and bit_dist(f["extra"].get("voted_key", f["key"]), k["key"]) == f["near_bits"]]
                k["near_bits"] = None if k["recovered"] or not near else min(near)
        uniq = {}
        for f in fs:
            uniq.setdefault((f["algo"], f["extra"].get("voted_key", f["key"])), []).append(f)
        J.update(state="done", phase="Bitti", result={
            "condition": cond, "condition_label": dict(CONDITIONS).get(cond, cond),
            "nonzero_mb": round(r["nonzero_bytes"] / 2**20, 1), "windows": int(r["windows"]),
            "candidates": int(r["cand_phys"].size), "findings": fs, "unique_keys": len(uniq),
            "chacha_groups": r.get("chacha_groups", []), "known": known,
            "seconds": round(scan_s, 2), "mb_s": round(r["nonzero_bytes"] / 2**20 / max(scan_s, 1e-6), 1),
            "threshold": s1.thr, "phys_hi": hi, "limited": bool(limit), "known_out": known_out,
            "regions": regions, "region_mb": round(sum(b - a for a, b in regions) / 2**20, 1) if regions else None,
            "total_mb": round(total / 2**20) if total else None,
            "map_cand": histogram(r["cand_phys"], hi),
        })
    except Exception as e:
        J.update(state="error", phase="Hata", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc())


# ---------------------------------------------------------------- web sunucusu
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)).encode(),
                   "application/json; charset=utf-8")

    def do_GET(self):
        u = urlparse(self.path).path
        if u == "/":
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif u == "/api/config":
            self._json({"model": ARGS.model, "data": ARGS.data, "dumps": list_dumps(),
                        "conditions": CONDITIONS, "model_ok": bool(ARGS.model) and Path(ARGS.model).is_file()})
        elif u == "/api/status":
            self._json({k: v for k, v in JOB.items() if k != "trace"})
        else:
            self._send(404, b"yok", "text/plain")

    def do_POST(self):
        if urlparse(self.path).path != "/api/scan":
            return self._send(404, b"yok", "text/plain")
        if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{ARGS.port}", f"http://localhost:{ARGS.port}"):
            return self._json({"error": "izin yok"}, 403)
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        with LOCK:
            if JOB.get("state") == "running":
                return self._json({"error": "Bir tarama zaten çalışıyor."}, 409)
            JOB.clear()
            JOB.update(state="running", phase="Başlıyor", started=time.time())
        threading.Thread(target=run_job, args=(req,), daemon=True).start()
        self._json({"ok": True})


PAGE = r"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><title>CryptoStack — Anahtar Kurtarma</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#0f1420;--card:#171e2e;--line:#283248;--tx:#e6eaf2;--mut:#8f9ab0;--acc:#4f9dff;--ok:#3ecf8e;--bad:#ff6b6b;--warn:#f5b94a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.45 "Segoe UI",system-ui,sans-serif}
header{padding:22px 32px 10px}h1{margin:0;font-size:26px}h1 b{color:var(--acc)}.sub{color:var(--mut);margin-top:4px}
main{padding:10px 32px 40px;display:grid;grid-template-columns:340px 1fr;gap:20px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.card h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:0 0 12px}
label{display:block;font-size:13px;color:var(--mut);margin:10px 0 4px}
input,select{width:100%;background:#0c111b;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:inherit}
.seg{display:flex;gap:6px}.seg button{flex:1;background:#0c111b;color:var(--mut);border:1px solid var(--line);border-radius:8px;padding:8px;cursor:pointer;font:inherit}
.seg button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.go{margin-top:16px;width:100%;background:var(--acc);color:#fff;border:0;border-radius:10px;padding:12px;font-size:16px;font-weight:600;cursor:pointer}
.go:disabled{opacity:.5;cursor:wait}.row{display:flex;gap:8px}.row>div{flex:1}
.hint{font-size:12px;color:var(--mut);margin-top:6px}
.pipe{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.st{background:#0c111b;border:1px solid var(--line);border-radius:10px;padding:14px;position:relative}
.st .n{font-size:28px;font-weight:700}.st .l{color:var(--mut);font-size:13px}.st .s{color:var(--mut);font-size:12px;margin-top:4px}
.st.k .n{color:var(--ok)}
.st:not(:last-child)::after{content:"›";position:absolute;right:-11px;top:34%;color:var(--mut);font-size:22px}
.bar{height:8px;background:#0c111b;border-radius:4px;overflow:hidden;margin:10px 0}.bar i{display:block;height:100%;background:var(--acc);width:0;transition:width .3s}
.phase{color:var(--mut);font-size:14px}
canvas{width:100%;height:70px;display:block;background:#0c111b;border-radius:8px}
.legend{display:flex;gap:16px;font-size:12px;color:var(--mut);margin-top:6px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
table{width:100%;border-collapse:collapse;font-size:13px}th{color:var(--mut);font-weight:500;text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:7px 8px;border-bottom:1px solid #1e2638;vertical-align:top}tr.f{cursor:pointer}tr.f:hover,tr.sel{background:#1d2741}
.mono{font-family:Consolas,"Cascadia Mono",monospace;font-size:12.5px;word-break:break-all}
.tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;background:#24304a}
.aes128{background:#21406b}.aes256{background:#3a2f6b}.chacha20{background:#5a3a1e}
.ok{color:var(--ok)}.bad{color:var(--bad)}.mut{color:var(--mut)}
.grid{display:grid;grid-template-columns:repeat(16,auto);gap:3px;justify-content:start;margin-top:8px}
.grid span{font-family:Consolas,monospace;font-size:12px;padding:2px 4px;border-radius:3px;background:#0c111b}
.grid span.fx{background:#5c1f27;color:#ffd0d0}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.err{color:var(--bad);white-space:pre-wrap}
#res{display:none}.empty{color:var(--mut);padding:30px;text-align:center}
</style></head><body>
<header><h1><b>CryptoStack</b> — bozulmuş RAM dökümünden AES / ChaCha20 anahtar kurtarma</h1>
<div class="sub">Aşama 1: 256 baytlık pencerelerde öznitelik + HistGradientBoosting ile aday tespiti · Aşama 2: hata yayılımsız yerel FIPS-197 ve ChaCha20 durum doğrulaması</div></header>
<main>
<section>
 <div class="card">
  <h2>1 · Bellek dökümü</h2>
  <div class="seg" id="src"><button data-v="demo" class="on">Demo dökümü</button><button data-v="file">Dosyadan</button></div>
  <div id="srcDemo"><div class="row"><div><label>Boyut (MB)</label><select id="mb"><option>16</option><option selected>32</option><option>64</option><option>128</option></select></div>
   <div><label>Demo tohumu</label><input id="dseed" type="number" value="7"></div></div>
   <div class="hint">Sahte RAM üretilir ve içine bilinen AES-128/256 ve ChaCha20 anahtar yapıları ekilir; sonuçlar bu anahtarlarla karşılaştırılır.</div></div>
  <div id="srcFile" style="display:none"><label id="dlLab">Veri klasöründeki dökümler</label><select id="dlist"></select>
   <label>ya da dosya yolu (.elf, .elf.zst, .elf.gz, ham)</label><input id="path" placeholder="E:\cs-data\dumps\...elf.zst">
   <label>Taranacak bölüm</label><select id="lim"><option value="around" selected>Hızlı gösterim: yalnızca bilinen anahtarların çevresi (saniyeler)</option><option value="64">İlk 64 MB (~15-20 sn)</option><option value="256">İlk 256 MB (hızlı gösterim, ~1-2 dk)</option><option value="512">İlk 512 MB</option><option value="0">Dökümün tamamı (1 GB ≈ 5 dk)</option></select>
   <div class="hint">Tarama tek çekirdekte saniyede yaklaşık 3-5 MB bellek işler (yöntemin ölçülen hızı). Hızlı gösterim, labels\ dosyasındaki anahtar konumlarının ±128 KB çevresini tarar; dökümün yalnızca küçük bir parçasıdır ve gerçek bir incelemede anahtarın yeri önceden bilinmez.</div></div>
 </div>
 <div class="card" style="margin-top:14px">
  <h2>2 · Bit çürümesi (benzetim)</h2>
  <label>Çürüme modeli</label><select id="cond"></select>
  <label>Çürüme tohumu</label><input id="seed" type="number" value="0">
  <label>Aşama 1 modeli</label><input id="model">
  <button class="go" id="go">Taramayı başlat</button>
  <div class="bar"><i id="pb"></i></div><div class="phase" id="phase">Hazır.</div>
 </div>
</section>
<section>
 <div class="card" id="empty"><div class="empty">Bir döküm ve çürüme koşulu seçip taramayı başlatın.</div></div>
 <div id="res">
  <div class="card" id="partial" style="display:none;border-color:#f5b94a;color:#f5d28a;margin-bottom:14px"></div>
  <div class="card"><h2>İki aşamalı hat</h2>
   <div class="pipe">
    <div class="st"><div class="n" id="cMB">–</div><div class="l">MB taranan bellek</div><div class="s" id="cSpd"></div></div>
    <div class="st"><div class="n" id="cWin">–</div><div class="l">256 B pencere</div><div class="s">128 B adımla</div></div>
    <div class="st"><div class="n" id="cCand">–</div><div class="l">Aşama 1 adayı (ML)</div><div class="s" id="cCandP"></div></div>
    <div class="st k"><div class="n" id="cKey">–</div><div class="l">farklı anahtar kurtarıldı</div><div class="s" id="cKeyS"></div></div>
   </div>
  </div>
  <div class="card" style="margin-top:14px"><h2>Bellek haritası</h2><canvas id="map" width="1200" height="70"></canvas>
   <div class="legend"><span><i style="background:#4f9dff"></i>Aşama 1 adayları (yoğunluk)</span><span><i style="background:#3ecf8e"></i><span id="mapK">Doğrulanan anahtar yapısı</span></span><span id="mapR"></span></div></div>
  <div class="card" style="margin-top:14px"><h2>Bulunan anahtar yapıları</h2><div class="hint" id="tblH" style="margin:-6px 0 8px"></div><div id="tbl"></div></div>
  <div class="cols" style="margin-top:14px">
   <div class="card"><h2>Seçili bulgu: düzeltilen bitler</h2><div id="bits" class="mut">Tablodan bir satır seçin.</div></div>
   <div class="card"><h2>Bilinen anahtarlarla karşılaştırma</h2><div id="known"></div></div>
  </div>
 </div>
</section></main>
<script>
const $=id=>document.getElementById(id);let src="demo",R=null,timer=null;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=n=>Number(n).toLocaleString("tr-TR");
document.querySelectorAll("#src button").forEach(b=>b.addEventListener("click",()=>{src=b.dataset.v;
 document.querySelectorAll("#src button").forEach(x=>x.classList.toggle("on",x===b));
 $("srcDemo").style.display=src==="demo"?"":"none";$("srcFile").style.display=src==="file"?"":"none";}));
fetch("/api/config").then(r=>r.json()).then(c=>{
 $("model").value=c.model||"";
 c.conditions.forEach(([v,l],i)=>{const o=document.createElement("option");o.value=v;o.textContent=l;if(v==="sym:0.03")o.selected=true;$("cond").appendChild(o);});
 const o0=document.createElement("option");o0.value="";o0.textContent=c.dumps.length?"— seçin —":"(--data verilmedi ya da döküm yok)";$("dlist").appendChild(o0);
 c.dumps.forEach(d=>{const o=document.createElement("option");o.value=d.path;o.textContent=`${d.name} (${d.mb} MB)${d.known?" · bilinen anahtarlar var":""}`;$("dlist").appendChild(o);});
 if(!c.model_ok)$("phase").textContent="Uyarı: model dosyası bulunamadı, yolunu girin.";
 poll();});
$("dlist").addEventListener("change",()=>{if($("dlist").value)$("path").value=$("dlist").value;});
$("go").addEventListener("click",()=>{
 const body={source:src,mb:$("mb").value,demo_seed:$("dseed").value,path:$("path").value,limit_mb:src==="file"&&$("lim").value!=="around"?$("lim").value:0,around:src==="file"&&$("lim").value==="around",condition:$("cond").value,seed:$("seed").value,model:$("model").value};
 if(src==="file"&&!body.path){$("phase").textContent="Bir döküm seçin ya da yol girin.";return;}
 $("go").disabled=true;$("pb").style.width="3%";
 fetch("/api/scan",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}).then(r=>r.json()).then(j=>{if(j.error){$("phase").textContent=j.error;$("go").disabled=false;}else poll();});});
function poll(){clearTimeout(timer);fetch("/api/status").then(r=>r.json()).then(s=>{
 if(s.state==="running"){$("go").disabled=true;let t=s.phase;
  if(s.total_bytes){const f=Math.min(1,s.done_bytes/s.total_bytes);$("pb").style.width=(3+97*f).toFixed(1)+"%";t+=` — ${fmt((s.done_bytes/1048576).toFixed(0))} / ${fmt((s.total_bytes/1048576).toFixed(0))} MB · ${fmt(Math.round((Date.now()/1000-s.started)))} sn`;}
  $("phase").textContent=t;timer=setTimeout(poll,400);}
 else{$("go").disabled=false;
  if(s.state==="done"){$("pb").style.width="100%";$("phase").textContent=`Bitti: ${s.dump_name}`;if(!R||R!==s.result){R=s.result;show(R);}}
  else if(s.state==="error"){$("pb").style.width="0";$("phase").innerHTML='<span class="err">'+esc(s.error)+"</span>";}}});}
function show(r){$("empty").style.display="none";$("res").style.display="block";
 const pa=$("partial");pa.style.display=(r.regions||r.limited)?"":"none";
 if(r.regions)pa.textContent=`Hızlı gösterim: dökümün tamamı değil, yalnızca bilinen anahtar yapılarının çevresindeki ${r.regions.length} bölge (toplam ${r.region_mb} MB) tarandı. Tam tarama 1 GB için yaklaşık 5 dakika sürer.`;
 else if(r.limited)pa.textContent=`Kısmi tarama: dökümün yalnızca ilk ${r.total_mb} MB'ı tarandı.`;
 $("cMB").textContent=fmt(r.nonzero_mb);$("cSpd").textContent=r.regions?`${fmt(r.seconds)} sn (dosyanın okunması dahil)`:`${fmt(r.seconds)} sn · ${fmt(r.mb_s)} MB/sn`;
 $("cWin").textContent=fmt(r.windows);$("cCand").textContent=fmt(r.candidates);
 $("cCandP").textContent=r.windows?`pencerelerin %${(100*r.candidates/r.windows).toLocaleString("tr-TR",{maximumFractionDigits:3})}'i · eşik ${r.threshold.toFixed(3)}`:"";
 $("cKey").textContent=fmt(r.unique_keys);$("cKeyS").textContent=r.findings.length>r.unique_keys?`bellekte ${r.findings.length} yapıda bulundu · ${esc(r.condition_label)}`:`${esc(r.condition_label)}`;
 drawMap(r);table(r);known(r);$("bits").innerHTML='<span class="mut">Tablodan bir satır seçin.</span>';
 if(r.findings.length){const a=r.findings.findIndex(f=>f.algo.startsWith("aes"));pick(a<0?0:a);}}
function drawMap(r){const c=$("map"),g=c.getContext("2d"),W=c.width,H=c.height;g.clearRect(0,0,W,H);
 if(r.regions){g.fillStyle="rgba(245,185,74,.18)";r.regions.forEach(([a,b])=>{const x=a/r.phys_hi*W;g.fillRect(x,0,Math.max(2,(b-a)/r.phys_hi*W),H);});}
 const m=Math.max(1,...r.map_cand),bw=W/r.map_cand.length;
 r.map_cand.forEach((v,i)=>{if(!v)return;const h=8+(H-16)*Math.sqrt(v/m);g.fillStyle="rgba(79,157,255,.55)";g.fillRect(i*bw,H-h,Math.max(1,bw-0.5),h);});
 r.findings.forEach(f=>{const x=f.phys_addr/r.phys_hi*W;g.fillStyle="#3ecf8e";g.fillRect(x-1.5,0,3,H);});
 $("mapR").textContent=`0 – ${(r.phys_hi/1048576).toFixed(0)} MB fiziksel adres${r.limited?" (dökümün yalnızca bu kısmı tarandı)":""}${r.regions?" · sarı: taranan bölgeler":""}`;
 $("mapK").textContent=`Doğrulanan anahtar yapısı (${r.findings.length} yapı = ${r.unique_keys} farklı anahtar)`;}
function vname(v){return {enc:"şifreleme çizelgesi",enc_bswap:"şifreleme çizelgesi (ters bayt sırası)",dec:"çözme çizelgesi",dec_bswap:"çözme çizelgesi (ters bayt sırası)",state:"ChaCha20 durum matrisi"}[v]||v;}
function table(r){if(!r.findings.length){$("tbl").innerHTML='<div class="empty">Doğrulanan anahtar yok.</div>';return;}
 const kid={};r.findings.forEach(f=>{const k=f.algo+(f.extra.voted_key||f.key);if(!(k in kid))kid[k]=Object.keys(kid).length+1;});
 $("tblH").textContent=r.findings.length>r.unique_keys?`Aynı anahtar bellekte birden çok yapı olarak bulunabilir (şifreleme ve çözme çizelgesi, ayrı kopyalar). "Anahtar" sütunu aynı anahtara ait satırları gösterir: ${r.findings.length} yapı, ${r.unique_keys} farklı anahtar.`:"";
 let h='<table><tr><th>#</th><th>Anahtar</th><th>Algoritma</th><th>Kurtarılan anahtar</th><th>Fiziksel adres</th><th>Yapı</th><th>Bit uzaklığı</th>'+(r.known?"<th>Bilinen?</th>":"")+"</tr>";
 r.findings.forEach((f,i)=>{const k=f.extra.voted_key||f.key;
  h+=`<tr class="f" data-i="${i}"><td>${i+1}</td><td><span class="tag" style="background:#1f3b2f;color:#9ff0c8">A${kid[f.algo+k]}</span></td><td><span class="tag ${esc(f.algo)}">${esc(f.algo.toUpperCase().replace("AES","AES-"))}</span></td><td class="mono">${esc(k)}</td><td class="mono">0x${f.phys_addr.toString(16)}</td><td>${esc(vname(f.variant))}${f.extra.copies>1?` · ${f.extra.copies} kopya oylandı`:""}</td><td>%${(100*f.dist_frac).toLocaleString("tr-TR",{maximumFractionDigits:2})}</td>`+
   (r.known?`<td>${f.match?'<span class="ok">✓ eşleşti</span>':f.near_bits!=null?`<span style="color:var(--warn)">≈ ${f.near_bits} bit hatalı</span>`:'<span class="mut">listede yok</span>'}</td>`:"")+"</tr>";});
 $("tbl").innerHTML=h+"</table>";
 document.querySelectorAll("tr.f").forEach(tr=>tr.addEventListener("click",()=>pick(+tr.dataset.i)));}
function pick(i){const f=R.findings[i];document.querySelectorAll("tr.f").forEach(tr=>tr.classList.toggle("sel",+tr.dataset.i===i));
 if(!f.observed||!f.expected){$("bits").innerHTML='<span class="mut">Bu bulgu için bayt görünümü yok.</span>';return;}
 const o=f.observed.match(/../g),e=f.expected.match(/../g);let nb=0,cells="";
 o.forEach((b,j)=>{const x=parseInt(b,16)^parseInt(e[j],16);let c=0,y=x;while(y){c+=y&1;y>>=1;}nb+=c;
  cells+=`<span class="${x?"fx":""}" title="bellekte ${b} → doğru ${e[j]}${x?" ("+c+" bit)":""}">${x?e[j]:b}</span>`;});
 $("bits").innerHTML=`<div><b>${o.length} bayt</b> ${esc(vname(f.variant))} · 0x${f.phys_addr.toString(16)} · <span class="${nb?"bad":"ok"}">${nb} bit</span> çürümüş, ${nb?(f.algo==="chacha20"?"(yalnızca sabit/oy ile düzeltilebilen bölümde)":"kurtarma sırasında düzeltildi"):"bozulma yok"}</div>`+
  `<div class="hint">Kırmızı baytlar çürümüş bellekte farklıydı; gösterilen değer anahtar çizelgesinden hesaplanan doğru değerdir (fareyle üzerine gelin).${f.algo==="chacha20"?" ChaCha20'de anahtar çizelgesi olmadığından tek kopyada anahtar bitleri doğrulanamaz; yalnızca &quot;expand 32-byte k&quot; sabiti ve birden çok kopya varsa çoğunluk oyu düzeltir.":""}</div><div class="grid">${cells}</div>`;}
function known(r){if(!r.known){$("known").innerHTML='<span class="mut">Bu döküm için bilinen anahtar listesi yok (labels/ ya da manifests/ dosyası bulunamadı).</span>';return;}
 const n=r.known.filter(k=>k.recovered).length;
 let h=`<div style="font-size:22px;font-weight:700" class="${n===r.known.length?"ok":""}">${n} / ${r.known.length}</div><div class="mut" style="margin-bottom:8px">${r.limited?"taranan bölgedeki ":""}bilinen anahtar tam kurtarıldı${r.known_out?` · ${r.known_out} anahtar taranmayan bölgede`:""}${r.known.some(k=>k.near_bits!=null)?" · ≈: yer bulundu, bitler tek kopyadan düzeltilemedi":""}</div><table>`;
 r.known.forEach(k=>{h+=`<tr><td><span class="tag ${esc(k.algo)}">${esc(k.algo)}</span></td><td class="mono">${esc(k.key.slice(0,24))}…</td><td>${k.recovered?'<span class="ok">✓</span>':k.near_bits!=null?`<span style="color:var(--warn)">≈ ${k.near_bits} bit</span>`:'<span class="bad">✗</span>'}</td></tr>`;});
 $("known").innerHTML=h+"</table>"+(r.findings.some(f=>!f.match&&f.near_bits==null)?'<div class="hint">Listede olmayan bulgu: bilinen anahtar listesinde olmayan ama doğrulamadan geçen gerçek bir yapı (ör. çekirdeğin kendi ChaCha20 RNG durumu).</div>':"");}
</script></body></html>
"""


def main(argv=None) -> int:
    global ARGS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=r"E:\cs-data\model\stage1.joblib", help="Aşama 1 modeli (stage1.joblib)")
    ap.add_argument("--data", default=None, help=r"veri klasörü (ör. E:\cs-data); dumps\ altındaki dökümler listelenir")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="tarayıcıyı otomatik açma")
    ARGS = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", ARGS.port), H)
    url = f"http://127.0.0.1:{ARGS.port}/"
    print(f"CryptoStack arayüzü: {url}  (durdurmak için Ctrl+C)")
    if not ARGS.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
