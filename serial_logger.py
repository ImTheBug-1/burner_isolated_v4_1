#!/usr/bin/env python3
"""
serial_logger.py - Backup logging burner lewat USB serial ESP32-S3 (sistem logging ke-2, di laptop).

Firmware mengirim 1 baris per detik:
    $LOG,2026-11-02 12:00:00,48.0,50.0,ON
    ($LOG, datetime, temp_c, setpoint_c, burner ON/OFF)
Baris lain (boot, debug heartbeat) diabaikan. Jika jam ESP belum ter-set ("NOTIME"),
datetime diganti jam laptop dan kolom ts_source diisi "pc".

Pakai:
    pip install pyserial
    python serial_logger.py                # auto-pilih port
    python serial_logger.py --list         # lihat daftar port
    python serial_logger.py --port COM5
    python serial_logger.py --port COM5 --out D:\\backup_log --show-other

Output: <out>/YYYY-MM-DD_HH-MM-SS_percobaan_001.csv (file baru setiap program dijalankan).
Nomor percobaan berlanjut dari file dalam folder output. Reconnect tetap memakai file sesi ini.
Pembacaan USB memakai thread terpisah; flush tiap baris, fsync setiap 5 detik dan saat ditutup.
Tutup Serial Monitor Arduino IDE dulu, karena satu port hanya bisa dibuka satu program.
Ctrl+C untuk berhenti.
"""
import argparse
import csv
import math
import os
import re
import queue
import signal
import threading
import sys
import time
from datetime import datetime

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial belum terpasang. Jalankan: pip install pyserial")

LINE_RE = re.compile(
    r"^\$LOG,(?P<ts>[^,]+),(?P<pv>-?\d+(?:\.\d+)?),(?P<sp>-?\d+(?:\.\d+)?),(?P<st>ON|OFF)$"
)
HEADER = ["datetime", "temp_c", "setpoint_c", "burner_status", "ts_source"]
ESP_VID = 0x303A            # Espressif (USB native ESP32-S3)
TS_FMT = "%Y-%m-%d %H:%M:%S"


def parse_line(line, received_at=None):
    """Kembalikan [datetime, temp, sp, status, ts_source] atau None bila bukan baris $LOG valid."""
    m = LINE_RE.match(line.strip())
    if not m:
        return None
    ts, src = m.group("ts"), "esp"
    if ts == "NOTIME":
        ts, src = received_at or datetime.now().strftime(TS_FMT), "pc"
    else:
        try:
            datetime.strptime(ts, TS_FMT)
        except ValueError:
            return None
    pv, sp = float(m.group("pv")), float(m.group("sp"))
    if not (math.isfinite(pv) and math.isfinite(sp)):
        return None
    return [ts, "%.1f" % pv, "%.1f" % sp, m.group("st"), src]


def pick_port(arg):
    if arg:
        return arg
    ports = list(list_ports.comports())
    if not ports:
        return None
    esp = [p for p in ports if p.vid == ESP_VID]
    if len(esp) == 1:
        return esp[0].device
    if len(ports) == 1:
        return ports[0].device
    print("Beberapa port ditemukan:")
    for i, p in enumerate(ports):
        print("  [%d] %s  %s" % (i, p.device, p.description))
    while True:
        try:
            return ports[int(input("Pilih nomor port: "))].device
        except (ValueError, IndexError):
            print("Nomor tidak valid.")


def open_serial(port, baud):
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = baud
    ser.timeout = 0.25
    ser.rts = False          # RTS sering terhubung ke EN pada USB ESP32: jaga supaya board tidak ter-reset saat dibuka
    ser.open()
    return ser


