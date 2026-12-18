"""Rapordaki her sayıyı ham sonuç dosyalarında arar; bulunamayanları bağlamıyla listeler.

Kullanım: python sayi_kontrol.py RAPOR.md [ham_klasör ...]   (varsayılan: bu dosyanın yanındaki ham/)
Bulunamayan bir sayı hatalı demek değildir (türetilmiş oran, yıl, kaynak numarası olabilir); elle bakılır.
"""
import re, sys, json
from pathlib import Path

def norm(tok: str) -> set[str]:
    t = tok.replace("\u2212", "-")
    out = {t}
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):          # 1.814 -> 1814 (binlik)
        out.add(t.replace(".", ""))
    if "," in t:                                         # 99,72 -> 99.72
        out.add(t.replace(".", "").replace(",", "."))
    v = set(out)
    for x in v:                                          # 100 <-> 100.0 / 100.00
        try:
            f = float(x)
            out |= {f"{f:g}", f"{f:.1f}", f"{f:.2f}", f"{f:.3f}", f"{f:.4f}"}
        except ValueError:
            pass
    return out

def main():
    rep = Path(sys.argv[1]).read_text(encoding="utf-8")
    dirs = [Path(p) for p in sys.argv[2:]] or [Path(__file__).parent / "ham"]
    corpus = set()
    for d in dirs:
        for f in d.rglob("*"):
            if f.suffix in (".md", ".json", ".txt") and f.is_file():
                txt = f.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(r"-?\d+(?:[.,]\d+)?", txt):
                    corpus |= norm(m.group())
    body = rep.split("# Kaynakça")[0]
    miss = []
    for m in re.finditer(r"(?<![\w\[])(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)(?![\w\]])", body):
        tok = m.group(1)
        if len(tok) <= 1 or re.fullmatch(r"20\d\d", tok):   # tek rakam ve yıllar atlanır
            continue
        if not (norm(tok) & corpus):
            ctx = body[max(0, m.start() - 50):m.end() + 30].replace("\n", " ")
            miss.append((tok, ctx))
    print(f"{len(miss)} sayı ham dosyalarda bulunamadı (elle kontrol):")
    for tok, ctx in miss:
        print(f"  {tok:>10}  …{ctx}…")

if __name__ == "__main__":
    main()
