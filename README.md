# Burner isolated v4.1

Salinan terpisah dari `burner_v4`. Folder asli, data percobaan, dan konfigurasi CX-Thermo tidak diubah. Server dashboard tetap ESP32; Flask hanya untuk preview di komputer.

Langkah pemasangan lengkap: [Panduan upload sketch, LittleFS, Serial Monitor, dan serial logger](PANDUAN_UPLOAD_DAN_SERIAL.md).

## Perbaikan

- **Salah alamat alarm:** versi lama membaca `0x2001` dan `0x2002` seolah dua word status. Padahal `0x2002` adalah Internal Set Point. Contoh SP 300 (`0x012C`) mempunyai bit 8 aktif sehingga salah dikenali sebagai SUB1 dan memicu STOP. Versi ini membaca Status LOW/HIGH dari `0x2406/0x2407`.
- **Salah bit LBA:** bit 13 LOW adalah Alarm 2. LBA adalah Alarm 1, bit 12 LOW, bila Alarm 1 Type (`0x2F00`) = 12. Alarm lain tetap memicu STOP, tetapi tidak diberi label LBA.
- **Hold terlalu dini:** nilai Soak Time Remain positif tidak lagi memindahkan fase ke HOLD ketika suhu masih jauh di bawah SP. Fase tampilan berpindah saat PV mencapai SP - 2 °C. Penyelesaian sesi memakai Program End, bit 15 LOW; bukan nilai sisa waktu nol atau batas waktu lokal yang berbeda dari program Omron.
- **START/STOP bertabrakan:** START baru menunggu STOP sebelumnya selesai. STOP membatalkan START/pematik yang masih antre. Sebelum perintah Program Start dikirim, task memeriksa pembatalan lagi. STOP manual selalu mengantrekan Program Reset, termasuk saat status lokal sudah idle.
- Status alarm dibaca setiap siklus, dengan pemeriksaan umur data maksimum 5 detik. Putus komunikasi PV dan kesalahan sensor tetap menghentikan sesi. Jeda antar-frame RTU dipertahankan; periode polling nominal 250 ms.
- Dashboard dan halaman data memakai card kategori, layout responsif, grafik pada ponsel, serta pesan koneksi/alarm yang membedakan akhir program normal dari gangguan.
- Draft set point dan durasi disimpan di `localStorage` browser sehingga bertahan saat pindah halaman atau refresh. Saat sesi berjalan, input mengikuti SP/durasi sesi dari ESP, mengalahkan draft lama. Penyimpanan ini tidak mengirim START dan tidak menghidupkan kembali sesi setelah ESP reboot. Data rusak diabaikan; jika penyimpanan browser diblokir, dashboard tetap berjalan tetapi draft tidak bertahan setelah reload.

Penyimpanan draft hanya beberapa angka di browser, tanpa penambahan state firmware, penulisan NVS, atau alokasi RAM ESP. Chart.js juga berjalan di browser. Firmware melayani aset dari LittleFS dan mengirim CSV dalam potongan maksimum 1 KB; jumlah baris CSV tetap dapat memengaruhi memori browser ketika membuat grafik. Hasil kompilasi global RAM bukan ukuran puncak heap saat Wi-Fi/server berjalan. Pemakaian heap nyata dan penyebab reboot fisik perlu diperiksa pada perangkat; reset isian saat navigasi saja tidak membuktikan ESP kehabisan RAM.

## Acuan PDF

`EXCCCommsH175.pdf` disertakan. Nomor berikut adalah nomor halaman tercetak dalam manual:

| Bagian | Acuan |
| --- | --- |
| `0x2001` Status LOW, `0x2002` Internal SP; `0x2406` LOW, `0x2407` HIGH | 5-2 |
| Modbus memakai definisi Status yang sama dengan CompoWay/F | 5-17 |
| LOW: output pemanas bit 8, Alarm 1/2/3 bit 12/13/14, Program End bit 15; HIGH: RUN/STOP bit 8, Program Start bit 11 | 3-25 |
| Alarm 1 Type `0x2F00` = 12 untuk LBA; Alarm 2/3/4 tidak mendukung LBA | 5-12 |
| Program Pattern `0x2D16`: 0=OFF, 1=STOP, 2=CONT | 5-8 |
| Soak Remain `0x2728`, Soak Time `0x2729`, Soak Unit `0x3327` | 5-5, 5-16 |
| Perintah `0x1100` Program Reset dan `0x1101` Program Start | 4-13 |

Manual ini tidak mendefinisikan `0x2002` sebagai status hasil Logic Operation/SUB1. Firmware tidak mengklaim membaca status fisik SUB1.

