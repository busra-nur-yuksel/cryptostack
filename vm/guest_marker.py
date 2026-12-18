"""Misafir (guest) VM içinde çalışır: belleğe bilinen bir işaretçi + rastgele AES-128 anahtarı koyar.

Döküm zincirinin uçtan uca çalıştığını test etmek için kullanılır. Sadece standart kütüphane gerekir.
Kullanım:  python3 guest_marker.py          (Ctrl+C ile çıkana kadar bellekte tutar)
"""
import os
import secrets
import time

MARKER = b"CRYPTOSTACK-MARKER-"
tag = secrets.token_hex(4).encode()          # her çalıştırmada farklı
key = secrets.token_bytes(16)                # AES-128 anahtarı (ham)
# Aynı içeriği birkaç kopya halinde tut ki sayfa takası vb. durumda bile bulunsun
blob = bytearray(MARKER + tag + b"|" + key) * 4

print(f"PID      : {os.getpid()}")
print(f"isaretci : {(MARKER + tag).decode()}")
print(f"anahtar  : {key.hex()}")
print("Simdi host uzerinde dokumu alin, sonra burada Ctrl+C'ye basin.")
try:
    while True:
        blob[0] = blob[0]                    # sayfayı canlı tut
        time.sleep(1)
except KeyboardInterrupt:
    pass
