"""H6 (E3) ve H5 çapraz kontrol: CryptoStack ile mevcut araçların AYNI bozulmuş bellek üzerinde karşılaştırması.

Araçlar (src/cryptostack/baselines.py; yazarların tanımına göre yeniden uygulanmıştır):
  aeskeyfind 1.0 (Halderman vd. 2008), eşik 10 bit     findaes 1.2 (Kornblum)
  McLaren vd. (2019) ChaCha20 sabit + entropi           [isteğe bağlı] aeskeyfind makomk çatalı (2017)
CryptoStack sonuçları final testin döküm başına JSON'larından okunur (test_sonuclari/<döküm>.json); yoksa
CryptoStack bu betik içinde aynı tohumla yeniden çalıştırılır.

Aynı bellek: dökümler final testteki kodla (scan.decayed_chunks) ve aynı tohumla (test listesindeki sıra) bozulur,
yani her araç CryptoStack'in gördüğü bayt bayt aynı bozulmuş belleği tarar.

Doğruluk referansı (kesinlik için): bozulmasız bellekte TAM (0 bit hata) AES çizelgesi ya da sabiti birebir
eşleşen ChaCha20 durum matrisi olarak bulunan anahtarlar (baselines.reference_structures). T = manifestteki
(yapısıyla bellekte bulunan) anahtarlar ∪ referans. Bir araç çıktısı T'de ise doğru, değilse yanlış pozitiftir
(çürümüş / komşu anahtar ya da gerçek olmayan bulgu). Ölçütler anahtar düzeyinde, döküm başına küme olarak
sayılıp toplanır:
  Kesinlik = DP / (DP + YP), Duyarlılık = DP / |T|, F1. Ayrıca manifest duyarlılığı (önceki raporlarla aynı
  payda) ve "konum tespiti" (çıktı bir T anahtarına <= 64 bit yakın: anahtar düzeltilmeden yeri bulunmuş).
H5: bozulmasız koşulda CryptoStack'in etiketsiz bulgularının kaçı referansta (bellekte tam yapı olarak) var,
kaçı aeskeyfind / findaes / McLaren tarafından da bulunuyor.

Kullanım:
  python scripts/karsilastirma.py --data E:\\cs-data
  python scripts/karsilastirma.py --data E:\\cs-data --limit 3        (süre denemesi)
Çıktı: <data>/model/karsilastirma/  karsilastirma_raporu.md, ozet.json, dokumler/<döküm>.json
Yarıda kalırsa aynı komut kaldığı yerden sürer (döküm başına JSON yeniden kullanılır).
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
from cryptostack.scan import decayed_chunks  # noqa: E402
from cryptostack.stage1 import dataset as ds  # noqa: E402
from cryptostack.stage2.verify import text_like  # noqa: E402

DEFAULT_CONDITIONS = "none,sym:0.01,sym:0.03,asym0:0.10"
TOOLS = {
    "aeskeyfind": ("aes", lambda b, a: bl.aeskeyfind(b, 10, "1.0")),
    "aeskeyfind:50": ("aes", lambda b, a: bl.aeskeyfind(b, 50, "1.0")),
    "aeskeyfind-makomk": ("aes", lambda b, a: bl.aeskeyfind(b, 10, "makomk")),
    "findaes": ("aes", lambda b, a: bl.findaes(b)),
    "mclaren": ("chacha", lambda b, a: bl.mclaren(b)),
}
LABEL = {"aeskeyfind": "aeskeyfind 1.0 (eşik 10, varsayılan)", "aeskeyfind:50": "aeskeyfind 1.0 (eşik 50)", "aeskeyfind-makomk": "aeskeyfind makomk (2017)",
         "findaes": "findaes 1.2", "mclaren": "McLaren vd. (2019)*", "cryptostack": "CryptoStack (final test, v9)", "cryptostack-v12": "CryptoStack + metin süzgeci (v12)***",
         "cryptostack+oracle": "CryptoStack + doğrulayıcı"}
FAM = {"aes128": "aes", "aes256": "aes", "chacha20": "chacha"}


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ---------------------------------------------------------------- döküm başına tarama
def scan_baselines(path: Path, conditions: list[str], tools: list[str], seed: int, a,
                   cs_states: dict | None = None) -> dict:
    """cs_states: {koşul: [(fiziksel, 64 B durum)]} CryptoStack'in etiketsiz ChaCha20 durum bulguları. Final
    testteki ikinci geçişin aynısı (scan._chacha_pass2) burada aynı bozulmuş tamponlarda yapılır: anahtarın
    ham kopyaları aranır ve EM ile birleştirilir; CryptoStack'in ChaCha20 çıktısı bu birleşik anahtardır."""
    from cryptostack.stage2 import chacha as cc
    conds = conditions if "none" in conditions else ["none"] + conditions
    out = {c: {t: {"keys": set(), "seconds": 0.0} for t in tools} for c in conditions}
    ref: dict[tuple[str, str], set] = {}
    ref_phys: dict[tuple[str, str], int] = {}
    plan = {}
    for c, st in (cs_states or {}).items():
        if st and c in conditions:
            groups = cc.cluster([x[1][16:48] for x in st])
            plan[c] = (st, groups, {gi: {} for gi in range(len(groups))})
    nbytes, t_ref, t_cc = 0, 0.0, 0.0
    for phys0, final, bufs, n in decayed_chunks(path, conds, seed):
        nbytes += n
        t0 = time.time()
        for off, algo, key, var in bl.reference_structures(bufs["none"][0]):
            ref.setdefault((algo, key), set()).add(var)
            ref_phys.setdefault((algo, key), phys0 + off)
        t_ref += time.time() - t0
        for c in conditions:
            buf = bufs[c][0]
            for t in tools:
                t0 = time.time()
                res = TOOLS[t][1](buf, a)
                out[c][t]["seconds"] += time.time() - t0
                out[c][t]["keys"] |= {(algo, key) for _o, algo, key in res}
            if c in plan:
                t0 = time.time()
                st, groups, found = plan[c]
                reps = [st[g[0]][1][16:48] for g in groups]
                for gi, offs in enumerate(cc.find_copies(buf, reps)):
                    own = {st[j][0] + 16 for j in groups[gi]}
                    for o in offs:
                        pa = phys0 + o
                        if not any(abs(pa - x) < 32 for x in own):
                            found[gi][pa] = buf[o:o + 32].copy()
                t_cc += time.time() - t0
    cs_ch = {}
    ref_ch = [k for (al, k) in ref if al == "chacha20"]
    for c, (st, groups, found) in plan.items():
        gs = []
        for gi, g in enumerate(groups):
            r = cc.combine_group([st[j][1] for j in g], list(found[gi].values()))
            gs.append(r)
        # doğrulayıcı simülasyonu: final testtekiyle aynı (simulate_recovery), bu kez referans anahtarlar için
        orc = {}
        for k in ref_ch:
            r = cc.simulate_recovery(k, gs, seed=seed)
            if r is not None:
                orc[k] = r["found"]
        cs_ch[c] = {"group_keys": [g["key"] for g in gs], "copies": [g["n_state"] + g["n_raw"] for g in gs],
                    "oracle": orc}
    return {"v": 2, "nonzero_MB": nbytes / 2**20, "ref_seconds": t_ref, "cs_chacha_seconds": t_cc,
            "reference": [[k[0], k[1], sorted(v), ref_phys[k]] for k, v in sorted(ref.items())],
            "cs_chacha": cs_ch,
            "tools": {c: {t: {"keys": sorted(map(list, v["keys"])), "seconds": round(v["seconds"], 2)}
                          for t, v in d.items()} for c, d in out.items()}}


