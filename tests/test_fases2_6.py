import os
import tempfile
import unittest
import threading
from unittest.mock import patch

import storage
import utils
from download_manager import DownloadManager, DownloadTask
from downloaders import youtube_downloader


class TestFases2A6(unittest.TestCase):

    def test_is_url_detection(self):
        # Links válidos
        self.assertTrue(utils.is_url("https://www.youtube.com/watch?v=7wtfhZwyrcc"))
        self.assertTrue(utils.is_url("http://youtu.be/7wtfhZwyrcc"))
        self.assertTrue(utils.is_url("youtube.com/watch?v=7wtfhZwyrcc"))
        self.assertTrue(utils.is_url("open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"))
        self.assertTrue(utils.is_url("https://music.youtube.com/watch?v=xyz"))

        # Termos de busca
        self.assertFalse(utils.is_url("imagine dragons believer"))
        self.assertFalse(utils.is_url("believer"))
        self.assertFalse(utils.is_url("metallica enter sandman"))
        self.assertFalse(utils.is_url("pink floyd - time"))
        self.assertFalse(utils.is_url(""))

    def test_metric_formatters(self):
        self.assertEqual(utils.format_bytes(1024), "1.0 KB")
        self.assertEqual(utils.format_bytes(1024 * 1024), "1.0 MB")
        self.assertEqual(utils.format_bytes(0), "—")

        self.assertEqual(utils.format_speed(1024 * 500), "500 KB/s")
        self.assertEqual(utils.format_speed(1024 * 1024 * 5.5), "5.5 MB/s")
        self.assertEqual(utils.format_speed(0), "—")

        self.assertEqual(utils.format_eta(65), "01:05")
        self.assertEqual(utils.format_eta(3665), "01:01:05")
        self.assertEqual(utils.format_eta(0), "—")

    def test_download_task_dataclass(self):
        task = DownloadTask(
            url="https://youtube.com/watch?v=test",
            title="Música de Teste",
            artist="Artista Teste",
            album="Álbum Teste",
            source="YouTube"
        )
        self.assertEqual(len(task.task_id), 8)
        self.assertFalse(task.cancel_event.is_set())
        self.assertEqual(task.artist, "Artista Teste")
        self.assertEqual(task.album, "Álbum Teste")

        # Teste de cancelamento da tarefa
        task.cancel_event.set()
        self.assertTrue(task.cancel_event.is_set())

    def test_history_with_artist_and_album(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            lock = threading.Lock()
            orig_hist_file = storage.HISTORY_FILE
            hist_file = os.path.join(tmpdir, "historico.json")
            storage.HISTORY_FILE = hist_file

            try:
                storage.save_history_entry(
                    title="Faixa Teste",
                    formato="MP3",
                    qualidade="320k",
                    file_path=os.path.join(tmpdir, "faixa.mp3"),
                    thumbnail_url="http://thumb.jpg",
                    url="https://youtube.com/watch?v=123",
                    source="YouTube",
                    history_lock=lock,
                    status="Concluído",
                    artist="Banda Incrível",
                    album="Álbum de Estreia"
                )

                entries = storage.load_history(lock)
                self.assertEqual(len(entries), 1)
                entry = entries[0]
                self.assertEqual(entry["titulo"], "Faixa Teste")
                self.assertEqual(entry["artista"], "Banda Incrível")
                self.assertEqual(entry["album"], "Álbum de Estreia")
            finally:
                storage.HISTORY_FILE = orig_hist_file

    def test_fetch_youtube_info_retries_without_cookies_when_none(self):
        tmp_dir = tempfile.mkdtemp(prefix="offstream_test_")
        calls = []

        class FakeYDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def extract_info(self, url, download=False):
                calls.append(self.opts.get("cookiesfrombrowser"))
                if self.opts.get("cookiesfrombrowser"):
                    return None
                return {"id": "1pev8oN1rio", "title": "Se a SÉRIE tem isso eu VEJO"}

        with patch.object(youtube_downloader, "get_cookie_file", return_value=(("firefox", tmp_dir), tmp_dir)), \
             patch.object(youtube_downloader, "YoutubeDL", FakeYDL):
            info = youtube_downloader.fetch_youtube_info("https://youtu.be/1pev8oN1rio")

        self.assertIsNotNone(info)
        self.assertEqual(info["title"], "Se a SÉRIE tem isso eu VEJO")
        self.assertEqual(calls, [("firefox", tmp_dir), None])
        self.assertFalse(os.path.exists(tmp_dir))

    def test_search_youtube_retries_without_cookies_when_none(self):
        tmp_dir = tempfile.mkdtemp(prefix="offstream_test_")
        calls = []

        class FakeYDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def extract_info(self, target, download=False):
                calls.append(self.opts.get("cookiesfrombrowser"))
                if self.opts.get("cookiesfrombrowser"):
                    return None
                return {"entries": [{"id": "abc12345678", "title": "Resultado", "duration": 90}]}

        with patch.object(youtube_downloader, "get_cookie_file", return_value=(("firefox", tmp_dir), tmp_dir)), \
             patch.object(youtube_downloader, "YoutubeDL", FakeYDL):
            results = youtube_downloader.search_youtube("teste", limit=1)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "abc12345678")
        self.assertEqual(calls, [("firefox", tmp_dir), None])
        self.assertFalse(os.path.exists(tmp_dir))




if __name__ == "__main__":
    unittest.main()
