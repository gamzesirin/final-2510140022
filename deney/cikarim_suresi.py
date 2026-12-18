"""Pi uzerinde cikarim suresi olcumu (isinma + N tekrar, perf_counter).

Is parcacigi sayisini (1, 2, 4) degistirerek olcer; ozellik cikarma suresini ayrica olcer.
Ornek (Pi'de, sanal ortam acikken, depo kokunden):
    python deney/cikarim_suresi.py
Cikti: deney/cikarim_suresi.csv (ham olcumler), deney/sistem_bilgisi.txt (olcum kosullari)
"""
import argparse
import csv
import glob
import json
import os
import platform
import subprocess
import sys
import time

import numpy as np

BURADA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURADA, "..")
sys.path.insert(0, os.path.join(KOK, "pi"))
import onnxruntime as ort  # noqa: E402

from ozellik import ozellik_cikar  # noqa: E402


def komut(k):
    try:
        return subprocess.run(k, shell=True, capture_output=True, text=True, timeout=5).stdout.strip() or "yok"
    except Exception:
        return "yok"


def sistem_bilgisi():
    model = komut("tr -d '\\0' < /proc/device-tree/model") or platform.machine()
    os_adi = komut(". /etc/os-release && echo $PRETTY_NAME")
    bellek = komut("free -h | awk '/Mem:/{print $2}'")
    return {
        "kart": model, "isletim_sistemi": os_adi, "cekirdek": platform.release(), "bellek": bellek,
        "python": platform.python_version(), "onnxruntime": ort.__version__, "numpy": np.__version__,
        "cpu_sayisi": os.cpu_count(), "sicaklik": komut("vcgencmd measure_temp"),
        "throttled": komut("vcgencmd get_throttled"), "zaman": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def ornek_pencere(veri_klasoru, pencere):
    dosyalar = sorted(glob.glob(os.path.join(veri_klasoru, "*", "*.csv")))
    if dosyalar:
        d = np.loadtxt(dosyalar[0], delimiter=",", skiprows=1, dtype=np.float32, ndmin=2)[:, 1:7]
        return d[:pencere]
    return np.random.default_rng(0).normal(0, 1, (pencere, 6)).astype(np.float32)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", default=os.path.join(KOK, "model", "model.onnx"))
    a.add_argument("--etiketler", default=os.path.join(KOK, "model", "etiketler.json"))
    a.add_argument("--veri", default=os.path.join(KOK, "veri"))
    a.add_argument("--tekrar", type=int, default=100)
    a.add_argument("--is-parcaciklari", type=int, nargs="+", default=[1, 2, 4])
    a.add_argument("--cikti", default=os.path.join(BURADA, "cikarim_suresi.csv"))
    a = a.parse_args()

    meta = json.load(open(a.etiketler, encoding="utf-8"))
    pencere = ornek_pencere(a.veri, meta["pencere"])

    bilgi_bas = sistem_bilgisi()
    satirlar = []

    # ozellik cikarma suresi
    ozellik_cikar(pencere)
    for i in range(a.tekrar):
        t0 = time.perf_counter()
        x = ozellik_cikar(pencere)[None, :]
        satirlar.append(["ozellik", 0, i, (time.perf_counter() - t0) * 1000])

    for n in a.is_parcaciklari:
        so = ort.SessionOptions()
        so.intra_op_num_threads = n
        oturum = ort.InferenceSession(a.model, so, providers=["CPUExecutionProvider"])
        giris = oturum.get_inputs()[0].name
        oturum.run(None, {giris: x})  # isinma: olcume katilmaz
        for i in range(a.tekrar):
            t0 = time.perf_counter()
            oturum.run(None, {giris: x})
            satirlar.append(["cikarim", n, i, (time.perf_counter() - t0) * 1000])

    with open(a.cikti, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["olcum", "is_parcacigi", "tekrar", "sure_ms"])
        w.writerows([[o, n, i, f"{s:.4f}"] for o, n, i, s in satirlar])

    bilgi_son = sistem_bilgisi()
    print(f"{'olcum':<10}{'thread':>7}{'ortalama':>10}{'medyan':>9}{'p95':>9}{'en buyuk':>10}  (ms, N={a.tekrar})")
    ozet = []
    for o, n in [("ozellik", 0)] + [("cikarim", n) for n in a.is_parcaciklari]:
        s = np.array([r[3] for r in satirlar if r[0] == o and r[1] == n])
        ozet.append(f"{o:<10}{n:>7}{s.mean():>10.3f}{np.median(s):>9.3f}{np.percentile(s, 95):>9.3f}{s.max():>10.3f}")
        print(ozet[-1])

    with open(os.path.join(BURADA, "sistem_bilgisi.txt"), "w") as f:
        for k, v in bilgi_bas.items():
            f.write(f"{k}: {v}\n")
        f.write(f"sicaklik_olcum_sonu: {bilgi_son['sicaklik']}\nthrottled_olcum_sonu: {bilgi_son['throttled']}\n")
        f.write(f"model: {a.model} ({os.path.getsize(a.model) / 1024:.1f} KB)\n\n")
        f.write("ozet (ms):\n" + "\n".join(ozet) + "\n")
    print(f"\nham sonuclar: {a.cikti}\nkosullar: {os.path.join(BURADA, 'sistem_bilgisi.txt')}")
    if bilgi_son["throttled"] not in ("throttled=0x0", "yok"):
        print("UYARI: get_throttled 0x0 degil -> frekans dusmus olabilir; guc kaynagini/sogutmayi kontrol edin.")


if __name__ == "__main__":
    main()
