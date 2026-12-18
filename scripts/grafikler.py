"""H5/H6 sonuç grafikleri (PNG, 200 dpi; rapora doğrudan eklenebilir).

Var olan sonuç dosyalarını okur, olmayanları atlar:
  <data>/model/test_sonuclari/ozet.json     -> h5_bozulma_kurtarma.png  (final test: algoritmaya göre kurtarma)
  <data>/model/karsilastirma/ozet.json      -> h6_aes_karsilastirma.png, h6_chacha_karsilastirma.png, h6_hiz_araclar.png
  <data>/model/hiz/hiz.json                 -> h6_hiz_boyut.png, h6_esik.png
  --e7 <klasör>/e7_sonuclar.json            -> e7_kopya_sayisi.png
Kullanım: python scripts/grafikler.py --data E:\\cs-data [--e7 E:\\cs-data\\model\\e7\\e7_sonuclar.json]
Çıktı: <data>/model/grafikler/
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

PAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TXT2 = "#666666"
COND_TR = {"none": "Bozulma yok", "sym:0.01": "%1 simetrik", "sym:0.03": "%3 simetrik",
           "asym0:0.10": "%10 asimetrik"}
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": "#191919",
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.titlesize": 11})


def _style(ax, ygrid=True):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if ygrid:
        ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)


def _bars(ax, groups, series, values, colors, ylabel=None, ylim=(0, 105), fmt="{:.0f}"):
    """groups: x etiketleri; series: seri adları; values[s][g] (None = yok)."""
    n = len(series)
    w = 0.8 / n
    for i, s in enumerate(series):
        xs = [g + (i - (n - 1) / 2) * w for g in range(len(groups))]
        ys = [values[s][g] if values[s][g] is not None and not (isinstance(values[s][g], float) and math.isnan(values[s][g])) else 0
              for g in range(len(groups))]
        ax.bar(xs, ys, w * 0.9, color=colors[i], label=s, edgecolor="white", linewidth=1)
        for x, y, v in zip(xs, ys, [values[s][g] for g in range(len(groups))]):
            if v is None or (isinstance(v, float) and math.isnan(v)):
                ax.text(x, 1, "–", ha="center", va="bottom", fontsize=7, color=TXT2)
            elif n <= 4:
                ax.text(x, y + 1, fmt.format(y), ha="center", va="bottom", fontsize=7, color=TXT2)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([COND_TR.get(g, g) for g in groups], fontsize=9)
    if ylim:
        ax.set_ylim(*ylim)
    if ylabel:
        ax.set_ylabel(ylabel)
    _style(ax)


def h5_plot(oz: dict, path: Path):
    S = oz["summary"]
    conds = list(S)
    series = {"AES-128": lambda t: t["by_algo"].get("aes128"), "AES-256": lambda t: t["by_algo"].get("aes256"),
              "ChaCha20": lambda t: t["by_algo"].get("chacha20"),
              "ChaCha20 + doğrulayıcı": lambda t: [t["chacha"]["oracle_found"], t["chacha"]["keys"]]}
    vals = {s: [] for s in series}
    for c in conds:
        for s, f in series.items():
            x = f(S[c])
            vals[s].append(100 * x[0] / x[1] if x and x[1] else None)
    fig, ax = plt.subplots(figsize=(8, 4))
    _bars(ax, conds, list(series), vals, PAL, "Kurtarılan anahtar (%)")
    n = {s: (series[s](S[conds[0]]) or [0, 0])[1] for s in series}
    ax.set_title(f"Bağımsız test: bozulma koşuluna göre kurtarma ({oz['meta']['dumps']} döküm)")
    fig.legend(ax.get_legend_handles_labels()[0], [f"{s} (n={n[s]})" for s in series], frameon=False, fontsize=8,
               ncol=4, loc="lower center")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def h6_metric_plot(oz: dict, fam: str, path: Path):
    S = oz["summary"]["cond"]
    conds = list(S)
    names = [k.split("|")[0] for k in S[conds[0]]["metrics"] if k.endswith("|" + fam) and not k.startswith("cryptostack+")]
    from karsilastirma import LABEL
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, key, title in zip(axes, ("precision", "recall", "f1"), ("Kesinlik", "Duyarlılık", "F1")):
        vals = {LABEL.get(t, t): [None if S[c]["metrics"][f"{t}|{fam}"][key] is None else
                                  100 * S[c]["metrics"][f"{t}|{fam}"][key] for c in conds] for t in names}
        cols = [PAL[0] if t == "cryptostack" else PAL[1 + i % 7] for i, t in enumerate(names)]
        if fam == "chacha":     # doğrulayıcılı CryptoStack (yanlış pozitif olamaz: kesinlik %100)
            mo = [S[c]["metrics"].get("cryptostack+oracle|chacha") for c in conds]
            vals[LABEL["cryptostack+oracle"]] = [None if m is None else
                                                 (100.0 if key == "precision" else
                                                  None if m.get(key) is None else 100 * m[key]) for m in mo]
            cols = cols + [PAL[6]]
        _bars(ax, conds, list(vals), vals, cols, "%" if key == "precision" else None)
        ax.set_title(title)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=9, ncol=len(l), loc="lower center")
    fam_tr = "AES-128 / AES-256" if fam == "aes" else "ChaCha20"
    fig.suptitle(f"{fam_tr}: araç karşılaştırması (aynı bozulmuş bellek, {oz['summary']['dumps']} döküm)", fontsize=12)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def h6_speed_tools(oz: dict, path: Path):
    from karsilastirma import LABEL
    S = oz["summary"]["cond"]
    c = "none" if "none" in S else list(S)[0]
    mb = {LABEL.get(t, t): v for t, v in S[c]["MBps"].items() if v}
    items = sorted(mb.items(), key=lambda kv: kv[1])
    fig, ax = plt.subplots(figsize=(7, 0.5 * len(items) + 1.2))
    ax.barh([k for k, _ in items], [v for _, v in items],
            color=[PAL[0] if k == "CryptoStack" else "#9c9c9c" for k, _ in items], height=0.6)
    for i, (_k, v) in enumerate(items):
        ax.text(v * 1.08, i, f"{v:.1f} MB/s", va="center", fontsize=8, color=TXT2)
    ax.set_xscale("log")
    ax.set_xlabel("Tarama hızı, MB/s (sıfır olmayan bellek, tek çekirdek, log ölçek)")
    ax.set_title("Tarama hızı (bozulmasız koşul)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def hiz_plots(hz: dict, out: Path):
    if hz.get("sizes"):
        conds = sorted({r["condition"] for r in hz["sizes"]})
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        for i, c in enumerate(conds):
            R = sorted([r for r in hz["sizes"] if r["condition"] == c], key=lambda r: r["size_GB"])
            xs = [r["size_GB"] for r in R]
            axes[0].plot(xs, [r["seconds_total"] / 60 for r in R], marker="o", lw=2, color=PAL[i], label=COND_TR.get(c, c))
            axes[1].plot(xs, [r["MBps_dump"] for r in R], marker="o", lw=2, color=PAL[i], label=COND_TR.get(c, c))
        for ax, yl in zip(axes, ("Tarama süresi (dk)", "MB/s (döküm boyutuna göre)")):
            ax.set_xscale("log", base=2)
            xs = sorted({r["size_GB"] for r in hz["sizes"]})
            ax.set_xticks(xs)
            ax.set_xticklabels([f"{x:g} GB" for x in xs])
            ax.set_xlabel("Döküm boyutu")
            ax.set_ylabel(yl)
            ax.set_ylim(bottom=0)
            _style(ax)
            ax.grid(axis="x", alpha=0.3)
        axes[0].legend(frameon=False, fontsize=8)
        fig.suptitle("CryptoStack tarama süresi ve döküm boyutu", fontsize=12)
        fig.tight_layout()
        fig.savefig(out / "h6_hiz_boyut.png", dpi=200)
        plt.close(fig)
    if hz.get("sweep"):
        R = hz["sweep"]
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        th = [r["threshold"] for r in R]
        axes[0].plot(th, [r["candidates_per_MB"] for r in R], marker="o", lw=2, color=PAL[0])
        axes[0].set_ylabel("Aday pencere / MB")
        axes[0].set_yscale("log")
        axes[1].plot(th, [100 * r["artifacts_stage1"] / max(r["artifacts"], 1) for r in R], marker="o", lw=2,
                     color=PAL[0], label="Aşama 1'in yakaladığı artık")
        axes[1].plot(th, [100 * r["keys_recovered"] / max(r["keys"], 1) for r in R], marker="s", lw=2,
                     color=PAL[1], label="Kurtarılan AES anahtarı")
        axes[1].set_ylabel("%")
        axes[1].legend(frameon=False, fontsize=8)
        for ax in axes:
            ax.set_xlabel("Aşama 1 eşiği")
            _style(ax)
        for r, ax in ((R, axes[0]),):
            for x, y, m in zip(th, [q["candidates_per_MB"] for q in R], [q["MBps"] for q in R]):
                ax.annotate(f"{m:.1f} MB/s", (x, y), textcoords="offset points", xytext=(0, 6), ha="center",
                            fontsize=7, color=TXT2)
        fig.suptitle(f"Aşama 1 eşiği: hız ve duyarlılık ({hz['meta']['sweep_condition']})", fontsize=12)
        fig.tight_layout()
        fig.savefig(out / "h6_esik.png", dpi=200)
        plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--e7", default=None)
    a = ap.parse_args(argv)
    m = Path(a.data) / "model"
    out = m / "grafikler"
    out.mkdir(parents=True, exist_ok=True)
    made = []
    p = m / "test_sonuclari" / "ozet.json"
    if p.exists():
        h5_plot(json.loads(p.read_text(encoding="utf-8")), out / "h5_bozulma_kurtarma.png")
        made.append("h5_bozulma_kurtarma.png")
    p = m / "karsilastirma" / "ozet.json"
    if p.exists():
        oz = json.loads(p.read_text(encoding="utf-8"))
        for fam in ("aes", "chacha"):
            h6_metric_plot(oz, fam, out / f"h6_{fam}_karsilastirma.png")
            made.append(f"h6_{fam}_karsilastirma.png")
        h6_speed_tools(oz, out / "h6_hiz_araclar.png")
        made.append("h6_hiz_araclar.png")
    p = m / "hiz" / "hiz.json"
    if p.exists():
        hiz_plots(json.loads(p.read_text(encoding="utf-8")), out)
        made += ["h6_hiz_boyut.png", "h6_esik.png"]
    if a.e7 and Path(a.e7).exists():
        import e7_kopya_sayisi as e7
        d = json.loads(Path(a.e7).read_text(encoding="utf-8"))
        S = {c: {int(k): v for k, v in row.items()} for c, row in d["summary"].items()}
        copies = sorted({k for row in S.values() for k in row})
        e7.plot(S, copies, d["meta"]["budget_log"], out / "e7_kopya_sayisi.png")
        made.append("e7_kopya_sayisi.png")
    print("Grafikler:", out)
    for f in made:
        print("  ", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
