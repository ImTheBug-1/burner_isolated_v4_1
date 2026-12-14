import contextlib
import csv
import importlib.util
import io
from pathlib import Path
import queue
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('burner_logger', Path(__file__).resolve().parents[1] / 'serial_logger.py')
logger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logger)


class FakeSerial:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.chunks[0]) if self.chunks else 0

    def read(self, count):
        if not self.chunks:
            raise logger.serial.SerialException('test disconnect')
        return self.chunks.pop(0)

    def close(self):
        self.closed = True


class SerialLoggerTests(unittest.TestCase):
    def test_new_file_per_launch_and_persistent_number(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            paths = []
            for number in range(1, 4):
                sink = logger.CsvSink(folder)
                paths.append(Path(sink.path))
                self.assertTrue(paths[-1].name.endswith('_percobaan_%03d.csv' % number))
                self.assertRegex(paths[-1].name, r'^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_percobaan_')
                sink.write(['2026-11-11 12:00:00', '30.0', '300.0', 'OFF', 'esp'])
                sink.close()
            self.assertEqual(len(set(paths)), 3)
            for path in paths:
                with path.open(newline='', encoding='utf-8') as f:
                    self.assertEqual(len(list(csv.reader(f))), 2)

    def test_existing_file_never_overwritten_on_collision(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            first = logger.CsvSink(folder)
            with patch.object(logger.os, 'listdir', return_value=[]):
                second = logger.CsvSink(folder)
            self.assertNotEqual(first.path, second.path)
            first.close()
            second.close()

    def test_fsync_periodic_not_per_sample(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), \
                patch.object(logger.os, 'fsync') as sync, patch.object(logger.time, 'monotonic', return_value=0) as clock:
            sink = logger.CsvSink(folder)
            for _ in range(10):
                sink.write(['2026-11-11 12:00:00', '30', '300', 'OFF', 'esp'])
            self.assertEqual(sync.call_count, 0)
            clock.return_value = 5
            sink.write(['2026-11-11 12:00:01', '31', '300', 'OFF', 'esp'])
            self.assertEqual(sync.call_count, 1)
            sink.close()
            self.assertEqual(sync.call_count, 2)

    def test_fragmented_lines_and_timeout_are_retained(self):
        ser = FakeSerial([b'$LO', b'', b'G,NOTIME,30.', b'0,300.0,OFF\r', b'\nheartbeat\n$LOG,NOTIME,31,300,ON\n'])
        reader = logger.SerialReader(ser)
        reader.start()
        reader.join(2)
        self.assertFalse(reader.is_alive())
        rows = [reader.rows.get_nowait()[0] for _ in range(reader.rows.qsize())]
        self.assertEqual([r[1] for r in rows], ['30.0', '31.0'])
        self.assertTrue(all(r[4] == 'pc' for r in rows))

    def test_slow_writer_preserves_order_and_reconnect_keeps_file(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            sink = logger.CsvSink(folder)
            path = sink.path
            original_write = sink.write

            def slow_write(row):
                time.sleep(0.001)
                original_write(row)

            sink.write = slow_write
            for start in (0, 100):
                chunks = [('$LOG,NOTIME,%d,300,ON\n' % n).encode() for n in range(start, start + 100)]
                ser = FakeSerial(chunks)
                with self.assertRaises(logger.serial.SerialException):
                    logger.record_connection(ser, sink, False, threading.Event())
                self.assertTrue(ser.closed)
                self.assertEqual(sink.path, path)
            sink.close()
            with open(path, newline='', encoding='utf-8') as f:
                rows = list(csv.reader(f))
            self.assertEqual([float(r[1]) for r in rows[1:]], list(range(200)))
            self.assertEqual(len(list(Path(folder).glob('*.csv'))), 1)

    def test_shutdown_drains_already_received_rows(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            sink = logger.CsvSink(folder)
            stop = threading.Event()
            original_write = sink.write

            def stop_after_first(row):
                original_write(row)
                stop.set()

            sink.write = stop_after_first
            ser = FakeSerial([b'$LOG,NOTIME,30,300,ON\n' * 20])
            logger.record_connection(ser, sink, False, stop)
            self.assertEqual(sink.count, 20)
            sink.close()

    def test_malformed_line_reported_and_overflow_not_silent(self):
        reader = logger.SerialReader(FakeSerial([b'$LOG,bad,1,2,ON\n']))
        reader.run()
        self.assertIsNone(reader.rows.get_nowait()[0])
        reader = logger.SerialReader(FakeSerial([b'$LOG,NOTIME,1,2,ON\n' * 3]))
        reader.rows = queue.Queue(maxsize=1)
        reader.run()
        self.assertIsInstance(reader.error, RuntimeError)
        self.assertIn('penuh', str(reader.error))

    def test_parser_rejects_bad_timestamp_and_nonfinite_value(self):
        self.assertIsNone(logger.parse_line('$LOG,2026-99-99 00:00:00,1,2,ON'))
        self.assertIsNone(logger.parse_line('$LOG,NOTIME,' + '9' * 400 + ',2,ON'))
        row = logger.parse_line('$LOG,NOTIME,1,2,ON', '2026-11-11 12:00:00')
        self.assertEqual(row[0], '2026-11-11 12:00:00')


if __name__ == '__main__':
    unittest.main()