## Persiapan Omron

1. Pertahankan wiring, unit ID 1, 9600 baud, 8E1, dan Communications Writing aktif seperti versi asal.
2. Pastikan **Alarm 1 Type = 12 (LBA)**, Program Pattern = **STOP (1)**, dan Soak Time Unit = **Minutes (0)**. START ditolak bila konfigurasi ini tidak sesuai. Pastikan mode controller RUN, bukan STOP.
3. Sesuaikan LBA Detection Time, LBA Level, dan LBA Band langsung di Omron terhadap proses nyata. Firmware tidak mengatur ulang parameter keselamatan atau menghapus latch alarm.
4. Pertahankan program/wiring yang sudah menghubungkan Program Start/Reset ke burner, pematik, dan valve. Program Reset bukan pengganti perintah RUN/STOP standar Omron; pemetaan fisiknya tetap bergantung pada konfigurasi perangkat Anda.
5. `SCALE = 1.0f` dipertahankan dari proyek asli: PV/SP dikonfigurasi tanpa desimal. Bila pembacaan Omron memakai satu desimal, sesuaikan SCALE menjadi 10 sebelum upload.

Proteksi lokal saat HOLD **tetap aktif**: setelah SP pertama kali tercapai, deviasi lebih dari ±5 °C selama 60 tick satu detik memicu STOP. Kode lama dapat mengaktifkannya terlalu dini melalui Soak Remain; jalur tersebut sudah diperbaiki. Endpoint `/api/cfg` hanya mengubah `hold_band` dan `hold_out_s` saat idle. Parameter `lba_s/lba_band/lba_mv` kini ditolak karena sebelumnya hanya mengubah variabel ESP tanpa mengatur LBA pada Omron.

## Isi dan upload

```text
burner_isolated_v4_1/
  burner_isolated_v4_1/
    burner_isolated_v4_1.ino   <- buka di Arduino IDE
    omron_status.h            <- decoder status + pemeriksaan compile-time
    data/                     <- seluruh aset dashboard untuk LittleFS
  static/                     <- aset identik untuk preview Flask
  app.py                      <- server simulasi lokal
  serial_logger.py            <- backup USB, CSV baru setiap program dijalankan
  littlefs.bin                <- image UI baru, bukan image lama v4
  EXCCCommsH175.pdf
  tests/dashboard.cjs
  preview-desktop.png
  preview-mobile.png
```

Profil kompilasi: ESP32S3 Dev Module, ESP32 core 3.3.7, Flash 16 MB, PSRAM OPI, USB CDC On Boot Enabled, partition scheme **Default 4 MB with SPIFFS**. Flash fisik tetap 16 MB; profil default memakai tabel partisi 4 MB. Library mengikuti instalasi proyek asal: ModbusMaster, ESP Async WebServer, AsyncTCP, RTClib/Adafruit BusIO, dan library bawaan ESP32.

Upload sketch melalui Arduino IDE. Kemudian upload **folder `data/` versi ini** menggunakan uploader LittleFS yang biasa dipakai. Upload firmware saja tidak memperbarui UI. Jangan menyalin `littlefs.bin` dari versi v4.

Image `littlefs.bin` dibuat untuk partisi `spiffs`/LittleFS ukuran `0x160000` (1.441.792 byte), offset `0x290000`, page 256, block 4096; hanya cocok dengan tabel partisi profil di atas. Gunakan uploader yang membaca tabel partisi board jika pengaturan Anda berbeda. Image UI ini tidak berisi CSV SD dan tidak perlu memformat SD.

## Preview dan pemeriksaan

Jalankan `python app.py` dari folder ini, lalu buka `http://127.0.0.1:5000`. Flask diperlukan pada komputer; tidak digunakan ESP. Simulator mempercepat hold dan tidak mengemulasikan komunikasi RS-485, latch, atau fisika burner.

Tes UI memakai Playwright yang tersedia di lingkungan pengembangan: dengan server preview berjalan, jalankan `node tests/dashboard.cjs` pada lingkungan yang menyediakan modul `playwright` dan browser Edge. Tes memakai localhost, membuat CSV simulasi, dan menghasilkan screenshot desktop/ponsel. Tidak mengirim perintah ke ESP.

Decoder status mempunyai 11 `static_assert` yang diperiksa saat firmware dikompilasi: output pemanas/pendingin bukan alarm, LBA bit 12, Alarm 2 tidak dilabeli LBA, salah konfigurasi Alarm 1, akhir program lama/baru, sensor error, STOP controller, prioritas LBA, dan CT2 overcurrent.

