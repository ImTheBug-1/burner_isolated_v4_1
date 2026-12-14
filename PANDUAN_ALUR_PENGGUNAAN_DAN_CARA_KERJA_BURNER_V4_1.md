# Panduan Alur Penggunaan dan Cara Kerja Burner Controller v4.1

Dokumen ini disusun dari isi proyek `burner_isolated_v4_1.zip`, terutama:

- `burner_isolated_v4_1/burner_isolated_v4_1.ino` — firmware ESP32-S3.
- `burner_isolated_v4_1/burner_isolated_v4_1/omron_status.h` — decoder status dan alasan penghentian dari Omron.
- `burner_isolated_v4_1/data/index.html`, `app.js`, `log.html`, dan `log.js` — dashboard dan halaman pencatatan.
- `app.py` — server simulasi untuk preview dashboard di komputer.
- `serial_logger.py` — pencatat cadangan USB serial ke CSV di laptop.
- `README.md` dan `PANDUAN_UPLOAD_DAN_SERIAL.md` — konfigurasi, batasan, dan prosedur instalasi dari proyek.

> **Batas dokumen:** penjelasan ini menggambarkan apa yang tertulis dan dilakukan oleh source code. File yang diunggah tidak membuktikan kondisi wiring, konfigurasi aktual Omron, rangkaian burner, valve, pemantik, atau interlock di mesin fisik. Semua hubungan fisik tersebut harus dicocokkan dengan panel, wiring diagram, dan pengujian teknisi yang berwenang.

---

## 1. Ringkasan sistem

`burner_isolated_v4_1` adalah sistem kontrol dan monitoring lokal dengan pembagian tugas utama sebagai berikut:

1. **ESP32-S3** menjadi pusat komunikasi, menjalankan web server, menyediakan Wi-Fi lokal, membaca data Omron, mengatur alur sesi, dan mengelola pencatatan.
2. **Omron E5CC** menjadi temperature controller. Program Omron menangani program temperatur dan waktu tahan (*soak time*). ESP32 mengirim set point, waktu tahan, perintah Program Start/Reset, lalu memantau statusnya melalui Modbus RTU.
3. **Dashboard web** menjadi antarmuka operator untuk melihat PV, SP, fase proses, status, alarm, log, dan grafik.
4. **Kartu SD** menyimpan CSV percobaan pada ESP32.
5. **USB serial + `serial_logger.py`** menyediakan salinan pencatatan tambahan pada laptop.
6. **RTC DS3231** menjadi sumber waktu utama; jam dari perangkat yang membuka dashboard menjadi cadangan.

### Diagram blok perangkat

```mermaid
flowchart LR
    OP[Operator: HP / Laptop] <-->|Wi-Fi lokal| ESP[ESP32-S3\nWeb server + pengelola sesi]
    ESP <-->|RS-485 / Modbus RTU| OMR[Omron E5CC\nTemperature controller]
    OMR --> PHY[Program dan wiring kontrol burner\naktuator fisik tidak dijabarkan lengkap di source]
    RTC[RTC DS3231] --> ESP
    SD[(Kartu SD\nCSV percobaan)] <--> ESP
    ESP -->|USB Serial $LOG| PC[serial_logger.py\nCSV cadangan di laptop]
```

**Penting:** firmware tidak memperlihatkan ESP32 mengendalikan valve atau pemantik fisik secara langsung melalui pin output digital. Firmware berkomunikasi dengan Omron melalui RS-485. Perilaku aktuator fisik bergantung pada program Omron dan wiring yang terpasang. Beberapa indikator dashboard bahkan secara eksplisit diberi label *estimasi*, bukan umpan balik sensor fisik.

---

## 2. Komponen dan fungsi software

| Komponen | Fungsi berdasarkan source |
|---|---|
| `burner_isolated_v4_1.ino` | Firmware utama ESP32-S3: Wi-Fi AP, web server, Modbus, status proses, SD, RTC, dan USB serial. |
| `omron_status.h` | Mengubah bit status Omron menjadi kondisi seperti sensor error, LBA, alarm, Program End, dan controller STOP. |
| `data/` | File HTML, JavaScript, CSS, dan Chart.js yang disimpan di LittleFS ESP32. |
| `static/` | Salinan aset dashboard yang digunakan oleh simulator Flask pada laptop. |
| `app.py` | Mock server Flask. Menyimulasikan respons API untuk melihat dan menguji UI tanpa ESP32/Omron. |
| `serial_logger.py` | Membaca baris `$LOG` dari USB serial dan membuat CSV baru pada laptop. |
| `littlefs.bin` | Image filesystem dashboard untuk partisi LittleFS sesuai profil partisi yang ditentukan dalam panduan upload. |
| `EXCCCommsH175.pdf` | Manual komunikasi Omron yang disertakan sebagai acuan alamat register dan status. |

Isi `static/` dan folder firmware `data/` di ZIP memiliki file UI yang identik menurut pemeriksaan hash untuk `app.js`, `index.html`, `log.html`, `log.js`, `style.css`, dan `chart.umd.js`.