def cryptostack_outputs(ev_c: dict) -> tuple[set, set, int]:
    """Final test JSON'undan (bir koşul): (çıktı anahtarları, doğrulayıcıyla bulunan ChaCha20 anahtarları,
    yeri bulunmuş ama anahtarı yanlış ChaCha20 sayısı)."""
    outs = set()
    oracle = set()
    wrong_ch = 0
    for k in ev_c["keys"]:
        if k["recovered"]:
            outs.add((k["algo"], k["key"]) if "key" in k else (k["algo"], "id:" + k["key_id"]))
        elif k["algo"] == "chacha20" and k.get("chacha"):
            wrong_ch += 1
        if k["algo"] == "chacha20" and (k.get("oracle") or {}).get("found"):
            oracle.add(k["key_id"])
    # etiketsiz ChaCha20 durum bulguları birleştirme öncesi (tek kopya) değerlerdir; CryptoStack'in ChaCha20
    # çıktısı birleşik anahtardır ve karşılaştırma taramasında hesaplanır (scan_baselines, cs_chacha)
    outs |= {(f["algo"], f["key"]) for f in ev_c["unlabeled_findings"] if f["algo"] != "chacha20"}
    outs |= {(f["algo"], f["key"]) for f in ev_c["wrong_aes_findings"]}
    return outs, oracle, wrong_ch


