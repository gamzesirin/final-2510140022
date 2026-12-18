"""Canli cikarim: seri porttan IMU -> kayan pencere -> ozellik -> ONNX -> kararli karar -> $LED.

Ornek:
    python cikarim.py --tetik sallama
    python cikarim.py --port /dev/pts/3 --tetik sallama      # benzetici ile

Kararlilik : olasilik esigi (--esik) + son N cikarimda cogunluk oylamasi (--oy, --oy-esik)
Dayaniklilik: seri port hatasinda kapanmaz, 2 s sonra yeniden baglanir;
              --zaman-asimi s boyunca gecerli satir gelmezse LED'i sondurur (guvenli durum).
Gunluk     : logging ile zaman damgali yz.log (+ systemd icin stderr).
"""
import argparse
import csv
import json
import logging
import os
import signal
import sys
import time
from collections import Counter, deque

import numpy as np
import onnxruntime as ort
import serial

from ozellik import ozellik_cikar
from protokol import coz, imu_coz, kodla

BURADA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURADA, "..")
log = logging.getLogger("yz")


def argumanlar():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--port", default="/dev/serial0")
    a.add_argument("--baud", type=int, default=115200)
    a.add_argument("--model", default=os.path.join(KOK, "model", "model.onnx"))
    a.add_argument("--etiketler", default=os.path.join(KOK, "model", "etiketler.json"))
    a.add_argument("--tetik", nargs="+", required=True, help="LED'i yakacak sinif(lar)")
    a.add_argument("--esik", type=float, default=0.6, help="olasilik esigi; altindaki tahmin oy vermez")
    a.add_argument("--oy", type=int, default=3, help="oylamaya katilan son cikarim sayisi")
    a.add_argument("--oy-esik", type=int, default=2, help="kararin degismesi icin gereken oy")
    a.add_argument("--zaman-asimi", type=float, default=5.0, help="veri yoksa guvenli duruma gecis (s)")
    a.add_argument("--is-parcacigi", type=int, default=1, help="onnxruntime intra_op thread sayisi")
    a.add_argument("--log", default=os.path.join(BURADA, "yz.log"))
    a.add_argument("--sure-kaydi", default="", help="her cikarimin surelerini yazacagi CSV (bos: kapali)")
    a.add_argument("--ayrintili", action="store_true", help="her cikarimi gunluge yaz (DEBUG)")
    return a.parse_args()


def gunluk_kur(dosya, ayrintili):
    bicim = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.DEBUG if ayrintili else logging.INFO)
    for h in (logging.FileHandler(dosya, encoding="utf-8"), logging.StreamHandler(sys.stderr)):
        h.setFormatter(bicim)
        log.addHandler(h)


class KararliKarar:
    """Olasilik esigi + cogunluk oylamasi. Yeterli oy yoksa onceki karar korunur."""

    def __init__(self, esik, oy, oy_esik):
        self.esik, self.oy_esik = esik, oy_esik
        self.son = deque(maxlen=oy)
        self.karar = None

    def guncelle(self, k, p):
        self.son.append(k if p >= self.esik else None)  # dusuk guvenli tahmin oy vermez
        sayim = Counter(v for v in self.son if v is not None)
        if sayim:
            oy, n = sayim.most_common(1)[0]
            if n >= self.oy_esik:
                self.karar = oy
        return self.karar

    def sifirla(self):
        self.son.clear()
        self.karar = None


