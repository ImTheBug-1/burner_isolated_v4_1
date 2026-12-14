# Panduan ESP32-S3 N16R8: upload program, LittleFS, dan serial

Panduan untuk proyek **burner_isolated_v4_1** di Windows, Arduino IDE 2.x, dengan ESP32 core **3.3.7** yang terpasang di komputer ini.

Urutan pertama kali: **upload sketch → upload LittleFS → cek Serial Monitor → buka dashboard → jalankan serial logger bila ingin menyimpan CSV di laptop**.

Lakukan upload ketika burner tidak sedang menjalankan percobaan. Upload/reset menghentikan program ESP; firmware ini mengirim Program Reset ke Omron setelah komunikasi tersedia saat boot.

## 1. Kenali file yang dipakai

Folder utama:

```text
C:\Users\LENOVO\Documents\File kuliah\Semester 5\Personal Project\Burner\burner_isolated_v4_1
```

Di dalamnya:

| File/folder | Fungsi |
| --- | --- |
| `burner_isolated_v4_1\burner_isolated_v4_1.ino` | Program ESP; buka file ini di Arduino IDE |
| `burner_isolated_v4_1\omron_status.h` | Pendamping sketch; biarkan dalam folder yang sama |
| `burner_isolated_v4_1\data\` | Aset dashboard untuk LittleFS ESP |
| `littlefs.bin` | Image LittleFS siap upload, sesuai profil partisi di panduan ini |
| `serial_logger.py` | Program laptop untuk merekam USB serial ke CSV |
| `app.py` dan `static\` | Preview simulasi laptop, tidak di-upload ke ESP |

Jangan hanya memindahkan `.ino` tanpa `omron_status.h`. File `data/` tidak ikut ter-upload hanya dengan menekan Upload sketch.

## 2. Atur Arduino IDE

1. Hubungkan ESP menggunakan kabel USB **data**. Untuk profil native USB di panduan ini, gunakan konektor USB bawaan ESP32-S3, biasanya bertuliskan USB/OTG. Jika board memiliki konektor UART terpisah, keduanya dapat muncul sebagai COM berbeda; label bergantung pada board.
2. Di Boards Manager, gunakan paket **esp32 by Espressif Systems**, versi **3.3.7** untuk mencocokkan build yang sudah diuji.
3. Buka `burner_isolated_v4_1\burner_isolated_v4_1.ino`.
4. Atur menu **Tools** seperti berikut:

| Menu | Pilihan |
| --- | --- |
| Board | ESP32S3 Dev Module |
| Flash Size | 16MB (128Mb) |
| Flash Mode | QIO 80MHz |
| PSRAM | OPI PSRAM |
| USB Mode | Hardware CDC and JTAG |
| USB CDC On Boot | Enabled |
| Upload Mode | UART0 / Hardware CDC |
| USB DFU On Boot / USB Firmware MSC On Boot | Disabled |
| Partition Scheme | **Default 4MB with spiffs (1.2MB APP/1.5MB SPIFFS)** |
| Erase All Flash Before Sketch Upload | Disabled |
| Port | COM milik ESP yang sedang terhubung |

Flash Size tetap **16 MB**. Pilihan partisi 4 MB di atas sengaja dipertahankan untuk mencocokkan image yang sudah dibuat; tidak berarti flash fisik board hanya 4 MB. Flash dan PSRAM bukan hal yang sama. Memilih partisi lain akan memerlukan pembuatan image LittleFS dengan ukuran/offset yang sesuai.

Library eksternal yang digunakan: **ModbusMaster**, **ESP Async WebServer**, **Async TCP**, **RTClib**, dan **Adafruit BusIO**. Library WiFi, LittleFS, SD, SPI, dan Wire berasal dari ESP32 core. Di komputer ini proyek sudah berhasil dikompilasi dengan library terpasang; tidak perlu mengganti versinya hanya untuk mengikuti panduan.

## 3. Upload program `.ino`

1. Tutup Serial Monitor, Serial Plotter, dan `serial_logger.py` jika sedang memakai COM yang sama. Hentikan logger dengan **Ctrl+C** dan tunggu selesai menyimpan.
2. Pastikan board, port, dan pengaturan bagian 2 sudah sesuai.
3. Klik **Verify** untuk kompilasi, kemudian **Upload**.
4. Tunggu upload selesai. Port native USB dapat berubah setelah board berpindah dari bootloader ke program; pilih lagi COM yang benar jika perlu.

Jika berhenti pada `Connecting...`, masuk bootloader secara manual: tahan **BOOT**, tekan-lepas **RESET/EN**, lalu lepaskan BOOT. Pilih port yang muncul dan ulangi upload. Setelah selesai, tekan RESET/EN bila program belum berjalan. Prosedur USB/bootloader mengikuti [panduan USB CDC Espressif](https://docs.espressif.com/projects/arduino-esp32/en/latest/tutorials/cdc_dfu_flash.html).

## 4. Upload LittleFS lewat PowerShell

Cara ini menggunakan `esptool.exe` yang **sudah terpasang**, sehingga tidak membutuhkan plugin uploader LittleFS di Arduino IDE.

**Syarat:** sketch sudah di-upload dengan Partition Scheme persis seperti bagian 2. Untuk profil ini, partisi bernama `spiffs` dipakai oleh LittleFS, dengan offset **`0x290000`** dan ukuran **`0x160000` = 1.441.792 byte**. Jangan memakai alamat ini pada tabel partisi berbeda.

Tutup Serial Monitor dan serial logger. Buka PowerShell, lalu jalankan:

```powershell
cd "C:\Users\LENOVO\Documents\File kuliah\Semester 5\Personal Project\Burner\burner_isolated_v4_1"