def _job(job):
    data, row, i, conditions, tools, cache, test_dir, args = job
    data = Path(data)
    f = Path(cache) / f"{row['name']}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("v") == 2 and all(c in d["tools"] and all(t in d["tools"][c] for t in tools) for c in conditions):
            return row["name"], d, 0.0
    t0 = time.time()
    path = data / "dumps" / row["stored_as"]
    tj = Path(test_dir) / f"{row['name']}.json"
    ev, rerun = None, None
    if tj.exists():
        ev = json.loads(tj.read_text(encoding="utf-8"))
        if not all(c in ev for c in conditions):
            ev = None
    if ev is None:
        if not args.model_path:
            raise SystemExit(f"{tj} yok ve model verilmedi")
        from evaluate_test import evaluate_dump
        from cryptostack.scan import Stage1, scan_dump
        res = scan_dump(path, Stage1.load(args.model_path), conditions, seed=i)
        ev = rerun = evaluate_dump(data, row, res)
    states = {c: [(fd["phys_addr"], np.frombuffer(bytes.fromhex(fd["extra"]["state"]), np.uint8))
                  for fd in ev[c]["unlabeled_findings"] if fd["algo"] == "chacha20" and "state" in fd.get("extra", {})]
              for c in conditions}
    d = scan_baselines(path, conditions, tools, seed=i, a=args, cs_states=states)
    if rerun is not None:
        d["cryptostack_rerun"] = rerun
    d["seconds_total"] = round(time.time() - t0, 1)
    f.write_text(json.dumps(d), encoding="utf-8")
    return row["name"], d, time.time() - t0


