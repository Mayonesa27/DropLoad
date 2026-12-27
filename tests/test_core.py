"""Pruebas del motor de DropLoad (sin red)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dropload.cli import build_parser  # noqa: E402
from dropload.core import downloader, ffmpeg  # noqa: E402
from dropload.core.formatting import (  # noqa: E402
    human_count,
    human_duration,
    human_eta,
    human_size,
    human_speed,
)
from dropload.core.history import HistoryStore  # noqa: E402
from dropload.core.models import (  # noqa: E402
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_ERROR,
    STATUS_PENDING,
    STATUS_RUNNING,
    DownloadTask,
)
from dropload.core.settings import AppSettings, SettingsStore  # noqa: E402


class FormattingTests(unittest.TestCase):
    def test_human_size(self) -> None:
        self.assertEqual(human_size(None), "—")
        self.assertEqual(human_size(0), "—")
        self.assertEqual(human_size(512), "512 B")
        self.assertEqual(human_size(1024), "1 KB")
        self.assertEqual(human_size(1536), "1.5 KB")
        self.assertEqual(human_size(1024**3 * 2), "2 GB")

    def test_human_duration(self) -> None:
        self.assertEqual(human_duration(None), "—")
        self.assertEqual(human_duration(0), "0:00")
        self.assertEqual(human_duration(75), "1:15")
        self.assertEqual(human_duration(3725), "1:02:05")

    def test_human_speed_and_eta(self) -> None:
        self.assertEqual(human_speed(None), "—")
        self.assertEqual(human_speed(2 * 1024 * 1024), "2 MB/s")
        self.assertEqual(human_eta(None), "—")
        self.assertEqual(human_eta(90), "1:30")

    def test_human_count(self) -> None:
        self.assertEqual(human_count(1, "descarga", "descargas"), "1 descarga")
        self.assertEqual(human_count(1500, "archivo", "archivos"), "1.500 archivos")


class UrlTests(unittest.TestCase):
    def test_valid_urls(self) -> None:
        self.assertTrue(downloader.validate_url("https://www.youtube.com/watch?v=abc"))
        self.assertTrue(downloader.validate_url("http://example.com/video"))
        self.assertTrue(downloader.validate_url("youtube.com/watch?v=abc"))

    def test_invalid_urls(self) -> None:
        for text in ("", "   ", "no es una url", "ftp://example.com/x"):
            self.assertFalse(downloader.validate_url(text), text)

    def test_normalise_adds_scheme(self) -> None:
        self.assertEqual(downloader.normalise_url("example.com/a"), "https://example.com/a")
        self.assertEqual(
            downloader.normalise_url("https://example.com/a"), "https://example.com/a"
        )


class FormatSelectorTests(unittest.TestCase):
    def test_audio_selector(self) -> None:
        self.assertEqual(downloader.build_format("audio", "1080"), "bestaudio/best")

    def test_best_video_selector(self) -> None:
        self.assertEqual(downloader.build_format("video", "best"), "bv*+ba/b")

    def test_height_selector(self) -> None:
        selector = downloader.build_format("video", "720")
        self.assertIn("height<=720", selector)
        self.assertIn("bv*+ba/b", selector)

    def test_unknown_quality_falls_back(self) -> None:
        self.assertEqual(downloader.build_format("video", "raro"), "bv*+ba/b")


class FriendlyErrorTests(unittest.TestCase):
    def test_sign_in_hint(self) -> None:
        message = downloader.friendly_error("ERROR: Sign in to confirm you're not a bot")
        self.assertIn("cookies", message.lower())

    def test_private_video(self) -> None:
        self.assertIn("privado", downloader.friendly_error("Private video").lower())

    def test_unknown_message_is_kept(self) -> None:
        self.assertEqual(downloader.friendly_error("algo raro"), "algo raro")

    def test_empty_message(self) -> None:
        self.assertTrue(downloader.friendly_error("").strip())


class SettingsTests(unittest.TestCase):
    def test_defaults_are_sane(self) -> None:
        settings = AppSettings().normalised()
        self.assertEqual(settings.mode, "video")
        self.assertIn(settings.concurrent, (1, 2, 3, 4))
        self.assertTrue(settings.download_dir)

    def test_normalisation_clamps(self) -> None:
        settings = AppSettings(
            mode="raro",
            quality="9999",
            audio_format="ogg",
            audio_bitrate="1000",
            concurrent=9,
            theme="neon",
            font_scale=4.0,
            history_limit=1,
        ).normalised()
        self.assertEqual(settings.mode, "video")
        self.assertEqual(settings.quality, "best")
        self.assertEqual(settings.audio_format, "mp3")
        self.assertEqual(settings.audio_bitrate, "192")
        self.assertEqual(settings.concurrent, 4)
        self.assertEqual(settings.theme, "dark")
        self.assertEqual(settings.font_scale, 1.4)
        self.assertEqual(settings.history_limit, 10)

    def test_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            store = SettingsStore(path)
            original = AppSettings(download_dir=folder, mode="audio", concurrent=1)
            self.assertTrue(store.save(original))
            loaded = store.load()
            self.assertEqual(loaded.download_dir, folder)
            self.assertEqual(loaded.mode, "audio")
            self.assertEqual(loaded.concurrent, 1)

    def test_corrupt_file_is_quarantined(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text("{esto no es json", encoding="utf-8")
            store = SettingsStore(path)
            settings = store.load()
            self.assertEqual(settings.mode, "video")
            self.assertTrue(path.with_suffix(".invalid").exists())


class HistoryTests(unittest.TestCase):
    def test_add_and_limit(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = HistoryStore(Path(folder) / "history.json", limit=2)
            for index in range(3):
                store.add(
                    title=f"Vídeo {index}",
                    url="https://example.com",
                    path=f"C:/tmp/{index}.mp4",
                    size=100 * index,
                    mode="video",
                )
            entries = store.entries()
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0].title, "Vídeo 2")

    def test_clear_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = HistoryStore(Path(folder) / "history.json", limit=10)
            store.add(
                title="Audio",
                url="https://example.com",
                path="C:/tmp/a.mp3",
                size=2048,
                mode="audio",
            )
            destination = Path(folder) / "historial.csv"
            self.assertEqual(store.export_csv(destination), 1)
            text = destination.read_text(encoding="utf-8")
            self.assertIn("Audio", text)
            store.clear()
            self.assertEqual(store.entries(), [])

    def test_missing_file_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = HistoryStore(Path(folder) / "no.json")
            self.assertEqual(store.entries(), [])

    def test_broken_json_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.json"
            path.write_text("{", encoding="utf-8")
            self.assertEqual(HistoryStore(path).entries(), [])


class FfmpegTests(unittest.TestCase):
    def test_override_wins(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / ffmpeg.EXECUTABLE
            executable.write_bytes(b"fake")
            previous = os.environ.get("DROPLOAD_FFMPEG")
            os.environ["DROPLOAD_FFMPEG"] = str(executable)
            try:
                self.assertEqual(ffmpeg.locate_ffmpeg(), executable)
                self.assertEqual(ffmpeg.ffmpeg_directory(), Path(folder))
            finally:
                if previous is None:
                    os.environ.pop("DROPLOAD_FFMPEG", None)
                else:
                    os.environ["DROPLOAD_FFMPEG"] = previous

    def test_override_directory(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / ffmpeg.EXECUTABLE
            executable.write_bytes(b"fake")
            previous = os.environ.get("DROPLOAD_FFMPEG")
            os.environ["DROPLOAD_FFMPEG"] = folder
            try:
                self.assertEqual(ffmpeg.locate_ffmpeg(), executable)
            finally:
                if previous is None:
                    os.environ.pop("DROPLOAD_FFMPEG", None)
                else:
                    os.environ["DROPLOAD_FFMPEG"] = previous

    def test_missing_version_text(self) -> None:
        previous = os.environ.get("DROPLOAD_FFMPEG")
        with tempfile.TemporaryDirectory() as folder:
            os.environ["DROPLOAD_FFMPEG"] = str(Path(folder) / "nada.exe")
            try:
                # Sin FFmpeg válido debe devolver algo descriptivo, nunca lanzar.
                self.assertIsInstance(ffmpeg.ffmpeg_version(), str)
            finally:
                if previous is None:
                    os.environ.pop("DROPLOAD_FFMPEG", None)
                else:
                    os.environ["DROPLOAD_FFMPEG"] = previous


class CookieTests(unittest.TestCase):
    def test_disabled_by_default(self) -> None:
        self.assertEqual(downloader.cookie_options(AppSettings()), {})

    def test_missing_file_raises(self) -> None:
        settings = AppSettings(use_cookies=True, cookies_file="C:/no/existe.txt")
        with self.assertRaises(downloader.DownloadFailed):
            downloader.cookie_options(settings)

    def test_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            cookies = Path(folder) / "cookies.txt"
            cookies.write_text("# Netscape", encoding="utf-8")
            settings = AppSettings(use_cookies=True, cookies_file=str(cookies))
            self.assertEqual(downloader.cookie_options(settings)["cookiefile"], str(cookies))


class TaskTests(unittest.TestCase):
    def test_labels(self) -> None:
        task = DownloadTask(id="1", url="https://example.com")
        self.assertEqual(task.label, "https://example.com")
        self.assertEqual(task.status, STATUS_PENDING)
        self.assertTrue(task.can_start())
        # Una tarea en espera también se puede cancelar antes de empezar.
        self.assertTrue(task.can_cancel())

        task.title = "Mi vídeo"
        self.assertEqual(task.label, "Mi vídeo")

    def test_reset(self) -> None:
        task = DownloadTask(id="1", url="https://example.com", status=STATUS_ERROR, error="x")
        task.progress = 40
        task.reset()
        self.assertEqual(task.status, STATUS_PENDING)
        self.assertEqual(task.progress, 0)
        self.assertEqual(task.error, "")
        self.assertTrue(task.can_start())

    def test_cancel_states(self) -> None:
        task = DownloadTask(id="1", url="https://example.com", status=STATUS_RUNNING)
        self.assertTrue(task.can_cancel())
        task.status = STATUS_DONE
        self.assertFalse(task.can_cancel())
        task.status = STATUS_CANCELLED
        self.assertTrue(task.can_start())


class CliParserTests(unittest.TestCase):
    def test_defaults(self) -> None:
        args = build_parser().parse_args([])
        self.assertEqual(args.url, [])
        self.assertEqual(args.quality, "best")
        self.assertEqual(args.audio_format, "mp3")
        self.assertFalse(args.list_formats)

    def test_repeated_urls(self) -> None:
        args = build_parser().parse_args(
            ["--url", "https://a.com/1", "--url", "https://a.com/2", "--audio", "--quality", "720"]
        )
        self.assertEqual(len(args.url), 2)
        self.assertTrue(args.audio)
        self.assertEqual(args.quality, "720")

    def test_invalid_choice_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["--url", "https://a.com", "--quality", "9000"])


class SettingsJsonTests(unittest.TestCase):
    def test_saved_file_has_expected_keys(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            SettingsStore(path).save(AppSettings(download_dir=folder))
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["mode"], "video")
            self.assertIn("concurrent", data)


if __name__ == "__main__":
    unittest.main()
