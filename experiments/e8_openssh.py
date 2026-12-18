"""E8: Gerçek doğrulayıcı - yakalanmış OpenSSH chacha20-poly1305@openssh.com oturumu.

Girdi: oturum açıkken alınan VM bellek dökümü (VirtualBox ELF) + aynı oturumun tcpdump kaydı (pcap).
1) pcap'ten SSH bağlantıları çözülür: sürüm satırı, açık KEXINIT/NEWKEYS paketleri, pazarlıkla seçilen
   şifre (yalnızca chacha20-poly1305 bağlantıları), kex-strict, şifreli ilk paketlerin sıra numaraları.
2) Bellekte anahtar arama (GERÇEK doğrulayıcı): dökümdeki her 8 bayt hizalı, rastgele görünen 32 baytlık
   pencere "başlık anahtarı" adayı olarak denenir: ChaCha20(K, nonce=sıra no) ile şifreli uzunluk alanı
   çözülür; iki ardışık paketin uzunluğu da geçerli (8'in katı, akıştaki bayt sayısıyla uyumlu) olmalıdır.
   Ana anahtar adayları Poly1305 etiketiyle (128 bit) doğrulanır. Doğrulayıcı anahtarı görmez, yalnızca
   yakalanmış trafiğe karşı evet/hayır der.
3) Bulunan anahtarların bellekteki tüm birebir kopyaları sayılır; CryptoStack dedektörünün (durum matrisi,
   sabit "expand 32-byte k") bu anahtarları bulup bulmadığı ayrıca kontrol edilir (--no-scan ile atlanır).
4) Bozulma deneyi: kopyalar gerçek fiziksel konumlarında bozulur (sym %1, %3, %5, asym0 %5, %10; 5 tohum),
   EM ile birleştirilir ve olasılık sıralı adaylar GERÇEK pcap doğrulayıcısına sorulur (2^16 bütçe).
   Not: kopyaların konumu bozulmasız dökümden alınır (yerelleştirme bu deneyin konusu değildir).

Kullanım:
  python experiments/e8_openssh.py --dump E:\\cs-data\\ssh\\ssh_dump.elf --pcap E:\\cs-data\\ssh\\ssh.pcap --data E:\\cs-data
Çıktı: <data>/model/e8/e8_raporu.md, e8.json
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from cryptostack.crypto.chacha20 import chacha20_block  # noqa: E402
from cryptostack.decay import fast as fdecay  # noqa: E402
from cryptostack.scan import iter_page_runs  # noqa: E402
from cryptostack.stage2 import chacha as cc  # noqa: E402

CIPHER = "chacha20-poly1305@openssh.com"
MSG_KEXINIT, MSG_NEWKEYS = 20, 21


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ================================================================== pcap ve TCP
def read_pcap(path: Path):
    """(src, sport, dst, dport, seq, payload, flags) üretir. libpcap (pcapng değil); DLT 1/113/276/101/0."""
    data = path.read_bytes()
    magic = data[:4]
    if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
        e = "<"
    elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        e = ">"
    elif magic == b"\x0a\x0d\x0d\x0a":
        sys.exit("pcapng biçimi desteklenmiyor: tcpdump'ı '-w dosya.pcap' ile çalıştırın (varsayılan pcap).")
    else:
        sys.exit("pcap dosyası tanınmadı")
    linktype = struct.unpack_from(e + "I", data, 20)[0]
    off = 24
    while off + 16 <= len(data):
        _ts, _us, incl, _orig = struct.unpack_from(e + "IIII", data, off)
        pkt = data[off + 16: off + 16 + incl]
        off += 16 + incl
        if linktype == 1:                          # Ethernet
            et, l3 = struct.unpack_from(">H", pkt, 12)[0], 14
            if et == 0x8100:
                et, l3 = struct.unpack_from(">H", pkt, 16)[0], 18
        elif linktype == 113:                      # Linux SLL
            et, l3 = struct.unpack_from(">H", pkt, 14)[0], 16
        elif linktype == 276:                      # Linux SLL2
            et, l3 = struct.unpack_from(">H", pkt, 0)[0], 20
        elif linktype in (101, 12, 14):            # ham IP
            et, l3 = (0x0800 if pkt[0] >> 4 == 4 else 0x86DD), 0
        elif linktype == 0:                        # BSD loopback
            et, l3 = (0x0800 if pkt[4] >> 4 == 4 else 0x86DD), 4
        else:
            sys.exit(f"desteklenmeyen bağlantı türü {linktype}")
        ip = pkt[l3:]
        if et == 0x0800 and len(ip) >= 20 and ip[9] == 6:
            ihl = (ip[0] & 15) * 4
            tot = struct.unpack_from(">H", ip, 2)[0]
            src, dst, tcp = ip[12:16], ip[16:20], ip[ihl:tot]
        elif et == 0x86DD and len(ip) >= 40 and ip[6] == 6:
            plen = struct.unpack_from(">H", ip, 4)[0]
            src, dst, tcp = ip[8:24], ip[24:40], ip[40:40 + plen]
        else:
            continue
        if len(tcp) < 20:
            continue
        sport, dport, seq = struct.unpack_from(">HHI", tcp, 0)
        doff = (tcp[12] >> 4) * 4
        yield src, sport, dst, dport, seq, bytes(tcp[doff:]), tcp[13]


def tcp_streams(path: Path, port: int = 22) -> dict:
    """{(istemci, sport, sunucu, dport): {'c2s': bytes, 's2c': bytes}} - sıra numarasına göre birleştirilir."""
    segs: dict = {}
    syn: dict = {}
    for src, sp, dst, dp, seq, pl, fl in read_pcap(path):
        if port not in (sp, dp):
            continue
        k = (src, sp, dst, dp)
        if fl & 0x02:                              # SYN: başlangıç sıra no
            syn[k] = seq + 1
        if pl:
            segs.setdefault(k, {})[seq] = pl
    out = {}
    for k, d in segs.items():
        start = syn.get(k, min(d))
        buf, nxt = bytearray(), start
        for s in sorted(d, key=lambda s: (s - start) & 0xFFFFFFFF):
            p = d[s]
            rel = (s - nxt) & 0xFFFFFFFF
            if rel > 0x7FFFFFFF:                   # örtüşen (yeniden iletim)
                cut = (nxt - s) & 0xFFFFFFFF
                if cut >= len(p):
                    continue
                p = p[cut:]
            elif rel > 0:                          # boşluk: kayıp segment, burada dur
                break
            buf += p
            nxt = (nxt + len(p)) & 0xFFFFFFFF
        out[k] = bytes(buf)
    conns = {}
    for (src, sp, dst, dp), b in out.items():
        if dp == port:
            conns.setdefault((src, sp, dst, dp), {})["c2s"] = b
        else:
            conns.setdefault((dst, dp, src, sp), {})["s2c"] = b
    return conns


# ================================================================== SSH akışı
def _namelists(payload: bytes) -> list[list[str]]:
    o = 17                                          # tip(1) + çerez(16)
    out = []
    for _ in range(10):
        n = struct.unpack_from(">I", payload, o)[0]
        out.append(payload[o + 4:o + 4 + n].decode(errors="replace").split(","))
        o += 4 + n
    return out


def parse_plain(stream: bytes) -> dict | None:
    """Sürüm satırı + şifresiz paketler. NEWKEYS'e kadar: {kexinit, n_plain, enc_off}."""
    i = stream.find(b"\r\n")
    if not stream.startswith(b"SSH-") or i < 0:
        return None
    o, n, kex = i + 2, 0, None
    while o + 5 <= len(stream):
        L = struct.unpack_from(">I", stream, o)[0]
        if L < 5 or L > 65536 or o + 4 + L > len(stream):
            return None
        payload = stream[o + 5: o + 4 + L - stream[o + 4]]
        o += 4 + L
        n += 1
        if payload and payload[0] == MSG_KEXINIT:
            kex = payload
        if payload and payload[0] == MSG_NEWKEYS:
            return {"version": stream[:i].decode(errors="replace"), "kexinit": kex, "n_plain": n, "enc_off": o}
    return None