# ---------------------------------------------------------------- değerlendirme
def evaluate(data: Path, row: dict, d: dict, ev: dict, conditions: list[str], tools: list[str]) -> dict:
    lab = json.loads((data / "labels" / f"{row['name']}.json").read_text(encoding="utf-8"))
    keys = {k["id"]: k for k in lab["keys"]}
    det_ids = {h["key_id"] for h in lab["hits"] if h["variant"] in ds.DETECTABLE}
    L = {(keys[k]["algo"], keys[k]["key"]) for k in det_ids}
    id_of = {(keys[k]["algo"], keys[k]["key"]): k for k in det_ids}
    # referanstan metin/yapılı "durumlar" çıkarılır (ör. OpenSSL .rodata'daki sabit + "ChaCha20 for x86_64,
    # CRYPTOGAMS" yazısı); eski önbellek dosyaları da bu süzgeçle yeniden değerlendirilir
    ref = [r for r in d["reference"] if not (r[0] == "chacha20" and text_like(np.frombuffer(bytes.fromhex(r[1]), np.uint8)))]
    R = {(r[0], r[1]): set(r[2]) for r in ref}
    R_phys = {(r[0], r[1]): r[3] for r in ref}
    T = L | set(R)
    res = {"L": len(L), "R": len(R), "T": len(T), "L_not_in_R": len(L - set(R)),
           "U_variants": {}, "per": {}}
    for (a, k), vs in R.items():
        if (a, k) not in L:
            for v in vs:
                res["U_variants"][f"{a}/{v}"] = res["U_variants"].get(f"{a}/{v}", 0) + 1
    for c in conditions:
        outs = {t: {tuple(x) for x in d["tools"][c][t]["keys"]} for t in tools}
        secs = {t: d["tools"][c][t]["seconds"] for t in tools}
        cs_out, cs_oracle, cs_wrong_ch = cryptostack_outputs(ev[c])
        # final test JSON'unda kurtarılan anahtar id ile tutulur: anahtara çevir
        cs_out = {(a, keys[k[3:]]["key"]) if k.startswith("id:") else (a, k) for a, k in cs_out}
        cch = d.get("cs_chacha", {}).get(c, {})
        cs_out |= {("chacha20", k) for k in cch.get("group_keys", [])}
        outs["cryptostack"] = cs_out
        secs["cryptostack"] = ev[c]["seconds"]
        # v12 süzgeci (metin/yapılı ChaCha20 "durumları") final test çıktısına sonradan uygulanmış hali
        # süzgeç dedektörde durum kopyasına uygulanır: birleşik anahtar, metin gibi görünen bir durumdan (<= 72 bit)
        # geliyorsa düşer
        txt = [f["key"] for f in ev[c]["unlabeled_findings"] if f["algo"] == "chacha20"
               and text_like(np.frombuffer(bytes.fromhex(f["key"]), np.uint8))]
        outs["cryptostack-v12"] = {x for x in cs_out if not (x[0] == "chacha20" and (
            text_like(np.frombuffer(bytes.fromhex(x[1]), np.uint8)) or any(bl.near(x[1], t, 72) for t in txt)))}
        secs["cryptostack-v12"] = ev[c]["seconds"]
        per = {}
        for t, O in outs.items():
            for fam in ("aes", "chacha"):
                if t != "cryptostack" and t in TOOLS and TOOLS[t][0] != fam:
                    continue
                Of = {x for x in O if FAM[x[0]] == fam}
                Tf = {x for x in T if FAM[x[0]] == fam}
                Lf = {x for x in L if FAM[x[0]] == fam}
                tp = len(Of & Tf)
                fp = len(Of - Tf) + (cs_wrong_ch if (t in ("cryptostack", "cryptostack-v12") and fam == "chacha") else 0)
                det = sum(any(o[0] == x[0] and bl.near(o[1], x[1]) for o in Of) for x in Tf)
                if t in ("cryptostack", "cryptostack-v12") and fam == "chacha":
                    located = {(keys[k["key_id"]]["algo"], keys[k["key_id"]]["key"]) for k in ev[c]["keys"]
                               if k["algo"] == "chacha20" and k.get("chacha")}
                    det = sum((x in located) or any(o[0] == x[0] and bl.near(o[1], x[1]) for o in Of) for x in Tf)
                per[f"{t}|{fam}"] = {"tp": tp, "fp": fp, "T": len(Tf), "L": len(Lf), "tp_L": len(Of & Lf),
                                     "detected": det}
        # doğrulayıcılı CryptoStack: manifest anahtarlarında final testteki simülasyon, manifestte olmayan
        # referans anahtarlarda karşılaştırma taramasındaki aynı simülasyon. Doğrulayıcı yalnızca doğru anahtara
        # 'evet' der, bu yüzden yanlış pozitif yoktur.
        Tc = {x for x in T if x[0] == "chacha20"}
        Lc = {x for x in L if x[0] == "chacha20"}
        orc = {x for x in Lc if id_of[x] in cs_oracle}
        orc |= {x for x in Tc - Lc if cch.get("oracle", {}).get(x[1])}
        per["cryptostack+oracle|chacha"] = {"tp": len(orc), "fp": 0, "T": len(Tc), "L": len(Lc),
                                            "tp_L": len(orc & Lc), "detected": None}
        h5 = None
        if c == "none":
            unl = {(f["algo"], f["key"]) for f in ev[c]["unlabeled_findings"]}
            h5 = {}
            for fam, others in (("aes", ("aeskeyfind", "aeskeyfind-makomk", "findaes")), ("chacha", ("mclaren",))):
                U = {x for x in unl if FAM[x[0]] == fam}
                h5[fam] = {"unlabeled": len(U), "in_reference": len(U & set(R)),
                           **{f"also_{o}": len(U & outs[o]) for o in others if o in outs},
                           "reference_not_labeled": len({x for x in set(R) - L if FAM[x[0]] == fam}),
                           "reference_not_labeled_found_by_cs": len({x for x in set(R) - L if FAM[x[0]] == fam} & cs_out)}
        missed = None
        if c == "none":      # tanı: bozulmasız bellekte tam yapısı olduğu halde CryptoStack'in bulmadığı anahtarlar
            missed = [{"algo": x[0], "variants": sorted(R[x]), "phys": R_phys[x],
                       "entropy": round(bl.shannon_entropy(bytes.fromhex(x[1])), 2)} for x in set(R) - cs_out]
        res["per"][c] = {"metrics": per, "seconds": secs, "h5": h5, "cs_missed_reference": missed}
    res["nonzero_MB"] = d["nonzero_MB"]
    return res