---

## 3. Alur penggunaan oleh operator

Bagian ini menjelaskan alur yang tergambar pada dashboard dan firmware. Ini bukan pengganti SOP operasi burner, permit kerja, prosedur start-up pabrik, atau instruksi keselamatan dari pembuat mesin.

### 3.1 Sebelum membuka dashboard

Periksa bahwa perangkat dan sistem pendukung berada dalam kondisi yang telah dinyatakan aman oleh prosedur tempat kerja. Dari sisi software, sistem memerlukan:

- ESP32-S3 menyala dan firmware berjalan.
- Komunikasi ESP32–Omron tersedia.
- Omron berada pada mode RUN, bukan STOP.
- Status sensor dan status Omron valid.
- RTC memiliki waktu valid atau waktu telah disinkronkan dari perangkat operator.
- Kartu SD terbaca untuk pencatatan normal.
- Konfigurasi Omron sesuai dengan yang diwajibkan firmware (lihat Bagian 8).

### 3.2 Hubungkan HP atau laptop ke ESP32

Firmware membuat Wi-Fi Access Point lokal:

| Parameter | Nilai di source |
|---|---|
| SSID | `Burner-ESP` |
| Password | `burner1234` |
| Alamat dashboard default | `http://192.168.4.1/` |

Alamat IP aktual juga dicetak pada Serial Monitor sebagai `AP IP`. Sambungkan HP/laptop ke Wi-Fi tersebut, kemudian buka alamat IP yang ditampilkan. Jaringan ini bersifat lokal dan tidak membutuhkan internet.

> Password yang tertanam di source adalah nilai bawaan proyek. Untuk pemakaian di luar lingkungan uji yang terisolasi, pengelolaan akses Wi-Fi harus ditinjau dan kredensial bawaan tidak boleh dianggap sebagai pengamanan produksi.

### 3.3 Periksa dashboard utama

Dashboard utama terdiri dari enam bagian:

| Bagian dashboard | Informasi/fungsi |
|---|---|
| **01 — Proses pemanasan** | PV (suhu terukur), SP (target), fase proses, dan sisa waktu tahan. |
| **02 — Pengaturan percobaan** | Pemilihan target suhu, durasi tahan, tombol Nyalakan burner, dan Matikan manual. |
| **03 — Peralatan** | Output pemanas Omron, permintaan panas, estimasi pemantik, estimasi kondisi panas, durasi kondisi panas, dan tombol Pematik manual. |
| **04 — Proteksi & status** | Alarm/proteksi, komunikasi Omron, status program, event terakhir, dan detail status register. |
| **05 — Rekaman & waktu** | Status SD, nama sesi CSV aktif, sumber waktu, status RTC, dan tombol sinkronisasi jam. |
| **06 — Jejak suhu** | Grafik dari file CSV aktif atau file terakhir yang dipilih. |

Dashboard mengambil `/api/status` secara berkala (sekitar sekali per detik) dan memperbarui tampilan. Bila request status gagal, dashboard menampilkan peringatan koneksi terputus serta menonaktifkan tombol START dan pemantik manual.

### 3.4 Sinkronkan waktu jika diperlukan

RTC DS3231 merupakan sumber waktu utama. Jika RTC belum memiliki waktu yang valid, dashboard mengirim waktu perangkat operator ke ESP32 sebagai cadangan.

Tombol **Sinkronkan jam** mengirim waktu perangkat operator untuk memperbarui jam ESP32 dan, bila RTC terdeteksi, menuliskannya kembali ke RTC. Perintah sinkronisasi paksa ditolak saat sesi berjalan atau logging sedang aktif.

### 3.5 Buat file CSV sebelum percobaan

Pada dashboard, buka **Data percobaan**.

1. Masukkan nama file percobaan.
2. Nama hanya boleh berisi huruf, angka, dan underscore (`_`), panjang 1–32 karakter. Contoh: `uji_awal_01`.
3. Tekan **Buat CSV**.
4. Pastikan sesi tampil pada daftar file dan statusnya siap digunakan.

File disimpan pada kartu SD di direktori `/logs/` dengan ekstensi `.csv`. Firmware menolak pembuatan sesi baru jika nama file sudah dipakai. Ada pilihan **Lanjutkan file ini** untuk menambahkan catatan pada file lama; firmware menambahkan penanda `# RESUME` sebelum data baru.

Dalam operasi normal, firmware meminta file log aktif terlebih dahulu sebelum START. Jika SD tidak terbaca, dashboard dapat menawarkan opsi untuk lanjut tanpa logging setelah dialog konfirmasi hitung mundur 10 detik. Memilih opsi tersebut berarti percobaan tidak direkam ke CSV pada SD. Opsi ini bukan perbaikan atas SD yang bermasalah dan hanya boleh digunakan jika prosedur operasional memang mengizinkannya.

### 3.6 Masukkan parameter percobaan

Kembali ke **Dashboard** dan masukkan:

- **Target suhu / SP**.
- **Waktu tahan** dalam jam dan menit.

Rentang pemeriksaan firmware:

