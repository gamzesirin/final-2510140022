"""Bir veya birkac kaydin ax, ay, az ve |a| grafigini cizer (her kaydi bir kez kontrol edin).

Ornek:
    python grafik_ciz.py ../veri/sallama/20261215_101532.csv
    python grafik_ciz.py --her-siniftan-bir --klasor ../veri --cikti ../deney/siniflar.png
"""
import argparse
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def main():
    a = argparse.ArgumentParser()
    a.add_argument("dosyalar", nargs="*")
    a.add_argument("--her-siniftan-bir", action="store_true")
    a.add_argument("--klasor", default=os.path.join(os.path.dirname(__file__), "..", "veri"))
    a.add_argument("--cikti", default="grafik.png")
    a.add_argument("--sure", type=float, default=10, help="cizilecek ilk saniye")
    a = a.parse_args()

    dosyalar = list(a.dosyalar)
    if a.her_siniftan_bir:
        for s in sorted(os.listdir(a.klasor)):
            d = sorted(glob.glob(os.path.join(a.klasor, s, "*.csv")))
            if d:
                dosyalar.append(d[0])
    if not dosyalar:
        a.error("dosya verin veya --her-siniftan-bir kullanin")

    fig, eksenler = plt.subplots(len(dosyalar), 1, figsize=(8, 2.2 * len(dosyalar)), sharex=True,
                                 squeeze=False, dpi=150)
    for ax, dosya in zip(eksenler[:, 0], dosyalar):
        d = np.loadtxt(dosya, delimiter=",", skiprows=1, ndmin=2)
        n = min(len(d), int(a.sure * 50))
        t = np.arange(n) / 50
        for i, ad in zip(range(1, 4), ["ax", "ay", "az"]):
            ax.plot(t, d[:n, i], lw=0.9, label=ad)
        ax.plot(t, np.linalg.norm(d[:n, 1:4], axis=1), lw=1.4, color="k", label="|a|")
        ax.set_title(os.path.relpath(dosya, a.klasor) if a.her_siniftan_bir else os.path.basename(dosya),
                     fontsize=9, loc="left")
        ax.set_ylabel("ivme (g)")
        ax.grid(alpha=0.3)
    eksenler[0, 0].legend(ncol=4, fontsize=8, loc="upper right")
    eksenler[-1, 0].set_xlabel("zaman (s)")
    fig.tight_layout()
    fig.savefig(a.cikti)
    print("kaydedildi:", a.cikti)


if __name__ == "__main__":
    main()
