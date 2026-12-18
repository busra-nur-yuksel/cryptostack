"""E6 + "skorlar ezber mi?" analizi: yalnızca gerçek anahtarlar tablosu ve öznitelik grubu ablasyonu.

İtiraz: Aşama 1 eğitiminde gerçek VM belleğine sentetik anahtar yapıları ekleniyor. Yüksek skorlar, modelin
sentetik yapıları (ya da belirli anahtarları) ezberlemesinden mi geliyor?

Bu betik eğitimde kullanılan önbellekteki öznitelikleri (<data>/features/*.npz) ve kayıtlı modelin eğitim /
doğrulama ayrımını (stage1.joblib: train_dumps, val_dumps) AYNEN kullanır. Dökümleri yeniden okumaz, test
kümesine dokunmaz. Her pozitif pencerenin türü önbellekte kayıtlıdır: "real:*" (misafir ajanının gerçekten
kullandığı anahtarın bellekteki yapısı) ya da "synth:*" (eğitim için eklenen sentetik yapı).

1) Yalnızca gerçek anahtarlar (kayıtlı model, yeniden eğitim yok): doğrulama oturumlarında (eğitimde hiç
   görülmemiş oturumlar ve anahtarlar) iz duyarlılığı, pencere duyarlılığı, AP ve ROC AUC; tüm pozitifler /
   yalnızca gerçek / yalnızca sentetik olarak ayrı ayrı. Bozulmasız ve bozulmuş kopyalar ayrı. Varsa bağımsız
   final testin (test_sonuclari/ozet.json) sonuçları da tabloya eklenir: orada sentetik yapı hiç yoktur.
2) Eğitim verisi ablasyonu: model (a) yalnızca sentetik pozitiflerle, (b) yalnızca gerçek pozitiflerle
   eğitilir ve aynı GERÇEK doğrulama izlerinde ölçülür. (a) yüksekse model gerçek anahtarları hiç görmeden
   bulmaktadır: ezber değil, yapı öğrenilmiştir.
3) Öznitelik grubu ablasyonu (E6): doğrusal çizelge bağıntıları, S-kutusu bağıntıları, ChaCha20 sabiti ve genel
   istatistikler (entropi vb.) tek tek çıkarılır; ayrıca yalnızca genel istatistikler (kriptografik yapı yok)
   ve yalnızca kriptografik öznitelikler. Her model aynı protokolle (doğrulamada %99 iz duyarlılığı için
   eşik, en fazla 0.9) değerlendirilir.

Kullanım:
  python experiments/e6_ablasyon.py --data E:\\cs-data                 (hepsi, ~30-60 dk)
  python experiments/e6_ablasyon.py --data E:\\cs-data --sadece-gercek  (yalnızca 1. tablo, ~2 dk)
Çıktı: <data>/model/e6/e6_raporu.md, e6.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cryptostack.stage1 import features as feat  # noqa: E402

FN = feat.FEATURE_NAMES
GROUPS = {
    "dogrusal": [f for f in FN if f[:2] in ("L1", "L2", "L3", "L4")],
    "sbox": [f for f in FN if f.startswith(("S1", "S3"))],
    "chacha": [f for f in FN if f.startswith("chacha")],
    "genel": ["entropy", "distinct", "zero_frac", "ff_frac", "print_frac", "bit_density", "rep_words", "ptr_words",
              "small_words"],
}
GROUP_TR = {"dogrusal": "doğrusal çizelge bağıntıları (L1–L4)", "sbox": "S-kutusu bağıntıları (S1, S3)",
            "chacha": "ChaCha20 sabiti", "genel": "genel istatistikler (entropi vb.)"}


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def load(paths):
    X, y, w, kind, aug, art = [], [], [], [], [], []
    for i, p in enumerate(paths):
        with np.load(p, allow_pickle=False) as z:
            X.append(z["X"]); y.append(z["y"]); w.append(z["w"]); kind.append(z["kind"].astype(str)); aug.append(z["aug"])
            art.append(np.where(z["art"] >= 0, i * 1_000_000 + z["art"].astype(np.int64), -1))
    return {"X": np.concatenate(X), "y": np.concatenate(y).astype(int), "w": np.concatenate(w).astype(np.float64),
            "kind": np.concatenate(kind), "aug": np.concatenate(aug), "art": np.concatenate(art)}


def fit(X, y, w, seed, max_iter):
    from sklearn.ensemble import HistGradientBoostingClassifier
    wp, wn = w[y == 1].sum(), w[y == 0].sum()
    w = np.where(y == 1, w * (wn / max(wp, 1e-9)), w)
    clf = HistGradientBoostingClassifier(max_iter=max_iter, learning_rate=0.08, max_leaf_nodes=48, min_samples_leaf=40,
                                         l2_regularization=1.0, early_stopping=True, validation_fraction=0.1,
                                         n_iter_no_change=25, random_state=seed)
    clf.fit(X, y, sample_weight=w)
    return clf


def art_best(p, va, mask):
    """İz (artık) başına en yüksek pencere skoru; mask: hangi pozitif pencereler sayılır."""
    m = (va["y"] == 1) & (va["art"] >= 0) & mask
    if not m.any():
        return np.zeros(0)
    ids, inv = np.unique(va["art"][m], return_inverse=True)
    best = np.full(ids.size, -1.0)
    np.maximum.at(best, inv, p[m])
    return best


def evaluate(p, va, thr=None, recall=0.99, thr_mask=None):
    """Eşik thr_mask'teki izlerde %99 duyarlılığa göre seçilir (train.py ile aynı protokol, en fazla 0.9)."""
    from sklearn.metrics import average_precision_score, roc_auc_score
    y, w = va["y"], va["w"]
    real = np.char.startswith(va["kind"], "real")
    synth = np.char.startswith(va["kind"], "synth")
    if thr is None:
        b = np.sort(art_best(p, va, thr_mask if thr_mask is not None else np.ones(y.size, bool)))
        thr = min(float(b[int(np.floor((1 - recall) * b.size))]) if b.size else 0.5, 0.9)
    sel = p >= thr
    neg = y == 0
    fpr = float(w[neg & sel].sum() / max(w[neg].sum(), 1))
    out = {"threshold": thr, "candidates_per_MB": fpr * (2**20 / feat.STRIDE)}
    for name, pm in (("tum", np.ones(y.size, bool)), ("gercek", real), ("sentetik", synth)):
        for aname, am in (("", np.ones(y.size, bool)), ("_bozulmasiz", va["aug"] == 0), ("_bozulmus", va["aug"] > 0)):
            pos = (y == 1) & pm & am
            b = art_best(p, va, pm & am)
            keep = neg | pos
            r = {"izler": int(b.size), "iz_duyarliligi": float((b >= thr).mean()) if b.size else None,
                 "pencere_duyarliligi": float(sel[pos].mean()) if pos.any() else None}
            if aname == "" and pos.any():
                r["AP"] = float(average_precision_score(y[keep], p[keep], sample_weight=w[keep]))
                r["ROC_AUC"] = float(roc_auc_score(y[keep], p[keep], sample_weight=w[keep]))
            out[name + aname] = r
    return out


