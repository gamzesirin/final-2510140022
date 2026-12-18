# Final Projesi: Raspberry Pi'de Random Forest ile Hareket Sınıflandırma (F1)

- **Hazırlayan:** Gamze Şirin, 2510140022
- **Ders:** İleri Gömülü Sistemler (Doktor Öğretim Üyesi Murat Sürücü)
- **Rapor:** [`rapor/rapor.pdf`](rapor/rapor.pdf) · **Sunum:** [`rapor/sunum.pdf`](rapor/sunum.pdf) · **Vize deposu:** [vize-2510140022](https://github.com/gamzesirin/vize-2510140022)

ESP32-S3, MPU-6050 sensöründen 50 Hz'de ivme ve dönü değerlerini okuyup UART ile Raspberry Pi 4'e
gönderir. Pi, 1 s'lik kayan pencerelerden 28 özellik çıkarır ve ONNX'e dönüştürülmüş bir Random
Forest modeliyle dört hareketi canlı olarak sınıflandırır. **Sallama** tanınınca ESP32'nin GPIO4'teki
LED'i yanar. Donanım ve ESP32 firmware'i vize projesindekiyle aynıdır, yalnızca Pi tarafındaki
program değişmiştir: `alici.py` yerine `cikarim.py` çalışır.

```
MPU-6050 --I2C--> ESP32-S3 --UART $IMU (50 Hz)--> Raspberry Pi 4 (cikarim.py, systemd)
                     ^                              pencere(50) -> 28 özellik -> ONNX RF
                     |                              -> eşik 0,6 + oylama 2/3
                     +------------- $LED,0/1 (yalnızca karar değişince) <-----------+
```

## Sonuçlar

| Ölçüt | Değer |
|---|---|
| Sınıflar | `durgun`, `sallama` (tetik), `daire`, `yukari_asagi` |
| Veri | 20 kayıt (sınıf başına 5 × 30 s): 16 Aralık'ta 4, 18 Aralık'ta 1 |
| Test ayrımı | Kayıt düzeyinde: her sınıfın son kaydı test (farklı gün), 944 eğitim / 236 test penceresi |
| Test doğruluğu / makro F1 | **%98,3 / 0,983** (236 pencereden 4 hata) |
| ONNX doğrulaması | etiket eşleşmesi 1,0000, olasılık farkı en çok 1,76e-07, model 191,3 KB |
| Çıkarım süresi (Pi 4, N=100) | medyan **0,064 ms**, p95 0,077 ms (1 iş parçacığı) |
| Özellik çıkarma | medyan 0,237 ms, p95 0,259 ms |
| Pi içi işlem (servis, N=7598) | medyan **1,317 ms**, p95 1,464 ms |
| Uçtan uca tepki (120 fps video, N=14) | medyan **1758 ms**, 1200–2358 ms |
| Ölçüm koşulları | 43,3→44,8 °C, `get_throttled` = 0x0 (bkz. `deney/sistem_bilgisi.txt`) |

**Ödünleşim deneyi (pencere uzunluğu):**

| Pencere | Doğruluk | Makro F1 | Tepki medyanı | Tepki aralığı | Deneme |
|---|---|---|---|---|---|
| **1 s (seçilen)** | %98,3 | 0,983 | 1758 ms | 1200–2358 ms | 14 |
| 0,5 s | %90,1 | 0,901 | 1217 ms | 800–1433 ms | 11 |

0,5 s'lik pencere tepkiyi %31 hızlandırmış, ancak doğruluğu 8,2 puan düşürmüş ve sallama biterken
LED'i daha sık erken söndürmüştür. Bu yüzden 1 s seçilmiştir.

## Depo yapısı

```
esp32/                vize firmware'i (ESP-IDF, değişmedi)
pi/protokol.py        $TIP,...*CS satırları, XOR checksum, ham değer -> g ve °/s
pi/ozellik.py         pencereleme ve 28 özellik (eğitimde ve çıkarımda ORTAK)
pi/veri_topla.py      etiketli kayıt -> veri/<sınıf>/<zaman>.csv + kayit_defteri.csv
pi/grafik_ciz.py      kayıt kontrol grafiği (ax, ay, az, |a|)
pi/egit.py            kayıt düzeyinde test ayrımı, Random Forest, ONNX dönüşümü ve doğrulama
pi/cikarim.py         canlı çıkarım: eşik, oylama, yeniden bağlanma, logging, güvenli durum
pi/sim_esp32.py       donanımsız geliştirme için benzetici (verisi raporlanmaz)
pi/yz.service         systemd servisi
model/                model.onnx ve etiketler.json (1 s pencere, sistemde çalışan model)
model_odunlesim/      ödünleşim deneyinin 1 s (50) ve 0,5 s (25) modelleri
veri/                 20 ham kayıt ve kayit_defteri.csv
deney/                ölçüm betikleri ve ham sonuçlar (aşağıda)
rapor/                rapor.pdf, rapor.tex, sunum.pdf, şekiller ve şekil betiği
```

`deney/` içeriği: `egitim_sonucu.txt` (sınıf başına ölçütler, karışıklık matrisi, ONNX doğrulaması),
`karisiklik_matrisi.png`, `ozellik_onemi.csv`, `cikarim_suresi.csv` ve `sistem_bilgisi.txt` (çıkarım
süresi ve ölçüm koşulları), `pi_ici_sure.csv` (servisin her çıkarımda yazdığı süreler),
`tepki_suresi.csv` (videolardan okunan kare numaraları), `odunlesim.csv`, `yz_ornek.txt` (kablo
çıkar-tak testini içeren günlük bölümü), `yz_gunluk_tam.txt` (tüm günlük).

## Bağlantılar

| ESP32-S3 | Bağlandığı yer | Not |
|---|---|---|
| GPIO17 (UART1 TX) | Pi pin 10 (GPIO15, RXD) | `/dev/serial0`, 115200 baud |
| GPIO18 (UART1 RX) | Pi pin 8 (GPIO14, TXD) | |
| GND | Pi pin 6 (GND) | ortak toprak |
| GPIO8 / GPIO9 | MPU-6050 SDA / SCL | I²C 400 kHz, uzun kablolarla breadboard dışında |
| 3V3 / GND | MPU-6050 VCC / GND | |
| GPIO4 | 330 Ω → LED → GND | `$LED` komutu: **final eylemi** |
| GPIO5 | 330 Ω → LED → GND | vize eğim uyarısı (sensör >30° eğilince ESP32 kendisi yakar) |

ESP32 gücünü Pi'nin USB portundan alır. MPU-6050: ±2 g (16384 LSB/g), ±250 °/s (131 LSB/(°/s)),
DLPF 44 Hz. Sensör, bütün kayıtlarda ve canlı kullanımda **el içinde aynı yön ve tutuşla** tutulur.

## Protokol

| Yön | Satır | Açıklama |
|---|---|---|
| ESP32 → Pi | `$IMU,<ms>,ax,ay,az,gx,gy,gz*CS` | ham tamsayılar, 50 Hz |
| Pi → ESP32 | `$LED,1*50` / `$LED,0*51` | GPIO4 LED |
| ESP32 → Pi | `$ACK,LED,1*35` | komut onayı |

`CS`: `$` ile `*` arasındaki karakterlerin XOR'u, iki haneli onaltılık.

## Kurulum (Raspberry Pi OS / Debian 13, 64 bit)

```bash
python3 -m venv --system-site-packages ~/yz
source ~/yz/bin/activate
git clone https://github.com/gamzesirin/final-2510140022 ~/final
pip install -r ~/final/pi/gereksinimler.txt
cd ~/final/pi && python protokol.py        # protokol öz testi
```

ESP32 firmware'i (gerekirse): `cd esp32 && idf.py set-target esp32s3 && idf.py build flash` (ESP-IDF).

## Çalıştırma

```bash
cd ~/final/pi
sudo systemctl stop yz                      # veri toplarken servis portu kullanmasın
python veri_topla.py --etiket sallama --sure 30 --kisi gamze --not "bilek hizli"
python grafik_ciz.py --her-siniftan-bir --cikti ../deney/siniflar.png
python egit.py                              # model/, deney/egitim_sonucu.txt
python cikarim.py --tetik sallama           # elle canlı deneme (Ctrl+C ile çıkış)
sudo systemctl start yz
```

Donanımsız deneme: `python sim_esp32.py --sira durgun:5 sallama:5`, ardından yazdığı `/dev/pts/N`
ile `python cikarim.py --port /dev/pts/N --tetik sallama`.

**Test ayrımı:** `egit.py` her sınıfın dosya adına (tarih-saat) göre **son** kaydını yalnızca test için
ayırır (`veri_yukle()` içindeki `son_kayit`). Örtüşen pencereler karıştırılmadığı için veri sızıntısı
olmaz. `random_state=0` olduğundan `python egit.py`, rapordaki sonucu (%98,3) yeniden üretir.

## Servis

```bash
sudo cp ~/final/pi/yz.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now yz
systemctl status yz
journalctl -u yz -f          # veya: tail -f ~/final/pi/yz.log
```

Pi açılınca servis kendiliğinden başlar. Seri port hatasında program kapanmaz, 2 s sonra yeniden
bağlanır. 5 s boyunca geçerli satır gelmezse LED söndürülür (güvenli durum), veri gelince kendiliğinden
devam eder. `systemctl stop` sırasında LED söndürülür. Kullanıcı adı `pi` değilse servis dosyasındaki
yolları değiştirin.

## Deneyler

```bash
cd ~/final/pi
python ../deney/cikarim_suresi.py   # 100 tekrar, 1/2/4 iş parçacığı -> cikarim_suresi.csv, sistem_bilgisi.txt
python ../deney/odunlesim.py        # 1 s ve 0,5 s pencere -> odunlesim.csv (tepki_suresi.csv'yi okur)
python ../deney/tepki_analiz.py     # video kare numaralarından tepki süresi
```

**Tepki süresi yöntemi:** Telefon sabitlenip sensörü tutan el ve GPIO4 LED'i aynı karede olacak şekilde
ağır çekim (120 kare/s, kare aralığı 8,3 ms) video çekildi. Her denemede el hareketsiz tutulup ani bir
sallamaya geçildi. Elin ilk kıpırdadığı kare (`kare_hareket`) ve LED'in ilk yandığı kare (`kare_led`)
kare kare incelenerek belirlendi; LED geçişleri `yz.log` zaman damgalarıyla eşleştirilerek oynatma hızı
doğrulandı. Ağır çekimin normal hıza geçtiği bölümlere denk gelen ya da elin önceden durmadığı
denemeler dışarıda bırakıldı.

## Kısıtlar

Bütün kayıtlar tek kişiden alınmıştır. Sensör bileğe bağlı değil, el içinde tutulmaktadır.
Yukarı-aşağı hareketinde `az` ekseni −2 g'de doygunluğa ulaşmaktadır. Test kümesi sınıf başına tek
kayıttır. Ayrıntılar raporun V. bölümündedir.

## Yapay zekâ asistanı beyanı

Bu projede bir yapay zekâ asistanından (Anthropic Claude) yararlanılmıştır. Asistan; `pi/` altındaki
Python betiklerinin, `deney/` betiklerinin ve `yz.service` dosyasının ilk taslağını yazmış, tepki
süresi videolarının kare kare incelenmesinde ve raporun taslağının hazırlanmasında kullanılmıştır.
Donanım kurulumu, bütün veri toplama, eğitim, canlı denemeler, ölçümler ve video çekimleri tarafımdan
yapılmış; kodun tamamı incelenmiş, Pi üzerinde çalıştırılarak test edilmiş ve sonuçlar doğrulanmıştır.
ESP32 firmware'i vize projesindekiyle aynıdır.
