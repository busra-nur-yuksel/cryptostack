"""Çürümüş ChaCha20 anahtarlarını kurtarma: kopya arama + olasılıksal birleştirme + güven sıralı adaylar.

Sorun: ChaCha20 durum matrisinde (RFC 8439) anahtarın kendisinde hiç fazlalık yoktur. AES çizelgesindeki
gibi anahtardan türetilmiş başka bitler yoktur, tek bir kopyadaki bozuk bitler düzeltilemez.
Bilgi kaynakları ise şunlardır:

1. Bellekteki DİĞER kopyalar: ham anahtar (ör. Python bytes nesnesi, OpenSSL bağlamındaki
   anahtar|sayaç|nonce düzeni), eski/serbest bırakılmış durum matrisleri. Bunların hiçbirinde sabit yoktur,
   tek başlarına bulunamazlar. Ama durum matrisi bulunduktan sonra, onun (çürümüş) anahtarına Hamming
   uzaklığı küçük olan 32 baytlık diziler dökümün tamamında aranabilir. Rastgele 256 bit için uzaklık
   ~Bin(256, 0.5) (ort. 128) olduğundan eşik COPY_MAX = 72 bitte konum başına yanlış eşleşme ~1e-12'dir.
2. Bozulma kanalı: durum matrisindeki 128 bitlik sabit "expand 32-byte k" bilinir. Hangi bitlerin
   hangi yöne çevrildiği bu kopyanın kanalını verir (0->1 ve 1->0 oranları ayrı ayrı). Soğuk önyüklemede
   bozulma büyük ölçüde tek yönlüdür (taban durumuna doğru). Taban durumunda OLMAYAN gözlenmiş bir bit
   neredeyse kesin doğrudur.
3. Birleştirme: her kopya için ikili asimetrik kanal (a = P(0->1), b = P(1->0)), anahtar bitleri için
   EM ile sonsal olasılık. Durum kopyalarının sabit bitleri kanal tahmininde bilinen etiket olarak
   kullanılır. Sonuç: en olası anahtar ve her bit için güven.
4. Güven sıralı aday listesi: tam eşleşme yoksa, en az güvenilen k bitin 2^k kombinasyonu denenir. Dış
   bir doğrulayıcı (ör. bilinen başlıklı şifreli dosya) varsa anahtar bu listeden bulunur. Raporlanan ölçüt:
   gerçek anahtarın listede yer alması için gereken en küçük k (yani "ilk 2^k aday içinde").
"""
from __future__ import annotations

import heapq

import numpy as np

from ..crypto.chacha20 import chacha20_block

CONST = np.frombuffer(b"expand 32-byte k", np.uint8)
COPY_MAX = 72          # bit (256 üzerinden)
CLUSTER_MAX = 72
RAW_MAX = 64           # bir anahtar için birleştirmeye alınan en yakın ham kopya sayısı (bellek sınırı)


def bits(b: np.ndarray) -> np.ndarray:
    return np.unpackbits(np.asarray(b, np.uint8))


def find_copies(buf: np.ndarray, keys: list[np.ndarray], max_bits: int = COPY_MAX,
                cap: int = RAW_MAX) -> list[list[int]]:
    """Her anahtar için buf içinde 4 bayt hizalı, Hamming uzaklığı <= max_bits olan 32 baytlık dizilerin
    ofsetleri (en yakından uzağa, en çok cap tane). Vektörel: kelime başına 8 XOR + popcount.

    Ağır çürümede anahtar taban duruma (çoğu 0) kayar; o zaman dökümdeki sıfır sayfaları da <= max_bits
    eşleşir ve yüz binlerce "kopya" çıkar. cap en yakınları tutar: bellek sınırlı, ağır çürümede zaten
    kurtarma mümkün değil."""
    n = buf.size // 4
    out: list[list[int]] = [[] for _ in keys]
    if n < 8 or not keys:
        return out
    W = buf[: 4 * n].view("<u4")
    for ki, k in enumerate(keys):
        kw = np.frombuffer(np.asarray(k, np.uint8).tobytes(), "<u4")
        # ön eleme: ilk iki kelimenin uzaklığı (64 bit) zaten > max_bits ise atla
        d = np.bitwise_count(W[: n - 7] ^ kw[0]).astype(np.int16)
        d += np.bitwise_count(W[1: n - 6] ^ kw[1])
        cand = np.nonzero(d <= max_bits)[0]
        if cand.size == 0:
            continue
        tot = d[cand].astype(np.int32)
        for j in range(2, 8):
            tot += np.bitwise_count(W[cand + j] ^ kw[j])
        keep = cand[tot <= max_bits]
        dist = tot[tot <= max_bits]
        order = np.argsort(dist, kind="stable")[:cap]        # en yakınları tut
        out[ki] = [int(4 * keep[i]) for i in order]
    return out