def cols_without(groups):
    drop = {f for g in groups for f in GROUPS[g]}
    return [i for i, f in enumerate(FN) if f not in drop]


def pct(x):
    return "-" if x is None else f"{100 * x:.2f}"


def report(R) -> str:
    L = ["# E6: \"Skorlar ezber mi?\" analizi ve öznitelik ablasyonu", "",
         f"- Tarih: {R['meta']['time']}, eğitim {R['meta']['train_dumps']} döküm, doğrulama {R['meta']['val_dumps']} döküm "
         f"(eğitimde hiç görülmemiş oturumlar), doğrulama pencereleri {R['meta']['val_windows']:,}",
         f"- Doğrulamadaki izler: gerçek {R['meta']['val_real_art']}, sentetik {R['meta']['val_synth_art']}. "
         "Gerçek iz: misafir ajanının kullandığı anahtarın bellekte kendiliğinden oluşan yapısı; sentetik: eğitim için "
         "eklenen yapı. Doğrulama oturumlarının gerçek anahtarları eğitimde hiç yoktur.", "",
         "## 1. Kayıtlı model: tüm / yalnızca gerçek / yalnızca sentetik izler", "",
         f"Kayıtlı modelin eşiği ({R['kayitli']['threshold']:.3f}) ile. Aday/MB: {R['kayitli']['candidates_per_MB']:.2f}.", "",
         "| İzler | İz sayısı | İz duyarlılığı % | Bozulmasız kopyada % | Bozulmuş kopyada % | Pencere duyarlılığı % | AP | ROC AUC |",
         "|---|---|---|---|---|---|---|---|"]
    for k, t in (("tum", "Tümü"), ("gercek", "Yalnızca gerçek"), ("sentetik", "Yalnızca sentetik")):
        r = R["kayitli"][k]
        L.append(f"| {t} | {r['izler']} | {pct(r['iz_duyarliligi'])} | {pct(R['kayitli'][k + '_bozulmasiz']['iz_duyarliligi'])} | "
                 f"{pct(R['kayitli'][k + '_bozulmus']['iz_duyarliligi'])} | {pct(r['pencere_duyarliligi'])} | "
                 f"{r.get('AP', 0):.4f} | {r.get('ROC_AUC', 0):.4f} |")
    if R.get("test"):
        L += ["", "Bağımsız final test (Debian/Fedora, eğitimde hiç görülmemiş dağıtımlar; **hiç sentetik yapı yok**, "
              "yalnızca gerçek anahtarlar):", "",
              "| Bozulma | Aşama 1'in yakaladığı gerçek iz | Kurtarılan gerçek anahtar | Etiketsiz gerçek AES anahtarı (hiçbir eğitim verisinde yok) |",
              "|---|---|---|---|"]
        for c, t in R["test"].items():
            L.append(f"| {c} | {t['artifacts_stage1']} / {t['artifacts_total']} | {t['keys_recovered']} / {t['keys_detectable']} | {t['unlabeled_aes']} |")
    if R.get("veri"):
        L += ["", "## 2. Eğitim verisi ablasyonu (aynı GERÇEK doğrulama izlerinde)", "",
              "Eşik her modelde gerçek doğrulama izlerinde %99 duyarlılığa göre seçilir (en fazla 0.9).", "",
              "| Eğitimde kullanılan pozitifler | İz duyarlılığı (gerçek) % | Bozulmuş kopyada % | AP (gerçek) | ROC AUC (gerçek) | Aday / MB | İterasyon |",
              "|---|---|---|---|---|---|---|"]
        for k, t in (("hepsi", "Gerçek + sentetik (kayıtlı modelle aynı)"), ("sadece_sentetik", "Yalnızca sentetik (gerçek anahtar hiç görülmedi)"),
                     ("sadece_gercek", "Yalnızca gerçek")):
            if k in R["veri"]:
                r = R["veri"][k]
                L.append(f"| {t} | {pct(r['gercek']['iz_duyarliligi'])} | {pct(r['gercek_bozulmus']['iz_duyarliligi'])} | "
                         f"{r['gercek'].get('AP', 0):.4f} | {r['gercek'].get('ROC_AUC', 0):.4f} | {r['candidates_per_MB']:.2f} | {r['n_iter']} |")
    if R.get("ablasyon"):
        L += ["", "## 3. Öznitelik grubu ablasyonu (E6)", "",
              "Her satırda model yeniden eğitilir; eşik doğrulamada tüm izlerde %99 duyarlılık için seçilir (en fazla 0.9). "
              "Aday/MB düşükse ön eleme verimlidir; aynı duyarlılıkta aday/MB'nin artması o grubun katkısını gösterir.", "",
              "| Model | Öznitelik | İz duyarlılığı (gerçek) % | İz duyarlılığı (tümü) % | AP (gerçek) | AP (tümü) | Aday / MB |",
              "|---|---|---|---|---|---|---|"]
        for k, r in R["ablasyon"].items():
            L.append(f"| {r['ad']} | {r['n_feat']} | {pct(r['gercek']['iz_duyarliligi'])} | {pct(r['tum']['iz_duyarliligi'])} | "
                     f"{r['gercek'].get('AP', 0):.4f} | {r['tum'].get('AP', 0):.4f} | {r['candidates_per_MB']:.2f} |")
        if R.get("onem"):
            L += ["", "Gruba göre permütasyon önemi (kayıtlı model, doğrulama, AP düşüşü; grubun sütunları birlikte karıştırılır): " +
                  ", ".join(f"{GROUP_TR[g]}: {v:.4f}" for g, v in sorted(R["onem"].items(), key=lambda kv: -kv[1]))]
    L += ["", "Yorum için: (1) gerçek ve sentetik izlerde duyarlılık benzerse model sentetik yapıya özgü bir işaret "
          "öğrenmemiştir; (2) yalnızca sentetik pozitiflerle eğitilen model gerçek izleri buluyorsa öğrenilen şey "
          "anahtarlar değil FIPS-197 / RFC 8439 yapısıdır; (3) yalnızca genel istatistiklerle eğitilen model belirgin "
          "biçimde kötüyse karar kriptografik bağıntılara dayanmaktadır."]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-iter", type=int, default=400)
    ap.add_argument("--sadece-gercek", action="store_true", help="yalnızca 1. tablo (yeniden eğitim yok)")
    a = ap.parse_args(argv)
    import joblib
    data = Path(a.data)
    b = joblib.load(a.model or data / "model" / "stage1.joblib")
    feats = data / "features"
    miss = [n for n in b["train_dumps"] + b["val_dumps"] if not (feats / f"{n}.npz").exists()]
    if miss:
        log(f"HATA: {len(miss)} dökümün öznitelik önbelleği yok (ör. {miss[0]}). Önbellek eğitimde oluşur: {feats}")
        return 1
    out = data / "model" / "e6"
    out.mkdir(parents=True, exist_ok=True)
    T0 = time.time()
    log(f"öznitelikler yükleniyor: eğitim {len(b['train_dumps'])}, doğrulama {len(b['val_dumps'])} döküm")
    va = load([feats / f"{n}.npz" for n in b["val_dumps"]])
    real = np.char.startswith(va["kind"], "real")
    synth = np.char.startswith(va["kind"], "synth")
    R = {"meta": {"time": time.strftime("%Y-%m-%d %H:%M"), "train_dumps": len(b["train_dumps"]),
                  "val_dumps": len(b["val_dumps"]), "val_windows": int(va["y"].size),
                  "val_real_art": int(art_best(np.zeros(va["y"].size), va, real).size),
                  "val_synth_art": int(art_best(np.zeros(va["y"].size), va, synth).size), "seed": a.seed}}
    p0 = b["model"].predict_proba(va["X"])[:, 1]
    R["kayitli"] = evaluate(p0, va, thr=float(b["threshold"]))
    t = data / "model" / "test_sonuclari" / "ozet.json"
    if t.exists():
        S = json.loads(t.read_text(encoding="utf-8"))["summary"]
        R["test"] = {c: {k: v[k] for k in ("artifacts_stage1", "artifacts_total", "keys_recovered", "keys_detectable",
                                            "unlabeled_aes")} for c, v in S.items()}
    log(f"kayıtlı model: gerçek iz duyarlılığı {pct(R['kayitli']['gercek']['iz_duyarliligi'])}%, "
        f"sentetik {pct(R['kayitli']['sentetik']['iz_duyarliligi'])}%")
    if not a.sadece_gercek:
        from sklearn.metrics import average_precision_score
        # permütasyon önemi (grup)
        rng = np.random.default_rng(a.seed)
        base = average_precision_score(va["y"], p0, sample_weight=va["w"])
        R["onem"] = {}
        for g, fs in GROUPS.items():
            Xp = va["X"].copy()
            idx = [FN.index(f) for f in fs]
            Xp[:, idx] = Xp[rng.permutation(Xp.shape[0])][:, idx]
            R["onem"][g] = float(base - average_precision_score(va["y"], b["model"].predict_proba(Xp)[:, 1],
                                                                sample_weight=va["w"]))
        log("eğitim öznitelikleri yükleniyor")
        tr = load([feats / f"{n}.npz" for n in b["train_dumps"]])
        trk = tr["kind"]
        R["veri"], R["ablasyon"] = {}, {}
        runs = [("veri", "hepsi", None, np.ones(tr["y"].size, bool)),
                ("veri", "sadece_sentetik", None, (tr["y"] == 0) | np.char.startswith(trk, "synth")),
                ("veri", "sadece_gercek", None, (tr["y"] == 0) | np.char.startswith(trk, "real"))]
        abl = [("tam", "Tam model (29 öznitelik)", [])] + \
              [(f"-{g}", f"Çıkarılan: {GROUP_TR[g]}", [g]) for g in GROUPS] + \
              [("yalniz_genel", "Yalnızca genel istatistikler (kriptografik yapı yok)", ["dogrusal", "sbox", "chacha"]),
               ]                      # "yalnızca kriptografik" = "-genel" satırı
        runs += [("ablasyon", k, (ad, grp), np.ones(tr["y"].size, bool)) for k, ad, grp in abl]
        for i, (sec, key, ab, m) in enumerate(runs):
            cols = cols_without(ab[1]) if ab else list(range(len(FN)))
            t0 = time.time()
            clf = fit(tr["X"][m][:, cols], tr["y"][m], tr["w"][m], a.seed, a.max_iter)
            p = clf.predict_proba(va["X"][:, cols])[:, 1]
            r = evaluate(p, va, thr_mask=real if sec == "veri" else None)
            r["n_iter"] = int(clf.n_iter_)
            if ab:
                r["ad"], r["n_feat"] = ab[0], len(cols)
            R[sec][key] = r
            log(f"[{i + 1}/{len(runs)}] {sec}/{key}: {(time.time() - t0) / 60:.1f} dk, gerçek iz "
                f"{pct(r['gercek']['iz_duyarliligi'])}%, AP(gerçek) {r['gercek'].get('AP', 0):.4f}, aday/MB {r['candidates_per_MB']:.2f}")
            (out / "e6.json").write_text(json.dumps(R, indent=1), encoding="utf-8")
    (out / "e6.json").write_text(json.dumps(R, indent=1), encoding="utf-8")
    md = report(R)
    (out / "e6_raporu.md").write_text(md, encoding="utf-8")
    print(md)
    log(f"BITTI ({(time.time() - T0) / 60:.0f} dk). Rapor: {out / 'e6_raporu.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