def _prf(tp, fp, n):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / n if n else float("nan")
    if tp == 0 and n:
        return p, 0.0, 0.0
    f = 2 * p * r / (p + r) if (p + r) and not (np.isnan(p) or np.isnan(r)) else float("nan")
    return p, r, f


def summarize(per_dump: dict, conditions: list[str]) -> dict:
    S = {"dumps": len(per_dump), "nonzero_MB": sum(r["nonzero_MB"] for r in per_dump.values()),
         "L": sum(r["L"] for r in per_dump.values()), "R": sum(r["R"] for r in per_dump.values()),
         "T": sum(r["T"] for r in per_dump.values()),
         "L_not_in_R": sum(r["L_not_in_R"] for r in per_dump.values()), "U_variants": {}, "cond": {}}
    S["cs_missed_reference"] = [m for r in per_dump.values() for m in (r["per"].get("none", {}).get("cs_missed_reference") or [])]
    for r in per_dump.values():
        for k, v in r["U_variants"].items():
            S["U_variants"][k] = S["U_variants"].get(k, 0) + v
    for c in conditions:
        M, secs, h5 = {}, {}, {}
        for r in per_dump.values():
            pc = r["per"][c]
            for key, m in pc["metrics"].items():
                acc = M.setdefault(key, {"tp": 0, "fp": 0, "T": 0, "L": 0, "tp_L": 0, "detected": 0})
                for f in acc:
                    acc[f] = None if (m[f] is None or acc[f] is None) else acc[f] + m[f]
            for t, s in pc["seconds"].items():
                secs[t] = secs.get(t, 0.0) + s
            if pc["h5"]:
                for fam, h in pc["h5"].items():
                    a = h5.setdefault(fam, {})
                    for k, v in h.items():
                        a[k] = a.get(k, 0) + v
        for key, m in M.items():
            p, rr, f = _prf(m["tp"], m["fp"], m["T"] if m["T"] is not None else m["L"])
            m.update({"precision": p, "recall": rr, "f1": f,
                      "recall_L": m["tp_L"] / m["L"] if m["L"] else float("nan"),
                      "detect_rate": (m["detected"] / m["T"]) if (m["T"] and m["detected"] is not None) else None})
        mb = S["nonzero_MB"]
        S["cond"][c] = {"metrics": M, "seconds": secs,
                        "MBps": {t: (mb / s if s > 0 else None) for t, s in secs.items()}, "h5": h5}
    return S


def _pct(x):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.1f}"