def channel_from_const(state_const: np.ndarray) -> tuple[float, float, int, int]:
    """Gözlenen 16 baytlık sabitten (a=P(0->1), b=P(1->0)) ve sayımlar."""
    t, o = bits(CONST), bits(state_const)
    n0, n1 = int((t == 0).sum()), int((t == 1).sum())
    up = int(((t == 0) & (o == 1)).sum())
    down = int(((t == 1) & (o == 0)).sum())
    return up / max(n0, 1), down / max(n1, 1), up, down


def combine(copies: list[np.ndarray], consts: list[np.ndarray | None], iters: int = 30
            ) -> tuple[np.ndarray, np.ndarray]:
    """copies: her biri 32 bayt (aynı anahtarın çürümüş kopyaları); consts: durum kopyaları için gözlenen
    16 baytlık sabit, ham kopyalar için None. (anahtar 32 bayt, bit başına P(bit=1) [256]) döndürür."""
    O = np.stack([bits(c) for c in copies]).astype(np.float64)          # (C, 256)
    C = O.shape[0]
    T = bits(CONST)
    # başlangıç: sabitten bilinen kanal, yoksa küçük simetrik oran
    a = np.full(C, 0.02)
    b = np.full(C, 0.02)
    pri = []
    for c in range(C):
        if consts[c] is not None:
            oc = bits(consts[c])
            pri.append((float(((T == 0) & (oc == 1)).sum()) + 0.5, float((T == 0).sum()) + 1.0,
                        float(((T == 1) & (oc == 0)).sum()) + 0.5, float((T == 1).sum()) + 1.0))
        else:
            pri.append((0.5, 1.0, 0.5, 1.0))                                 # zayıf önsel
        a[c], b[c] = pri[c][0] / pri[c][1], pri[c][2] / pri[c][3]
    post = O.mean(0)
    for _ in range(iters):
        a = np.clip(a, 1e-4, 0.45)
        b = np.clip(b, 1e-4, 0.45)
        # E: log P(o | bit=1), log P(o | bit=0)
        l1 = (O * np.log(1 - b)[:, None] + (1 - O) * np.log(b)[:, None]).sum(0)
        l0 = (O * np.log(a)[:, None] + (1 - O) * np.log(1 - a)[:, None]).sum(0)
        post = 1 / (1 + np.exp(np.clip(l0 - l1, -50, 50)))
        # M: sayımlar + önsel (sabit bitleri)
        for c in range(C):
            up = ((1 - post) * O[c]).sum() + pri[c][0]
            z = (1 - post).sum() + pri[c][1]
            dn = (post * (1 - O[c])).sum() + pri[c][2]
            o = post.sum() + pri[c][3]
            a[c], b[c] = up / z, dn / o
    key = np.packbits((post > 0.5).astype(np.uint8))
    return key, post


def rank_bits_needed(post: np.ndarray, true_key: np.ndarray) -> int:
    """Gerçek anahtarın güven sıralı aday listesinde yer alması için gereken en küçük k (ilk 2^k aday).
    Hatalı bit yoksa 0. Liste: en belirsiz k bitin tüm kombinasyonları."""
    est = (post > 0.5).astype(np.uint8)
    wrong = np.nonzero(est != bits(true_key))[0]
    if wrong.size == 0:
        return 0
    order = np.argsort(np.abs(post - 0.5), kind="stable")             # en belirsiz önce
    rank = np.empty(256, np.int64)
    rank[order] = np.arange(256)
    return int(rank[wrong].max()) + 1


