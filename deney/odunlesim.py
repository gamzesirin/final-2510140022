"""Odunlesim deneyi (F1): pencere uzunlugu 1 s ve 0,5 s -> dogruluk ve tepki suresi.

Ayni veri ve ayni kayit duzeyi test ayrimiyla, farkli pencere/adim ile egitir.
Her ayar icin modeli model_odunlesim/<pencere>/ altina kaydeder; bu modelle cikarim.py
calistirilip tepki suresi videoyla olculur (deney/tepki_suresi.csv) ve buraya eklenir.

Ornek (depo kokunden):
    python deney/odunlesim.py
Cikti: deney/odunlesim.csv
"""
import argparse
import csv
import os
import sys

import numpy as np

BURADA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURADA, "..")
sys.path.insert(0, os.path.join(KOK, "pi"))
from egit import egit  # noqa: E402

HIZ = 50  # Hz


def tepki_ozeti(yol):
    """tepki_suresi.csv varsa pencere basina medyan ve en buyuk tepki (ms)."""
    if not os.path.exists(yol):
        return {}
    sonuc = {}
    with open(yol, newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("kare_hareket") or not r.get("kare_led"):
                continue
            ms = (int(r["kare_led"]) - int(r["kare_hareket"])) * 1000 / float(r["fps"])
            sonuc.setdefault(int(r["pencere"]), []).append(ms)
    return {k: (float(np.median(v)), float(np.max(v)), len(v)) for k, v in sonuc.items()}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--klasor", default=os.path.join(KOK, "veri"))
    a.add_argument("--ayarlar", nargs="+", default=["50:25", "25:12"], help="pencere:adim (ornek)")
    a.add_argument("--cikti", default=os.path.join(BURADA, "odunlesim.csv"))
    a = a.parse_args()

    tepki = tepki_ozeti(os.path.join(BURADA, "tepki_suresi.csv"))
    satirlar = []
    for ayar in a.ayarlar:
        pencere, adim = map(int, ayar.split(":"))
        mk = os.path.join(KOK, "model_odunlesim", str(pencere))
        s = egit(a.klasor, pencere, adim, model_klasor=mk, sessiz=True)
        t = tepki.get(pencere, (None, None, 0))
        satirlar.append({
            "pencere_ornek": pencere, "pencere_s": pencere / HIZ, "adim_s": adim / HIZ,
            "dogruluk": round(s["dogruluk"], 4), "makro_f1": round(s["makro_f1"], 4),
            "tepki_medyan_ms": "" if t[0] is None else round(t[0]),
            "tepki_enbuyuk_ms": "" if t[1] is None else round(t[1]), "tepki_tekrar": t[2],
        })
        print(satirlar[-1], f"-> model: {mk}")

    with open(a.cikti, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    print(f"yazildi: {a.cikti}")


if __name__ == "__main__":
    main()
