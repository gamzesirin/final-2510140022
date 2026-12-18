"""ESP32 <-> Raspberry Pi metin protokolu (vize tabani).

Satir bicimi (NMEA benzeri):
    $TIP,alan1,alan2,...*CS\r\n
CS: '$' ile '*' arasindaki tum karakterlerin XOR'u, iki haneli onaltilik.

ESP32 -> Pi  : $IMU,<zaman_ms>,ax,ay,az,gx,gy,gz*CS   (MPU-6050 HAM tamsayilari, 50 Hz)
               ornek: $IMU,267443,-8228,-568,-15024,165,-213,-12*58
Pi -> ESP32  : $LED,<0|1>*CS

NOT: Vize firmware'iniz farkli bir bicim kullaniyorsa YALNIZCA bu dosyayi
uyarlayin; diger tum betikler coz(), kodla() ve imu_coz() fonksiyonlarini kullanir.
"""

CHECKSUM_ZORUNLU = True  # vize protokolunuzde checksum yoksa False yapin

# MPU-6050 varsayilan olcekleri: ivme +-2 g -> 16384 LSB/g, donu +-250 deg/s -> 131 LSB/(deg/s).
# Durgun sensorde |a| ~ 1.05 g cikmasi +-2 g ayarini dogrular. imu_coz() g ve deg/s doner.
IVME_LSB_G = 16384.0
DONU_LSB_DPS = 131.0


def checksum(govde: str) -> str:
    cs = 0
    for c in govde:
        cs ^= ord(c)
    return f"{cs:02X}"


def kodla(tip: str, *alanlar) -> bytes:
    """kodla("LED", 1) -> b'$LED,1*XX\\r\\n'"""
    govde = ",".join([tip] + [str(a) for a in alanlar])
    return f"${govde}*{checksum(govde)}\r\n".encode("ascii")


def coz(satir: str):
    """Gecerli satirdan alan listesi doner; bozuksa None.

    coz("$IMU,1234,0.01,...*5A") -> ["IMU", "1234", "0.01", ...]
    """
    satir = satir.strip()
    if not satir.startswith("$"):
        return None
    if "*" in satir:
        govde, cs = satir[1:].rsplit("*", 1)
        if cs.upper() != checksum(govde):
            return None
    else:
        if CHECKSUM_ZORUNLU:
            return None
        govde = satir[1:]
    alanlar = govde.split(",")
    return alanlar if alanlar and alanlar[0] else None


def imu_coz(alanlar):
    """IMU alanlarindan (zaman_ms, [ax,ay,az], [gx,gy,gz]) doner.

    Zaman alani olmayan 7 alanli bicimi de kabul eder (zaman None olur).
    Hatalı satirda ValueError firlatir.
    """
    sayilar = alanlar[1:]
    if len(sayilar) == 7:
        zaman = int(float(sayilar[0]))
        degerler = [float(v) for v in sayilar[1:]]
    elif len(sayilar) == 6:
        zaman = None
        degerler = [float(v) for v in sayilar]
    else:
        raise ValueError(f"IMU alan sayisi beklenmedik: {len(sayilar)}")
    ivme = [v / IVME_LSB_G for v in degerler[0:3]]
    donu = [v / DONU_LSB_DPS for v in degerler[3:6]]
    return zaman, ivme, donu


if __name__ == "__main__":
    # kucuk oz-test: python protokol.py
    s = kodla("LED", 1)
    print(s)
    assert coz(s.decode()) == ["LED", "1"]
    imu = "$IMU,267443,-8228,-568,-15024,165,-213,-12*58"  # gercek ESP32 satiri
    print(imu, "->", imu_coz(coz(imu)))
    assert coz(imu.replace("-568", "-569")) is None  # bozuk checksum reddedilir
    print("protokol testleri gecti")
