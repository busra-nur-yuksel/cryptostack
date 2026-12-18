"""E1: tam bozulma–duyarlılık eğrisi (%0–35, dört bozulma modeli, 5 tohum).

Final test dökümlerinden (yalnızca gerçek anahtarlar) her anahtar izinin çevresi (±16 KB) ve döküm başına
rastgele seçilmiş sıfır olmayan arka plan sayfaları (varsayılan 2 MB) bir kez çıkarılıp önbelleğe alınır.
Sonra her (döküm, tohum) için tüm koşullar uygulanır ve Aşama 1 + Aşama 2 ile aeskeyfind (karşılaştırma)
çalıştırılır. Bozulma modelleri:
    sym      M1 simetrik bit dönmesi
    asym0    M2 asimetrik (bitler 0'a düşer; ters yön 0,001)
    striped  M3 şeritli taban durumu (512 B)
    ow       M4 kısmi üzerine yazma: baytların P oranı 4–64 baytlık rastgele aralıklarda rastgele veriyle değişir
             (eğitimde hiç kullanılmadı)
Ölçülen: Aşama 1'in yakaladığı iz oranı, kurtarılan AES anahtarı, tek kopyadan tam bulunan ChaCha20 anahtarı
(doğrulayıcısız), yanlış AES anahtarı, aday/MB; aeskeyfind'in bulduğu AES anahtarı.

Kullanım:
  python experiments/e1_bozulma_egrisi.py --data E:\\cs-data                 (tümü, kaldığı yerden sürer)
  python experiments/e1_bozulma_egrisi.py --data E:\\cs-data --hizli         (deneme: 3 döküm, 1 tohum)
Çıktı: <data>/model/e1/e1_raporu.md, e1.json, e1_bozulma_egrisi.png
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")        # işçi başına tek çekirdek

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from cryptostack import baselines as bl  # noqa: E402
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.scan import Stage1, iter_page_runs, process_buffer  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402

RATES = [0.005, 0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35]
MODELS = ["sym", "asym0", "striped", "ow"]
MNAME = {"sym": "M1 simetrik", "asym0": "M2 asimetrik", "striped": "M3 şeritli", "ow": "M4 üzerine yazma"}
CTX = 16 << 10
PAGE = 4096


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ------------------------------------------------------------------ önbellek: iz çevresi + arka plan
def prepare(data: Path, row: dict, cache: Path, bg_bytes: int) -> Path:
    out = cache / f"{row['name']}.npz"
    if out.exists():
        return out
    lab = json.loads((data / "labels" / f"{row['name']}.json").read_text(encoding="utf-8"))
    hits = [h for h in lab["hits"] if h["variant"] in ds.DETECTABLE]
    want = []
    for h in hits:
        lo = max(0, (h["phys_addr"] - CTX) // PAGE * PAGE)
        hi = (h["phys_addr"] + h["length"] + CTX + PAGE - 1) // PAGE * PAGE
        want.append((lo, hi))
    want.sort()
    merged = []
    for lo, hi in want:
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    rng = np.random.default_rng(zlib.crc32(row["name"].encode()))
    nz_pages = 0
    for p0, buf, _f in iter_page_runs(data / "dumps" / row["stored_as"]):
        nz_pages += buf.size // PAGE
    q = min(1.0, bg_bytes / max(nz_pages * PAGE, 1))
    segs: dict[int, np.ndarray] = {}
    bg = 0
    for p0, buf, _f in iter_page_runs(data / "dumps" / row["stored_as"]):
        n = buf.size // PAGE
        for lo, hi in merged:                       # iz çevreleri
            a, b = max(lo, p0), min(hi, p0 + n * PAGE)
            if a < b:
                segs[a] = buf[a - p0:b - p0].copy()
        if bg < bg_bytes:                           # arka plan: 64 KB'lık rastgele bloklar
            for k in range(0, n, 16):
                if rng.random() < q:
                    a = p0 + k * PAGE
                    blk = buf[k * PAGE:min(n, k + 16) * PAGE]
                    if blk.any() and not any(lo - 65536 < a < hi for lo, hi in merged):
                        segs[a] = blk.copy()
                        bg += blk.size
    # örtüşen parçaları birleştir
    items = sorted(segs.items())
    fused: list[tuple[int, np.ndarray]] = []
    for a, b in items:
        if fused and a < fused[-1][0] + fused[-1][1].size:
            pa, pb = fused[-1]
            end = max(pa + pb.size, a + b.size)
            nb = np.zeros(end - pa, np.uint8)
            nb[:pb.size] = pb
            nb[a - pa:a - pa + b.size] = b
            fused[-1] = (pa, nb)
        else:
            fused.append((a, b))
    np.savez_compressed(out, phys=np.array([a for a, _ in fused], np.int64),
                        lens=np.array([b.size for _, b in fused], np.int64),
                        blob=np.concatenate([b for _, b in fused]) if fused else np.zeros(0, np.uint8),
                        meta=json.dumps({"hits": hits, "keys": lab["keys"], "bg_bytes": bg}))
    return out


def load_cache(p: Path):
    z = np.load(p, allow_pickle=False)
    segs, off = [], 0
    for a, n in zip(z["phys"], z["lens"]):
        segs.append((int(a), z["blob"][off:off + n]))
        off += n
    return segs, json.loads(str(z["meta"]))


# ------------------------------------------------------------------ bozulma
def overwrite(buf: np.ndarray, frac: float, rng: np.random.Generator) -> None:
    target = int(round(frac * buf.size))
    if target <= 0:
        return
    k = max(1, target // 34 + 8)
    runs = rng.integers(4, 65, k)
    while runs.sum() < target:
        runs = np.concatenate([runs, rng.integers(4, 65, k)])
    runs = runs[: np.searchsorted(np.cumsum(runs), target) + 1]
    starts = rng.integers(0, max(1, buf.size - 64), runs.size)
    fill = rng.integers(0, 256, int(runs.sum()), dtype=np.uint8)
    o = 0
    for s, r in zip(starts, runs):
        r = int(min(r, buf.size - s))
        buf[s:s + r] = fill[o:o + r]
        o += r


def apply(buf: np.ndarray, model: str, rate: float, rng: np.random.Generator, phys0: int) -> None:
    if model == "none" or rate <= 0:
        return
    if model == "ow":
        overwrite(buf, rate, rng)
    else:
        fdecay.apply(buf, f"{model}:{rate}", rng, phys0)


# ------------------------------------------------------------------ bir (döküm, tohum) işi
_S1 = None


def _init(model_path: str) -> None:
    global _S1
    _S1 = Stage1.load(model_path)


def run_job(job: dict) -> dict:
    segs, meta = load_cache(Path(job["cache"]))
    hits, keys = meta["hits"], {k["id"]: k for k in meta["keys"]}
    det_ids = sorted({h["key_id"] for h in hits})
    truth = {(keys[i]["algo"], keys[i]["key"]) for i in det_ids}
    nbytes = sum(b.size for _, b in segs)
    res = {}
    ref = None
    for model, rate in job["conds"]:
        cname = "none" if model == "none" else f"{model}:{rate:g}"
        rng = np.random.default_rng([job["seed"], zlib.crc32(cname.encode())])
        cand, found, akf = [], set(), set()
        t0 = time.time()
        for p0, raw in segs:
            buf = raw.copy()
            apply(buf, model, rate, rng, p0)
            r = process_buffer(buf, p0, _S1)
            cand.append(r.cand_phys)
            found |= {(f.algo, f.key) for f in r.findings}
            found |= {(f.algo, f.extra["voted_key"]) for f in r.findings if "voted_key" in f.extra}
            if job["aeskeyfind"]:
                for _off, _algo, khex in bl.aeskeyfind(buf):
                    akf.add(khex)
        secs = time.time() - t0
        cand = np.concatenate(cand) if cand else np.zeros(0, np.int64)
        art = [bool(np.any((cand + 256 > h["phys_addr"]) & (cand < h["phys_addr"] + h["length"]))) for h in hits]
        aes_ids = [i for i in det_ids if keys[i]["algo"] != "chacha20"]
        ch_ids = [i for i in det_ids if keys[i]["algo"] == "chacha20"]
        if model == "none":
            ref = {k for k in found if k[0] != "chacha20"}
        allowed = truth | (ref or set())
        wrong = [k for k in found if k[0] != "chacha20" and k not in allowed]
        akf_keys = {k.lower() for k in akf}
        res[cname] = {
            "artifacts": len(art), "artifacts_stage1": int(sum(art)),
            "aes_keys": len(aes_ids), "aes_recovered": sum((keys[i]["algo"], keys[i]["key"]) in found for i in aes_ids),
            "chacha_keys": len(ch_ids),
            "chacha_exact": sum(("chacha20", keys[i]["key"]) in found for i in ch_ids),
            "aeskeyfind_recovered": sum(keys[i]["key"].lower() in akf_keys for i in aes_ids) if job["aeskeyfind"] else None,
            "wrong_aes": len(wrong), "candidates": int(cand.size), "MB": nbytes / 2**20, "seconds": secs}
    return {"dump": job["dump"], "seed": job["seed"], "res": res}


# ------------------------------------------------------------------ özet, rapor, grafik
def summarize(parts: list[dict]) -> dict:
    by: dict[str, dict] = {}
    for p in parts:
        for c, r in p["res"].items():
            s = by.setdefault(c, {"seeds": {}})
            t = s["seeds"].setdefault(p["seed"], {k: 0 for k in r if r[k] is not None})
            for k, v in r.items():
                if v is not None:
                    t[k] += v
    out = {}
    for c, s in by.items():
        seeds = list(s["seeds"].values())
        def pct(a, b):
            v = [100 * x[a] / x[b] for x in seeds if x[b]]
            return (float(np.mean(v)), float(np.min(v)), float(np.max(v))) if v else (None, None, None)
        tot = {k: sum(x[k] for x in seeds) for k in seeds[0]}
        out[c] = {"n_seeds": len(seeds), "stage1": pct("artifacts_stage1", "artifacts"),
                  "aes": pct("aes_recovered", "aes_keys"), "chacha_exact": pct("chacha_exact", "chacha_keys"),
                  "aeskeyfind": pct("aeskeyfind_recovered", "aes_keys") if "aeskeyfind_recovered" in tot else (None,) * 3,
                  "wrong_aes": tot["wrong_aes"], "cand_per_MB": tot["candidates"] / max(tot["MB"], 1e-9),
                  "MB_per_seed": tot["MB"] / len(seeds), "aes_keys": seeds[0]["aes_keys"],
                  "chacha_keys": seeds[0]["chacha_keys"], "artifacts": seeds[0]["artifacts"]}
    return out


def f1(x) -> str:
    return "–" if x is None else f"{x:.1f}"


def report_md(S: dict, meta: dict) -> str:
    n0 = S.get("none", next(iter(S.values())))
    L = ["# E1: Bozulma oranına göre tespit ve kurtarma", "",
         f"- Tarih: {meta['time']}; {meta['dumps']} bağımsız test dökümü, tohum: {meta['seeds']}; "
         f"{n0['aes_keys']} AES anahtarı, {n0['chacha_keys']} ChaCha20 anahtarı, {n0['artifacts']} iz; "
         f"döküm başına ~{n0['MB_per_seed'] / max(meta['dumps'], 1):.1f} MB (iz çevresi ±16 KB + rastgele arka plan).",
         "- Değerler tohumlar arası ortalama %; köşeli parantezde en düşük–en yüksek. ChaCha20: tek kopyadan, "
         "doğrulayıcısız tam anahtar (kopya araması ve doğrulayıcı bu deneyde yok, bkz. E7).", ""]
    for m in MODELS:
        L += [f"## {MNAME[m]}", "",
              "| Oran % | Aşama 1 iz % | AES kurtarma % | aeskeyfind % | ChaCha20 tam % | Yanlış AES | Aday / MB |",
              "|---|---|---|---|---|---|---|"]
        for r in [0.0] + RATES:
            c = "none" if r == 0 else f"{m}:{r:g}"
            if c not in S:
                continue
            s = S[c]
            def cell(t):
                return f"{f1(t[0])} [{f1(t[1])}–{f1(t[2])}]" if t[0] is not None and s["n_seeds"] > 1 else f1(t[0])
            L.append(f"| {100 * r:g} | {cell(s['stage1'])} | {cell(s['aes'])} | {cell(s['aeskeyfind'])} | "
                     f"{cell(s['chacha_exact'])} | {s['wrong_aes']} | {s['cand_per_MB']:.2f} |")
        L.append("")
    return "\n".join(L) + "\n"


def plot(S: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    series = [("stage1", "Aşama 1 iz tespiti", "#257de0"), ("aes", "CryptoStack AES kurtarma", "#00b894"),
              ("aeskeyfind", "aeskeyfind AES", "#f47230"), ("chacha_exact", "ChaCha20 tek kopya (doğrulayıcısız)", "#6a4ce2")]
    fig, axs = plt.subplots(1, 4, figsize=(16, 4.2), sharey=True)
    for ax, m in zip(axs, MODELS):
        xs = [0.0] + RATES
        for key, lab, col in series:
            pts = [(100 * r, S["none" if r == 0 else f"{m}:{r:g}"][key]) for r in xs
                   if ("none" if r == 0 else f"{m}:{r:g}") in S]
            pts = [(x, t) for x, t in pts if t[0] is not None]
            if not pts:
                continue
            x = [p[0] for p in pts]
            ax.plot(x, [p[1][0] for p in pts], "-o", ms=3, lw=2, color=col, label=lab)
            ax.fill_between(x, [p[1][1] for p in pts], [p[1][2] for p in pts], color=col, alpha=0.15, lw=0)
        ax.set_title(MNAME[m])
        ax.set_xlabel("Bozulma oranı (%)")
        ax.grid(alpha=0.3)
        ax.set_ylim(-3, 103)
    axs[0].set_ylabel("Oran (%)")
    h, lab = axs[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, frameon=False)
    fig.suptitle("E1: Bozulma oranına göre tespit ve kurtarma (bağımsız test dökümleri)")
    fig.tight_layout(rect=(0, 0.08, 1, 0.95))
    fig.savefig(path, dpi=160)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--bg-mb", type=float, default=2.0, help="döküm başına arka plan (MB)")
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--no-aeskeyfind", action="store_true")
    ap.add_argument("--hizli", action="store_true", help="deneme: 3 döküm, 1 tohum")
    a = ap.parse_args(argv)
    data = Path(a.data)
    model_path = str(a.model or data / "model" / "stage1.joblib")
    out = data / "model" / "e1"
    cache = out / "onbellek"
    parts_dir = out / ("parcalar_hizli" if a.hizli else "parcalar")
    cache.mkdir(parents=True, exist_ok=True)
    parts_dir.mkdir(parents=True, exist_ok=True)
    rows = [r for r in ds.list_dumps(data) if r["role"] == "test"]
    seeds = 1 if a.hizli else a.seeds
    if a.hizli:
        rows = rows[:3]
    log(f"{len(rows)} test dökümü hazırlanıyor (ilk seferde dökümler bir kez okunur) ...")
    for i, row in enumerate(rows, 1):
        prepare(data, row, cache, int(a.bg_mb * 2**20))
        if i % 5 == 0 or i == len(rows):
            log(f"  önbellek {i}/{len(rows)}")
    models = [m for m in a.models.split(",") if m]
    conds = [("none", 0.0)] + [(m, r) for m in models for r in RATES]
    jobs = []
    for row in rows:
        for s in range(seeds):
            pf = parts_dir / f"{row['name']}_s{s}.json"
            if not pf.exists():
                jobs.append({"dump": row["name"], "seed": s, "cache": str(cache / f"{row['name']}.npz"),
                             "conds": conds, "aeskeyfind": not a.no_aeskeyfind, "out": str(pf)})
    log(f"{len(jobs)} iş kaldı ({len(rows)} döküm × {seeds} tohum, her işte {len(conds)} koşul), {a.workers} işçi")
    T0 = time.time()
    if jobs:
        with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(model_path,)) as ex:
            futs = {ex.submit(run_job, j): j for j in jobs}
            for k, f in enumerate(as_completed(futs), 1):
                r = f.result()
                Path(futs[f]["out"]).write_text(json.dumps(r), encoding="utf-8")
                el = time.time() - T0
                log(f"[{k}/{len(jobs)}] {r['dump']} tohum {r['seed']}  ({el / 60:.1f} dk, kalan ~{el / k * (len(jobs) - k) / 60:.0f} dk)")
    parts = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(parts_dir.glob("*.json"))]
    S = summarize(parts)
    meta = {"time": time.strftime("%Y-%m-%d %H:%M"), "dumps": len({p["dump"] for p in parts}),
            "seeds": seeds, "workers": a.workers}
    tag = "_hizli" if a.hizli else ""
    (out / f"e1{tag}.json").write_text(json.dumps({"meta": meta, "summary": S}, indent=1), encoding="utf-8")
    md = report_md(S, meta)
    (out / f"e1_raporu{tag}.md").write_text(md, encoding="utf-8")
    try:
        plot(S, out / f"e1_bozulma_egrisi{tag}.png")
    except Exception as e:  # noqa: BLE001
        log(f"grafik çizilemedi: {e}")
    print(md)
    log(f"BITTI ({(time.time() - T0) / 60:.0f} dk). Rapor: {out / f'e1_raporu{tag}.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
