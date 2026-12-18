"""Uctan uca tepki suresi: ağır cekim videodan kare numaralarini okuyup ms'ye cevirir.

Olcum yontemi:
  1. Telefonu 240 kare/s agir cekime alin; sensor ve ESP32 LED'i ayni karede gorunsun.
  2. 'durgun' durumdan 'sallama'ya gecin. Her deneme icin videoda
     kare_hareket = sensorun hareket etmeye basladigi kare,
     kare_led     = LED'in yandigi ilk kare.
  3. En az 10 deneme; deney/tepki_suresi.csv'ye yazin.

Ornek: python deney/tepki_analiz.py
"""
import csv
import os
from collections import defaultdict

import numpy as np

BURADA = os.path.dirname(os.path.abspath(__file__))


def main(yol=os.path.join(BURADA, "tepki_suresi.csv")):
    gruplar = defaultdict(list)
    with open(yol, newline="") as f:
        for r in csv.DictReader(f):
            if r["kare_hareket"] and r["kare_led"]:
                ms = (int(r["kare_led"]) - int(r["kare_hareket"])) * 1000 / float(r["fps"])
                gruplar[r["pencere"]].append(ms)
    for p, v in sorted(gruplar.items()):
        v = np.array(v)
        print(f"pencere={p} ornek: N={len(v)}  medyan={np.median(v):.0f} ms  "
              f"en kucuk={v.min():.0f}  en buyuk={v.max():.0f}  (cozunurluk ~8.3 ms, 120 fps)")
        if len(v) < 10:
            print("  UYARI: en az 10 tekrar gerekli")


if __name__ == "__main__":
    main()