| Parameter | Batas firmware |
|---|---:|
| SP | 1–1200 |
| Waktu tahan | 1–5999 menit (maksimum 99 jam 59 menit) |

Pilihan SP pada dropdown dashboard disediakan per 50 °C dari 50 sampai 1200 °C. Firmware API sendiri memvalidasi rentang 1–1200, jadi batas pilihan yang ditampilkan UI dan validasi API tidak persis sama.

Nilai draft yang dimasukkan disimpan pada `localStorage` browser. Itu hanya menyimpan isian antarmuka, bukan mengirim perintah START dan bukan menyimpan status sesi di ESP32. Ketika sesi sedang berjalan, nilai dari ESP32 menjadi acuan tampilan.

### 3.7 START dan pemeriksaan awal

Tombol **Nyalakan burner** mengirim permintaan ke endpoint `/api/start` pada ESP32. Tombol hanya aktif jika kondisi dasar yang dipantau dashboard terpenuhi. Firmware melakukan pemeriksaan yang lebih lengkap sebelum menerima sesi, termasuk:

- Tidak ada sesi yang sedang berjalan.
- Tidak ada proses START/STOP sebelumnya yang masih sibuk.
- Pemantik manual tidak sedang aktif atau menunggu.
- Status Omron tersedia dan belum kedaluwarsa (maksimum 5 detik).
- `Alarm 1 Type` Omron bernilai 12 (LBA).
- Omron tidak sedang menunjukkan alarm, Program End lama yang belum di-reset, atau mode STOP.
- Waktu sudah tersedia.
- Komunikasi Modbus dan pembacaan sensor valid.
- SD terbaca dan file log telah disiapkan, kecuali operator secara eksplisit memilih mode tanpa logging ketika SD tidak tersedia.

Setelah diterima, dashboard menampilkan fase **Pemanasan**. Penerimaan request oleh API bukan bukti bahwa burner fisik sudah menyala; status fisik tetap harus dikonfirmasi lewat perangkat, controller, dan prosedur keselamatan yang berlaku.

### 3.8 Monitoring saat proses berjalan

Operator dapat memantau PV, SP, fase, sisa waktu tahan, status komunikasi, alarm, event terakhir, dan grafik. Input SP/durasi dikunci selama sesi berjalan. Tombol pemantik manual juga dikunci ketika sesi aktif.

Dashboard memiliki tombol **Matikan manual**. Perintah ini meminta firmware menjalankan STOP ke Omron. Setelah request diterima, operator tetap harus memastikan status aktual perangkat menunjukkan proses berhenti sesuai SOP; pesan “STOP diterima” hanya mengonfirmasi request diterima oleh software.

### 3.9 Selesai dan lihat hasil

Firmware menganggap sesi selesai secara normal berdasarkan status **Program End** dari Omron, bukan semata-mata karena timer lokal mencapai nol. Setelah sesi berhenti, pencatatan SD tetap berlangsung sampai indikator `burner` estimasi menjadi OFF; estimasi tersebut menggunakan ambang suhu yang dijelaskan pada Bagian 6.

Pada halaman **Data percobaan**, operator dapat memilih file, melihat grafik, dan mengunduh CSV. Grafik menampilkan suhu terhadap waktu. Di dashboard utama, grafik mengacu pada file sesi aktif atau file terakhir yang dipilih.

---

## 4. Cara kerja teknis: urutan proses

### 4.1 Saat ESP32 boot

Urutan utama pada `setup()`:

1. Serial USB dimulai pada 115200 baud.
2. Pin kontrol arah RS-485 disiapkan.
3. Zona waktu sistem diatur ke WIB.
4. Mutex dibuat untuk melindungi data bersama.
5. ESP32 mencoba membaca RTC DS3231 melalui I²C.
6. LittleFS di-mount untuk menyajikan file dashboard.
7. SD di-mount dan direktori `/logs` dibuat bila belum ada.
8. `Serial1` dimulai untuk Modbus RTU pada 9600 baud, format `8E1`, dengan Omron unit ID 1.
9. Task Modbus dibuat untuk komunikasi berkala dengan Omron.
10. Wi-Fi AP `Burner-ESP` diaktifkan.
11. Rute API didaftarkan dan web server dimulai.

Firmware memiliki `STOP_ON_BOOT = true`. Setelah pembacaan PV berhasil saat boot, firmware mengantrekan perintah Program Reset ke Omron. Ini merupakan tindakan reset/STOP program yang dilakukan firmware saat mulai, bukan bukti bahwa semua perangkat eksternal atau sumber energi telah terisolasi.

### 4.2 Pembacaan Omron melalui Modbus RTU

Komunikasi Omron menggunakan RS-485 dan library `ModbusMaster`. Parameter yang terlihat di source:

| Parameter | Nilai |
|---|---|
| Omron unit ID | `1` |
| Baud rate | `9600` |
| Format serial | `8E1` |
| RX ESP32 | GPIO 18 |
| TX ESP32 | GPIO 17 |
| RS-485 direction control | GPIO 4 |
| Periode polling nominal | 250 ms |