class Sistem:
    def __init__(self, a):
        self.a = a
        with open(a.etiketler, encoding="utf-8") as f:
            meta = json.load(f)
        self.etiketler = meta["etiketler"]
        self.PENCERE, self.ADIM = meta["pencere"], meta["adim"]
        bilinmeyen = set(a.tetik) - set(self.etiketler)
        if bilinmeyen:
            sys.exit(f"HATA: tetik sinifi modelde yok: {bilinmeyen}; siniflar: {self.etiketler}")

        secenek = ort.SessionOptions()
        secenek.intra_op_num_threads = a.is_parcacigi
        self.oturum = ort.InferenceSession(a.model, secenek, providers=["CPUExecutionProvider"])
        self.giris = self.oturum.get_inputs()[0].name
        self.oturum.run(None, {self.giris: np.zeros((1, meta["ozellik_sayisi"]), np.float32)})  # isinma

        self.karar = KararliKarar(a.esik, a.oy, a.oy_esik)
        self.led = None  # bilinmiyor
        self.sure_yazici = None
        if a.sure_kaydi:
            yeni = not os.path.exists(a.sure_kaydi)
            self._sure_dosya = open(a.sure_kaydi, "a", newline="")
            self.sure_yazici = csv.writer(self._sure_dosya)
            if yeni:
                self.sure_yazici.writerow(["zaman", "isleme_ms", "cikarim_ms", "tahmin", "olasilik",
                                           "karar", "led", "komut_gonderildi"])
        log.info("model yuklendi: %s | siniflar=%s | pencere=%d adim=%d | tetik=%s esik=%.2f oy=%d/%d",
                 a.model, self.etiketler, self.PENCERE, self.ADIM, a.tetik, a.esik, a.oy_esik, a.oy)

    def led_ayarla(self, ser, deger, neden):
        if deger != self.led:
            ser.write(kodla("LED", deger))
            ser.flush()
            self.led = deger
            log.info("LED=%d (%s)", deger, neden)
            return True
        return False

    def calis(self, ser):
        """Ana dongu. Seri port hatasinda SerialException firlatir (disarida yakalanir)."""
        pencere = deque(maxlen=self.PENCERE)
        yeni = 0
        self.led = None
        self.karar.sifirla()
        self.led_ayarla(ser, 0, "baslangic: guvenli durum")
        son_veri = time.monotonic()
        veri_yok = False

        while True:
            satir = ser.readline()
            t_satir = time.perf_counter()
            alanlar = coz(satir.decode("ascii", "replace")) if satir else None

            if not alanlar or alanlar[0] != "IMU":
                if alanlar:
                    log.debug("ESP32: %s", ",".join(alanlar))
                if not veri_yok and time.monotonic() - son_veri > self.a.zaman_asimi:
                    veri_yok = True
                    log.warning("%.0f s boyunca gecerli IMU satiri yok; guvenli duruma geciliyor",
                                self.a.zaman_asimi)
                    self.led_ayarla(ser, 0, "veri yok")
                    pencere.clear()
                    yeni = 0
                    self.karar.sifirla()
                continue
            try:
                _, ivme, donu = imu_coz(alanlar)
            except ValueError as e:
                log.debug("hatali IMU satiri: %s", e)
                continue

            son_veri = time.monotonic()
            if veri_yok:
                veri_yok = False
                log.info("veri akisi yeniden basladi")
            pencere.append(ivme + donu)
            yeni += 1
            if len(pencere) < self.PENCERE or yeni < self.ADIM:
                continue  # ADIM kadar yeni ornek bekle
            yeni = 0

            x = ozellik_cikar(np.array(pencere))[None, :]  # (1, 28)
            t0 = time.perf_counter()
            sinif, olasilik = self.oturum.run(None, {self.giris: x})
            cikarim_ms = (time.perf_counter() - t0) * 1000
            k = int(sinif[0])
            p = float(olasilik[0][k])
            onceki = self.karar.karar
            karar = self.karar.guncelle(k, p)
            if karar != onceki and karar is not None:
                log.info("karar: %s (son tahmin %s p=%.2f)", self.etiketler[karar], self.etiketler[k], p)

            istenen = 1 if karar is not None and self.etiketler[karar] in self.a.tetik else 0
            gonderildi = self.led_ayarla(ser, istenen, f"karar={self.etiketler[karar] if karar is not None else '-'}")
            isleme_ms = (time.perf_counter() - t_satir) * 1000

            log.debug("tahmin=%s p=%.2f karar=%s isleme=%.2f ms cikarim=%.3f ms",
                      self.etiketler[k], p, karar, isleme_ms, cikarim_ms)
            if self.sure_yazici:
                self.sure_yazici.writerow([f"{time.time():.3f}", f"{isleme_ms:.3f}", f"{cikarim_ms:.4f}",
                                           self.etiketler[k], f"{p:.3f}",
                                           self.etiketler[karar] if karar is not None else "",
                                           self.led, int(gonderildi)])
                self._sure_dosya.flush()


def main():
    a = argumanlar()
    gunluk_kur(a.log, a.ayrintili)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # systemctl stop -> temiz cikis
    sistem = Sistem(a)
    ser = None
    try:
        while True:
            try:
                ser = serial.Serial(a.port, a.baud, timeout=1)
                log.info("seri port acildi: %s", a.port)
                sistem.calis(ser)
            except (serial.SerialException, OSError) as e:
                log.warning("seri port hatasi: %s; 2 s sonra tekrar", e)
                try:
                    if ser:
                        ser.close()
                except Exception:
                    pass
                ser = None
                time.sleep(2)
    except (KeyboardInterrupt, SystemExit):
        log.info("kapatiliyor")
    finally:
        if ser and ser.is_open:
            try:
                ser.write(kodla("LED", 0))  # kapanirken guvenli durum
                ser.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
