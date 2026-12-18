"""E7: ChaCha20 kopya sayısı deneyi (1, 2, 4, 8 kopya), kontrollü sentetik bozulma.

Soru: Bellekte aynı ChaCha20 anahtarının kaç kopyası varsa, bozulmuş bellekten anahtar ne oranda kurtarılır?

Her deneme:
  1. Rastgele anahtar/nonce/sayaç -> RFC 8439 durum matrisi (64 B).
  2. Arka plan tamponu (varsayılan 2 MB): sayfaların yarısı sıfır, yarısı rastgele bayt. Sıfır sayfalar
     önemlidir: ağır tek yönlü bozulmada anahtar sıfıra kayar ve sıfır sayfaları da "kopya" gibi eşleşir;
     gerçek dökümlerdeki bu etki deneyde de vardır.
  3. 1 durum matrisi + (c - 1) ham anahtar kopyası (32 B, 4 bayt hizalı) rastgele konumlara yerleştirilir.
  4. Tamponun TAMAMI aynı bozulma modeliyle bozulur (decay.fast.apply; final testteki koşullarla aynı kod).
  5. Kurtarma, final testteki kodun aynısıyla yapılır: durumdan anahtar alınır, stage2.chacha.find_copies ile
     tamponda kopyalar aranır, combine_group (EM) ile birleştirilir.
Ölçülen:
  - Doğrulayıcısız tam kurtarma: EM'nin en olası anahtarı gerçek anahtara bit bit eşit mi.
  - Doğrulayıcı ile kurtarma: olasılık sıralı aday listesinde (stage2.chacha.enumerate_candidates) gerçek anahtar
    ilk 2^B aday içinde mi. 32 baytlık bilinen düz metinli doğrulayıcı yalnızca gerçek anahtara "evet" der
    (yanlış "evet" olasılığı 2^-256), bu yüzden bu, doğrulayıcıyı her adayda çağırmakla aynı sonucu verir;
    burada hız için gerçek anahtarın sıradaki yeri doğrudan hesaplanır (--check-oracle ile gerçek doğrulayıcıyla
    karşılaştırılır).
  - Çoğunluk oyu (karşılaştırma): bulunan kopyalarda bit bazında çoğunluk, eşitlikte durum kopyası.
  - Bulunan kopya sayısı ve birleştirme sonrası kalan bit hatası.

Kullanım:
  python experiments/e7_kopya_sayisi.py --n 200 --out sonuclar/e7
  python experiments/e7_kopya_sayisi.py --n 20 --check-oracle      (hızlı kontrol)
Çıktı: <out>/e7_sonuclar.json, e7_tablo.md, e7_kopya_sayisi.png (matplotlib varsa).
"""
from __future__ import annotations

import argparse
import heapq
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cryptostack.crypto.chacha20 import chacha20_block, chacha20_state  # noqa: E402
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.stage2 import chacha as cc  # noqa: E402
from cryptostack.stage2.verify import CHACHA_MAX  # noqa: E402

PAGE = 4096
DEFAULT_CONDS = "sym:0.01,sym:0.03,sym:0.05,asym0:0.05,asym0:0.10"
DEFAULT_COPIES = "1,2,4,8"


def oracle_rank(post: np.ndarray, true_key: np.ndarray, budget: int) -> int | None:
    """Gerçek anahtarın enumerate_candidates sırasındaki 1 tabanlı yeri (doğrulayıcı kaçıncı adayda 'evet' der);
    bütçe içinde değilse None. enumerate_candidates ile aynı yığın sırası, aday dizisi kurulmadan."""
    p = np.clip(post, 1e-9, 1 - 1e-9)
    est = (p > 0.5).astype(np.uint8)
    cost = np.abs(np.log(p / (1 - p)))
    order = np.argsort(cost, kind="stable")
    c = cost[order]
    pos_of = np.empty(256, np.int64)
    pos_of[order] = np.arange(256)
    target = tuple(sorted(int(pos_of[i]) for i in np.nonzero(est != cc.bits(true_key))[0]))
    if not target:
        return 1
    n = 1
    heap = [(float(c[0]), 0, (0,))]
    while heap and n < budget:
        tot, j, flips = heapq.heappop(heap)
        n += 1
        if flips == target:
            return n
        if j + 1 < order.size:
            heapq.heappush(heap, (tot + float(c[j + 1]), j + 1, flips + (j + 1,)))
            heapq.heappush(heap, (tot - float(c[j]) + float(c[j + 1]), j + 1, flips[:-1] + (j + 1,)))
    return None


