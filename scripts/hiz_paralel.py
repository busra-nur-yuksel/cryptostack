"""E4 devamı: çok çekirdekli tarama hızı.

hiz_olcumu.py ile aynı sanal döküm akışı (test dökümleri art arda) 8 MB'lık parçalara bölünür ve
1, 2, 4, ... işçi süreciyle taranır (Aşama 1 + Aşama 2, çürütme işçide). Her işçi tek çekirdek kullanır
(OMP_NUM_THREADS=1). Ölçülen: duvar saati süresi, MB/s (sıfır olmayan bellek), tek işçiye göre hızlanma,
bulunan anahtar sayısı (tüm işçi sayılarında aynı olmalı).

Kullanım:
  python scripts/hiz_paralel.py --data E:\\cs-data                          (4 GB; 1, 2, 4 işçi)
  python scripts/hiz_paralel.py --data E:\\cs-data --workers 1,2,4,8 --size 16
Çıktı: <data>/model/hiz/hiz_paralel.md, hiz_paralel.json
Not: Ölçüm sırasında bilgisayarda başka ağır iş çalışmamalıdır (E1 vb.), yoksa sonuçlar bozulur.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.scan import Stage1, process_buffer  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402
from hiz_olcumu import GB, chained_stream  # noqa: E402

_S1 = None


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def _init(model_path: str) -> None:
    global _S1
    _S1 = Stage1.load(model_path)


def _work(args):
    phys0, buf, cond, seed = args
    fdecay.apply(buf, cond, np.random.default_rng([seed, phys0]), phys0)
    r = process_buffer(buf, phys0, _S1)
    return buf.size, int(r.cand_phys.size), {(f.algo, f.key) for f in r.findings}


def jobs(paths, target, cond, seed=0):
    for phys0, buf, _end in chained_stream(paths, target):
        yield phys0, buf.copy(), cond, seed


def measure(paths, model_path, target, cond, n) -> dict:
    T0 = time.time()
    nz = cand = 0
    found = set()
    if n == 1:
        _init(model_path)
        it = map(_work, jobs(paths, target, cond))
        for b, c, f in it:
            nz += b; cand += c; found |= f
    else:
        with ProcessPoolExecutor(n, initializer=_init, initargs=(model_path,)) as ex:
            for b, c, f in ex.map(_work, jobs(paths, target, cond), chunksize=1):
                nz += b; cand += c; found |= f
    wall = time.time() - T0
    return {"workers": n, "size_GB": target / GB, "condition": cond, "seconds": round(wall, 1),
            "nonzero_MB": round(nz / 2**20, 1), "MBps_nonzero": round(nz / 2**20 / wall, 2),
            "MBps_dump": round(target / 2**20 / wall, 2), "candidates": cand, "keys_found": len(found)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--size", type=float, default=4.0, help="GB")
    ap.add_argument("--workers", default="1,2,4")
    ap.add_argument("--conditions", default="none,sym:0.03")
    a = ap.parse_args(argv)
    data = Path(a.data)
    model_path = str(a.model or data / "model" / "stage1.joblib")
    rows = [r for r in ds.list_dumps(data) if r["role"] == "test"]
    paths = [data / "dumps" / r["stored_as"] for r in rows]
    out = data / "model" / "hiz"
    out.mkdir(parents=True, exist_ok=True)
    jf = out / "hiz_paralel.json"
    R = json.loads(jf.read_text(encoding="utf-8")) if jf.exists() else {"rows": []}
    done = {(r["workers"], r["size_GB"], r["condition"]) for r in R["rows"]}
    log(f"çekirdek sayısı (os.cpu_count): {os.cpu_count()}")
    for cond in [c for c in a.conditions.split(",") if c]:
        for n in [int(x) for x in a.workers.split(",") if x]:
            if (n, a.size, cond) in done:
                continue
            log(f"{a.size:g} GB, {cond}, {n} işçi ...")
            r = measure(paths, model_path, int(a.size * GB), cond, n)
            R["rows"].append(r)
            jf.write_text(json.dumps(R, indent=1), encoding="utf-8")
            log(f"  {r['seconds'] / 60:.1f} dk, {r['MBps_nonzero']} MB/s (sıfır olmayan), anahtar {r['keys_found']}")
    R["meta"] = {"time": time.strftime("%Y-%m-%d %H:%M"), "cpu_count": os.cpu_count()}
    jf.write_text(json.dumps(R, indent=1), encoding="utf-8")
    L = ["# Çok çekirdekli tarama hızı (E4)", "",
         f"- Tarih: {R['meta']['time']}, mantıksal çekirdek: {R['meta']['cpu_count']}; her işçi tek çekirdek; okuma ana süreçte.",
         "", "| Boyut | Bozulma | İşçi | Süre (dk) | MB/s (sıfır olmayan) | MB/s (döküm) | Hızlanma | Bulunan anahtar |",
         "|---|---|---|---|---|---|---|---|"]
    for r in sorted(R["rows"], key=lambda r: (r["size_GB"], r["condition"], r["workers"])):
        base = next((x for x in R["rows"] if x["workers"] == 1 and x["size_GB"] == r["size_GB"]
                     and x["condition"] == r["condition"]), None)
        sp = f"{base['seconds'] / r['seconds']:.2f}×" if base else "–"
        L.append(f"| {r['size_GB']:g} GB | {r['condition']} | {r['workers']} | {r['seconds'] / 60:.1f} | "
                 f"{r['MBps_nonzero']} | {r['MBps_dump']} | {sp} | {r['keys_found']} |")
    md = "\n".join(L) + "\n"
    (out / "hiz_paralel.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
