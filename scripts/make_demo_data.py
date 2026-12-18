"""Gerçek veri olmadan tüm hattı denemek için küçük sahte veri seti üretir (duman testi).

Sahte "RAM" gerçekçi sayfa türlerinden oluşur (sıfır, metin, işaretçili yapılar, yüksek entropi, tekrar),
içine bilinen anahtar yapıları ekilir; sonra gerçek toplayıcıyla aynı kod (label_dump, extract_pages,
compress) etiketleyip saklar. Çıktı klasörü E:\\cs-data ile aynı düzende olur.

    python scripts/make_demo_data.py --out C:\\temp\\cs-demo --train 6 --test 2 --mb 32
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cryptostack.crypto import chacha20_state, decryption_schedule, expand_key  # noqa: E402
from cryptostack.data.label import label_dump  # noqa: E402
from cryptostack.data.store import compress, extract_pages  # noqa: E402

PAGE = 4096


def fake_ram(mb: int, rng: np.random.Generator) -> np.ndarray:
    n = mb * 256
    kinds = rng.choice(6, n, p=[0.45, 0.12, 0.2, 0.08, 0.1, 0.05])
    ram = np.zeros((n, PAGE), np.uint8)
    words = b"the of and to in is for on that with kernel page memory process thread file system user "
    for i, k in enumerate(kinds):
        if k == 1:
            t = np.frombuffer(words * 60, np.uint8)
            ram[i] = np.roll(t[:PAGE], int(rng.integers(PAGE)))
        elif k == 2:
            w = rng.integers(0, 1 << 16, PAGE // 4, dtype=np.uint32)
            ptr = rng.random(PAGE // 4) < 0.3
            w[ptr] = 0xFFFF8880 + rng.integers(0, 64, int(ptr.sum()))
            ram[i] = w.view(np.uint8)
        elif k == 3:
            ram[i] = rng.integers(0, 256, PAGE, dtype=np.uint8)
        elif k == 4:
            pat = rng.integers(0, 256, int(rng.choice([4, 8, 16, 64])), dtype=np.uint8)
            ram[i] = np.resize(pat, PAGE)
        elif k == 5:
            ram[i, : PAGE // 2] = rng.integers(0, 256, PAGE // 2, dtype=np.uint8)
    return ram.reshape(-1)


def elf(path: Path, ram: np.ndarray) -> None:
    eh = b"\x7fELF" + bytes([2, 1, 1]) + b"\0" * 9 + struct.pack("<HHIQQQIHHHHHH", 4, 62, 1, 0, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    ph = struct.pack("<IIQQQQQQ", 1, 6, PAGE, 0, 0, ram.size, ram.size, 0)
    with open(path, "wb") as f:
        f.write(eh + ph + b"\0" * (PAGE - len(eh) - len(ph)))
        f.write(ram.tobytes())


def plant_keys(ram: np.ndarray, rng: np.random.Generator, run_id: str) -> list[dict]:
    keys = []
    nonzero = np.nonzero(ram.reshape(-1, PAGE).any(1))[0]
    for j in range(int(rng.integers(3, 7))):
        algo = ["aes128", "aes256", "chacha20"][j % 3]
        key = os.urandom(32 if algo != "aes128" else 16)
        nonce, ctr = os.urandom(12), int(rng.integers(0, 1000))
        k = {"id": f"{run_id}-k{j}", "algo": algo, "key": key.hex(), "nonce": nonce.hex(), "counter": ctr,
             "impl": "py", "state": "live", "run_id": run_id}
        if algo == "chacha20":
            structs = [chacha20_state(key, ctr, nonce), key]
        else:
            enc = expand_key(key)
            structs = [enc if j % 2 else np.frombuffer(enc, "<u4").byteswap().tobytes(), decryption_schedule(key), key]
        for s in structs:
            pg = int(rng.choice(nonzero))
            off = pg * PAGE + 16 * int(rng.integers(0, (PAGE - len(s)) // 16))
            ram[off:off + len(s)] = np.frombuffer(s, np.uint8)
        keys.append(k)
    # etiketsiz gerçek yapı: çekirdeğin kendi ChaCha20 RNG durumu
    pg = int(rng.choice(nonzero))
    ram[pg * PAGE + 64: pg * PAGE + 128] = np.frombuffer(chacha20_state(os.urandom(32), 1, os.urandom(12)), np.uint8)
    return keys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--train", type=int, default=6)
    ap.add_argument("--test", type=int, default=2)
    ap.add_argument("--mb", type=int, default=32)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--neg-pages", type=int, default=512)
    ap.add_argument("--test-vm", default="cs-debian", help="test dökümlerinin VM adı (ör. cs-fedora)")
    a = ap.parse_args()
    out = Path(a.out)
    for d in ("dumps", "labels", "manifests"):
        (out / d).mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    jobs = [("cs-ubuntu", "train", i) for i in range(a.train)] + [(a.test_vm, "test", i) for i in range(a.test)]
    for vm, split, i in jobs:
        name = f"{vm}_demo_s{i // 4:02d}_r{i % 4:02d}"
        ram = fake_ram(a.mb, rng)
        keys = plant_keys(ram, rng, name)
        dump = out / "dumps" / f"{name}.elf"
        elf(dump, ram)
        res = label_dump(str(dump), keys)
        if split == "train":
            npz = out / "dumps" / f"{name}.pages.npz"
            res["pages"] = extract_pages(str(dump), res["hits"], npz, a.neg_pages, seed=i)
            dump.unlink()
            stored = npz
        else:
            stored = compress(dump)
        res.update(vm=vm, split=split, stored_as=stored.name)
        (out / "labels" / f"{name}.json").write_text(json.dumps(res), encoding="utf-8")
        (out / "manifests" / f"{name}.json").write_text(json.dumps({"run_id": name, "keys": keys}), encoding="utf-8")
        row = {"name": name, "vm": vm, "split": split, "stored_as": stored.name, "keys_planted": len(keys),
               "keys_found": sum(1 for v in res["summary"].values() if v["hits"]), "artifacts": len(res["hits"])}
        with open(out / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        print(name, split, len(res["hits"]), "artık", stored.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
