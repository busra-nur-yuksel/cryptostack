"""VM RAM dökümü okuyucu: ELF64 core (VirtualBox dumpvmcore, virsh dump --format elf) veya ham döküm."""
from __future__ import annotations

import mmap
import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    file_offset: int
    phys_addr: int
    size: int


class MemImage:
    def __init__(self, path: str):
        self.path = path
        self._f = open(path, "rb")
        self.mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
        self.segments = self._elf_segments() or [Segment(0, 0, len(self.mm))]
        self.is_elf = self.mm[:4] == b"\x7fELF"

    def _elf_segments(self) -> list[Segment]:
        mm = self.mm
        if mm[:4] != b"\x7fELF" or mm[4] != 2:
            return []
        e = "<" if mm[5] == 1 else ">"
        phoff, = struct.unpack_from(e + "Q", mm, 0x20)
        phentsize, phnum = struct.unpack_from(e + "HH", mm, 0x36)
        segs = []
        for i in range(phnum):
            p_type, _fl, p_off, _va, p_pa, p_filesz = struct.unpack_from(e + "IIQQQQ", mm, phoff + i * phentsize)
            if p_type == 1 and p_filesz:
                segs.append(Segment(p_off, p_pa, p_filesz))
        return segs

    @property
    def ram_bytes(self) -> int:
        return sum(s.size for s in self.segments)

    def phys(self, file_offset: int) -> int | None:
        for s in self.segments:
            if s.file_offset <= file_offset < s.file_offset + s.size:
                return s.phys_addr + file_offset - s.file_offset
        return None

    def close(self) -> None:
        self.mm.close()
        self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