Register utama yang dibaca/ditulis firmware:

| Register | Nama di source | Tujuan |
|---|---|---|
| `0x2000` | `REG_PV` | Membaca Process Value (PV). |
| `0x2103` | `REG_SP` | Membaca/menulis Set Point. |
| `0x2004` | `REG_MV` | Membaca MV monitor pemanasan. |
| `0x2406` | `REG_STATUS_LOW` | Membaca Status LOW dan, pada pembacaan dua word, Status HIGH di `0x2407`. |
| `0x2F00` | `REG_ALARM1_TYPE` | Memastikan Alarm 1 Type = 12 (LBA). |
| `0x2728` | `REG_SOAK_REM` | Membaca Soak Time Remain dari Omron. |
| `0x2729` | `REG_SOAK_SET` | Menulis Soak Time. |
| `0x3327` | `REG_SOAK_UNIT` | Memastikan satuan Soak Time adalah menit (nilai 0). |
| `0x2D16` | `REG_PTRN` | Memastikan Program Pattern = STOP (nilai 1). |
| `0x0000` | `REG_CMD` | Register perintah program. |
| `0x1100` | `CMD_PR_RESET` | Program Reset. Dipakai firmware sebagai perintah reset/STOP program. |
| `0x1101` | `CMD_PRST` | Program Start. Dipakai untuk memulai program Omron. |

**Catatan versi 4.1:** firmware membaca Status LOW/HIGH dari `0x2406/0x2407`. Source secara eksplisit menyebut `0x2002` sebagai *Internal Set Point*, bukan register status. Koreksi ini penting karena pembacaan `0x2002` sebagai status pada versi sebelumnya dapat membuat bit pada nilai SP salah ditafsirkan sebagai status alarm.

### 4.3 Urutan START yang dilakukan firmware

Setelah pemeriksaan awal API lolos, task Modbus menjalankan urutan berikut:

```mermaid
flowchart TD
    A[Permintaan START dari dashboard] --> B{Sesi dan status siap?}
    B -- Tidak --> X[START ditolak + pesan alasan]
    B -- Ya --> C[Baca Soak Time Unit]
    C --> D{Satuan = menit?}
    D -- Tidak --> X
    D -- Ya --> E[Baca Program Pattern]
    E --> F{Pattern = STOP (1)?}
    F -- Tidak --> X
    F -- Ya --> G[Tulis SP ke Omron]
    G --> H[Tulis Soak Time ke Omron]
    H --> I{Alarm 1 Type = 12?}
    I -- Tidak --> X
    I -- Ya --> J[Program Reset]
    J --> K[Baca status awal]
    K --> L{Tidak ada alarm / STOP / Program End?}
    L -- Tidak --> X
    L -- Ya --> M[Periksa ulang apakah STOP membatalkan START]
    M --> N[Program Start]
    N --> O[Omron menjalankan program temperatur]
```

Dengan kata lain, ESP32 tidak menjalankan sendiri timer tahan sebagai pengendali utama. Firmware menulis SP dan durasi ke Omron, memastikan konfigurasi tertentu, melakukan reset program, lalu mengirim Program Start. Omron menjadi sumber kebenaran untuk berjalannya program dan status Program End.

### 4.4 Fase pemanasan

Firmware menyimpan fase lokal `IDLE`, `HEATING`, atau `HOLD`.

- Ketika sesi diterima, fase lokal diatur ke `HEATING`.
- Firmware membaca PV dan membandingkannya dengan SP.
- Indikator `valve` pada API/UI berubah menjadi ON ketika PV lebih rendah dari `SP - 2 °C`, dan OFF ketika PV mencapai atau melampaui SP.
- Saat PV pertama kali mencapai `SP - 2 °C` setelah program Omron berhasil dimulai, fase tampilan berpindah ke `HOLD`.

**Batas interpretasi:** `valve` diberi label “Permintaan panas · estimasi” di dashboard. Kode ini adalah logika indikator berbasis suhu. Jangan mengartikan nilai tersebut sebagai umpan balik posisi valve fisik.

### 4.5 Fase HOLD / soaking

Waktu tahan utama disimpan dan dijalankan oleh program Omron melalui Soak Time. Firmware membaca `Soak Time Remain` untuk menyelaraskan hitung mundur yang ditampilkan pada web.

- Fase tampilan baru berubah ke HOLD setelah PV mendekati SP (ambang `SP - 2 °C`) dan program sudah *armed*.
- Hitung mundur lokal diperbarui per detik agar tampilan halus.
- Nilai lokal diselaraskan dengan Soak Time Remain Omron yang memiliki resolusi menit.
- Program selesai secara normal ketika bit Program End Omron terdeteksi pada sesi yang sudah dimulai.

Firmware juga memiliki proteksi deviasi lokal saat HOLD:

| Parameter | Nilai awal di source |
|---|---:|
| `holdBand` | 5 °C |
| `holdOutS` | 60 detik |