Hasil pemeriksaan 11 November 2026: kompilasi profil di atas berhasil (program 1.141.371 byte/87%, global RAM 47.656 byte/14%), seluruh 11 assertion lulus. Tes browser lulus untuk desktop 1440 px dan ponsel 390 px, alur CSV/START/STOP, LBA vs Alarm 2 vs Program End, konfigurasi LBA, status kedaluwarsa/koneksi putus, serta dialog SD dan fokus keyboard. Sintaks JavaScript/Python, kesamaan `static/` dengan `data/`, dan ukuran image LittleFS juga diperiksa.

## Backup CSV dari USB serial

Tutup Arduino Serial Monitor, lalu jalankan dari folder ini:

```powershell
python -m pip install pyserial
python serial_logger.py --list
python serial_logger.py --port COM5
```

Ganti `COM5` sesuai daftar port. Tanpa `--port`, logger mencoba memilih ESP secara otomatis. Output default `serial_logs/` relatif terhadap direktori terminal; `--out "D:\backup_log"` memilih folder lain.

**Satu kali menjalankan program = satu file baru**, misalnya `2026-11-11_13-30-00_percobaan_001.csv`. Nomor naik dari nomor tertinggi yang masih ada di folder output, termasuk hari sebelumnya. File tidak ditimpa, tidak digabung ke CSV harian, dan tidak berganti ketika lewat tengah malam atau USB reconnect. Jalankan ulang program untuk percobaan berikutnya. Program langsung membuat file/header walaupun port belum tersedia. START/STOP pada dashboard tidak memecah file serial.

Pembaca USB terpisah dari disk dan terminal. Fragmen antar-read/timeout disambung sampai newline; antrean dibatasi 4096 baris di RAM **laptop**, tanpa perubahan firmware atau RAM ESP. Setiap baris di-flush, `fsync` dilakukan setiap 5 detik dan saat ditutup. Saat Ctrl+C, baris lengkap yang sudah diterima dikuras sebelum file ditutup. Disk error atau antrean penuh menghentikan logger dengan pesan kegagalan; tidak menganggap masalah disk sebagai putus USB. Antrean penuh berarti data sudah dapat hilang, sehingga pesannya harus ditindaklanjuti.

Jeda timestamp ESP dan tidak adanya `$LOG` valid selama 10 detik menghasilkan peringatan. Timestamp mundur dapat berasal dari perubahan jam/reboot; timestamp melompat tidak sendirinya membuktikan jumlah sampel hilang. Logger tidak mengisi data rekaan untuk menutup jeda. CSV mempertahankan kolom `datetime,temp_c,setpoint_c,burner_status,ts_source`. Saat `NOTIME`, jam laptop dicatat ketika pembaca menerima baris, bukan setelah menunggu antrean disk.

Tes: `python -m unittest discover -s tests -p test_serial_logger.py -v`. Delapan tes mencakup penamaan/nomor file, pencegahan overwrite, interval fsync, fragmen/timeout, disk lambat dan urutan data, reconnect, penghentian yang menguras antrean, parser, dan pelaporan overflow. Tes memakai serial simulasi. Data yang tidak dikirim firmware/terputus di USB tidak dapat dipulihkan; daya laptop mati mendadak dapat menghilangkan data yang belum disinkronkan ke disk. Logger ini merekam seluruh `$LOG` selama program berjalan, termasuk idle dan pendinginan, seperti versi sebelumnya.

## Verifikasi pada perangkat

Belum ada pengujian ESP/Omron atau burner fisik pada sesi ini. Lakukan pemeriksaan awal dengan suplai bahan bakar diisolasi: cocokkan PV/SP dan output dengan panel Omron, coba SP yang dahulu dapat menyalakan bit SP palsu (300/400/800 °C), uji STOP saat START sedang diproses, dan periksa penghentian ketika komunikasi/sensor terputus. Kemudian uji Program End dan LBA sesuai prosedur pengujian perangkat Anda, sebelum percobaan pembakaran terawasi.

Indikator **kondisi panas** dan kolom CSV `burner_status` mempertahankan estimasi lama berbasis suhu (>50 °C ON, ≤48 °C OFF); bukan sensor nyala api. Permintaan panas/valve dan waktu pematik juga estimasi. Bit output pemanas Omron ditampilkan terpisah dan bukan bukti nyala fisik. Gangguan suplai, relay, ignition, wiring, atau interlock di luar ESP tetap memerlukan pemeriksaan perangkat.
