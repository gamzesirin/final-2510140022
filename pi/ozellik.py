"""Pencereleme ve ozellik cikarma: EGITIMDE VE CANLI CIKARIMDA ORTAK KOD.

Pencere: 50 ornek (50 Hz'de 1 s), adim 25 ornek (%50 ortusme).
Ozellikler: 6 eksen + |a| icin ortalama, std, min, max -> 7 x 4 = 28.
"""
import numpy as np

PENCERE = 50
ADIM = 25
SUTUNLAR = ["ax", "ay", "az", "gx", "gy", "gz"]
SINYALLER = SUTUNLAR + ["a_buyukluk"]
ISTATISTIKLER = ["ort", "std", "min", "max"]
OZELLIK_ADLARI = [f"{s}_{i}" for i in ISTATISTIKLER for s in SINYALLER]
OZELLIK_SAYISI = len(OZELLIK_ADLARI)  # 28


def ozellik_cikar(pencere):
    """(N, 6) pencere -> (28,) float32 ozellik vektoru."""
    x = np.asarray(pencere, dtype=np.float32)
    buyukluk = np.linalg.norm(x[:, 0:3], axis=1, keepdims=True)  # |a|
    x = np.hstack([x, buyukluk])  # (N, 7)
    return np.concatenate([x.mean(0), x.std(0), x.min(0), x.max(0)]).astype(np.float32)


def pencerele(dizi, pencere=PENCERE, adim=ADIM):
    """(T, 6) zaman serisi -> pencere listesi. (T - pencere) // adim + 1 adet."""
    dizi = np.asarray(dizi, dtype=np.float32)
    return [dizi[b:b + pencere] for b in range(0, len(dizi) - pencere + 1, adim)]