Jika PV berada di luar rentang SP ± `holdBand`, penghitung deviasi bertambah. Jika kondisi di luar band berlangsung hingga batas `holdOutS`, firmware meminta STOP dengan event `Suhu keluar band hold`. Jika PV kembali ke dalam band, penghitung deviasi di-reset.

Parameter ini bukan pengganti konfigurasi alarm Omron atau proteksi keselamatan perangkat. Endpoint `/api/cfg` hanya mengizinkan perubahan `hold_band` (1–50) dan `hold_out_s` (10–3600 detik) ketika sistem idle. Parameter LBA tidak diubah dari ESP32.

### 4.6 STOP dan penghentian otomatis

STOP manual dari dashboard mengubah status sesi lokal ke berhenti dan memasang `stopPending`. Task Modbus kemudian mengirim Program Reset (`0x1100`) ke Omron. Jika belum berhasil, permintaan STOP tetap tertunda dan dicoba lagi oleh task.

STOP otomatis diminta bila firmware mendeteksi kondisi berikut saat sesi berjalan:

- Kesalahan sensor/input yang dikenali dari status Omron.
- LBA aktif pada Alarm 1 dengan konfigurasi Type 12.
- Alarm Omron lain yang diklasifikasikan sebagai kondisi penghentian.
- Bit Program End menandakan program selesai.
- Omron berada dalam mode STOP.
- Komunikasi PV gagal atau status kritis tidak valid/kedaluwarsa.
- Konfigurasi Alarm 1 berubah dari Type 12 saat sesi berjalan.
- PV keluar dari band HOLD selama waktu yang ditentukan.

Firmware juga mengatur urutan START/STOP agar START baru menunggu STOP sebelumnya selesai. STOP membatalkan START atau pemantik yang masih antre, dan firmware memeriksa pembatalan lagi sebelum mengirim Program Start.

---

## 5. Pemantik manual dan indikator peralatan

Tombol **Pematik manual** hanya dapat digunakan ketika tidak ada sesi aktif dan kondisi komunikasi/status Omron dinyatakan siap. Firmware meminta task Modbus melakukan urutan:

1. Mengirim Program Start (`0x1101`) sebagai pulsa perintah Burner ON.
2. Menunggu sekitar 0,3 detik.
3. Mengirim Program Reset (`0x1100`) untuk perintah OFF; firmware mencoba sampai tiga kali bila perlu.
4. UI mengunci tombol pemantik selama sekitar 20 detik sesuai konstanta tampilan `IGN_OMRON_S`.

Komentar firmware menyatakan bahwa sisa urutan pemantik dan valve dikerjakan oleh program Omron. Durasi 0,3 detik adalah lamanya pulsa register perintah dari ESP32, bukan durasi nyala api yang diverifikasi.

Jika perintah OFF gagal, firmware memasang `stopPending` agar Program Reset terus diulang. Namun source tidak menyediakan bukti sensor api (*flame detector*) atau umpan balik fisik valve. Karena itu:

- `igniter` di dashboard adalah estimasi/indikator waktu, bukan pembacaan arus atau status fisik pemantik.
- `valve` adalah permintaan panas berbasis suhu, bukan feedback posisi valve.
- `burner` adalah estimasi berbasis ambang suhu, bukan deteksi nyala api.
- `control_output` adalah bit output pemanas yang dibaca dari status Omron; ini tidak dengan sendirinya membuktikan api menyala.

---

## 6. Arti indikator dan data yang ditampilkan

| Indikator | Sumber data / arti |
|---|---|
| **PV** | Nilai suhu proses yang dibaca dari register Omron `0x2000`. |
| **SP** | Set point yang diminta; `sp_omron` menunjukkan nilai yang terbaca kembali dari Omron. |
| **Output pemanas Omron** | Status output pemanas dari bit status Omron yang dibaca firmware. Bukan deteksi api. |
| **Permintaan panas / valve** | Estimasi logika berbasis perbandingan PV terhadap SP. Bukan sensor posisi valve. |
| **Pematik** | Timer/indikator software setelah pemicu, bukan feedback hardware. |
| **Kondisi panas / burner** | Estimasi suhu: ON ketika PV > 50 °C dan OFF ketika PV ≤ 48 °C. Bukan flame detection. |
| **Durasi kondisi panas** | Akumulasi detik selama estimasi `burner` berstatus ON. Bukan bukti durasi nyala api. |
| **LBA** | Alarm 1 Omron, hanya dilabeli LBA ketika `Alarm 1 Type = 12` dan bit LBA terkait aktif. |
| **Program** | Status dari bit Omron: program berjalan, controller STOP, Program End, atau menunggu STOP. |
| **SD card** | Kondisi mount kartu SD yang digunakan untuk CSV di ESP32. |
| **Sumber jam** | RTC atau HP/perangkat yang mengakses dashboard. |
| **Soak Remain** | Sisa waktu tahan dari Omron, digunakan untuk menyelaraskan tampilan timer web. |
| **MV** | Monitor manipulated value dari Omron, ditampilkan sebagai informasi. |