def ssh_connections(pcap: Path) -> list[dict]:
    conns = []
    for k, d in tcp_streams(pcap).items():
        if "c2s" not in d or "s2c" not in d:
            continue
        c, s = parse_plain(d["c2s"]), parse_plain(d["s2c"])
        if not c or not s or not c["kexinit"] or not s["kexinit"]:
            continue
        cl, sl = _namelists(c["kexinit"]), _namelists(s["kexinit"])
        strict = "kex-strict-c-v00@openssh.com" in cl[0] and "kex-strict-s-v00@openssh.com" in sl[0]
        enc_c2s = next((x for x in cl[2] if x in sl[2]), None)
        enc_s2c = next((x for x in cl[3] if x in sl[3]), None)
        dirs = {}
        for name, st, p, enc in (("c2s", d["c2s"], c, enc_c2s), ("s2c", d["s2c"], s, enc_s2c)):
            if enc != CIPHER:
                continue
            seq0 = 0 if strict else p["n_plain"]
            dirs[name] = {"stream": st[p["enc_off"]:], "seq0": seq0}
        conns.append({"client_port": k[1], "strict": strict, "cipher": [enc_c2s, enc_s2c],
                      "client": c["version"], "server": s["version"], "dirs": dirs})
    return conns


# ================================================================== ChaCha20 (vektörel, orijinal 64 bit nonce)
def _rotl(v, c):
    return (v << np.uint32(c)) | (v >> np.uint32(32 - c))


