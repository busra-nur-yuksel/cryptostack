"""E2: Harici bellek görüntülerinde yanlış pozitif ölçümü (eğitimde hiç görülmemiş işletim sistemleri).

Amaç: CryptoStack Linux VM dökümleriyle eğitildi. Tamamen farklı bir kaynaktan gelen görüntülerde
(ör. NIST CFReDS Windows 2000/2003/XP/Vista bellek görüntüleri) şunlar ölçülür:
  * Aşama 1 aday yoğunluğu (aday / MB, sıfır olmayan bayt üzerinden),
  * Aşama 2'nin kabul ettiği AES anahtarları: her biri bozulmasız görüntüde BİREBİR (hatasız) bir anahtar
    çizelgesi olarak da bulunuyorsa "gerçek çizelge"; bulunmuyorsa "doğrulanamayan" (olası yanlış pozitif),
  * aeskeyfind (port) bulguları ve CryptoStack ile örtüşmesi (karşılaştırma için; --no-aeskeyfind ile kapanır),
  * ChaCha20 durum bulguları: v12 metin süzgeci (text_like) KAPALI taranır, süzgecin kaç bulguyu elediği ve
    elenmeyenlerin kaçının birebir durum matrisi olduğu raporlanır (süzgecin harici veride doğrulanması),
  * Bozulma koşullarında (varsayılan sym %1 ve %3) yanlış AES: bozulmasız görüntüdeki doğru küme
    (birebir çizelgeler ∪ bozulmasız koşulda bulunan anahtarlar) dışında kalan her AES bulgusu.
Görüntülerde etiket yoktur; "doğru küme" bozulmasız görüntünün kendisinden çıkarılır.

Biçimler: ham (.raw/.mem/.img/.dd/.bin/.vmem, fiziksel 0'dan ardışık), ELF çekirdek dökümü, .zst.
Her görüntü ayrı işlemde taranır (--workers); yarıda kalırsa tamamlanan görüntüler atlanır.

Kullanım:
  python experiments/e2_harici.py --images E:\\cs-data\\e2\\goruntuler --data E:\\cs-data --workers 5
Çıktı: <data>/model/e2/e2_raporu.md, e2.json, parcalar/<görüntü>.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from cryptostack import baselines as bl  # noqa: E402
from cryptostack import scan  # noqa: E402
from cryptostack.stage1 import features as feat  # noqa: E402
from cryptostack.stage2 import verify  # noqa: E402

EXTS = {".raw", ".mem", ".img", ".dd", ".bin", ".vmem", ".elf", ".zst", ".dmp", ".lime"}
DEF_CONDS = "none,sym:0.01,sym:0.03"


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def find_images(p: Path) -> list[Path]:
    if p.is_file():
        return [p]
    # bilinen uzantılar + uzantısı farklı olsa da >= 64 MB olan (arşiv olmayan) dosyalar
    skip = {".rar", ".zip", ".7z", ".gz", ".txt", ".md", ".json", ".pdf", ".html", ".xml", ".log"}
    return sorted(x for x in p.rglob("*") if x.is_file() and (
        x.suffix.lower() in EXTS or x.name.lower().endswith(".elf.zst")
        or (x.suffix.lower() not in skip and x.stat().st_size >= 64 << 20)))


def scan_image(path: str, model_path: str, conds: list[str], seed: int, use_akf: bool) -> dict:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    verify.CHACHA_TEXT_FILTER = False          # süzgecin etkisini ölçmek için kapalı tara, sonra uygula
    s1 = scan.Stage1.load(model_path)
    t0 = time.time()
    size = Path(path).stat().st_size
    ref: dict[tuple[str, str], dict] = {}       # birebir yapılar (bozulmasız)
    akf: dict[tuple[str, str], int] = {}
    per = {c: {"findings": [], "n_cand": 0, "seconds": 0.0} for c in conds}
    nbytes, last = 0, 0
    for phys0, final, bufs, n in scan.decayed_chunks(path, conds, seed):
        nbytes += n
        raw = bufs["none"][0] if "none" in bufs else None
        if raw is not None:
            for off, algo, key, var in bl.reference_structures(raw):
                r = ref.setdefault((algo, key), {"vars": set(), "phys": phys0 + off})
                r["vars"].add(var)
            if use_akf:
                for off, algo, key in bl.aeskeyfind(raw):
                    akf.setdefault((algo, key), phys0 + off)
        for c in conds:
            t1 = time.time()
            buf, own_lo = bufs[c]
            own_hi = None if final else phys0 + buf.size - scan.MARGIN - feat.WIN
            r = scan.process_buffer(buf, phys0, s1, own_lo, own_hi, True)
            per[c]["n_cand"] += int(r.cand_phys.size)
            per[c]["findings"] += r.findings
            per[c]["seconds"] += time.time() - t1
        if nbytes - last >= 256 << 20:
            last = nbytes
            log(f"  {Path(path).name}: {nbytes / 2**20:,.0f} MB (sıfır olmayan) işlendi, "
                f"{time.time() - t0:.0f} s")
    mb = max(nbytes, 1) / 2**20
    ref_aes = {k for k in ref if k[0] != "chacha20"}
    ref_cc = {k[1] for k in ref if k[0] == "chacha20"}
    out = {"image": Path(path).name, "file_bytes": size, "nonzero_bytes": nbytes,
           "seconds": round(time.time() - t0, 1),
           "ref_aes": [{"algo": a, "key": k, "vars": sorted(ref[(a, k)]["vars"]), "phys": ref[(a, k)]["phys"]}
                       for a, k in sorted(ref_aes)],
           "ref_chacha": sorted(ref_cc),
           "aeskeyfind": [{"algo": a, "key": k, "phys": p} for (a, k), p in sorted(akf.items())] if use_akf else None,
           "conditions": {}}
    truth: set[tuple[str, str]] = set(ref_aes)
    for c in conds:                              # önce bozulmasız koşul: doğru küme ona göre genişler
        fs = per[c]["findings"]
        aes = {}
        for f in fs:
            if f.algo != "chacha20":
                aes.setdefault((f.algo, f.key), {"vars": set(), "phys": f.phys_addr, "dist": f.dist_frac})
                aes[(f.algo, f.key)]["vars"].add(f.variant)
        if c == "none":
            truth |= set(aes)
        cc_all = {}
        for f in fs:
            if f.algo == "chacha20":
                cc_all.setdefault(f.key, f.phys_addr)
        cc_text = {k for k in cc_all if verify.text_like(np.frombuffer(bytes.fromhex(k), np.uint8))}
        cc_kept = set(cc_all) - cc_text
        if c == "none":
            cc_truth = set(cc_kept) | ref_cc
        cc_near = {k for k in cc_kept if any(bl.near(k, t, 64) for t in cc_truth)}
        d = {"n_cand": per[c]["n_cand"], "cand_per_mb": round(per[c]["n_cand"] / mb, 3),
             "seconds": round(per[c]["seconds"], 1),
             "aes_found": len(aes),
             "aes_exact_schedule": len(set(aes) & ref_aes),
             "aes_unverified": sorted(f"{a}:{k}" for a, k in set(aes) - ref_aes),
             "aes_wrong": sorted(f"{a}:{k}" for a, k in set(aes) - truth) if c != "none" else None,
             "aes_ref_missed": len(ref_aes - set(aes)),
             "aes": [{"algo": a, "key": k, "vars": sorted(v["vars"]), "phys": v["phys"], "dist": v["dist"]}
                     for (a, k), v in sorted(aes.items())],
             "chacha_raw": len(cc_all), "chacha_text_filtered": len(cc_text), "chacha_kept": len(cc_kept),
             "chacha_kept_exact": len(cc_kept & ref_cc),
             "chacha_kept_near_true": len(cc_near),
             "chacha_wrong": len(cc_kept - cc_near) if c != "none" else None,
             "chacha_filtered_examples": [{"key": k, "ascii": bytes.fromhex(k).decode("latin-1")
                                           .encode("unicode_escape").decode()[:80], "phys": cc_all[k]}
                                          for k in sorted(cc_text)[:10]],
             "chacha_kept_list": [{"key": k, "phys": cc_all[k], "exact": k in ref_cc} for k in sorted(cc_kept)]}
        if use_akf and c == "none":
            ak = set(akf)
            d["akf_found"] = len(ak)
            d["akf_and_cs"] = len(ak & set(aes))
            d["akf_only"] = len(ak - set(aes))
            d["cs_only"] = len(set(aes) - ak)
        out["conditions"][c] = d
    return out


def _pct(a, b):
    return f"{100 * a / b:.1f}" if b else "-"


def write_report(res: list[dict], conds: list[str], outdir: Path, args) -> None:
    L = ["# E2: Harici bellek görüntülerinde yanlış pozitifler", "",
         f"Görüntü sayısı: {len(res)}. Koşullar: {', '.join(conds)}. Tohum: {args.seed}. "
         "ChaCha20 metin süzgeci tarama sırasında kapalı, sonradan uygulandı.", "",
         "## Görüntüler", "", "| Görüntü | Dosya (MB) | Sıfır olmayan (MB) | Süre (s) | Birebir AES çizelgesi | Birebir ChaCha durumu |",
         "|---|---:|---:|---:|---:|---:|"]
    for r in res:
        L.append(f"| {r['image']} | {r['file_bytes'] / 2**20:,.0f} | {r['nonzero_bytes'] / 2**20:,.0f} | "
                 f"{r['seconds']:.0f} | {len(r['ref_aes'])} | {len(r['ref_chacha'])} |")
    tot_mb = sum(r["nonzero_bytes"] for r in res) / 2**20
    L += ["", f"Toplam sıfır olmayan: {tot_mb:,.0f} MB.", "", "## AES (koşul başına, tüm görüntüler)", "",
          "| Koşul | Aday/MB | AES bulgusu | Birebir çizelgeyle eşleşen | Doğrulanamayan | Yanlış AES (doğru küme dışı) | Kaçırılan birebir çizelge |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for c in conds:
        ds = [r["conditions"][c] for r in res]
        nc = sum(d["n_cand"] for d in ds)
        wrong = "-" if c == "none" else str(sum(len(d["aes_wrong"]) for d in ds))
        L.append(f"| {c} | {nc / max(tot_mb, 1e-9):.2f} | {sum(d['aes_found'] for d in ds)} | "
                 f"{sum(d['aes_exact_schedule'] for d in ds)} | {sum(len(d['aes_unverified']) for d in ds)} | "
                 f"{wrong} | {sum(d['aes_ref_missed'] for d in ds)} |")
    L += ["", "Birebir çizelge: bozulmasız görüntüde hatasız AES anahtar çizelgesi (enc/dec, bswap dahil) olarak da "
          "bulunan anahtar. Doğrulanamayan: Aşama 2 kabul etti ama görüntüde birebir çizelgesi yok (gerçekten "
          "bozuk duran bir çizelge ya da yanlış pozitif; tek tek incelenmeli, listesi e2.json'da).", ""]
    if args.aeskeyfind:
        ds = [r["conditions"]["none"] for r in res if "none" in r["conditions"]]
        if ds:
            L += ["## aeskeyfind ile karşılaştırma (bozulmasız)", "",
                  "| aeskeyfind bulgusu | İkisinin ortak bulgusu | Yalnız aeskeyfind | Yalnız CryptoStack |",
                  "|---:|---:|---:|---:|",
                  f"| {sum(d['akf_found'] for d in ds)} | {sum(d['akf_and_cs'] for d in ds)} | "
                  f"{sum(d['akf_only'] for d in ds)} | {sum(d['cs_only'] for d in ds)} |", ""]
    L += ["## ChaCha20 durum bulguları ve v12 metin süzgeci", "",
          "| Koşul | Süzgeçsiz bulgu | Süzgecin elediği | Kalan | Kalanlardan birebir durum matrisi | Kalanlardan gerçek anahtarın bozulmuş hâli | Yanlış ChaCha (kalan, gerçek anahtara yakın değil) |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for c in conds:
        ds = [r["conditions"][c] for r in res]
        L.append(f"| {c} | {sum(d['chacha_raw'] for d in ds)} | {sum(d['chacha_text_filtered'] for d in ds)} | "
                 f"{sum(d['chacha_kept'] for d in ds)} | {sum(d['chacha_kept_exact'] for d in ds)} | "
                 f"{sum(d['chacha_kept_near_true'] for d in ds)} | "
                 f"{'-' if c == 'none' else sum(d['chacha_wrong'] for d in ds)} |")
    L += ["", "Gerçek anahtarın bozulmuş hâli: bozulmasız koşulda bulunan bir ChaCha20 anahtarından en çok 64 bit "
          "farklı. Yanlış ChaCha: süzgeçten geçen ve hiçbir gerçek anahtara yakın olmayan bulgu."]
    ex = [e for r in res for e in r["conditions"].get("none", {}).get("chacha_filtered_examples", [])][:10]
    if ex:
        L += ["", "Süzgecin elediği örnekler (anahtar alanı, ilk 80 karakter):", ""]
        L += [f"- `{e['ascii']}`" for e in ex]
    L += ["", "## Görüntü başına (bozulmasız)", "",
          "| Görüntü | Aday/MB | AES | Birebir | Doğrulanamayan | ChaCha süzgeçsiz | ChaCha kalan |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for r in res:
        d = r["conditions"].get("none")
        if d:
            L.append(f"| {r['image']} | {d['cand_per_mb']:.2f} | {d['aes_found']} | {d['aes_exact_schedule']} | "
                     f"{len(d['aes_unverified'])} | {d['chacha_raw']} | {d['chacha_kept']} |")
    (outdir / "e2_raporu.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True, help="görüntü dosyası ya da klasörü")
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--conditions", default=DEF_CONDS)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=max(1, min(5, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--no-aeskeyfind", dest="aeskeyfind", action="store_false")
    a = ap.parse_args()
    conds = [c.strip() for c in a.conditions.split(",") if c.strip()]
    if "none" not in conds:
        conds = ["none"] + conds
    conds = ["none"] + [c for c in conds if c != "none"]
    data = Path(a.data)
    model_path = str(a.model or data / "model" / "stage1.joblib")
    outdir = data / "model" / "e2"
    parts = outdir / "parcalar"
    parts.mkdir(parents=True, exist_ok=True)
    imgs = find_images(Path(a.images))
    if not imgs:
        sys.exit(f"görüntü bulunamadı: {a.images} (uzantılar: {', '.join(sorted(EXTS))})")
    log(f"{len(imgs)} görüntü, koşullar {conds}, {a.workers} işçi")
    todo = []
    for p in imgs:
        pf = parts / (p.name + ".json")
        if pf.exists():
            log(f"  {p.name}: önceden tamamlanmış, atlanıyor")
        else:
            todo.append(p)
    if todo:
        with ProcessPoolExecutor(min(a.workers, len(todo))) as ex:
            futs = {ex.submit(scan_image, str(p), model_path, conds, a.seed, a.aeskeyfind): p for p in todo}
            for fu in as_completed(futs):
                p = futs[fu]
                r = fu.result()
                (parts / (p.name + ".json")).write_text(json.dumps(r, indent=1), encoding="utf-8")
                d = r["conditions"]["none"]
                log(f"  bitti {p.name}: {r['seconds']:.0f} s, aday/MB {d['cand_per_mb']:.2f}, AES {d['aes_found']} "
                    f"(birebir {d['aes_exact_schedule']}), ChaCha süzgeçsiz {d['chacha_raw']} -> {d['chacha_kept']}")
    res = [json.loads((parts / (p.name + ".json")).read_text(encoding="utf-8")) for p in imgs]
    (outdir / "e2.json").write_text(json.dumps({"conditions": conds, "seed": a.seed, "images": res}, indent=1),
                                    encoding="utf-8")
    write_report(res, conds, outdir, a)
    log(f"rapor: {outdir / 'e2_raporu.md'}")
    print((outdir / "e2_raporu.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
