"""ESP32 benzeticisi: sanal seri port acar ve 50 Hz sentetik IMU satiri (ham MPU-6050 tamsayilari) gonderir.

YALNIZCA GELISTIRME ICINDIR. Bu verilerle elde edilen sonuclar raporlanamaz.

Ornek:
    python sim_esp32.py --hareket sallama
    python sim_esp32.py --sira durgun:10 sallama:10 yuruyus:10   # sirayla, sonra basa doner
Calisirken terminale bir hareket adi yazip Enter'a basarak hareketi degistirebilirsiniz.
Gelen $LED komutlari ekrana yazilir ve $ACK ile yanitlanir.
"""
import argparse
import os
import select
import sys
import time
import tty

import numpy as np

from protokol import DONU_LSB_DPS, IVME_LSB_G, coz, kodla

HAREKETLER = ("durgun", "yuruyus", "sallama", "el_sallama")


def ornek(hareket, t, rng):
    g = np.array([0.0, 0.0, 1.0])  # sensor duz, yercekimi z ekseninde (g)
    gurultu_a, gurultu_g = rng.normal(0, 0.01, 3), rng.normal(0, 0.5, 3)
    if hareket == "durgun":
        a, w = g, np.zeros(3)
    elif hareket == "yuruyus":  # ~1.8 Hz, orta genlik, dusey agirlikli
        f = 1.8
        a = g + np.array([0.15 * np.sin(2 * np.pi * f * t), 0.1 * np.sin(2 * np.pi * f * t + 1),
                          0.35 * np.abs(np.sin(np.pi * f * t))])
        w = np.array([20 * np.sin(2 * np.pi * f * t), 10 * np.cos(2 * np.pi * f * t), 5 * np.sin(np.pi * f * t)])
    elif hareket == "sallama":  # ~5 Hz, buyuk genlik, x ekseninde
        f = 5.0
        a = g + np.array([1.2 * np.sin(2 * np.pi * f * t), 0.2 * np.sin(2 * np.pi * f * t + 0.5), 0.1])
        w = np.array([30 * np.sin(2 * np.pi * f * t), 150 * np.cos(2 * np.pi * f * t), 40 * np.sin(2 * np.pi * f * t)])
    elif hareket == "el_sallama":  # ~2.5 Hz, bilek donusu agirlikli
        f = 2.5
        a = np.array([0.3 * np.sin(2 * np.pi * f * t), 0.6, 0.8]) + np.array([0, 0.2 * np.cos(2 * np.pi * f * t), 0])
        w = np.array([5 * np.sin(2 * np.pi * f * t), 10, 180 * np.sin(2 * np.pi * f * t)])
    else:
        raise ValueError(hareket)
    return a + gurultu_a, w + gurultu_g


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hareket", default="durgun", choices=HAREKETLER)
    p.add_argument("--sira", nargs="*", help="hareket:sure_s listesi, dongusel")
    p.add_argument("--hiz", type=float, default=50.0, help="ornekleme hizi (Hz)")
    p.add_argument("--tohum", type=int, default=None)
    a = p.parse_args()

    ana, yan = os.openpty()
    tty.setraw(yan)
    os.set_blocking(ana, False)
    print(f"Sanal port: {os.ttyname(yan)}", flush=True)
    rng = np.random.default_rng(a.tohum)

    sira = [(s.split(":")[0], float(s.split(":")[1])) for s in a.sira] if a.sira else None
    hareket = sira[0][0] if sira else a.hareket
    sira_i, sira_t = 0, time.monotonic()
    periyot = 1.0 / a.hiz
    t0 = time.monotonic()
    sonraki = t0
    gelen = b""
    print(f"hareket: {hareket}", flush=True)

    while True:
        simdi = time.monotonic()
        if sira and simdi - sira_t >= sira[sira_i][1]:
            sira_i = (sira_i + 1) % len(sira)
            sira_t = simdi
            hareket = sira[sira_i][0]
            print(f"hareket: {hareket}", flush=True)

        ivme, donu = ornek(hareket, simdi - t0, rng)
        alanlar = [int((simdi - t0) * 1000)] + [int(v * IVME_LSB_G) for v in ivme] + [int(v * DONU_LSB_DPS) for v in donu]
        try:
            os.write(ana, kodla("IMU", *alanlar))
        except BlockingIOError:
            pass  # okuyan yoksa tampon dolar; ornegi at

        okunabilir = [ana] + ([sys.stdin] if sys.stdin.isatty() else [])
        sonraki += periyot
        while True:
            kalan = sonraki - time.monotonic()
            if kalan <= 0:
                break
            r, _, _ = select.select(okunabilir, [], [], kalan)
            if ana in r:
                gelen += os.read(ana, 1024)
                while b"\n" in gelen:
                    satir, gelen = gelen.split(b"\n", 1)
                    alan = coz(satir.decode("ascii", "replace"))
                    if alan and alan[0] == "LED":
                        print(f"[ESP32] LED -> {alan[1]}", flush=True)
                        try:
                            os.write(ana, kodla("ACK", "LED", alan[1]))
                        except BlockingIOError:
                            pass
            if sys.stdin in r:
                yeni = sys.stdin.readline().strip()
                if yeni in HAREKETLER:
                    hareket = yeni
                    print(f"hareket: {hareket}", flush=True)
                elif yeni:
                    print(f"bilinmeyen hareket; secenekler: {HAREKETLER}", flush=True)


if __name__ == "__main__":
    main()