class CsvSink:
    """Satu file eksklusif per proses; tidak berganti saat reconnect/tengah malam."""

    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        numbers = [int(m.group(1)) for name in os.listdir(folder)
                   if (m := re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_percobaan_(\d+)\.csv", name))]
        number = max(numbers, default=0) + 1
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        while True:
            self.path = os.path.join(folder, "%s_percobaan_%03d.csv" % (stamp, number))
            try:
                self.f = open(self.path, "x", newline="", encoding="utf-8")
                break
            except FileExistsError:
                number += 1
        try:
            self.w = csv.writer(self.f)
            self.w.writerow(HEADER)
            self.f.flush()
        except BaseException:
            self.f.close()
            raise
        self.count = 0
        self.last_sync = time.monotonic()
        print("[file] %s" % os.path.abspath(self.path))

    def write(self, row):
        self.w.writerow(row)
        self.f.flush()
        self.count += 1
        if time.monotonic() - self.last_sync >= 5:
            os.fsync(self.f.fileno())
            self.last_sync = time.monotonic()

    def close(self):
        if self.f and not self.f.closed:
            try:
                self.f.flush()
                os.fsync(self.f.fileno())
            finally:
                self.f.close()


class SerialReader(threading.Thread):
    """Pola pembaca dari burner_v5: drain USB terpisah dari disk/terminal."""

    def __init__(self, ser, show_other=False):
        super().__init__(daemon=True)
        self.ser = ser
        self.show_other = show_other
        self.rows = queue.Queue(maxsize=4096)
        self.stop_flag = threading.Event()
        self.error = None
        self.partial_bytes = 0
        self.last_log = time.monotonic()

    def run(self):
        buf = b""
        try:
            while not self.stop_flag.is_set():
                chunk = self.ser.read(min(self.ser.in_waiting or 1, 4096))
                if not chunk:
                    continue
                received_at = datetime.now().strftime(TS_FMT)
                buf += chunk
                while b"\n" in buf:
                    raw, buf = buf.split(b"\n", 1)
                    if len(raw) > 4096:
                        raise RuntimeError("Baris serial melebihi 4096 byte; periksa firmware/baud")
                    line = raw.decode("utf-8", "replace").strip()
                    row = parse_line(line, received_at)
                    if row:
                        self.last_log = time.monotonic()
                    if row or line.startswith("$LOG") or (self.show_other and line):
                        self.rows.put_nowait((row, line))
                if len(buf) > 4096:
                    raise RuntimeError("Serial tanpa newline melebihi 4096 byte")
        except queue.Full:
            self.error = RuntimeError("Antrean 4096 baris penuh: disk/terminal terlalu lambat. Ada data tidak tersimpan")
        except (serial.SerialException, OSError) as error:
            if not self.stop_flag.is_set():
                self.error = serial.SerialException(str(error))
        except RuntimeError as error:
            if not self.stop_flag.is_set():
                self.error = error
        finally:
            # shortcut: fragmen USB tak bisa dipulihkan, perlu replay firmware untuk menjaminnya.
            self.partial_bytes = len(buf)


def record_connection(ser, sink, show_other, shutdown):
    reader = SerialReader(ser, show_other)
    reader.start()
    last_print, warned = 0, False
    previous_ts = None
    try:
        while not shutdown.is_set():
            try:
                row, line = reader.rows.get(timeout=0.5)
            except queue.Empty:
                if not reader.is_alive():
                    if reader.error:
                        raise reader.error
                    break
                if time.monotonic() - reader.last_log > 10 and not warned:
                    print("[!] Tidak ada $LOG valid selama 10 detik; cek ESP/USB. Port tetap dibuka.")
                    warned = True
                continue
            if row:
                sink.write(row)
                warned = False
                if row[4] == "esp":
                    ts = datetime.strptime(row[0], TS_FMT)
                    if previous_ts is not None:
                        gap = (ts - previous_ts).total_seconds()
                        if gap > 1:
                            print("[!] Jeda timestamp ESP %.0f detik; data yang tidak dikirim tidak direka ulang." % gap)
                    previous_ts = ts
                if time.monotonic() - last_print >= 1:
                    print("%s  PV %7s  SP %7s  %-3s  [%d baris, antrean %d]" % (
                        row[0][11:], row[1], row[2], row[3], sink.count, reader.rows.qsize()))
                    last_print = time.monotonic()
            elif line.startswith("$LOG"):
                print("[!] Baris $LOG rusak: " + line)
            elif show_other:
                print("   | " + line)
    finally:
        reader.stop_flag.set()
        reader.join(timeout=2)
        ser.close()
        reader.join(timeout=2)
        # Selesaikan data yang sudah diterima sebelum Ctrl+C/reconnect.
        while not reader.rows.empty():
            row, _ = reader.rows.get_nowait()
            if row:
                sink.write(row)
        if reader.partial_bytes:
            print("[!] %d byte fragmen serial belum lengkap, tidak dimasukkan ke CSV." % reader.partial_bytes)


def main():
    ap = argparse.ArgumentParser(description="Backup logger serial ESP32-S3 burner")
    ap.add_argument("--port", help="contoh: COM5 (kosong = auto)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--out", default="serial_logs", help="folder output CSV")
    ap.add_argument("--list", action="store_true", help="tampilkan daftar port lalu keluar")
    ap.add_argument("--show-other", action="store_true", help="tampilkan juga baris serial non-$LOG")
    args = ap.parse_args()

    if args.list:
        for p in list_ports.comports():
            print("%s  %s  (VID:PID=%s:%s)" % (
                p.device, p.description,
                "%04X" % p.vid if p.vid else "----", "%04X" % p.pid if p.pid else "----"))
        return

    sink = CsvSink(args.out)
    shutdown = threading.Event()
    try:
        while not shutdown.is_set():
            port = pick_port(args.port)
            if not port:
                print("Tidak ada port serial. Mencoba lagi...")
                time.sleep(2)
                continue
            try:
                ser = open_serial(port, args.baud)
            except (serial.SerialException, OSError) as e:
                print("Gagal buka %s (%s). Mencoba lagi..." % (port, e))
                time.sleep(2)
                continue

            print("[ok] terhubung ke %s. Ctrl+C untuk menyimpan dan berhenti." % port)
            # Hentikan normal agar baris yang sudah diterima tetap dikuras ke CSV.
            old_handler = signal.signal(signal.SIGINT, lambda *_: shutdown.set())
            try:
                record_connection(ser, sink, args.show_other, shutdown)
            except serial.SerialException as e:
                print("[!] koneksi terputus (%s). Menyambung ulang ke file yang sama..." % e)
                shutdown.wait(2)
            finally:
                signal.signal(signal.SIGINT, old_handler)
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as e:
        print("[GAGAL] Logging dihentikan: %s. Periksa file %s" % (e, sink.path), file=sys.stderr)
        return 1
    finally:
        sink.close()
        print("Berhenti. Total %d baris tersimpan di %s" % (sink.count, os.path.abspath(sink.path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
