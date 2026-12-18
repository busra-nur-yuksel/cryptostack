import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("e2", ROOT / "experiments" / "e2_harici.py")
e2 = importlib.util.module_from_spec(spec)
sys.modules["e2"] = e2
spec.loader.exec_module(e2)


def test_find_images(tmp_path):
    for n in ("a.raw", "b.mem", "c.vmem", "d.elf.zst", "notlar.txt", "x.rar"):
        (tmp_path / n).write_bytes(b"\0")
    names = [p.name for p in e2.find_images(tmp_path)]
    assert names == ["a.raw", "b.mem", "c.vmem", "d.elf.zst"]