def cluster(keys: list[np.ndarray]) -> list[list[int]]:
    used = [False] * len(keys)
    groups = []
    for i in range(len(keys)):
        if used[i]:
            continue
        g = [j for j in range(i, len(keys)) if not used[j]
             and int(np.bitwise_count(keys[i] ^ keys[j]).sum()) <= CLUSTER_MAX]
        for j in g:
            used[j] = True
        groups.append(g)
    return groups


def combine_group(states: list[np.ndarray], raw: list[np.ndarray]) -> dict:
    """states: aynı anahtarın 64 baytlık gözlenen durum kopyaları; raw: 32 baytlık ham kopyalar."""
    copies = [s[16:48] for s in states] + list(raw)
    consts = [s[:16] for s in states] + [None] * len(raw)
    key, post = combine(copies, consts)
    order = np.argsort(np.abs(post - 0.5), kind="stable")
    return {"key": key.tobytes().hex(), "post": post, "n_state": len(states), "n_raw": len(raw),
            "uncertain_bits": int((np.abs(post - 0.5) < 0.45).sum()),
            "least_confident_bits": order[:32].tolist()}


def recover(states: list[tuple[int, np.ndarray]], buf: np.ndarray | None = None) -> list[dict]:
    """states: (ofset, 64 baytlık gözlenen durum), ofsetler buf içinde. Aynı anahtarın kopyalarını kümeler,
    buf verilirse ham kopyaları arar (durumların kendi anahtar baytları hariç) ve birleştirir."""
    keys = [s[16:48] for _, s in states]
    out = []
    for g in cluster(keys):
        own = {states[j][0] + 16 for j in g}
        raw = []
        if buf is not None:
            seen = set()
            for o in find_copies(buf, [keys[g[0]]])[0]:
                if any(abs(o - x) < 32 for x in own) or o in seen:
                    continue
                seen.add(o)
                raw.append(buf[o:o + 32].copy())
        r = combine_group([states[j][1] for j in g], raw)
        r["members"] = g
        out.append(r)
    return out


def evaluate_key(true_hex: str, groups: list[dict]) -> dict | None:
    """Bilinen bir ChaCha20 anahtarı için en yakın grup: tam eşleşme, kalan bit hatası, gereken k."""
    t = np.frombuffer(bytes.fromhex(true_hex), np.uint8)
    best = None
    for g in groups:
        d = int(np.bitwise_count(np.frombuffer(bytes.fromhex(g["key"]), np.uint8) ^ t).sum())
        if best is None or d < best[0]:
            best = (d, g)
    if best is None or best[0] > CLUSTER_MAX:
        return None
    d, g = best
    return {"exact": d == 0, "bit_errors": d, "k": rank_bits_needed(g["post"], t),
            "n_state": g["n_state"], "n_raw": g["n_raw"]}


# --- Tek kopya: kanaldan türetilen olasılığa göre sıralı aday sayımı + doğrulayıcı ---
#
# Tek bir durum kopyasında anahtarda fazlalık yoktur. Ama aynı matristeki 128 bitlik sabit o kopyanın
# bozulma kanalını (a=P(0->1), b=P(1->0)) verir. combine() bu kanalı sabit bitlerinden tahmin edip her
# anahtar biti için sonsal olasılık (post) üretir; tek kopya durumu combine([key],[const]) ile kurulur.
# Asimetrik (tek yönlü) bozulmada taban durumunda OLMAYAN gözlenmiş bitler post~1/0 (neredeyse kesin),
# yalnızca taban durumunda gözlenmiş bitler belirsizdir -> arama uzayı kör Hamming aramasına göre küçülür.
#
# Dış doğrulayıcı (bilinen düz metin / yakalanmış şifreli veri) varsa adaylar en olasıdan başlayarak
# üretilir ve doğrulayıcıya karşı denenir. Doğrulayıcı yalnızca evet/hayır döndürür, anahtar sızdırmaz.