def chacha_first_words(K: np.ndarray, counter: int, nonce8: bytes, nwords: int = 1) -> np.ndarray:
    """K: (N, 32) uint8 anahtarlar. OpenSSH düzeni: kelime 12-13 sayaç (64 bit LE), 14-15 nonce (8 bayt).
    Anahtar akışının ilk nwords kelimesini (N, nwords) döndürür."""
    N = K.shape[0]
    kw = np.ascontiguousarray(K).view("<u4").reshape(N, 8).T.astype(np.uint32)
    c = np.frombuffer(b"expand 32-byte k", "<u4")
    n = np.frombuffer(nonce8, "<u4")
    init = [np.full(N, c[i], np.uint32) for i in range(4)] + [kw[i].copy() for i in range(8)] + \
           [np.full(N, counter & 0xFFFFFFFF, np.uint32), np.full(N, counter >> 32, np.uint32),
            np.full(N, n[0], np.uint32), np.full(N, n[1], np.uint32)]
    x = [v.copy() for v in init]

    def qr(a, b, cc_, d):
        x[a] += x[b]; x[d] ^= x[a]; x[d] = _rotl(x[d], 16)
        x[cc_] += x[d]; x[b] ^= x[cc_]; x[b] = _rotl(x[b], 12)
        x[a] += x[b]; x[d] ^= x[a]; x[d] = _rotl(x[d], 8)
        x[cc_] += x[d]; x[b] ^= x[cc_]; x[b] = _rotl(x[b], 7)

    with np.errstate(over="ignore"):
        for _ in range(10):
            qr(0, 4, 8, 12); qr(1, 5, 9, 13); qr(2, 6, 10, 14); qr(3, 7, 11, 15)
            qr(0, 5, 10, 15); qr(1, 6, 11, 12); qr(2, 7, 8, 13); qr(3, 4, 9, 14)
        return np.stack([x[i] + init[i] for i in range(nwords)], 1)


def ks(key: bytes, counter: int, seq: int, n: int) -> bytes:
    """OpenSSH chacha: nonce = sıra no (8 bayt big-endian), sayaç 64 bit."""
    nonce = struct.pack(">Q", seq)
    out = b""
    while len(out) < n:
        out += _block_djb(key, counter, nonce)
        counter += 1
    return out[:n]