Dashboard menampilkan detail komunikasi yang mencakup Status LOW (`0x2406`), Status HIGH (`0x2407`), mode RUN/STOP, Alarm 1 Type, error Modbus, dan error penulisan.

---

## 7. Pencatatan dan file CSV

Proyek memiliki dua jalur pencatatan yang terpisah.

### 7.1 Logging utama pada kartu SD ESP32

- Lokasi direktori: `/logs/`.
- Satu percobaan menggunakan satu file CSV dengan nama yang dibuat operator.
- Header CSV:

```csv
datetime,temp_c,burner_on_s,burner_status
```

- Data ditulis sekitar sekali per detik selama logging aktif.
- File dibuat sebelum START melalui halaman Data percobaan.
- Setelah logging selesai, sesi log aktif dibersihkan sehingga percobaan berikutnya perlu membuat atau memilih sesi lagi.
- File dapat dibaca melalui halaman Data percobaan dan diunduh lewat endpoint `/api/log?dl=1&file=nama`.
- Jika SD tidak terbaca, firmware mencoba mount ulang secara berkala (sekitar setiap 5 detik).

Waktu pada CSV berasal dari jam sistem ESP32. `NOTIME` berarti jam belum tersedia; firmware tidak menyatakan waktu tersebut valid.

### 7.2 Backup USB serial ke laptop

Firmware mengirim baris log USB setiap detik dengan format:

```text
$LOG,<datetime>,<temp_c>,<setpoint_c>,<ON|OFF>
```

Contoh:

```text
$LOG,2026-11-11 13:30:00,30.0,300.0,OFF
```

Program `serial_logger.py` membaca hanya baris `$LOG` yang valid dan mengabaikan pesan debug/heartbeat lainnya. CSV laptop memiliki kolom:

```csv
datetime,temp_c,setpoint_c,burner_status,ts_source
```

Catatan penting tentang logger laptop:

- Pasang dependensi dengan `python -m pip install pyserial`.
- Lihat COM dengan `python serial_logger.py --list`.
- Jalankan, misalnya, `python serial_logger.py --port COM5`.
- Satu kali menjalankan program membuat satu file CSV baru di folder `serial_logs` (atau folder dari `--out`).
- USB reconnect tetap menggunakan file yang sama.
- Logger USB tidak membuat file baru ketika operator menekan START/STOP pada dashboard; ia merekam semua baris `$LOG` selama proses logger berjalan, termasuk idle dan pendinginan.
- Jika ESP mengirim `NOTIME`, timestamp laptop dipakai dan kolom `ts_source` menjadi `pc`; timestamp dari ESP diberi sumber `esp`.
- Tutup Arduino Serial Monitor sebelum menjalankan logger karena satu COM tidak dapat dibuka oleh dua aplikasi secara bersamaan.
- Gunakan `Ctrl+C` untuk berhenti dengan benar dan biarkan logger menyelesaikan penulisan file.

CSV SD dan CSV USB adalah dua arsip berbeda. Nama dan nomor percobaannya tidak disinkronkan otomatis.

---

## 8. Konfigurasi Omron yang diwajibkan firmware

Berdasarkan `README.md` dan `PANDUAN_UPLOAD_DAN_SERIAL.md`, kondisi berikut perlu dipenuhi agar firmware menerima START:

| Parameter | Kondisi yang diharapkan | Mengapa |
|---|---|---|
| Unit ID Omron | `1` | Sesuai `OMRON_ID` di firmware. |
| Komunikasi | 9600 baud, 8E1 | Sesuai konfigurasi `Serial1`. |
| Communications Writing | Aktif | Diperlukan agar ESP32 dapat menulis SP, Soak Time, dan perintah program. |
| Alarm 1 Type | `12` (LBA) | Firmware mensyaratkan LBA sebagai Alarm 1. |
| Program Pattern (`0x2D16`) | `1` (STOP) | Firmware menolak nilai selain STOP. |
| Soak Time Unit (`0x3327`) | `0` (Minutes) | Firmware memeriksa satuan menit. |
| Mode controller | RUN | Firmware menolak Omron yang sedang STOP. |
| Wiring | Sesuai wiring sistem yang telah diverifikasi | Hubungan Program Start/Reset ke rangkaian burner tergantung desain fisik. |

Parameter LBA Detection Time, LBA Level, dan LBA Band disetel langsung pada Omron sesuai kebutuhan proses oleh personel kompeten. Firmware tidak mengatur ulang parameter keselamatan tersebut dan tidak menghapus latch alarm.

Konstanta `SCALE = 1.0f` berarti PV/SP diperlakukan tanpa satu angka desimal. Dokumentasi proyek menyebut penyesuaian diperlukan bila konfigurasi Omron memakai satu desimal. Jangan mengubah skala berdasarkan perkiraan; cocokkan dengan konfigurasi input/controller dan pembacaan aktual.

---

## 9. Preview dashboard di laptop: Flask vs dashboard asli

Ada dua cara mengakses UI, tetapi keduanya bukan hal yang sama.

### 9.1 Dashboard asli ESP32