def single_copy_posterior(state: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """64 baytlık tek durum kopyasından (anahtar baytları [16:48], sabit [:16]) anahtar biti sonsalları."""
    return combine([state[16:48]], [state[:16]])


def enumerate_candidates(post: np.ndarray, max_candidates: int):
    """post (256) için anahtar adaylarını azalan olabilirlik sırasıyla üretir (en olası MAP ilk).
    Her bir biti çevirmenin bedeli |logit(post)|; alt kümeler en-iyi-önce (best-first) yığınla sıralanır."""
    p = np.clip(post, 1e-9, 1 - 1e-9)
    est = (p > 0.5).astype(np.uint8)
    cost = np.abs(np.log(p / (1 - p)))                      # biti MAP'ten ters çevirmenin bedeli
    order = np.argsort(cost, kind="stable")                 # en ucuz (en belirsiz) önce
    c = cost[order]
    n = 0
    yield np.packbits(est), n                               # MAP adayı
    n += 1
    if n >= max_candidates or order.size == 0:
        return
    heap = [(float(c[0]), 0, (0,))]                         # (toplam bedel, son indeks, çevrilen order-indeksleri)
    while heap and n < max_candidates:
        tot, j, flips = heapq.heappop(heap)
        cand = est.copy()
        cand[order[list(flips)]] ^= 1
        yield np.packbits(cand), n
        n += 1
        if j + 1 < order.size:
            heapq.heappush(heap, (tot + float(c[j + 1]), j + 1, flips + (j + 1,)))        # genişlet
            heapq.heappush(heap, (tot - float(c[j]) + float(c[j + 1]), j + 1, flips[:-1] + (j + 1,)))  # son biti değiştir


def known_plaintext_oracle(counter: int, nonce: bytes, known_plain: bytes, ciphertext: bytes):
    """Yakalanmış şifreli verinin ilk bloğunun (<=64 bayt) bir kısmı düz metin olarak biliniyorsa
    verify(32 baytlık anahtar)->bool döndürür. Anahtar yalnızca evet/hayır ile doğrulanır."""
    m = min(len(known_plain), len(ciphertext), 64)
    kp, ct = known_plain[:m], ciphertext[:m]

    def verify(key: bytes) -> bool:
        ks = chacha20_block(key, counter, nonce)[:m]
        return bytes(a ^ b for a, b in zip(ct, ks)) == kp

    return verify


def oracle_search(post: np.ndarray, verify, max_candidates: int = 1 << 18) -> dict:
    """Olasılık sıralı adayları doğrulayıcıya karşı dener. {found, candidates, key} döndürür.
    candidates: doğrulayıcının çağrıldığı aday sayısı (bulununca durur)."""
    for cand, i in enumerate_candidates(post, max_candidates):
        if verify(cand.tobytes()):
            return {"found": True, "candidates": i + 1, "key": cand.tobytes().hex()}
    return {"found": False, "candidates": max_candidates, "key": None}


def simulate_recovery(true_hex: str, groups: list[dict], seed: int = 0, budget: int = 1 << 16) -> dict | None:
    """Final test için doğrulayıcı simülasyonu: yakalanmış trafik yokken, gerçek anahtarla (açık sayaç/nonce
    ve 32 baytlık bilinen düz metinle) kısa bir şifreli blok üretilir -> doğrulayıcı. Kurtarma yalnızca
    evet/hayır görür, anahtarı GÖRMEZ. En yakın grubun sonsalıyla olasılık sıralı arama yapılır.
    {found, candidates, budget} döndürür; grup yoksa None."""
    t = np.frombuffer(bytes.fromhex(true_hex), np.uint8)
    best = None
    for g in groups:
        d = int(np.bitwise_count(np.frombuffer(bytes.fromhex(g["key"]), np.uint8) ^ t).sum())
        if best is None or d < best[0]:
            best = (d, g)
    if best is None or best[0] > CLUSTER_MAX:
        return None
    r = np.random.default_rng([seed, int.from_bytes(bytes.fromhex(true_hex)[:4], "little")])
    nonce = bytes(r.integers(0, 256, 12, dtype=np.uint8))          # protokolde açık
    ctr = int(r.integers(0, 2 ** 31))
    plain = bytes(r.integers(0, 256, 32, dtype=np.uint8))          # bilinen başlık
    ct = bytes(x ^ y for x, y in zip(plain, chacha20_block(bytes.fromhex(true_hex), ctr, nonce)[:32]))
    res = oracle_search(best[1]["post"], known_plaintext_oracle(ctr, nonce, plain, ct), budget)
    return {"found": res["found"], "candidates": res["candidates"], "budget": budget}
