"""Host üzerinde çalışır: bir VM RAM dökümünü (ELF core veya ham) okuyup bir bayt dizisini arar.

VirtualBox `debugvm dumpvmcore` ve `virsh dump --memory-only --format elf` ikisi de ELF64 core üretir.
Bulunan her eşleşme için dosya ofsetini ve (ELF ise) misafir fiziksel adresini yazdırır.

Örnekler:
  python3 check_dump.py dump.elf --text CRYPTOSTACK-MARKER-1a2b3c4d
  python3 check_dump.py dump.elf --hex 00112233445566778899aabbccddeeff
  python3 check_dump.py dump.elf --info
"""
from __future__ import annotations

import argparse
import mmap
import struct
import sys


def load_segments(mm) -> list[tuple[int, int, int]]:
    """ELF64 PT_LOAD segmentleri: (dosya_ofseti, fiziksel_adres, boyut). ELF değilse boş liste."""
    if mm[:4] != b"\x7fELF" or mm[4] != 2:
        return []
    endian = "<" if mm[5] == 1 else ">"
    phoff, = struct.unpack_from(endian + "Q", mm, 0x20)
    phentsize, phnum = struct.unpack_from(endian + "HH", mm, 0x36)
    segs = []
    for i in range(phnum):
        p_type, _flags, p_off, _vaddr, p_paddr, p_filesz = struct.unpack_from(
            endian + "IIQQQQ", mm, phoff + i * phentsize)
        if p_type == 1 and p_filesz:          # PT_LOAD
            segs.append((p_off, p_paddr, p_filesz))
    return segs


def to_phys(off: int, segs) -> int | None:
    for s_off, s_pa, s_sz in segs:
        if s_off <= off < s_off + s_sz:
            return s_pa + (off - s_off)
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--text", help="aranacak ASCII metin")
    g.add_argument("--hex", help="aranacak bayt dizisi (hex)")
    g.add_argument("--info", action="store_true", help="sadece döküm özetini yazdır")
    ap.add_argument("--max", type=int, default=20, help="yazdırılacak en fazla eşleşme")
    a = ap.parse_args(argv)

    with open(a.dump, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        segs = load_segments(mm)
        ram = sum(s[2] for s in segs)
        kind = "ELF64 core" if segs else "ham (raw) döküm"
        print(f"dosya: {a.dump}  boyut: {len(mm) / 2**20:.1f} MiB  tür: {kind}")
        if segs:
            print(f"PT_LOAD segment: {len(segs)}  toplam misafir RAM: {ram / 2**20:.1f} MiB")
        if a.info:
            return 0
        needle = a.text.encode() if a.text else bytes.fromhex(a.hex)
        n, pos = 0, mm.find(needle)
        while pos != -1:
            n += 1
            if n <= a.max:
                pa = to_phys(pos, segs) if segs else pos
                pa_s = f"0x{pa:x}" if pa is not None else "(ELF başlık/not alanı)"
                print(f"  eşleşme {n}: dosya_ofseti=0x{pos:x}  fiziksel_adres={pa_s}")
            pos = mm.find(needle, pos + 1)
        print(f"toplam eşleşme: {n}")
        return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
