import os
import tempfile
import unittest
import json
import threading

import storage
import utils
from config import logger


class TestFase1(unittest.TestCase):

    def test_app_data_dir_exists(self):
        app_dir = storage.get_app_data_dir()
        self.assertTrue(os.path.isdir(app_dir))

    def test_atomic_write_and_read(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "test.json")
            data = {"app": "Offstream", "version": 2}
            storage._atomic_write_json(test_file, data)
            self.assertTrue(os.path.exists(test_file))

            read_data = storage._read_json_safe(test_file, dict)
            self.assertEqual(read_data, data)

    def test_corrupted_json_creates_backup(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "corrupted.json")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write("{invalid json content!!!")

            default_val = {"recovered": True}
            result = storage._read_json_safe(test_file, lambda: default_val)
            self.assertEqual(result, default_val)

            # Checa se o arquivo .bak foi gerado no diretório
            files = os.listdir(tmpdir)
            bak_files = [f for f in files if "corrupted" in f and ".bak" in f]
            self.assertGreaterEqual(len(bak_files), 1)

    def test_track_padding_logic(self):
        selected_tracks = [{'track_number': 3}, {'track_number': 50}, {'track_number': 120}]
        max_track = max(t['track_number'] for t in selected_tracks)
        digits = max(len(str(max_track)), 2)
        self.assertEqual(digits, 3)

        padded_3 = str(3).zfill(digits)
        padded_120 = str(120).zfill(digits)
        self.assertEqual(padded_3, "003")
        self.assertEqual(padded_120, "120")

    def test_format_duration(self):
        self.assertEqual(utils.format_duration(65), "1:05")
        self.assertEqual(utils.format_duration(3665), "1:01:05")
        self.assertEqual(utils.format_duration(0), "")

    def test_logger_functionality(self):
        logger.info("Teste de log unitário Fase 1")
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