def report_md(S: dict, conditions: list[str], tools: list[str], meta: dict) -> str:
    L = ["# H6 karşılaştırma ve H5 çapraz kontrol raporu", "",
         f"- Tarih: {meta['time']}, döküm: {S['dumps']}, taranan sıfır olmayan bellek: {S['nonzero_MB'] / 1024:.1f} GB "
         f"(koşul başına), süre {meta['minutes']} dk",
         f"- Doğruluk kümesi T: manifestte yapısıyla bulunan {S['L']} + bozulmasız bellekte tam yapı olarak bulunan "
         f"(referans) {S['R']} anahtar, birleşim {S['T']}. Manifest anahtarlarından referansta olmayan: {S['L_not_in_R']}.",
         "- Tüm araçlar aynı bozulmuş belleği (aynı kod ve tohum) tarar. Kesinlik: çıktıların T'de olanı; "
         "duyarlılık: T'nin bulunanı; manifest duyarlılığı: önceki raporlarla aynı payda; konum: anahtar yanlış olsa da "
         "<= 64 bit yakın çıktı.",
         "- (*) McLaren vd. (2019) yöntemi yazarların kodu yayımlanmadığı için makaledeki tanıma göre yeniden "
         "uygulanmıştır (Algoritma 3: 16 bayt adım, sabitin birebir eşleşmesi, ardındaki 32 baytta Shannon "
         "entropisi > 4.5). aeskeyfind ve findaes de orijinal C koduna göre NumPy ile yeniden uygulanmıştır "
         "(birim testlerde C döngüsünün satır satır çevirisiyle aynı çıktı). aeskeyfind bit düzeltmesi yapmaz: bulduğu "
         "konumdaki çürümüş baytları anahtar olarak verir." + (" Eşik 50 satırı, düşük kurtarmanın eşik seçiminden "
         "kaynaklanmadığını göstermek içindir." if "aeskeyfind:50" in tools else ""), ""]
    for fam, title in (("aes", "AES-128 / AES-256"), ("chacha", "ChaCha20")):
        L += [f"## {title}", "",
              "| Bozulma | Araç | Kesinlik % | Duyarlılık % | F1 % | Manifest duyarlılığı % | Konum tespiti % | DP | YP |",
              "|---|---|---|---|---|---|---|---|---|"]
        names = [t for t in tools if TOOLS[t][0] == fam] + ["cryptostack"] + (["cryptostack-v12", "cryptostack+oracle"] if fam == "chacha" else [])
        for c in conditions:
            for t in names:
                m = S["cond"][c]["metrics"].get(f"{t}|{fam}")
                if not m:
                    continue
                if t == "cryptostack+oracle":
                    L.append(f"| {c} | {LABEL[t]} | 100** | {_pct(m['recall'])} | {_pct(m['f1'])} | "
                             f"{_pct(m['recall_L'])} | - | {m['tp']} | 0 |")
                    continue
                L.append(f"| {c} | {LABEL[t]} | {_pct(m['precision'])} | {_pct(m['recall'])} | {_pct(m['f1'])} | "
                         f"{_pct(m['recall_L'])} | {_pct(m['detect_rate'])} | {m['tp']} | {m['fp']} |")
        L.append("")
    L += ["(**) Doğrulayıcı (bilinen başlıklı şifreli blok, 2^16 aday bütçesi) yalnızca doğru anahtara 'evet' der; "
          "yanlış pozitif olamaz. Final testtekiyle aynı simülasyon, T'deki tüm ChaCha20 anahtarlarına uygulanır. "
          "McLaren vd. de anahtarı yakalanmış trafikle doğrular, ancak yalnızca bellekte birebir duran anahtarı "
          "dener; doğrulayıcılı McLaren duyarlılığı yukarıdaki McLaren duyarlılığına eşittir.",
          "(***) Final testten SONRA eklenen süzgeç: anahtar alanı yazdırılabilir metinse (>= %75) ya da 8+ aynı bayt "
          "içeriyorsa ChaCha20 bulgusu reddedilir. Bozulmasız koşuldaki yanlış pozitiflerin incelenmesiyle bulundu (metin "
          "parçaları sabite <= 24 bit yakın: 2^-39 sınırı rastgele veri varsayar). Test kümesinde bulunduğu için bu satır "
          "test sonrası analizdir; süzgecin manifest anahtarlarından hiçbirini reddetmediği satırda görülür.",
          "- CryptoStack ChaCha20 çıktısı: durum matrisinden başlayıp bellekteki ham kopyalarla EM ile birleştirilmiş "
          "anahtar (doğrulayıcısız). ChaCha20 anahtarında fazlalık olmadığından bozulmalı koşulda bu anahtar çoğu kez "
          "birkaç bit hatalıdır ve yanlış pozitif sayılır; asıl karşılaştırma doğrulayıcılı satırdır.", "",
          "## Tarama hızı (MB/s, sıfır olmayan bellek, tek çekirdek)", "",
          "| Bozulma | " + " | ".join(LABEL[t] for t in tools + ["cryptostack"]) + " |",
          "|---|" + "---|" * (len(tools) + 1)]
    for c in conditions:
        mb = S["cond"][c]["MBps"]
        L.append(f"| {c} | " + " | ".join("-" if mb.get(t) is None else f"{mb[t]:.1f}" for t in tools + ["cryptostack"]) + " |")
    L += ["", "Not: araçların süreleri NumPy yeniden uygulamalarına aittir (orijinal C programları farklı hızda çalışır); "
          "CryptoStack süresi final testteki ölçümdür (Aşama 1 + Aşama 2 + ChaCha20 kopya araması).", "",
          "## H5: etiketsiz bulguların çapraz kontrolü (bozulmasız koşul)", ""]
    h5 = S["cond"].get("none", {}).get("h5", {})
    for fam, title in (("aes", "AES"), ("chacha", "ChaCha20")):
        h = h5.get(fam)
        if not h:
            continue
        extra = ", ".join(f"{LABEL.get(k[5:], k[5:])} da buldu: {v}" for k, v in h.items() if k.startswith("also_"))
        L.append(f"- {title}: CryptoStack'in etiketsiz bulgusu {h['unlabeled']}; bunların bozulmasız bellekte tam yapı "
                 f"olarak bulunan (referans): {h['in_reference']}; {extra}. Referansta olup manifestte olmayan "
                 f"{h['reference_not_labeled']} anahtarın {h['reference_not_labeled_found_by_cs']} tanesini CryptoStack buldu.")
    miss = S.get("cs_missed_reference") or []
    if miss:
        by = {}
        for m in miss:
            k = f"{m['algo']}/{'+'.join(m['variants'])}"
            by.setdefault(k, []).append(m["entropy"])
        L += ["", "Bozulmasız bellekte tam yapısı olduğu halde CryptoStack'in bulmadığı anahtarlar (tanı; döküm "
              "başına JSON'da fiziksel adresleriyle): " + ", ".join(
                  f"{k}: {len(v)} (anahtar entropisi ort. {np.mean(v):.2f})" for k, v in sorted(by.items()))]
    if S["U_variants"]:
        L += ["", "Manifestte olmayan referans anahtarların bellekteki biçimi (algoritma/varyant: sayı): " +
              ", ".join(f"{k}: {v}" for k, v in sorted(S["U_variants"].items()))]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--conditions", default=DEFAULT_CONDITIONS)
    ap.add_argument("--tools", default="aeskeyfind,findaes,mclaren",
                    help="virgülle; ayrıca aeskeyfind-makomk (yavaş), aeskeyfind:50 = eşik 50 bit (duyarlılık analizi, ~20 kat yavaş)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--model", default=None, help="CryptoStack test JSON'u olmayan dökümler için (varsayılan model/stage1.joblib)")
    a = ap.parse_args(argv)
    data = Path(a.data)
    conditions = [c.strip() for c in a.conditions.split(",") if c.strip()]
    tools = [t.strip() for t in a.tools.split(",") if t.strip()]
    a.model_path = a.model or str(data / "model" / "stage1.joblib")
    test_dir = data / "model" / "test_sonuclari"
    out = data / "model" / "karsilastirma"
    cache = out / "dokumler"
    cache.mkdir(parents=True, exist_ok=True)
    rows = [r for r in ds.list_dumps(data) if r["role"] == "test"]
    idx = {r["name"]: i for i, r in enumerate(rows)}            # final testteki tohum = bu sıra
    if a.limit:
        rows = rows[: a.limit]
    log(f"{len(rows)} test dökümü, araçlar: {', '.join(tools)}, koşullar: {', '.join(conditions)}")
    jobs = [(str(data), r, idx[r["name"]], conditions, tools, str(cache), str(test_dir), a) for r in rows]
    T0 = time.time()
    raw = {}
    if a.workers > 1:
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(a.workers) as ex:
            futs = [ex.submit(_job, j) for j in jobs]
            for k, fu in enumerate(as_completed(futs)):
                name, d, el = fu.result()
                raw[name] = d
                log(f"[{k + 1}/{len(jobs)}] {name}: {el / 60:.1f} dk, kalan ~"
                    f"{(time.time() - T0) / (k + 1) * (len(jobs) - k - 1) / 60:.0f} dk")
    else:
        for k, j in enumerate(jobs):
            name, d, el = _job(j)
            raw[name] = d
            log(f"[{k + 1}/{len(jobs)}] {name}: {el / 60:.1f} dk")
    per = {}
    for r in rows:
        d = raw[r["name"]]
        ev = d.get("cryptostack_rerun") or json.loads((test_dir / f"{r['name']}.json").read_text(encoding="utf-8"))
        per[r["name"]] = evaluate(data, r, d, ev, conditions, tools)
    S = summarize(per, conditions)
    meta = {"time": time.strftime("%Y-%m-%d %H:%M"), "minutes": round((time.time() - T0) / 60, 1),
            "tools": tools, "conditions": conditions}
    (out / "ozet.json").write_text(json.dumps({"meta": meta, "summary": S, "per_dump": per}, indent=1, default=float),
                                   encoding="utf-8")
    md = report_md(S, conditions, tools, meta)
    (out / "karsilastirma_raporu.md").write_text(md, encoding="utf-8")
    print(md)
    log(f"BITTI. Rapor: {out / 'karsilastirma_raporu.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
