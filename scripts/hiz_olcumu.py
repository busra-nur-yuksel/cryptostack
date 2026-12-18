"""H6 / E4: tarama hızı ölçümü.

1) Döküm boyutu (varsayılan 1, 4, 16 GB): test dökümleri art arda eklenerek (fiziksel adresler kaydırılarak)
   istenen büyüklükte tek bir sanal döküm akışı oluşturulur ve CryptoStack baştan sona taranır. Ölçülen:
   toplam süre, okuma+açma (zstd) süresi, Aşama 1 (öznitelik + model) ve Aşama 2 (doğrulama) süreleri, MB/s
   (döküm boyutuna ve sıfır olmayan belleğe göre), aday pencere / MB ve veri azaltma oranı (Aşama 2'ye giden
   bayt / taranan bayt). ChaCha20 kopya araması (ikinci geçiş) burada yoktur; final testteki süreye dahildir.
   --tools ile aynı akışta aeskeyfind / findaes / McLaren yeniden uygulamalarının hızı da ölçülür.
2) Aşama 1 eşiği (varsayılan 0.5 ... 0.99): ilk --sweep-dumps test dökümünde, --sweep-condition çürümesiyle,
   eşiğe göre hız, aday / MB, Aşama 1'in yakaladığı artık ve kurtarılan anahtar (hız-duyarlılık ödünleşimi).

Kullanım:
  python scripts/hiz_olcumu.py --data E:\\cs-data                         (hepsi)
  python scripts/hiz_olcumu.py --data E:\\cs-data --sizes 1 --no-sweep   (hızlı deneme)
Çıktı: <data>/model/hiz/hiz_raporu.md, hiz.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cryptostack import baselines as bl  # noqa: E402
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.scan import Stage1, iter_page_runs, scan_dump  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402
from cryptostack.stage1 import features as feat  # noqa: E402
from cryptostack.stage2.verify import verify_region  # noqa: E402

GB = 1 << 30
BTOOLS = {"aeskeyfind": lambda b: bl.aeskeyfind(b), "findaes": bl.findaes, "mclaren": bl.mclaren}


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def chained_stream(paths: list[Path], target: int):
    """(sanal_fiziksel, tampon, mantıksal_bitiş) - dökümler art arda; target mantıksal bayta ulaşınca durur.
    Döküm listesi biterse baştan devam eder (ayrı adres aralığında)."""
    base, k = 0, 0
    while True:
        p = paths[k % len(paths)]
        end = 0
        for phys0, buf, _final in iter_page_runs(p):
            lo = base + phys0
            if lo >= target:
                return
            if lo + buf.size > target:
                buf = buf[: (target - lo) // 4096 * 4096]
            if buf.size:
                yield lo, buf, lo + buf.size
            end = max(end, phys0 + buf.size)
        base += (end + (2 << 20) - 1) // (2 << 20) * (2 << 20)   # sonraki döküm hemen ardından (2 MB hizalı)
        k += 1


def measure_size(paths, s1, target: int, cond: str, tools: list[str], seed: int = 0) -> dict:
    t_io = t_s1 = t_s2 = t_decay = 0.0
    tt = {t: 0.0 for t in tools}
    nz = cand = keys = 0
    T0 = time.time()
    t_last = time.time()
    found = set()
    for phys0, buf, _end in chained_stream(paths, target):
        t_io += time.time() - t_last
        buf = buf.copy()
        t0 = time.time()
        fdecay.apply(buf, cond, np.random.default_rng([seed, phys0]), phys0)
        t_decay += time.time() - t0
        nz += buf.size
        t0 = time.time()
        starts, F = feat.extract(buf)
        k = np.nonzero(F[:, feat.FEATURE_NAMES.index("zero_frac")] < 1.0)[0]
        p = s1.proba(F[k])
        c = k[p >= s1.thr]
        t_s1 += time.time() - t0
        t0 = time.time()
        if c.size:
            for f in verify_region(buf, phys0, starts[c]):
                found.add((f.algo, f.key))
        t_s2 += time.time() - t0
        cand += int(c.size)
        for t in tools:
            t0 = time.time()
            BTOOLS[t](buf)
            tt[t] += time.time() - t0
        t_last = time.time()
    wall = time.time() - T0 - t_decay - sum(tt.values())
    mb, nzmb = target / 2**20, nz / 2**20
    return {"size_GB": target / GB, "condition": cond, "nonzero_MB": round(nzmb, 1),
            "seconds_total": round(wall, 1), "seconds_io": round(t_io, 1), "seconds_stage1": round(t_s1, 1),
            "seconds_stage2": round(t_s2, 1), "MBps_dump": round(mb / max(wall, 1e-9), 2),
            "MBps_nonzero": round(nzmb / max(t_s1 + t_s2, 1e-9), 2),
            "candidates": cand, "candidates_per_MB": round(cand / max(nzmb, 1e-9), 3),
            "reduction": round(nz / max(cand * feat.WIN, 1), 1), "keys_found": len(found),
            "tools_MBps_nonzero": {t: round(nzmb / max(s, 1e-9), 2) for t, s in tt.items()}}


def threshold_sweep(data, rows, s1, thresholds, cond) -> list[dict]:
    from evaluate_test import evaluate_dump
    out = []
    base = s1.thr
    for thr in thresholds:
        s1.thr = thr
        acc = {"threshold": thr, "seconds": 0.0, "nonzero_MB": 0.0, "candidates": 0, "artifacts": 0,
               "artifacts_stage1": 0, "keys": 0, "keys_recovered": 0}
        for i, row in rows:
            res = scan_dump(data / "dumps" / row["stored_as"], s1, [cond], seed=i, chacha_copies=False)
            ev = evaluate_dump(data, row, res)[cond]
            acc["seconds"] += ev["seconds"]
            acc["nonzero_MB"] += ev["nonzero_MB"]
            acc["candidates"] += ev["candidates"]
            acc["artifacts"] += ev["artifacts_total"]
            acc["artifacts_stage1"] += ev["artifacts_stage1"]
            acc["keys"] += ev["keys_detectable"]
            acc["keys_recovered"] += sum(k["recovered"] for k in ev["keys"] if k["algo"] != "chacha20")
            acc["keys"] -= sum(1 for k in ev["keys"] if k["algo"] == "chacha20")
        acc["MBps"] = round(acc["nonzero_MB"] / max(acc["seconds"], 1e-9), 2)
        acc["candidates_per_MB"] = round(acc["candidates"] / max(acc["nonzero_MB"], 1e-9), 3)
        out.append(acc)
        log(f"eşik {thr}: {acc['MBps']} MB/s, aday/MB {acc['candidates_per_MB']}, artık "
            f"{acc['artifacts_stage1']}/{acc['artifacts']}, AES anahtar {acc['keys_recovered']}/{acc['keys']}")
    s1.thr = base
    return out


def report_md(R: dict) -> str:
    L = ["# Tarama hızı (H6 / E4)", "", f"- Tarih: {R['meta']['time']}, Aşama 1 eşiği {R['meta']['threshold']:.3f}, "
         "tek çekirdek, okuma dahil. ChaCha20 kopya araması (ikinci geçiş) hariç.", ""]
    if R["sizes"]:
        tools = list(R["sizes"][0]["tools_MBps_nonzero"])
        L += ["## Döküm boyutuna göre", "",
              "| Boyut | Bozulma | Süre (dk) | MB/s (döküm) | MB/s (sıfır olmayan) | Okuma (dk) | Aşama 1 (dk) | Aşama 2 (dk) "
              "| Aday / MB | Veri azaltma (kat) | Bulunan anahtar |" + "".join(f" {t} MB/s |" for t in tools),
              "|---|---|---|---|---|---|---|---|---|---|---|" + "---|" * len(tools)]
        for r in R["sizes"]:
            L.append(f"| {r['size_GB']:g} GB | {r['condition']} | {r['seconds_total'] / 60:.1f} | {r['MBps_dump']} | "
                     f"{r['MBps_nonzero']} | {r['seconds_io'] / 60:.1f} | {r['seconds_stage1'] / 60:.1f} | "
                     f"{r['seconds_stage2'] / 60:.1f} | {r['candidates_per_MB']} | {r['reduction']:g} | {r['keys_found']} |"
                     + "".join(f" {r['tools_MBps_nonzero'][t]} |" for t in tools))
        L += ["", "Döküm boyutu = sanal adres aralığı (sıfır sayfalar dahil); sıfır olmayan = gerçekten taranan bellek. "
              "Veri azaltma = taranan bayt / Aşama 2'ye giden bayt.", ""]
    if R["sweep"]:
        L += [f"## Aşama 1 eşiğine göre ({R['meta']['sweep_dumps']} döküm, {R['meta']['sweep_condition']})", "",
              "| Eşik | MB/s | Aday / MB | Aşama 1'in yakaladığı artık | Kurtarılan AES anahtarı |", "|---|---|---|---|---|"]
        for r in R["sweep"]:
            L.append(f"| {r['threshold']:g} | {r['MBps']} | {r['candidates_per_MB']} | {r['artifacts_stage1']} / "
                     f"{r['artifacts']} | {r['keys_recovered']} / {r['keys']} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--sizes", default="1,4,16", help="GB, virgülle")
    ap.add_argument("--size-conditions", default="none,sym:0.03")
    ap.add_argument("--tools", default="", help="aynı akışta ölçülecek araçlar: aeskeyfind,findaes,mclaren")
    ap.add_argument("--thresholds", default="0.5,0.7,0.8,0.9,0.95,0.99")
    ap.add_argument("--sweep-dumps", type=int, default=5)
    ap.add_argument("--sweep-condition", default="sym:0.01")
    ap.add_argument("--no-sweep", action="store_true")
    a = ap.parse_args(argv)
    data = Path(a.data)
    s1 = Stage1.load(a.model or data / "model" / "stage1.joblib")
    rows = [r for r in ds.list_dumps(data) if r["role"] == "test"]
    paths = [data / "dumps" / r["stored_as"] for r in rows]
    out = data / "model" / "hiz"
    out.mkdir(parents=True, exist_ok=True)
    R = {"meta": {"time": time.strftime("%Y-%m-%d %H:%M"), "threshold": s1.thr, "sweep_dumps": a.sweep_dumps,
                  "sweep_condition": a.sweep_condition}, "sizes": [], "sweep": []}
    prev = out / "hiz.json"
    if prev.exists():                                   # yarıda kalan ölçümü sürdür
        old = json.loads(prev.read_text(encoding="utf-8"))
        R["sizes"] = old.get("sizes", [])
    done = {(r["size_GB"], r["condition"]) for r in R["sizes"]}
    tools = [t for t in a.tools.split(",") if t]
    for g in [float(x) for x in a.sizes.split(",") if x]:
        for cond in [c for c in a.size_conditions.split(",") if c]:
            if (g, cond) in done:
                continue
            log(f"boyut {g:g} GB, {cond} ...")
            r = measure_size(paths, s1, int(g * GB), cond, tools)
            R["sizes"].append(r)
            log(f"  {r['seconds_total'] / 60:.1f} dk, {r['MBps_dump']} MB/s (döküm), aday/MB {r['candidates_per_MB']}")
            prev.write_text(json.dumps(R, indent=1), encoding="utf-8")
    if not a.no_sweep:
        R["sweep"] = threshold_sweep(data, list(enumerate(rows))[: a.sweep_dumps], s1,
                                     [float(x) for x in a.thresholds.split(",")], a.sweep_condition)
    prev.write_text(json.dumps(R, indent=1), encoding="utf-8")
    md = report_md(R)
    (out / "hiz_raporu.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