def make_background(rng, size: int, zero_frac: float) -> np.ndarray:
    npg = size // PAGE
    buf = rng.integers(0, 256, npg * PAGE, dtype=np.uint8)
    z = rng.random(npg) < zero_frac
    buf.reshape(npg, PAGE)[z] = 0
    return buf


def trial(cond: str, copies: int, seed: int, size: int, zero_frac: float, budget: int,
          check_oracle: bool = False) -> dict:
    rng = np.random.default_rng(seed)
    key = bytes(rng.integers(0, 256, 32, dtype=np.uint8))
    nonce = bytes(rng.integers(0, 256, 12, dtype=np.uint8))
    ctr = int(rng.integers(0, 2 ** 31))
    st = np.frombuffer(chacha20_state(key, ctr, nonce), np.uint8)
    buf = make_background(rng, size, zero_frac)
    # çakışmayan konumlar: her kopya kendi 256 B'lık yuvasında
    slots = rng.choice(size // 256, copies, replace=False) * 256
    s_off = int(slots[0]) + 64 * int(rng.integers(0, 3))
    buf[s_off:s_off + 64] = st
    raw_offs = []
    for s in slots[1:]:
        o = int(s) + 4 * int(rng.integers(0, 56))
        buf[o:o + 32] = np.frombuffer(key, np.uint8)
        raw_offs.append(o)
    fdecay.apply(buf, cond, np.random.default_rng([seed, 7]))
    obs = buf[s_off:s_off + 64].copy()
    tk = np.frombuffer(key, np.uint8)
    const_d = int(np.bitwise_count(obs[:16] ^ cc.CONST).sum())
    out = {"cond": cond, "copies": copies, "seed": seed, "const_dist": const_d,
           "state_detected": const_d <= CHACHA_MAX}
    # kopya arama (final testteki gibi; durumun kendi anahtar baytları hariç)
    found = cc.find_copies(buf, [obs[16:48]])[0]
    raws = [buf[o:o + 32].copy() for o in found if abs(o - (s_off + 16)) >= 32]
    true_found = sum(any(abs(o - r) < 4 for o in found) for r in raw_offs)
    g = cc.combine_group([obs], raws)
    est = np.frombuffer(bytes.fromhex(g["key"]), np.uint8)
    errs = int(np.bitwise_count(est ^ tk).sum())
    rank = oracle_rank(g["post"], tk, budget)
    # çoğunluk oyu (durum kopyası + bulunan ham kopyalar), eşitlikte durum kopyası
    B = np.stack([cc.bits(obs[16:48])] + [cc.bits(r) for r in raws]).astype(np.int32)
    s = B.sum(0) * 2 - B.shape[0]
    mv = np.where(s > 0, 1, np.where(s < 0, 0, B[0]))
    mv_errs = int((mv != cc.bits(tk)).sum())
    out.update({"copies_found_true": true_found, "copies_found_total": len(raws), "bit_errors_raw_state":
                int(np.bitwise_count(obs[16:48] ^ tk).sum()), "bit_errors_em": errs, "exact_em": errs == 0,
                "bit_errors_majority": mv_errs, "exact_majority": mv_errs == 0,
                "k": cc.rank_bits_needed(g["post"], tk), "oracle_rank": rank, "oracle_found": rank is not None})
    if check_oracle:      # gerçek doğrulayıcıyla aynı sonucu verdiğini göster
        plain = bytes(rng.integers(0, 256, 32, dtype=np.uint8))
        ct = bytes(x ^ y for x, y in zip(plain, chacha20_block(key, ctr, nonce)[:32]))
        r = cc.oracle_search(g["post"], cc.known_plaintext_oracle(ctr, nonce, plain, ct), budget)
        out["oracle_check_ok"] = (r["found"] == (rank is not None)) and (not r["found"] or r["candidates"] == rank)
    return out


def _run(job):
    return trial(*job)


def summarize(rows: list[dict], conds: list[str], copies: list[int]) -> dict:
    S = {}
    for c in conds:
        S[c] = {}
        for k in copies:
            R = [r for r in rows if r["cond"] == c and r["copies"] == k]
            n = len(R)
            if not n:
                continue
            ranks = [r["oracle_rank"] for r in R if r["oracle_rank"]]
            S[c][k] = {
                "n": n,
                "state_detected": sum(r["state_detected"] for r in R),
                "exact_em": sum(r["exact_em"] for r in R),
                "exact_majority": sum(r["exact_majority"] for r in R),
                "oracle_found": sum(r["oracle_found"] for r in R),
                "oracle_median_candidates": float(np.median(ranks)) if ranks else None,
                "copies_found_true_mean": float(np.mean([r["copies_found_true"] for r in R])),
                "copies_found_total_mean": float(np.mean([r["copies_found_total"] for r in R])),
                "bit_errors_state_mean": float(np.mean([r["bit_errors_raw_state"] for r in R])),
                "bit_errors_em_mean": float(np.mean([r["bit_errors_em"] for r in R])),
                "bit_errors_majority_mean": float(np.mean([r["bit_errors_majority"] for r in R])),
                "k_median": float(np.median([r["k"] for r in R])),
            }
    return S


def wilson(x: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = x / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, m - h), min(1.0, m + h)


def table_md(S: dict, budget_log: int, meta: dict) -> str:
    L = ["# E7: ChaCha20 kopya sayısı deneyi", "",
         f"- {meta['n']} anahtar / hücre, arka plan {meta['size_mb']} MB (%{int(meta['zero_frac'] * 100)} sıfır sayfa), "
         f"doğrulayıcı bütçesi 2^{budget_log}, süre {meta['minutes']} dk",
         "- Kopya = 1 durum matrisi + (c-1) ham anahtar kopyası; hepsi aynı bozulma modeliyle, bağımsız bozuldu.",
         "- Tam (EM): doğrulayıcı olmadan en olası anahtar doğru. Çoğunluk: bit bazında çoğunluk oyu. "
         "Doğrulayıcı ile: gerçek anahtar ilk 2^B aday içinde. Oranlar % (parantez içinde %95 Wilson aralığı).", "",
         "| Bozulma | Kopya | Bulunan kopya (ort.) | Kalan bit hatası: tek kopya → EM | Tam (EM) | Tam (çoğunluk) "
         "| Doğrulayıcı ile | Medyan aday |",
         "|---|---|---|---|---|---|---|---|"]
    for c, row in S.items():
        for k, s in row.items():
            n = s["n"]
            lo, hi = wilson(s["oracle_found"], n)
            elo, ehi = wilson(s["exact_em"], n)
            mc = "-" if s["oracle_median_candidates"] is None else f"{s['oracle_median_candidates']:.0f}"
            L.append(f"| {c} | {k} | {s['copies_found_true_mean'] + 1:.2f} | {s['bit_errors_state_mean']:.1f} → "
                     f"{s['bit_errors_em_mean']:.2f} | {100 * s['exact_em'] / n:.1f} ({100 * elo:.0f}-{100 * ehi:.0f}) | "
                     f"{100 * s['exact_majority'] / n:.1f} | {100 * s['oracle_found'] / n:.1f} "
                     f"({100 * lo:.0f}-{100 * hi:.0f}) | {mc} |")
    return "\n".join(L) + "\n"


def plot(S: dict, copies: list[int], budget_log: int, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pal = ["#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2", "#ec4647"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, key, title in ((axes[0], "exact_em", "Doğrulayıcısız tam kurtarma (EM)"),
                           (axes[1], "oracle_found", f"Doğrulayıcı ile (bütçe 2^{budget_log} aday)")):
        for i, (c, row) in enumerate(S.items()):
            xs = [k for k in copies if k in row]
            ys = [100 * row[k][key] / row[k]["n"] for k in xs]
            ci = [wilson(row[k][key], row[k]["n"]) for k in xs]
            ax.plot(xs, ys, marker="o", lw=2, color=pal[i % len(pal)], label=c)
            ax.fill_between(xs, [100 * a for a, _ in ci], [100 * b for _, b in ci], color=pal[i % len(pal)],
                            alpha=0.12, lw=0)
        ax.set_xscale("log", base=2)
        ax.set_xticks(copies)
        ax.set_xticklabels([str(k) for k in copies])
        ax.set_xlabel("Bellekteki kopya sayısı")
        ax.set_title(title, fontsize=11)
        ax.grid(alpha=0.3)
        ax.set_ylim(-2, 102)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("Kurtarılan anahtar (%)")
    axes[1].legend(title="Bozulma", frameon=False, fontsize=9)
    fig.suptitle("ChaCha20 anahtar kurtarma oranı ve kopya sayısı (E7)", fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=200, help="hücre başına anahtar (deneme) sayısı")
    ap.add_argument("--conditions", default=DEFAULT_CONDS)
    ap.add_argument("--copies", default=DEFAULT_COPIES)
    ap.add_argument("--budget-log", type=int, default=16, help="doğrulayıcı aday bütçesi 2^B (final testte 16)")
    ap.add_argument("--size-mb", type=float, default=2.0, help="arka plan tamponu (MB)")
    ap.add_argument("--zero-frac", type=float, default=0.5, help="arka plandaki sıfır sayfa oranı")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=7000)
    ap.add_argument("--check-oracle", action="store_true", help="gerçek doğrulayıcıyla eşdeğerliği de denetle (yavaş)")
    ap.add_argument("--out", default="sonuclar/e7")
    a = ap.parse_args(argv)
    conds = [c.strip() for c in a.conditions.split(",") if c.strip()]
    copies = [int(x) for x in a.copies.split(",")]
    size = int(a.size_mb * (1 << 20)) // PAGE * PAGE
    budget = 1 << a.budget_log
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for ci, c in enumerate(conds):
        for k in copies:
            for t in range(a.n):
                # aynı anahtar/nonce tohumu tüm kopya sayılarında: eşleştirilmiş karşılaştırma
                jobs.append((c, k, a.seed + 100000 * ci + t, size, a.zero_frac, budget, a.check_oracle))
    t0 = time.time()
    print(f"E7: {len(conds)} bozulma x {len(copies)} kopya sayısı x {a.n} anahtar = {len(jobs)} deneme", flush=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(_run, jobs, chunksize=8)):
            rows.append(r)
            if (i + 1) % max(1, len(jobs) // 20) == 0:
                print(f"  {i + 1}/{len(jobs)}  {time.time() - t0:.0f} sn", flush=True)
    if a.check_oracle:
        bad = [r for r in rows if not r.get("oracle_check_ok", True)]
        print(f"Doğrulayıcı eşdeğerlik kontrolü: {len(rows) - len(bad)}/{len(rows)} aynı")
    S = summarize(rows, conds, copies)
    meta = {"n": a.n, "size_mb": a.size_mb, "zero_frac": a.zero_frac, "budget_log": a.budget_log,
            "minutes": round((time.time() - t0) / 60, 1), "time": time.strftime("%Y-%m-%d %H:%M")}
    (out / "e7_sonuclar.json").write_text(json.dumps({"meta": meta, "summary": S, "trials": rows}, indent=1),
                                          encoding="utf-8")
    md = table_md(S, a.budget_log, meta)
    (out / "e7_tablo.md").write_text(md, encoding="utf-8")
    try:
        plot(S, copies, a.budget_log, out / "e7_kopya_sayisi.png")
    except ImportError:
        print("matplotlib yok: grafik atlandı (pip install matplotlib)")
    print(md)
    print(f"Çıktı: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