$taskEsptool = "$env:LOCALAPPDATA\Arduino15\packages\esp32\tools\esptool_py\5.1.0\esptool.exe"
$taskPort = "COM5"

Test-Path -LiteralPath $taskEsptool
Get-Item -LiteralPath ".\littlefs.bin" | Select-Object Name, Length
```

**Ganti `COM5` dengan port ESP Anda.** `Test-Path` harus menghasilkan `True`, dan panjang image harus `1441792`. Jika path tool tidak ditemukan, cari versi `esptool.exe` dalam folder `Arduino15\packages\esp32\tools\esptool_py`; perintah di bawah khusus sintaks esptool **5.x** (`write-flash`).

Kemudian upload:

```powershell
& $taskEsptool --chip esp32s3 --port $taskPort --baud 460800 write-flash 0x290000 ".\littlefs.bin"
```

Tunggu verifikasi penulisan dan proses selesai tanpa error. Jika koneksi gagal, gunakan langkah BOOT/RESET dari bagian 3. Bila transfer tidak stabil, ubah `460800` menjadi `115200`. Tekan RESET/EN setelah selesai bila board tidak kembali menjalankan sketch.

Perintah ini menulis image UI pada partisi yang dituju. **Jangan menambahkan `--erase-all` atau menjalankan erase seluruh flash** untuk update UI biasa. Upload LittleFS mengganti isi filesystem dashboard, tidak menghapus CSV pada kartu SD. Sintaks penulisan mengikuti [dokumentasi esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/basic-commands.html).

### Jika file UI di folder `data/` diubah

`littlefs.bin` yang disertakan sudah berisi UI terbaru pada saat panduan ini dibuat. Jika Anda mengedit `data/` sendiri, bangun ulang image **sebelum** menjalankan perintah upload:

```powershell
$taskMkLittlefs = "$env:LOCALAPPDATA\Arduino15\packages\esp32\tools\mklittlefs\3.0.0-gnu12-dc7f933\mklittlefs.exe"

& $taskMkLittlefs -c ".\burner_isolated_v4_1\data" -b 4096 -p 256 -s 1441792 ".\littlefs.bin"
```

Tunggu pembuat image selesai tanpa error. Gunakan **`data/`**, bukan `static/`, sebagai sumber aset ESP. Untuk preview lokal yang sama, salin perubahan UI juga ke `static/`.

## 5. Jalankan Serial Monitor Arduino IDE

Serial Monitor untuk **melihat** output; serial logger Python untuk **menyimpan** output ke CSV. Gunakan bergantian pada satu COM.

1. Hentikan `serial_logger.py` jika sedang berjalan.
2. Pilih port ESP melalui **Tools → Port**.
3. Buka **Tools → Serial Monitor**.
4. Atur baud rate ke **115200**. Tidak perlu mengetik perintah; firmware mengirim data otomatis.
5. Untuk melihat pesan boot, tekan RESET/EN saat burner idle. Reset dapat mengubah port USB; pilih ulang jika monitor terputus.

Contoh output:

```text
RTC: OK | sumber waktu: RTC
LittleFS OK: total=... used=...
SD OK: ... MB
AP IP: 192.168.4.1
$LOG,2026-11-11 13:30:00,30.0,300.0,OFF
heap=... klien=... pv=... fase=... | ...
```

`$LOG` dikirim nominal sekali per detik; heartbeat `heap=...` sekitar setiap 5 detik. Nilai sebenarnya bergantung pada perangkat. `NOTIME` berarti jam RTC/browser belum tersedia; logger Python memakai jam laptop untuk baris tersebut. `OFF` pada `$LOG` memakai estimasi suhu, bukan sensor api.

## 6. Buka dashboard ESP

1. Sambungkan HP/laptop ke Wi-Fi **Burner-ESP**, password **burner1234**.
2. Pertahankan koneksi meskipun perangkat menyebut jaringan tidak memiliki internet.
3. Buka **http://192.168.4.1/**, atau alamat AP IP yang tercetak di Serial Monitor.
4. Pastikan card dashboard tampil. Jika tampil versi lama, refresh/hard refresh browser.
5. Untuk memeriksa LittleFS, buka `http://192.168.4.1/api/fs`. Pada profil panduan ini, `part_addr` harus `0x290000`, `part_size` harus `1441792`, dan daftar file harus mencakup `index.html`, `app.js`, `style.css`, `log.html`, `log.js`, serta `chart.umd.js`.