```text
HP/Laptop --Wi-Fi--> ESP32 web server --> Omron / SD / RTC
```

- Tidak memerlukan Flask di laptop.
- Aset UI diambil dari LittleFS ESP32.
- Akses melalui `http://192.168.4.1/` atau IP AP yang dicetak pada Serial Monitor.
- Endpoint `/api/status`, `/api/start`, `/api/stop`, dan endpoint lain dilayani firmware ESP32.

### 9.2 Preview simulasi Flask di komputer

```text
Browser laptop --> app.py (Flask) --> state simulasi Python
```

Dari folder proyek, jalankan:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install flask
python app.py
```

Kemudian buka:

```text
http://127.0.0.1:5000
```

Jika Flask sudah terpasang pada environment yang digunakan, langkah install dapat dilewati. `app.py` tidak mengakses ESP32, Omron, SD fisik, valve, atau burner. Ia hanya meniru API agar tampilan web dapat diperiksa.

Perbedaan penting pada simulator:

- Suhu simulasi naik 6 °C per detik ketika fase HEATING.
- Suhu simulasi turun 2 °C per detik ketika tidak berjalan, sampai suhu ambient 30 °C.
- Waktu HOLD dipercepat 10 kali (1 detik nyata mengurangi 10 detik timer simulasi).
- Status burner simulasi menggunakan ambang suhu >50 °C untuk ON dan ≤48 °C untuk OFF.
- Status komunikasi Omron dan LBA dikembalikan sebagai nilai simulasi.
- Simulator tidak mengemulasikan komunikasi RS-485/Modbus sesungguhnya, perilaku latch alarm Omron, atau fisika burner.
- Endpoint `/mock/sd/missing`, `/mock/sd/ok`, dan `/mock/reset` hanya tersedia pada `app.py`, bukan endpoint operasi firmware ESP32.

Karena itu, keberhasilan menjalankan Flask hanya membuktikan UI dan mock API berjalan. Itu tidak membuktikan ESP32, Omron, aktuator, maupun burner fisik siap digunakan.

---

## 10. Upload firmware dan dashboard (ringkasan dari panduan proyek)

Panduan instalasi terperinci sudah tersedia di `PANDUAN_UPLOAD_DAN_SERIAL.md`. Ringkasan konfigurasi yang dicatat di sana:

- Board: **ESP32S3 Dev Module**.
- ESP32 Arduino core: **3.3.7**.
- Flash Size: **16 MB**.
- PSRAM: **OPI PSRAM**.
- USB CDC On Boot: **Enabled**.
- Partition Scheme: **Default 4MB with spiffs (1.2MB APP/1.5MB SPIFFS)**.
- Upload sketch `.ino` bersama `omron_status.h`.
- Setelah itu upload isi dashboard dari folder `data/` ke LittleFS. Upload sketch saja tidak memperbarui UI.
- `littlefs.bin` yang disertakan ditujukan pada partisi `spiffs` berukuran `0x160000` byte dengan offset `0x290000`; alamat tersebut hanya cocok untuk profil partisi yang dinyatakan pada panduan proyek.

Jangan menyalin alamat partisi tersebut ke konfigurasi board lain atau menghapus seluruh flash tanpa memeriksa tabel partisi yang benar. Reset/upload firmware menghentikan program ESP dan, sesuai firmware, program Omron akan menerima Program Reset saat komunikasi siap pada boot. Lakukan proses upload ketika sistem tidak sedang menjalankan percobaan.

---

## 11. Kondisi proteksi dan batas keselamatan yang perlu dipahami

Bagian ini penting karena nama indikator pada dashboard dapat disalahartikan sebagai feedback fisik.

### Proteksi yang memang terlihat di source

1. Pemeriksaan status Omron dilakukan berkala.
2. Data status dianggap tidak valid bila tidak diperbarui lebih dari 5 detik.
3. Kegagalan komunikasi PV dihitung; setelah 5 kegagalan beruntun, komunikasi ditandai gagal.
4. Sensor/input error memicu STOP saat sesi berjalan.
5. LBA pada Alarm 1 Type 12 memicu STOP.
6. Alarm Omron lain yang dikenali decoder memicu STOP.
7. Program End mengakhiri sesi secara normal.
8. Controller STOP saat program aktif memicu STOP lokal.
9. Penyimpangan PV dari SP ± hold band selama batas waktu memicu STOP.
10. Kegagalan perintah pemantik OFF menyebabkan STOP diulang.
11. START diblokir bila syarat komunikasi, waktu, status, konfigurasi LBA, atau logging yang diwajibkan belum terpenuhi.

### Yang tidak dapat dipastikan hanya dari source

- Apakah flame detector benar-benar terpasang dan dipakai pada rangkaian.
- Apakah valve benar-benar menutup saat STOP atau kehilangan daya.
- Apakah output fisik relay/SSR/contactor sesuai asumsi program.
- Apakah emergency stop hardwired memutus energi/bahan bakar secara independen.
- Apakah interlock tekanan, aliran, ventilasi, purge, dan keselamatan pembakaran lain tersedia.
- Apakah wiring dan program Omron aktual identik dengan asumsi firmware.
- Apakah kondisi sensor, aktuator, burner, atau suplai bahan bakar di mesin nyata sehat.

**Jangan menganggap ESP32, dashboard, Modbus, atau status `OFF` sebagai satu-satunya lapisan keselamatan.** Sistem pembakaran harus memiliki interlock dan pemutusan aman yang dirancang, diuji, dan diverifikasi secara independen oleh personel yang kompeten. Jangan mengubah atau menonaktifkan LBA/alarm untuk melewati penolakan START. Pengujian awal yang disebut dalam panduan proyek dilakukan dengan suplai bahan bakar diisolasi; pengujian pembakaran hanya setelah validasi perangkat dan prosedur kerja yang berwenang.

---

## 12. Troubleshooting berdasarkan source dan panduan proyek

| Gejala | Pemeriksaan awal |
|---|---|
| Wi-Fi `Burner-ESP` tidak terlihat | Periksa daya dan boot ESP32; lihat Serial Monitor untuk pesan `AP IP`. |
| Dashboard tidak terbuka | Pastikan perangkat tersambung ke AP ESP32 dan gunakan IP yang tercetak pada serial. |
| Tampilan kosong/versi UI lama | Periksa LittleFS mount dan pastikan aset `data/`/`littlefs.bin` versi yang sesuai sudah di-upload. |
| Status Omron tidak terverifikasi | Periksa catu daya/controller, kabel RS-485, unit ID, baud, parity, dan status polling. |
| START ditolak karena LBA | Periksa Alarm 1 Type = 12 di Omron; jangan melewati proteksi. |
| START ditolak karena Pattern/Soak Unit | Pastikan Program Pattern = STOP (1), Soak Time Unit = Minutes (0), serta komunikasi penulisan aktif. |
| START ditolak karena waktu | Periksa RTC DS3231 atau sinkronkan jam dari perangkat melalui dashboard. |
| START ditolak karena file log | Periksa kartu SD; buat sesi CSV dari halaman Data percobaan. |
| Dashboard memberi peringatan koneksi | Status API tidak berhasil diperbarui; periksa koneksi Wi-Fi dan apakah ESP32 masih hidup. |
| Serial Logger tidak menemukan COM | Periksa kabel USB data, Device Manager, dan jalankan `python serial_logger.py --list`. |
| COM sedang dipakai | Tutup Serial Monitor/Plotter atau aplikasi lain sebelum menjalankan serial logger. |
| Tidak ada `$LOG` selama 10 detik | Periksa USB, port, reboot ESP, dan apakah firmware masih mengirim data. |
| Antrean logger penuh / disk error | Hentikan logger dengan benar dan periksa penyimpanan laptop; data yang tidak tersimpan tidak dapat direka ulang. |

---

## 13. Ringkasan alur dalam satu diagram

```mermaid
flowchart TD
    A[ESP32 menyala] --> B[Inisialisasi RTC, LittleFS, SD, Modbus, Wi-Fi]
    B --> C[Dashboard lokal tersedia]
    C --> D[Operator periksa status dan waktu]
    D --> E[Siapkan file CSV pada SD]
    E --> F[Atur SP dan durasi tahan]
    F --> G{Syarat START lengkap?}
    G -- Tidak --> H[START ditolak; periksa pesan/status]
    H --> D
    G -- Ya --> I[ESP tulis SP dan Soak Time ke Omron]
    I --> J[ESP validasi Pattern, LBA, status awal]
    J --> K[Program Start ke Omron]
    K --> L[Pemanasan: pantau PV dan status]
    L --> M[PV mendekati SP; fase UI menjadi HOLD]
    M --> N[Omron menjalankan Soak Time]
    N --> O{Program End atau kondisi STOP?}
    O -- Belum --> N
    O -- Alarm / fault / STOP manual --> P[ESP meminta Program Reset]
    O -- Program End --> Q[Sesi selesai normal]
    P --> R[Pastikan keadaan fisik aman sesuai SOP]
    Q --> R
    R --> S[Logging berakhir setelah kondisi panas estimasi OFF]
    S --> T[Lihat grafik / unduh CSV]
```

## 14. Kesimpulan teknis

Burner Controller v4.1 adalah sistem lokal dengan ESP32-S3 sebagai penghubung antara dashboard dan Omron E5CC. ESP32 mengelola antarmuka, validasi awal, komunikasi Modbus, status sesi, RTC, SD, dan backup serial. Omron menjalankan program temperatur serta waktu tahan (*soak*) dan menjadi sumber status akhir program. Dashboard menampilkan status tersebut dan menyediakan perintah operator, tetapi beberapa indikator peralatan merupakan estimasi software, bukan sensor feedback fisik.

Pemisahan ini adalah kunci untuk memahami sistem: **Flask hanya untuk preview di laptop; dashboard operasional sesungguhnya dilayani ESP32; Omron menjalankan program kontrol temperatur; dan kondisi aktuator serta keselamatan fisik tetap harus diverifikasi pada mesin.**