def _block_djb(key: bytes, counter: int, nonce8: bytes) -> bytes:
    # chacha20_block (RFC 8439) 32 bit sayaç + 12 bayt nonce bekler; DJB düzeni: sayaç düşük kelime,
    # nonce = sayaç yüksek kelimesi (4 bayt) + 8 bayt nonce
    return chacha20_block(key, counter & 0xFFFFFFFF, struct.pack("<I", counter >> 32) + nonce8)


def poly1305(key: bytes, msg: bytes) -> bytes:
    r = int.from_bytes(key[:16], "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s = int.from_bytes(key[16:32], "little")
    p, acc = (1 << 130) - 5, 0
    for i in range(0, len(msg), 16):
        blk = msg[i:i + 16] + b"\x01"
        acc = (acc + int.from_bytes(blk, "little")) * r % p
    return ((acc + s) & ((1 << 128) - 1)).to_bytes(16, "little")


# ================================================================== doğrulayıcılar (yalnız trafik)
def header_ok(key: bytes, d: dict, npk: int = 3) -> bool:
    """Başlık anahtarı: ilk npk paketin uzunlukları zincir halinde akışla tutarlı mı?"""
    st, o, seq = d["stream"], 0, d["seq0"]
    for _ in range(npk):
        if o + 4 > len(st):
            return _ >= 2
        L = int.from_bytes(bytes(a ^ b for a, b in zip(st[o:o + 4], ks(key, 0, seq, 4))), "big")
        if L < 8 or L > 262144 or L % 8 or o + 4 + L + 16 > len(st):
            return False
        o += 4 + L + 16
        seq += 1
    return True


def packet_lengths(hkey: bytes, d: dict, npk: int = 3) -> list[tuple[int, int, int]]:
    st, o, seq, out = d["stream"], 0, d["seq0"], []
    for _ in range(npk):
        if o + 4 > len(st):
            break
        L = int.from_bytes(bytes(a ^ b for a, b in zip(st[o:o + 4], ks(hkey, 0, seq, 4))), "big")
        out.append((o, L, seq))
        o += 4 + L + 16
        seq += 1
    return out


def main_ok(key: bytes, d: dict, pk: list) -> bool:
    """Ana anahtar: Poly1305 etiketi (anahtar = ChaCha20(K_ana, sıra no, sayaç 0) ilk 32 bayt)."""
    st = d["stream"]
    for o, L, seq in pk[:2]:
        if poly1305(ks(key, 0, seq, 32), st[o:o + 4 + L]) != st[o + 4 + L:o + 4 + L + 16]:
            return False
    return bool(pk)


# ================================================================== bellek taraması
def candidate_windows(buf: np.ndarray, step: int = 8) -> np.ndarray:
    """Rastgele görünen 32 baytlık pencerelerin başlangıçları (step hizalı)."""
    n = (buf.size - 32) // step + 1
    if n <= 0:
        return np.zeros(0, np.int64)
    st = np.arange(n, dtype=np.int64) * step
    z = np.concatenate([[0], np.cumsum(buf == 0, dtype=np.int32)])
    pr = (buf >= 0x20) & (buf <= 0x7E)
    pz = np.concatenate([[0], np.cumsum(pr, dtype=np.int32)])
    nz = z[st + 32] - z[st]
    npr = pz[st + 32] - pz[st]
    W = buf[: (buf.size // 8) * 8].view("<u8")
    w0 = st // 8
    ok = w0 + 3 < W.size
    st, nz, npr, w0 = st[ok], nz[ok], npr[ok], w0[ok]
    pc = sum(np.bitwise_count(W[w0 + j]).astype(np.int16) for j in range(4))
    keep = (nz <= 3) & (npr < 24) & (pc >= 96) & (pc <= 160)
    return st[keep]


def search_dump(dump: Path, conns: list[dict], batch: int = 1 << 19) -> dict:
    """Başlık anahtarı adaylarını vektörel ChaCha ile eler, kalanları tam doğrular; ana anahtarı başlık
    anahtarının yakınında ve tüm adaylarda Poly1305 ile arar."""
    targets = []                                   # (bağlantı, yön, ilk 4 şifreli bayt, sıra no)
    for ci, c in enumerate(conns):
        for dn, d in c["dirs"].items():
            if len(d["stream"]) >= 4:
                targets.append((ci, dn, np.frombuffer(d["stream"][:4], ">u4")[0], d["seq0"]))
    found = {"header": {}, "main": {}}
    n_cand = n_bytes = 0
    last_log = 0
    T0 = time.time()
    for phys0, buf, _f in iter_page_runs(dump):
        n_bytes += buf.size
        st = candidate_windows(buf)
        n_cand += st.size
        for b0 in range(0, st.size, batch):
            s = st[b0:b0 + batch]
            K = buf[s[:, None] + np.arange(32)]
            for ci, dn, enc4, seq in targets:
                w = chacha_first_words(K, 0, struct.pack(">Q", seq), 1)[:, 0]
                L = _len_from(w, enc4)
                hit = np.nonzero((L >= 8) & (L <= 262144) & (L % 8 == 0))[0]
                for h in hit:
                    key = K[h].tobytes()
                    d = conns[ci]["dirs"][dn]
                    if header_ok(key, d):
                        found["header"].setdefault((ci, dn), {"key": key.hex(), "phys": []})["phys"].append(int(phys0 + s[h]))
        if n_bytes - last_log >= 256 << 20:
            last_log = n_bytes
            log(f"  {n_bytes / 2**30:.2f} GB tarandı, {n_cand:,} aday pencere, {time.time() - T0:.0f} sn")
    # ana anahtar: OpenSSH'ta 64 baytlık anahtar K_1 (ana) || K_2 (başlık) olarak tutulur; başlık anahtarının
    # her kopyasının ±4 KB çevresindeki 8 bayt hizalı pencereler Poly1305 etiketiyle denenir
    near = {}
    for (ci, dn), h in found["header"].items():
        for ph in h["phys"]:
            near.setdefault(ph // 4096, []).append((ci, dn, ph))
    if near:
        for phys0, buf, _f in iter_page_runs(dump):
            for pg in range(phys0 // 4096, (phys0 + buf.size) // 4096 + 1):
                for ci, dn, ph in near.get(pg, []):
                    if (ci, dn) in found["main"]:
                        continue
                    d = conns[ci]["dirs"][dn]
                    pk = packet_lengths(bytes.fromhex(found["header"][(ci, dn)]["key"]), d)
                    for off in range(max(phys0, ph - 4096), min(phys0 + buf.size - 32, ph + 4096), 8):
                        key = buf[off - phys0: off - phys0 + 32].tobytes()
                        if main_ok(key, d, pk):
                            found["main"][(ci, dn)] = {"key": key.hex(), "phys": [off]}
                            break
    return {"found": found, "candidates": n_cand, "bytes": n_bytes, "seconds": time.time() - T0}


def _len_from(w: np.ndarray, enc4) -> np.ndarray:
    """Anahtar akışı kelimesi (LE) ile big-endian şifreli uzunluğu çözer."""
    ksb = w.astype("<u4").view(np.uint8).reshape(-1, 4)          # anahtar akışının ilk 4 baytı
    e = np.frombuffer(int(enc4).to_bytes(4, "big"), np.uint8)
    p = ksb ^ e
    return (p[:, 0].astype(np.uint32) << 24) | (p[:, 1].astype(np.uint32) << 16) | \
           (p[:, 2].astype(np.uint32) << 8) | p[:, 3].astype(np.uint32)


def all_copies(dump: Path, keys: list[bytes]) -> dict[str, list[int]]:
    out = {k.hex(): [] for k in keys}
    for phys0, buf, _f in iter_page_runs(dump):
        b = buf.tobytes()
        for k in keys:
            i = b.find(k)
            while i >= 0:
                out[k.hex()].append(phys0 + i)
                i = b.find(k, i + 1)
    return {k: sorted(set(v)) for k, v in out.items()}


def detector_check(dump: Path, data: Path | None, keys: list[str]) -> dict:
    from cryptostack.scan import Stage1, scan_dump
    s1 = Stage1.load(data / "model" / "stage1.joblib")
    r = scan_dump(dump, s1, ["none"], chacha_copies=True)["none"]
    ch = [f for f in r["findings"] if f.algo == "chacha20"]
    gk = {g["key"] for g in r.get("chacha_groups", [])}
    found = {f.key for f in ch} | gk
    return {"chacha_states": len(ch), "chacha_groups": len(gk), "ssh_keys_found_by_detector": sorted(set(keys) & found)}


# ================================================================== bozulma deneyi
def decay_experiment(copies: dict, verifiers: dict, conds: list[str], seeds: int, budget: int) -> list[dict]:
    rows = []
    for cond in conds:
        for kh, locs in copies.items():
            if not locs or kh not in verifiers:
                continue
            true = np.frombuffer(bytes.fromhex(kh), np.uint8)
            label, verify = verifiers[kh]
            for nc in sorted({1, 2, 4, len(locs)} & set(range(1, len(locs) + 1))):
                ok = cand_sum = exact = 0
                for s in range(seeds):
                    obs = []
                    for j, ph in enumerate(locs[:nc]):
                        b = true.copy()
                        fdecay.apply(b, cond, np.random.default_rng([s, j, ph]), ph)
                        obs.append(b)
                    key, post = cc.combine(obs, [None] * len(obs))
                    exact += int(key.tobytes() == true.tobytes())
                    r = cc.oracle_search(post, verify, budget)
                    ok += int(r["found"] and r["key"] == kh)
                    cand_sum += r["candidates"]
                rows.append({"condition": cond, "key": label, "copies_in_memory": len(locs), "copies_used": nc,
                             "recovered": ok, "exact_without_oracle": exact, "seeds": seeds,
                             "mean_candidates": round(cand_sum / seeds, 1)})
                log(f"  {cond:10s} {label:22s} {nc} kopya: {ok}/{seeds} (doğrulayıcısız tam {exact}/{seeds})")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--pcap", required=True)
    ap.add_argument("--data", default=None, help="model ve çıktı için (yoksa döküm klasörüne yazılır)")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--budget", type=int, default=1 << 16)
    ap.add_argument("--conditions", default="sym:0.01,sym:0.03,sym:0.05,asym0:0.05,asym0:0.10")
    ap.add_argument("--no-scan", action="store_true")
    a = ap.parse_args(argv)
    dump, pcap = Path(a.dump), Path(a.pcap)
    data = Path(a.data) if a.data else None
    out = (data / "model" / "e8") if data else dump.parent / "e8"
    out.mkdir(parents=True, exist_ok=True)

    conns = ssh_connections(pcap)
    log(f"pcap: {len(conns)} SSH bağlantısı; chacha20-poly1305 yönü olanlar: "
        f"{sum(bool(c['dirs']) for c in conns)}")
    for c in conns:
        log(f"  istemci port {c['client_port']}: {c['cipher']} strict={c['strict']} {c['client']} / {c['server']}")
    conns = [c for c in conns if c["dirs"]]
    if not conns:
        sys.exit("pcap'te chacha20-poly1305 kullanan, başı yakalanmış SSH bağlantısı yok. Yakalamayı oturumdan ÖNCE başlatın.")

    log("bellek taranıyor (gerçek doğrulayıcı) ...")
    S = search_dump(dump, conns)
    F = S["found"]
    log(f"tarama: {S['bytes'] / 2**30:.2f} GB, {S['candidates']:,} aday, {S['seconds'] / 60:.1f} dk; "
        f"başlık anahtarı {len(F['header'])}, ana anahtar {len(F['main'])}")

    keys, verifiers, table = [], {}, []
    for (ci, dn), h in F["header"].items():
        d = conns[ci]["dirs"][dn]
        hk = bytes.fromhex(h["key"])
        keys.append(hk)
        verifiers[h["key"]] = (f"{dn} başlık (K_2)", lambda k, d=d: header_ok(k, d))
        pk = packet_lengths(hk, d)
        if (ci, dn) in F["main"]:
            mk = F["main"][(ci, dn)]["key"]
            keys.append(bytes.fromhex(mk))
            verifiers[mk] = (f"{dn} ana (K_1)", lambda k, d=d, pk=pk: main_ok(k, d, pk))
    copies = all_copies(dump, keys)
    for kh, locs in copies.items():
        table.append({"key": verifiers[kh][0], "copies": len(locs), "phys": [hex(p) for p in locs[:8]]})
        log(f"  {verifiers[kh][0]}: bellekte {len(locs)} birebir kopya")

    det = None
    if not a.no_scan and data:
        log("CryptoStack dedektörü aynı dökümde çalıştırılıyor (bozulmasız) ...")
        det = detector_check(dump, data, list(copies))
        log(f"  dedektör: {det['chacha_states']} ChaCha20 durumu; SSH anahtarlarından bulunan: {len(det['ssh_keys_found_by_detector'])}")

    log("bozulma deneyi (gerçek pcap doğrulayıcısı) ...")
    rows = decay_experiment(copies, verifiers, [c for c in a.conditions.split(",") if c], a.seeds, a.budget)

    R = {"meta": {"time": time.strftime("%Y-%m-%d %H:%M"), "dump": dump.name, "pcap": pcap.name},
         "connections": [{k: v for k, v in c.items() if k != "dirs"} | {"dirs": list(c["dirs"])} for c in conns],
         "scan": {"bytes": S["bytes"], "candidates": S["candidates"], "seconds": round(S["seconds"], 1)},
         "keys": table, "detector": det, "decay": rows}
    (out / "e8.json").write_text(json.dumps(R, indent=1, ensure_ascii=False), encoding="utf-8")
    L = ["# E8: Gerçek doğrulayıcı - yakalanmış OpenSSH chacha20-poly1305 oturumu", "",
         f"- Tarih: {R['meta']['time']}; döküm {dump.name}, pcap {pcap.name}",
         f"- Bağlantılar: " + "; ".join(f"{c['client']} → {c['server']}, kex-strict {c['strict']}" for c in conns),
         f"- Bellek taraması: {S['bytes'] / 2**30:.2f} GB, {S['candidates']:,} rastgele görünen 32 baytlık pencere "
         f"gerçek trafiğe karşı denendi, {S['seconds'] / 60:.1f} dk.", "",
         "## Bulunan anahtarlar (yalnızca trafik doğrulayıcısıyla, bozulmasız döküm)", "",
         "| Anahtar | Bellekteki birebir kopya |", "|---|---|"]
    L += [f"| {t['key']} | {t['copies']} |" for t in table]
    if det:
        L += ["", f"CryptoStack dedektörü (durum matrisi araması) aynı dökümde {det['chacha_states']} ChaCha20 durumu "
              f"buldu; bunlardan SSH oturum anahtarı olan: {len(det['ssh_keys_found_by_detector'])}."]
    L += ["", "## Bozulmuş kopyalardan gerçek doğrulayıcıyla kurtarma", "",
          f"Kopyalar gerçek konumlarında bozuldu, EM ile birleştirildi, adaylar pcap'e karşı denendi (bütçe {a.budget:,}).", "",
          "| Bozulma | Anahtar | Kullanılan kopya | Kurtarılan | Doğrulayıcısız tam | Ort. aday |", "|---|---|---|---|---|---|"]
    L += [f"| {r['condition']} | {r['key']} | {r['copies_used']} / {r['copies_in_memory']} | {r['recovered']}/{r['seeds']} | "
          f"{r['exact_without_oracle']}/{r['seeds']} | {r['mean_candidates']} |" for r in rows]
    md = "\n".join(L) + "\n"
    (out / "e8_raporu.md").write_text(md, encoding="utf-8")
    print(md)
    log(f"BITTI. Rapor: {out / 'e8_raporu.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
