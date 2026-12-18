"""Etiketli IMU verisi kaydeder.

Ornek:
    python veri_topla.py --etiket sallama --sure 30 --kisi ahmet --not "sag el, hizli"
Cikti: veri/<etiket>/<YYYYmmdd_HHMMSS>.csv  ve veri/kayit_defteri.csv'ye bir satir.
"""
import argparse
import csv
import os
import time
from datetime import datetime

import serial

from protokol import coz, imu_coz

BURADA = os.path.dirname(os.path.abspath(__file__))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--port", default="/dev/serial0")
    a.add_argument("--baud", type=int, default=115200)
    a.add_argument("--etiket", required=True)
    a.add_argument("--sure", type=float, default=30, help="kayit suresi (s)")
    a.add_argument("--klasor", default=os.path.join(BURADA, "..", "veri"))
    a.add_argument("--kisi", default="ben")
    a.add_argument("--not", dest="aciklama", default="")
    a.add_argument("--geri-sayim", type=int, default=3)
    a = a.parse_args()

    klasor = os.path.join(a.klasor, a.etiket)
    os.makedirs(klasor, exist_ok=True)
    zaman = datetime.now()
    dosya = os.path.join(klasor, zaman.strftime("%Y%m%d_%H%M%S") + ".csv")

    ser = serial.Serial(a.port, a.baud, timeout=1)
    for i in range(a.geri_sayim, 0, -1):
        print(f"{a.etiket}: {i} saniye sonra kayit basliyor...")
        time.sleep(1)
    ser.reset_input_buffer()  # geri sayimda biriken eski satirlari at

    satirlar, hatali = [], 0
    bitis = time.monotonic() + a.sure
    while time.monotonic() < bitis:
        alanlar = coz(ser.readline().decode("ascii", "replace"))
        if not alanlar or alanlar[0] != "IMU":
            hatali += 1 if alanlar is None else 0
            continue
        try:
            t, ivme, donu = imu_coz(alanlar)
        except ValueError:
            hatali += 1
            continue
        satirlar.append([t if t is not None else int(time.monotonic() * 1000)] + ivme + donu)
    ser.close()

    with open(dosya, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_ms", "ax", "ay", "az", "gx", "gy", "gz"])
        w.writerows(satirlar)

    defter = os.path.join(a.klasor, "kayit_defteri.csv")
    yeni = not os.path.exists(defter)
    with open(defter, "a", newline="") as f:
        w = csv.writer(f)
        if yeni:
            w.writerow(["dosya", "sinif", "kisi", "tarih", "sure_s", "ornek_sayisi", "not"])
        w.writerow([os.path.relpath(dosya, a.klasor), a.etiket, a.kisi,
                    zaman.isoformat(timespec="seconds"), a.sure, len(satirlar), a.aciklama])

    beklenen = int(a.sure * 50)
    print(f"{len(satirlar)} ornek kaydedildi: {dosya}  (hatali satir: {hatali})")
    if len(satirlar) < 0.9 * beklenen:
        print(f"UYARI: ~{beklenen} ornek bekleniyordu; baglantiyi/ornekleme hizini kontrol edin.")


if __name__ == "__main__":
    main()
