"""CryptoStack Aşama 1 eğitimi + doğrulama kümesinde uçtan uca (Aşama 1 + Aşama 2) değerlendirme.

Adımlar:
  0. (--wait) Veri toplama bitene kadar bekler: runs.jsonl --wait-quiet dakika boyunca değişmezse
     ya da eğitim dökümü sayısı --target'a ulaşırsa başlar.
  1. Her eğitim dökümünden öznitelikler (önbellek: <data>/features/, yeniden çalıştırınca atlanır).
  2. Oturum bazlı ayrım: aynı VM açılışındaki dökümler aynı anahtarları paylaştığı için ya hep eğitimde
     ya hep doğrulamada (pencere bazlı ayrım sızıntı yapardı). Test (cs-debian) dökümlerine DOKUNULMAZ.
  3. HistGradientBoosting eğitimi; eşik doğrulama kümesinde pencere duyarlılığı >= --recall olacak şekilde.
  4. Doğrulama dökümlerinde uçtan uca: çürüme koşulları altında Aşama 1 adayları -> Aşama 2 -> anahtar.
  5. Model: <data>/model/stage1.joblib, rapor: <data>/model/egitim_raporu.md ve .json

Örnek:  python scripts/train.py --data E:\\cs-data --wait
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402
from cryptostack.stage1 import features as feat  # noqa: E402

VAL_CONDITIONS = ["none", "sym:0.01", "sym:0.03", "asym0:0.10"]


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def wait_for_collection(data: Path, target: int, quiet_min: float) -> None:
    p = data / "runs.jsonl"
    log(f"veri toplamanın bitmesi bekleniyor (hedef {target} eğitim dökümü ya da {quiet_min:.0f} dk sessizlik)")
    last_report = 0.0
    while True:
        n = sum(1 for r in ds.list_dumps(data) if r["role"] == "train")
        idle = (time.time() - p.stat().st_mtime) / 60
        if n >= target:
            log(f"{n} eğitim dökümü var, başlıyoruz")
            return
        if idle >= quiet_min:
            log(f"runs.jsonl {idle:.0f} dakikadır değişmedi, toplama bitmiş sayılıyor ({n} eğitim dökümü)")
            return
        if time.time() - last_report > 600:
            log(f"  bekleniyor: {n} eğitim dökümü, son değişiklik {idle:.0f} dk önce")
            last_report = time.time()
        time.sleep(60)


def _build(args):
    data, row, cache = args
    t0 = time.time()
    p = ds.cached_build(Path(data), row, Path(cache))
    return row["name"], str(p), time.time() - t0


def split_sessions(rows: list[dict], val_frac: float, seed: int) -> set[str]:
    sess = sorted({r["session_id"] for r in rows})
    counts = {s: sum(1 for r in rows if r["session_id"] == s) for s in sess}
    rng = np.random.default_rng(seed)
    order = list(rng.permutation(sess))
    total, val, acc = sum(counts.values()), set(), 0
    for s in order:
        if acc >= val_frac * total:
            break
        if len(val) == len(sess) - 1:
            break
        val.add(s)
        acc += counts[s]
    if len(sess) == 1:          # tek oturum: döküm bazlı ayrıma düş (uyarı verilir)
        return set()
    return val


def load_features(paths: list[str]) -> dict:
    X, y, w, kind, aug, src, art = [], [], [], [], [], [], []
    stats = {}
    for i, p in enumerate(paths):
        with np.load(p, allow_pickle=False) as z:
            X.append(z["X"]); y.append(z["y"]); w.append(z["w"]); kind.append(z["kind"]); aug.append(z["aug"])
            src.append(np.full(z["y"].size, i, np.int32))
            art.append(np.where(z["art"] >= 0, i * 1_000_000 + z["art"].astype(np.int64), -1))
            for k, v in json.loads(str(z["stats"])).items():
                stats[k] = stats.get(k, 0) + v
    return {"X": np.concatenate(X), "y": np.concatenate(y), "w": np.concatenate(w),
            "kind": np.concatenate(kind), "aug": np.concatenate(aug), "src": np.concatenate(src), "art": np.concatenate(art),
            "stats": stats}


def val_end_to_end(data: Path, rows: list[dict], bundle: dict) -> dict:
    """Doğrulama dökümlerinin sayfa gruplarında tam hat: çürüme -> Aşama 1 -> Aşama 2 -> anahtar eşleşmesi."""
    from cryptostack.scan import Stage1, process_buffer
    s1 = Stage1(bundle)
    out = {}
    for ci, cond in enumerate(VAL_CONDITIONS):
        tot = {"keys_detectable": 0, "keys_recovered": 0, "artifacts": 0, "artifacts_candidate": 0,
               "findings": 0, "findings_unlabeled": 0, "wrong_aes_keys": 0, "windows": 0, "candidates": 0, "seconds": 0.0,
               "by_algo": {}}
        t0 = time.time()
        for row in rows:
            z = np.load(data / "dumps" / row["stored_as"])
            pages, phys = z["pages"], z["phys"].astype(np.int64)
            o = np.argsort(phys)
            pages, phys = pages[o], phys[o]
            lab = json.loads((data / "labels" / f"{row['name']}.json").read_text(encoding="utf-8"))
            keys = {k["id"]: k for k in lab["keys"]}
            det = [h for h in lab["hits"] if h["variant"] in ds.DETECTABLE]
            buf, roff, rphys, rlen = ds.pack_runs(pages, phys, ds._runs(phys))
            fdecay.apply(buf, cond, np.random.default_rng([7, ci, len(rows)]))
            r = process_buffer(buf, 0, s1)
            from cryptostack.stage2 import chacha as cc
            states = [(f.phys_addr, np.frombuffer(bytes.fromhex(f.extra["state"]), np.uint8))
                      for f in r.findings if f.algo == "chacha20" and "state" in f.extra]
            groups = cc.recover(states, buf) if states else []
            tot["windows"] += r.n_windows
            cands = [ds.buf_to_phys(r.cand_phys, roff, rphys, rlen)]
            finds = r.findings
            cand = np.concatenate(cands) if cands else np.zeros(0, np.int64)
            tot["candidates"] += int(cand.size)
            found_keys = {(f.algo, f.key) for f in finds} | {("chacha20", g["key"]) for g in groups}
            for f in finds:
                if f.algo == "chacha20" and "voted_key" in f.extra:
                    found_keys.add((f.algo, f.extra["voted_key"]))
            from cryptostack.stage2.verify import unlabeled, wrong_aes
            tot["findings"] += len({(f.algo, f.key) for f in finds})
            tot["findings_unlabeled"] += len({(f.algo, f.key) for f in unlabeled(finds, keys.values())})
            tot["wrong_aes_keys"] += len({(f.algo, f.key) for f in wrong_aes(finds, keys.values())})
            for f in unlabeled(finds, keys.values()):
                tot.setdefault("unlabeled_by_algo", {})
                tot["unlabeled_by_algo"][f.algo] = tot["unlabeled_by_algo"].get(f.algo, 0) + 1
            det_keys = {}
            for h in det:
                tot["artifacts"] += 1
                hit = np.any((cand + feat.WIN > h["phys_addr"]) & (cand < h["phys_addr"] + h["length"]))
                tot["artifacts_candidate"] += int(hit)
                det_keys[h["key_id"]] = keys[h["key_id"]]
            for kid, k in det_keys.items():
                ok = (k["algo"], k["key"]) in found_keys
                tot["keys_detectable"] += 1
                tot["keys_recovered"] += int(ok)
                if k["algo"] == "chacha20":
                    ce = cc.evaluate_key(k["key"], groups)
                    orc = cc.simulate_recovery(k["key"], groups)
                    cs = tot.setdefault("chacha", {"keys": 0, "located": 0, "exact": 0, "k_le16": 0, "k_le32": 0,
                                                   "copies": [], "oracle_found": 0, "oracle_cands": []})
                    cs["keys"] += 1
                    if ce:
                        cs["located"] += 1
                        cs["exact"] += int(ce["exact"])
                        cs["k_le16"] += int(ce["k"] <= 16)
                        cs["k_le32"] += int(ce["k"] <= 32)
                        cs["copies"].append(ce["n_state"] + ce["n_raw"])
                    if orc and orc["found"]:
                        cs["oracle_found"] += 1
                        cs["oracle_cands"].append(orc["candidates"])
                b = tot["by_algo"].setdefault(k["algo"], [0, 0])
                b[0] += 1
                b[1] += int(ok)
        tot["seconds"] = round(time.time() - t0, 1)
        out[cond] = tot
        log(f"  doğrulama [{cond}]: anahtar {tot['keys_recovered']}/{tot['keys_detectable']}, "
            f"artık aday {tot['artifacts_candidate']}/{tot['artifacts']}, aday pencere {tot['candidates']}/"
            f"{tot['windows']}, yanlış AES anahtarı {tot['wrong_aes_keys']}, etiketsiz bulgu {tot['findings_unlabeled']}, "
            f"{tot['seconds']} sn")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="veri klasörü (ör. E:\\cs-data)")
    ap.add_argument("--wait", action="store_true", help="önce veri toplamanın bitmesini bekle")
    ap.add_argument("--target", type=int, default=100, help="--wait: bu kadar eğitim dökümü olunca başla")
    ap.add_argument("--wait-quiet", type=float, default=45, help="--wait: runs.jsonl bu kadar dk değişmezse başla")
    ap.add_argument("--workers", type=int, default=max(1, min(2, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--val-frac", type=float, default=0.2)
    ap.add_argument("--recall", type=float, default=0.99, help="doğrulamada hedef artık duyarlılığı")
    ap.add_argument("--max-iter", type=int, default=400)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-e2e", action="store_true", help="uçtan uca doğrulamayı atla")
    ap.add_argument("--e2e-only", action="store_true",
                    help="yeniden eğitme: kayıtlı modelle yalnızca doğrulama dökümlerinde uçtan uca ölçümü tekrarla")
    a = ap.parse_args(argv)
    data = Path(a.data)
    T0 = time.time()
    if a.e2e_only:
        import joblib
        bundle = joblib.load(data / "model" / "stage1.joblib")
        names = set(bundle["val_dumps"])
        va_rows = [r for r in ds.list_dumps(data) if r["name"] in names]
        log(f"kayıtlı model, {len(va_rows)} doğrulama dökümü, eşik {bundle['threshold']:.4f}")
        e2e = val_end_to_end(data, va_rows, bundle)
        out = data / "model" / "dogrulama_e2e.json"
        out.write_text(json.dumps(e2e, indent=1), encoding="utf-8")
        log(f"BITTI. Sonuç: {out}")
        for c, t in e2e.items():
            cs = t.get("chacha", {})
            print(f"{c}: anahtar {t['keys_recovered']}/{t['keys_detectable']} {t['by_algo']}, yanlış AES {t['wrong_aes_keys']}, "
                  f"etiketsiz {t.get('unlabeled_by_algo', {})}")
            if cs:
                import numpy as _np
                oc = int(_np.mean(cs['oracle_cands'])) if cs.get('oracle_cands') else '-'
                print(f"    ChaCha20: konum {cs['located']}/{cs['keys']}, tam {cs['exact']}, ilk 2^16 aday içinde "
                      f"{cs['k_le16']}, ilk 2^32 içinde {cs['k_le32']}, kopya sayıları {sorted(cs['copies'])}; "
                      f"oracle ile (2^16 bütçe) {cs.get('oracle_found', 0)}/{cs['keys']}, ort aday {oc}")
        return 0
    if a.wait:
        wait_for_collection(data, a.target, a.wait_quiet)

    rows = [r for r in ds.list_dumps(data) if r["role"] == "train"]
    ntest = sum(1 for r in ds.list_dumps(data) if r["role"] == "test")
    if len(rows) < 2:
        log("HATA: en az 2 eğitim dökümü gerekli")
        return 1
    log(f"{len(rows)} eğitim dökümü ({len({r['session_id'] for r in rows})} oturum); "
        f"{ntest} test dökümüne dokunulmayacak")

    # 1. öznitelikler
    cache = data / "features"
    t0 = time.time()
    paths = {}
    jobs = [(str(data), r, str(cache)) for r in rows]
    done = 0
    if a.workers > 1:
        with ProcessPoolExecutor(a.workers) as ex:
            for name, p, sec in ex.map(_build, jobs):
                paths[name] = p
                done += 1
                if done % 5 == 0 or done == len(jobs):
                    el = time.time() - t0
                    log(f"  öznitelik {done}/{len(jobs)} döküm, kalan ~{el / done * (len(jobs) - done) / 60:.0f} dk")
    else:
        for j in jobs:
            name, p, sec = _build(j)
            paths[name] = p
            done += 1
            if done % 5 == 0 or done == len(jobs):
                el = time.time() - t0
                log(f"  öznitelik {done}/{len(jobs)} döküm, kalan ~{el / done * (len(jobs) - done) / 60:.0f} dk")
    t_feat = time.time() - t0

    # 2. ayrım
    val_s = split_sessions(rows, a.val_frac, a.seed)
    if not val_s:
        log("UYARI: tek oturum var; doğrulama döküm bazlı ayrılıyor (aynı oturum anahtarları sızabilir)")
        names = sorted(r["name"] for r in rows)
        vnames = set(names[-max(1, int(len(names) * a.val_frac)):])
    else:
        vnames = {r["name"] for r in rows if r["session_id"] in val_s}
    tr_rows = [r for r in rows if r["name"] not in vnames]
    va_rows = [r for r in rows if r["name"] in vnames]
    log(f"ayrım: eğitim {len(tr_rows)} döküm, doğrulama {len(va_rows)} döküm "
        f"(doğrulama oturumları: {', '.join(sorted(val_s)) or '-'})")
    tr = load_features([paths[r["name"]] for r in tr_rows])
    va = load_features([paths[r["name"]] for r in va_rows])
    log(f"eğitim pencereleri: {tr['X'].shape[0]:,} ({int(tr['y'].sum()):,} pozitif), "
        f"doğrulama: {va['X'].shape[0]:,} ({int(va['y'].sum()):,} pozitif); "
        f"bellek ~{(tr['X'].nbytes + va['X'].nbytes) / 2**20:.0f} MB")

    # 3. eğitim
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import average_precision_score, roc_auc_score
    y, w = tr["y"].astype(int), tr["w"].astype(np.float64)
    wp, wn = w[y == 1].sum(), w[y == 0].sum()
    w = np.where(y == 1, w * (wn / max(wp, 1e-9)), w)        # sınıf dengesi (eşik ayrıca seçiliyor)
    clf = HistGradientBoostingClassifier(max_iter=a.max_iter, learning_rate=0.08, max_leaf_nodes=48,
                                         min_samples_leaf=40, l2_regularization=1.0, early_stopping=True,
                                         validation_fraction=0.1, n_iter_no_change=25, random_state=a.seed)
    t0 = time.time()
    log("model eğitiliyor (HistGradientBoosting)...")
    clf.fit(tr["X"], y, sample_weight=w)
    t_fit = time.time() - t0
    log(f"  {clf.n_iter_} iterasyon, {t_fit / 60:.1f} dk")

    # eşik ve doğrulama metrikleri
    pv = clf.predict_proba(va["X"])[:, 1]
    yv, wv = va["y"].astype(int), va["w"].astype(np.float64)
    # eşik artık (artifact) düzeyinde: bir artığın en az bir penceresi aday olursa Aşama 2 onu görür
    m = (yv == 1) & (va["art"] >= 0)
    ids, inv = np.unique(va["art"][m], return_inverse=True)
    best = np.full(ids.size, -1.0)
    np.maximum.at(best, inv, pv[m])
    best = np.sort(best)
    thr = float(best[int(np.floor((1 - a.recall) * best.size))]) if best.size else 0.5
    thr = min(thr, 0.9)
    sel = pv >= thr
    art_rec = float((best >= thr).mean()) if best.size else float("nan")
    rec = float(sel[yv == 1].mean()) if (yv == 1).any() else float("nan")
    fp_w = float(wv[(yv == 0) & sel].sum())
    neg_w = float(wv[yv == 0].sum())
    fpr = fp_w / max(neg_w, 1)
    metrics = {
        "threshold": thr, "artifact_recall": art_rec, "artifacts": int(best.size), "window_recall": rec, "window_fpr": fpr,
        "candidates_per_MB": fpr * (2**20 / feat.STRIDE),
        "average_precision": float(average_precision_score(yv, pv, sample_weight=wv)) if (yv == 1).any() else None,
        "roc_auc": float(roc_auc_score(yv, pv, sample_weight=wv)) if 0 < yv.sum() < yv.size else None,
        "recall_by_kind": {}, "recall_by_aug": {},
    }
    for k in sorted(set(va["kind"][yv == 1])):
        m = (va["kind"] == k) & (yv == 1)
        metrics["recall_by_kind"][k] = [int(sel[m].sum()), int(m.sum())]
    for g in sorted(set(va["aug"])):
        m = (va["aug"] == g) & (yv == 1)
        metrics["recall_by_aug"][int(g)] = [int(sel[m].sum()), int(m.sum())]
    log(f"eşik {thr:.4f}: artık duyarlılığı {art_rec:.4f} ({best.size} artık), pencere duyarlılığı {rec:.4f}, yanlış pozitif oranı {fpr:.2e} "
        f"(~{metrics['candidates_per_MB']:.1f} aday/MB), AP {metrics['average_precision']}")

    import joblib
    bundle = {"model": clf, "threshold": thr, "feature_names": feat.FEATURE_NAMES,
              "trained": time.strftime("%Y-%m-%dT%H:%M:%S"), "train_dumps": [r["name"] for r in tr_rows],
              "val_dumps": [r["name"] for r in va_rows], "metrics": metrics, "cache_version": ds.CACHE_VERSION}
    mdir = data / "model"
    mdir.mkdir(exist_ok=True)
    joblib.dump(bundle, mdir / "stage1.joblib")
    log(f"model kaydedildi: {mdir / 'stage1.joblib'}")

    # 4. uçtan uca doğrulama
    e2e = {}
    if not a.no_e2e:
        log("uçtan uca doğrulama (Aşama 1 + Aşama 2), çürüme koşulları: " + ", ".join(VAL_CONDITIONS))
        e2e = val_end_to_end(data, va_rows, bundle)

    total = time.time() - T0
    rep = {"train_dumps": len(tr_rows), "val_dumps": len(va_rows), "train_windows": int(tr["X"].shape[0]),
           "train_pos": int(tr["y"].sum()), "val_windows": int(va["X"].shape[0]), "val_pos": int(va["y"].sum()),
           "dataset_stats_train": tr["stats"], "metrics": metrics, "end_to_end_val": e2e,
           "n_iter": int(clf.n_iter_), "minutes": {"features": round(t_feat / 60, 1), "fit": round(t_fit / 60, 1),
                                                   "total": round(total / 60, 1)}}
    (mdir / "egitim_raporu.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    (mdir / "egitim_raporu.md").write_text(report_md(rep), encoding="utf-8")
    log(f"BITTI ({total / 60:.0f} dk). Rapor: {mdir / 'egitim_raporu.md'}")
    return 0


def report_md(r: dict) -> str:
    m = r["metrics"]
    L = ["# CryptoStack eğitim raporu", "",
         f"- Eğitim: {r['train_dumps']} döküm, {r['train_windows']:,} pencere ({r['train_pos']:,} pozitif)",
         f"- Doğrulama (ayrı oturumlar): {r['val_dumps']} döküm, {r['val_windows']:,} pencere ({r['val_pos']:,} pozitif)",
         f"- Süre: öznitelik {r['minutes']['features']} dk, eğitim {r['minutes']['fit']} dk, toplam {r['minutes']['total']} dk",
         "", "## Aşama 1 (doğrulama kümesi, pencere düzeyi)", "",
         f"- Eşik: {m['threshold']:.4f}",
         f"- Artık düzeyinde duyarlılık (recall): {m['artifact_recall']:.4f} ({m['artifacts']} artık)",
         f"- Pencere düzeyinde duyarlılık: {m['window_recall']:.4f}",
         f"- Yanlış pozitif oranı: {m['window_fpr']:.2e} (~{m['candidates_per_MB']:.1f} aday pencere / MB)",
         f"- Ortalama kesinlik (AP): {m['average_precision']}", f"- ROC AUC: {m['roc_auc']}", "",
         "| Pozitif türü | yakalanan / toplam |", "|---|---|"]
    for k, (a, b) in m["recall_by_kind"].items():
        L.append(f"| {k} | {a} / {b} |")
    L += ["", "Çürüme kopyası (0 = çürümesiz, 1-2 = rastgele M1-M3):", ""]
    for k, (a, b) in m["recall_by_aug"].items():
        L.append(f"- kopya {k}: {a} / {b}")
    if r["end_to_end_val"]:
        L += ["", "## Uçtan uca (Aşama 1 + Aşama 2), doğrulama dökümleri", "",
              "| Çürüme | Kurtarılan anahtar | Aday olan artık | Aday pencere | Yanlış AES anahtarı | Etiketsiz bulgu |",
              "|---|---|---|---|---|---|"]
        for c, t in r["end_to_end_val"].items():
            L.append(f"| {c} | {t['keys_recovered']} / {t['keys_detectable']} | {t['artifacts_candidate']} / "
                     f"{t['artifacts']} | {t['candidates']:,} / {t['windows']:,} | {t['wrong_aes_keys']} | {t['findings_unlabeled']} |")
        L += ["", "Yanlış AES anahtarı: gerçek bir anahtarın birkaç bit farklı komşusu kabul edildi (yanlış pozitif).",
              "Etiketsiz bulgu: Aşama 2'nin kabul ettiği ama manifestte olmayan anahtar. AES için kabul ölçütü "
              "kanıtlanabilir biçimde gerçek bir anahtar çizelgesi gerektirir; bunlar genelde misafirin kendi "
              "anahtarlarıdır (ör. çekirdeğin ChaCha20 RNG durumu, sshd oturum anahtarları)."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