Jika muncul `LittleFS GAGAL mount` atau halaman 404, periksa kecocokan tabel partisi, image, dan offset upload. Jangan mengubah kode agar memformat otomatis sebagai pengganti pemeriksaan tersebut.

`python app.py` dan `http://127.0.0.1:5000` adalah **simulasi laptop**; tidak diperlukan untuk membuka dashboard asli ESP.

## 7. Jalankan serial logger untuk CSV laptop

Tutup Serial Monitor/Serial Plotter dahulu. Pada PowerShell:

```powershell
cd "C:\Users\LENOVO\Documents\File kuliah\Semester 5\Personal Project\Burner\burner_isolated_v4_1"

python -m pip install pyserial
python serial_logger.py --list
python serial_logger.py --port COM5
```

Pemasangan `pyserial` cukup sekali jika belum ada. Ganti COM sesuai hasil daftar; jangan memilih COM Bluetooth. Tanpa `--port`, program mencoba memilih ESP otomatis.

Contoh file yang dibuat:

```text
serial_logs\2026-11-11_13-30-00_percobaan_001.csv
```

- Satu kali menjalankan logger membuat satu file baru. Nomor berikutnya mengikuti file yang sudah ada dalam folder output.
- Untuk folder output lain: `python serial_logger.py --port COM5 --out "D:\backup_log"`.
- Logger tetap merekam ketika Anda berpindah halaman dashboard.
- Jika USB reconnect, logger memakai file yang sama.
- Setelah percobaan dan pendinginan yang ingin direkam selesai, tekan **Ctrl+C**, lalu tunggu ringkasan total baris. Jalankan program lagi untuk file percobaan berikutnya.
- Jangan mematikan terminal secara paksa sebagai pengganti Ctrl+C. Sinkronisasi disk berkala berarti mati daya mendadak masih dapat menghilangkan baris terakhir.

Logger USB merekam seluruh `$LOG` selama program berjalan, termasuk idle. File CSV ini terpisah dari CSV pada SD; nomor percobaannya juga tidak otomatis sama dengan nama sesi SD.

## 8. Masalah yang sering muncul

| Gejala | Langkah pemeriksaan |
| --- | --- |
| `Access is denied` / port sibuk | Tutup aplikasi lain yang membuka COM tersebut, termasuk Serial Monitor dan logger lain |
| COM tidak muncul | Periksa kabel data, konektor USB yang dipakai, lalu BOOT/RESET; cek kembali Device Manager |
| Tidak ada output serial setelah upload | Pastikan USB CDC On Boot Enabled, USB Mode sesuai, native USB dipakai, dan COM setelah boot sudah dipilih |
| UI kosong/versi lama | Pastikan upload LittleFS dilakukan setelah sketch, image berasal dari versi ini, lalu refresh browser |
| `No module named serial` | Jalankan `python -m pip install pyserial` memakai Python yang sama |
| Peringatan tidak ada `$LOG` valid | Periksa kabel, output Serial Monitor secara bergantian, pesan reboot, dan apakah firmware masih berjalan |
| Logger melaporkan antrean penuh/disk error | Hentikan percobaan pencatatan, periksa ruang/kecepatan disk dan terminal; pesan ini berarti data tidak boleh dianggap lengkap |
| START ditolak karena LBA/PtRn | Sesuaikan Omron: Alarm 1 Type=12, Program Pattern=STOP (1), Soak Unit=Minutes (0), mode RUN; jangan menonaktifkan proteksi untuk melewati penolakan |

Detail pengaturan board mengacu pada [menu Tools Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/guides/tools_menu.html). Alamat partisi, path tool, dan nama library di panduan ini diperiksa terhadap instalasi lokal; nama versi/path dapat berbeda pada komputer lain.

Panduan dan sintaks tool diperiksa tanpa melakukan upload ke board. Perangkat fisik, wiring, serta penghentian burner tetap perlu diverifikasi pada perangkat sebelum percobaan pembakaran.
