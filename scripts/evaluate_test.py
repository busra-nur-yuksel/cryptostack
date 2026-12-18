"""FİNAL TEST: eğitilmiş hattı bağımsız VM (cs-debian, cs-fedora, ...) dökümlerinde BİR KEZ değerlendirir.

Test dökümleri eğitimde, eşik seçiminde ya da herhangi bir ayarda kullanılmadı. Bu betik test BAŞARIYLA
tamamlanınca <data>/model/TEST_YAPILDI.txt dosyasını yazar (çöken/yarım bir deneme bir-kez hakkını yemez);
sonuçlara bakıp modeli değiştirip testi tekrarlamak yöntemsel olarak test kümesini ayar için kullanmak
olur. Yine de gerekirse --force (ya da işaret dosyasını silin).

Her döküm akış halinde okunur (.elf.zst diske açılmaz), sıfır sayfalar atlanır. Bit çürümesi
sanal makinede olmadığı için çürüme koşulları dökümün tamamına (arka plan dahil) uygulanır; döküm
her koşul için bir kez değil, toplam bir kez okunur.

Test kümesi sonradan büyütülürse (aynı model, yeni test dökümleri) --extend kullanılır: model önceki testteki
modelle aynıysa önceki dökümlerin sonuçları yeniden kullanılır, yalnızca yeni dökümler taranır. Model
değiştiyse --extend reddedilir (o zaman yeni bir final test gerekir, --force).

Örnek:  python scripts/evaluate_test.py --data E:\\cs-data
        python scripts/evaluate_test.py --data E:\\cs-data --extend
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cryptostack.scan import Stage1, findings_json, scan_dump  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402
from cryptostack.stage2.verify import unlabeled, wrong_aes  # noqa: E402
from cryptostack.stage2 import chacha as cc  # noqa: E402
from cryptostack.stage1 import features as feat  # noqa: E402

DEFAULT_CONDITIONS = "none,sym:0.01,sym:0.03,asym0:0.10"


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def evaluate_dump(data: Path, row: dict, res: dict) -> dict:
    lab = json.loads((data / "labels" / f"{row['name']}.json").read_text(encoding="utf-8"))
    keys = {k["id"]: k for k in lab["keys"]}
    det = [h for h in lab["hits"] if h["variant"] in ds.DETECTABLE]
    det_ids = {h["key_id"] for h in det}
    undetectable = {k for k in {h["key_id"] for h in lab["hits"]} - det_ids}
    out = {}
    for cond, r in res.items():
        cand = r["cand_phys"]
        fs = r["findings"]
        groups = r.get("chacha_groups", [])
        found = {(f.algo, f.key) for f in fs} | {(f.algo, f.extra["voted_key"]) for f in fs if "voted_key" in f.extra}
        found |= {("chacha20", g["key"]) for g in groups}
        arts = []
        for h in det:
            hit = bool(np.any((cand + feat.WIN > h["phys_addr"]) & (cand < h["phys_addr"] + h["length"])))
            arts.append({"key_id": h["key_id"], "variant": h["variant"], "phys_addr": h["phys_addr"], "stage1": hit})
        per_key = []
        for kid in sorted(det_ids):
            k = keys[kid]
            rec = (k["algo"], k["key"]) in found
            ce = cc.evaluate_key(k["key"], groups) if k["algo"] == "chacha20" else None
            orc = cc.simulate_recovery(k["key"], groups) if k["algo"] == "chacha20" else None
            per_key.append({"key_id": kid, "algo": k["algo"], "impl": k.get("impl"), "state": k.get("state"),
                            "role": k.get("role"), "recovered": rec, "chacha": ce, "oracle": orc})
        unl = unlabeled(fs, keys.values())
        wrong = wrong_aes(fs, keys.values())
        out[cond] = {
            "keys": per_key, "artifacts": arts,
            "keys_detectable": len(per_key), "keys_recovered": sum(k["recovered"] for k in per_key),
            "keys_only_raw_in_memory": len(undetectable),
            "artifacts_total": len(arts), "artifacts_stage1": sum(a["stage1"] for a in arts),
            "windows": r["windows"], "candidates": int(cand.size), "nonzero_MB": round(r["nonzero_bytes"] / 2**20, 1),
            "findings_unique_keys": len({(f.algo, f.key) for f in fs}),
            "unlabeled_findings": findings_json(unl), "wrong_aes_findings": findings_json(wrong), "seconds": round(r["seconds"], 1),
        }
    return out


def summarize(all_res: dict, conditions: list[str]) -> dict:
    S = {}
    for c in conditions:
        t = {"dumps": 0, "keys_detectable": 0, "keys_recovered": 0, "artifacts_total": 0, "artifacts_stage1": 0,
             "windows": 0, "candidates": 0, "nonzero_MB": 0.0, "wrong_aes": 0, "unlabeled_aes": 0, "unlabeled_chacha": 0,
             "by_algo": {}, "by_impl": {}, "seconds": 0.0,
             "chacha": {"keys": 0, "located": 0, "exact": 0, "k_le16": 0, "k_le24": 0, "k_le32": 0, "copies": [],
                        "oracle_found": 0, "oracle_cands": []}}
        for name, d in all_res.items():
            r = d[c]
            t["dumps"] += 1
            for k in ("keys_detectable", "keys_recovered", "artifacts_total", "artifacts_stage1", "windows",
                      "candidates", "nonzero_MB", "seconds"):
                t[k] += r[k]
            t["wrong_aes"] += len({f["key"] for f in r["wrong_aes_findings"]})
            t["unlabeled_aes"] += len({(f["algo"], f["key"]) for f in r["unlabeled_findings"] if f["algo"] != "chacha20"})
            t["unlabeled_chacha"] += len({f["key"] for f in r["unlabeled_findings"] if f["algo"] == "chacha20"})
            for k in r["keys"]:
                if k["algo"] == "chacha20":
                    cs = t["chacha"]
                    cs["keys"] += 1
                    ce = k.get("chacha")
                    if ce:
                        cs["located"] += 1
                        cs["exact"] += int(ce["exact"])
                        for lim in (16, 24, 32):
                            cs[f"k_le{lim}"] += int(ce["k"] <= lim)
                        cs["copies"].append(ce["n_state"] + ce["n_raw"])
                    orc = k.get("oracle")
                    if orc and orc["found"]:
                        cs["oracle_found"] += 1
                        cs["oracle_cands"].append(orc["candidates"])
                for grp, val in (("by_algo", k["algo"]), ("by_impl", k.get("impl") or "?")):
                    b = t[grp].setdefault(val, [0, 0])
                    b[0] += int(k["recovered"])
                    b[1] += 1
        t["candidates_per_MB"] = round(t["candidates"] / max(t["nonzero_MB"], 1e-9), 3)
        S[c] = t
    return S


def report_md(S: dict, meta: dict, by_vm: dict | None = None, keyless: list | None = None) -> str:
    vms = ", ".join(f"{v} {n}" for v, n in sorted(meta.get("dumps_by_vm", {}).items()))
    L = ["# CryptoStack final test raporu (bağımsız test VM dökümleri)", "",
         f"- Tarih: {meta['time']}, model eğitim tarihi: {meta['model_trained']}, Aşama 1 eşiği: {meta['threshold']:.4f}",
         f"- Test dökümü: {meta['dumps']}" + (f" ({vms})" if vms else "") +
         f", bu çalıştırmada taranan: {meta.get('scanned', meta['dumps'])}, süre: {meta['minutes']} dk", "",
         "| Çürüme | Kurtarılan anahtar | Aşama 1'in yakaladığı artık | Aday pencere / MB | Yanlış AES anahtarı | Etiketsiz AES | Etiketsiz ChaCha20 |",
         "|---|---|---|---|---|---|---|"]
    for c, t in S.items():
        L.append(f"| {c} | {t['keys_recovered']} / {t['keys_detectable']} | {t['artifacts_stage1']} / {t['artifacts_total']} "
                 f"| {t['candidates_per_MB']} | {t['wrong_aes']} | {t['unlabeled_aes']} | {t['unlabeled_chacha']} |")
    L += ["", "Algoritmaya göre kurtarma (yakalanan / bellekte yapısıyla bulunan):", ""]
    for c, t in S.items():
        L.append(f"- {c}: " + ", ".join(f"{a} {x}/{y}" for a, (x, y) in sorted(t["by_algo"].items())))
    L += ["", "ChaCha20 (kopya arama + olasılıksal birleştirme). k: gerçek anahtarın güven sıralı aday listesinde "
          "ilk 2^k aday içinde olması. 'Oracle ile kurtarılan': simüle doğrulayıcı (bilinen başlıklı kısa şifreli "
          "blok; kurtarma yalnızca evet/hayır görür) ile 2^16 aday bütçesinde bulunan; ortalama aday sayısıyla:", "",
          "| Çürüme | Konumu bulunan | Tam kurtarılan | k<=16 | k<=24 | k<=32 | Oracle ile kurtarılan | Ort. aday | Ort. kopya |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c, t in S.items():
        cs = t["chacha"]
        mc = round(float(np.mean(cs["copies"])), 1) if cs["copies"] else 0
        oc = int(np.mean(cs["oracle_cands"])) if cs["oracle_cands"] else "-"
        L.append(f"| {c} | {cs['located']} / {cs['keys']} | {cs['exact']} | {cs['k_le16']} | {cs['k_le24']} | "
                 f"{cs['k_le32']} | {cs['oracle_found']} / {cs['keys']} | {oc} | {mc} |")
    L += ["", "Uygulamaya göre (py / openssl / dm-crypt):", ""]
    for c, t in S.items():
        L.append(f"- {c}: " + ", ".join(f"{a} {x}/{y}" for a, (x, y) in sorted(t["by_impl"].items())))
    if by_vm and len(by_vm) > 1:
        conds = list(S)
        L += ["", "Dağıtıma göre (kurtarılan anahtar / yapısıyla bulunan; yanlış AES anahtarı parantez içinde). "
              "cs-ubuntu eğitimde kullanıldı; test VM'lerinin hiçbir dökümü eğitimde yok:", "",
              "| VM | Döküm | " + " | ".join(conds) + " |", "|---|---|" + "---|" * len(conds)]
        for vm, Sv in sorted(by_vm.items()):
            L.append(f"| {vm} | {Sv[conds[0]]['dumps']} | " + " | ".join(
                f"{Sv[c]['keys_recovered']} / {Sv[c]['keys_detectable']} ({Sv[c]['wrong_aes']})" for c in conds) + " |")
    if keyless:
        L += ["", f"Anahtarsız dökümler ({len(keyless)}): döküm anında bellekte yapısıyla bulunabilecek ekilmiş anahtar "
              "yok. Kurtarma oranının paydasına girmez, ama yanlış pozitif sayımına dahildir:", ""]
        for k in keyless:
            why = ("ajan dökümden önce kapatıldı (exit_before): anahtarlar silindi, beklenen durum"
                   if k.get("exit_before") else "ajan çalışıyordu: incelenmeli")
            L.append(f"- {k['name']}: ekilen {k.get('keys_planted', '?')} anahtar, {why}")
    L += ["", "Notlar:",
          "- Yanlış AES anahtarı: kabul edilen anahtar gerçek bir anahtardan farklı ama ona <= 64 bit yakın "
          "(çizelgesi gözleme gerçek anahtarınki kadar yakın bir komşu). Bunlar yanlış pozitif sayılır.",
          "- Paydada yalnızca bellekte yapısıyla (AES çizelgesi ya da ChaCha20 durum matrisi) bulunan anahtarlar var. "
          "Bellekte yalnızca ham hali kalan anahtarlar yapısal olarak tespit edilemez; JSON'da `keys_only_raw_in_memory`.",
          "- Etiketsiz bulgu: kabul edilen ama manifestte olmayan anahtar. AES kabul ölçütünün rastgele veride "
          "geçilme olasılığı < 2^-100'dür, bu yüzden bunlar misafirin kendi gerçek anahtarlarıdır (çekirdek, sshd). "
          "ChaCha20 için çekirdeğin RNG durumu ve sshd'nin chacha20-poly1305 anahtarları beklenir.",
          "- ChaCha20 anahtarında fazlalık yoktur: tek kopyadaki çürümüş bitler düzeltilemez. Durum matrisi bulununca "
          "anahtarın dökümdeki diğer (ham) kopyaları aranır ve kanal (bozulma yönü/oranı) sabitten tahmin edilerek "
          "birleştirilir. Kurtarma kopya sayısına bağlıdır."]
    return "\n".join(L) + "\n"


_S1 = {}


def _one(job):
    data, mpath, row, conditions, i, out_dir = job
    data = Path(data)
    if mpath not in _S1:
        _S1[mpath] = Stage1.load(mpath)
    s1 = _S1[mpath]
    t0 = time.time()
    path = data / "dumps" / row["stored_as"]
    log(f"başladı: {row['name']} ({path.stat().st_size / 2**20:.0f} MB sıkıştırılmış)")
    res = scan_dump(path, s1, conditions, seed=i)
    ev = evaluate_dump(data, row, res)
    (Path(out_dir) / f"{row['name']}.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    return row["name"], ev, time.time() - t0


def _report_progress(name, ev, el, conditions, k, n, T0):
    msg = "; ".join(f"{c}: {ev[c]['keys_recovered']}/{ev[c]['keys_detectable']} anahtar" for c in conditions)
    rem = (time.time() - T0) / (k + 1) * (n - k - 1)
    log(f"[{k + 1}/{n}] {name}: {el / 60:.1f} dk. {msg}. Kalan ~{rem / 60:.0f} dk")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default=None, help="varsayılan <data>/model/stage1.joblib")
    ap.add_argument("--conditions", default=DEFAULT_CONDITIONS, help=f"virgülle (varsayılan {DEFAULT_CONDITIONS})")
    ap.add_argument("--limit", type=int, default=0, help="yalnızca ilk N döküm (süre ölçümü için; final sayılmaz)")
    ap.add_argument("--force", action="store_true", help="test daha önce yapılmış olsa da çalıştır")
    ap.add_argument("--workers", type=int, default=2, help="aynı anda işlenen döküm sayısı (bellek: ~400 MB/işçi)")
    ap.add_argument("--extend", action="store_true",
                    help="test kümesi büyütüldü: aynı modelle önceki döküm sonuçlarını kullan, yalnızca yenileri tara")
    a = ap.parse_args(argv)
    data = Path(a.data)
    mpath = Path(a.model) if a.model else data / "model" / "stage1.joblib"
    marker = data / "model" / "TEST_YAPILDI.txt"
    out_dir = data / "model" / ("test_sonuclari" if not a.limit else "test_deneme")
    prev_meta = {}
    if (out_dir / "ozet.json").exists():
        prev_meta = json.loads((out_dir / "ozet.json").read_text(encoding="utf-8")).get("meta", {})
    if marker.exists() and a.extend and not a.limit:
        pass                                    # model aşağıda önceki testteki modelle karşılaştırılır
    elif marker.exists() and not a.force and not a.limit:
        print(marker.read_text(encoding="utf-8"))
        print("Final test zaten yapılmış. Yeniden çalıştırmak test kümesini ayar için kullanmak demek olur.\n"
              "Yeni test dökümleri eklendiyse --extend, yine de baştan çalıştırmak için --force ekleyin.")
        return 1
    s1 = Stage1.load(mpath)
    _S1[str(mpath)] = s1
    conditions = [c.strip() for c in a.conditions.split(",") if c.strip()]
    rows = [r for r in ds.list_dumps(data) if r["role"] == "test"]
    if a.limit:
        rows = rows[: a.limit]
    if not rows:
        log("HATA: test dökümü bulunamadı (runs.jsonl'da cs-debian / split=test ve .elf.zst)")
        return 1
    train_names = set(s1.bundle.get("train_dumps", [])) | set(s1.bundle.get("val_dumps", []))
    assert not train_names & {r["name"] for r in rows}, "test dökümü eğitimde kullanılmış!"
    out_dir.mkdir(parents=True, exist_ok=True)
    all_res = {}
    if a.extend:
        if prev_meta.get("model_trained") != s1.bundle.get("trained"):
            log(f"HATA: --extend yalnızca aynı modelle olur. Önceki test modeli {prev_meta.get('model_trained')}, "
                f"şimdiki {s1.bundle.get('trained')}. Model değiştiyse yeni final test: --force")
            return 1
        for r in rows:
            f = out_dir / f"{r['name']}.json"
            if f.exists():
                ev = json.loads(f.read_text(encoding="utf-8"))
                if all(c in ev for c in conditions):
                    all_res[r["name"]] = ev
        old = out_dir / "test_raporu.md"
        if old.exists() and not (out_dir / "test_raporu_onceki.md").exists():
            (out_dir / "test_raporu_onceki.md").write_text(old.read_text(encoding="utf-8"), encoding="utf-8")
        log(f"--extend: önceki testten {len(all_res)} döküm sonucu kullanılıyor (model {s1.bundle.get('trained')})")
    by_vm_n = {}
    for r in rows:
        by_vm_n[r.get("vm", "?")] = by_vm_n.get(r.get("vm", "?"), 0) + 1
    log(f"{len(rows)} test dökümü ({', '.join(f'{v} {n}' for v, n in sorted(by_vm_n.items()))}), "
        f"taranacak {len(rows) - len(all_res)}, koşullar: {', '.join(conditions)}, eşik {s1.thr:.4f}")
    T0 = time.time()
    todo = [(i, row) for i, row in enumerate(rows) if row["name"] not in all_res]
    jobs = [(str(data), str(mpath), row, conditions, i, str(out_dir)) for i, row in todo]
    if a.workers > 1:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(a.workers) as ex:
            futs = [ex.submit(_one, j) for j in jobs]
            for k, fu in enumerate(as_completed(futs)):
                name, ev, el = fu.result()
                all_res[name] = ev
                _report_progress(name, ev, el, conditions, k, len(jobs), T0)
    else:
        for k, j in enumerate(jobs):
            name, ev, el = _one(j)
            all_res[name] = ev
            _report_progress(name, ev, el, conditions, k, len(jobs), T0)
    S = summarize(all_res, conditions)
    vm_of = {r["name"]: r.get("vm", "?") for r in rows}
    by_vm = {vm: summarize({n: e for n, e in all_res.items() if vm_of[n] == vm}, conditions) for vm in by_vm_n}
    keyless = [{"name": r["name"], "vm": r.get("vm"), "exit_before": r.get("exit_before"),
                "keys_planted": r.get("keys_planted")} for r in rows if all_res[r["name"]][conditions[0]]["keys_detectable"] == 0]
    meta = {"time": time.strftime("%Y-%m-%d %H:%M"), "model_trained": s1.bundle.get("trained"),
            "threshold": s1.thr, "dumps": len(rows), "dumps_by_vm": by_vm_n, "scanned": len(jobs),
            "minutes": round((time.time() - T0) / 60, 1)}
    (out_dir / "ozet.json").write_text(json.dumps({"meta": meta, "summary": S, "by_vm": by_vm, "keyless": keyless},
                                                  indent=1), encoding="utf-8")
    (out_dir / "test_raporu.md").write_text(report_md(S, meta, by_vm, keyless), encoding="utf-8")
    if not a.limit:        # kilit yalnızca başarılı ve tam bir test sonunda yazılır (çöken deneme bir-kez hakkını yemez)
        marker.write_text(f"Final test tamamlandı: {time.strftime('%Y-%m-%d %H:%M')}, model {s1.bundle.get('trained')}, "
                          f"{len(rows)} döküm\n", encoding="utf-8")
    log(f"BITTI. Rapor: {out_dir / 'test_raporu.md'}")
    print(report_md(S, meta, by_vm, keyless))
    return 0


if __name__ == "__main__":
    sys.exit(main())
