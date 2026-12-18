"""Random Forest egitimi, KAYIT DUZEYINDE test ayrimi, ONNX donusumu ve dogrulama.

Ornek:
    python egit.py --klasor ../veri
Cikti: ../model/model.onnx, ../model/etiketler.json, ../deney/egitim_sonucu.txt,
       ../deney/karisiklik_matrisi.png, ../deney/ozellik_onemi.csv

Test ayrimi: her sinifin (dosya adina gore) SON kaydi yalnizca test icin ayrilir.
Pencereler karistirilip bolunmez; ortusen pencereler veri sizintisina yol acar.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from ozellik import ADIM, OZELLIK_ADLARI, OZELLIK_SAYISI, PENCERE, ozellik_cikar, pencerele

BURADA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURADA, "..")


def kayit_oku(dosya):
    d = np.loadtxt(dosya, delimiter=",", skiprows=1, dtype=np.float32, ndmin=2)
    return d[:, 1:7]  # t_ms sutununu at -> (T, 6)


def veri_yukle(klasor, pencere=PENCERE, adim=ADIM):
    """X (n, 28), y (n,), test_mi (n,), etiketler, kayit_bilgisi doner."""
    etiketler = sorted(d for d in os.listdir(klasor) if os.path.isdir(os.path.join(klasor, d)))
    X, y, test_mi, bilgi = [], [], [], []
    for k, etiket in enumerate(etiketler):
        dosyalar = sorted(glob.glob(os.path.join(klasor, etiket, "*.csv")))
        if len(dosyalar) < 2:
            sys.exit(f"HATA: '{etiket}' sinifinda en az 2 kayit olmali (bulunan: {len(dosyalar)})")
        for i, dosya in enumerate(dosyalar):
            son_kayit = i == len(dosyalar) - 1
            pencereler = pencerele(kayit_oku(dosya), pencere, adim)
            for p in pencereler:
                X.append(ozellik_cikar(p))
                y.append(k)
                test_mi.append(son_kayit)
            bilgi.append((etiket, os.path.basename(dosya), len(pencereler), "test" if son_kayit else "egitim"))
    return np.array(X, np.float32), np.array(y, np.int64), np.array(test_mi), etiketler, bilgi


def onnx_kaydet_ve_dogrula(model, X_test, yol):
    import onnxruntime as ort
    from skl2onnx import convert_sklearn
    from skl2onnx.common.data_types import FloatTensorType

    onnx_model = convert_sklearn(
        model, initial_types=[("ozellik", FloatTensorType([None, OZELLIK_SAYISI]))],
        options={id(model): {"zipmap": False}}, target_opset={"": 17, "ai.onnx.ml": 3})
    with open(yol, "wb") as f:
        f.write(onnx_model.SerializeToString())

    oturum = ort.InferenceSession(yol, providers=["CPUExecutionProvider"])
    etiket, olasilik = oturum.run(None, {"ozellik": X_test})
    ayni = float((etiket == model.predict(X_test)).mean())
    fark = float(np.abs(olasilik - model.predict_proba(X_test)).max())
    return ayni, fark, os.path.getsize(yol)


def egit(klasor, pencere=PENCERE, adim=ADIM, model_klasor=None, deney_klasor=None, sessiz=False):
    yaz = (lambda *a, **k: None) if sessiz else print
    X, y, test_mi, etiketler, bilgi = veri_yukle(klasor, pencere, adim)
    egitim, test = ~test_mi, test_mi
    satirlar = []

    def kaydet(s=""):
        satirlar.append(s)
        yaz(s)

    kaydet(f"{len(X)} pencere, {X.shape[1]} ozellik, siniflar: {etiketler}")
    kaydet(f"pencere={pencere} ornek, adim={adim} ornek")
    kaydet(f"egitim: {egitim.sum()} pencere, test: {test.sum()} pencere")
    kaydet("Kayitlar (sinif, dosya, pencere sayisi, kume):")
    for b in bilgi:
        kaydet(f"  {b[0]:<12} {b[1]:<22} {b[2]:>4}  {b[3]}")

    model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=0)
    model.fit(X[egitim], y[egitim])
    tahmin = model.predict(X[test])
    cm = confusion_matrix(y[test], tahmin, labels=range(len(etiketler)))
    sonuc = {
        "dogruluk": float(accuracy_score(y[test], tahmin)),
        "makro_f1": float(f1_score(y[test], tahmin, average="macro")),
        "pencere": pencere, "adim": adim,
    }

    kaydet()
    kaydet(classification_report(y[test], tahmin, labels=range(len(etiketler)),
                                 target_names=etiketler, digits=3, zero_division=0))
    kaydet("Karisiklik matrisi (satir: gercek, sutun: tahmin):")
    kaydet(np.array2string(cm))

    onem = sorted(zip(OZELLIK_ADLARI, model.feature_importances_), key=lambda t: -t[1])
    kaydet()
    kaydet("En onemli 5 ozellik:")
    for ad, o in onem[:5]:
        kaydet(f"  {ad:<16} {o:.3f}")

    if model_klasor:
        os.makedirs(model_klasor, exist_ok=True)
        ayni, fark, boyut = onnx_kaydet_ve_dogrula(model, X[test], os.path.join(model_klasor, "model.onnx"))
        with open(os.path.join(model_klasor, "etiketler.json"), "w") as f:
            json.dump({"etiketler": etiketler, "pencere": pencere, "adim": adim,
                       "ozellik_sayisi": OZELLIK_SAYISI}, f, ensure_ascii=False, indent=2)
        kaydet()
        kaydet("ONNX dogrulamasi (ayni test verisi):")
        kaydet(f"  etiket eslesme orani (ONNX vs scikit-learn): {ayni:.4f}")
        kaydet(f"  olasiliklarda en buyuk mutlak fark: {fark:.2e}")
        kaydet(f"  model boyutu: {boyut / 1024:.1f} KB")
        sonuc.update(onnx_eslesme=ayni, onnx_fark=fark)

    if deney_klasor:
        os.makedirs(deney_klasor, exist_ok=True)
        with open(os.path.join(deney_klasor, "egitim_sonucu.txt"), "w") as f:
            f.write("\n".join(satirlar) + "\n")
        with open(os.path.join(deney_klasor, "ozellik_onemi.csv"), "w") as f:
            f.write("ozellik,onem\n")
            f.writelines(f"{ad},{o:.5f}\n" for ad, o in onem)
        karisiklik_ciz(cm, etiketler, os.path.join(deney_klasor, "karisiklik_matrisi.png"))
    return sonuc


def karisiklik_ciz(cm, etiketler, yol):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, ax = plt.subplots(figsize=(4.2, 3.6), dpi=150)
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(etiketler)), etiketler, rotation=30, ha="right")
    ax.set_yticks(range(len(etiketler)), etiketler)
    ax.set_xlabel("Tahmin")
    ax.set_ylabel("Gercek")
    esik = cm.max() / 2 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > esik else "black", fontsize=9)
    fig.tight_layout()
    fig.savefig(yol)
    plt.close(fig)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--klasor", default=os.path.join(KOK, "veri"))
    a.add_argument("--model-klasor", default=os.path.join(KOK, "model"))
    a.add_argument("--deney-klasor", default=os.path.join(KOK, "deney"))
    a.add_argument("--pencere", type=int, default=PENCERE)
    a.add_argument("--adim", type=int, default=ADIM)
    a = a.parse_args()
    egit(a.klasor, a.pencere, a.adim, a.model_klasor, a.deney_klasor)


if __name__ == "__main__":
    main()
