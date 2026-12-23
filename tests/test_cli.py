import io
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from capcut_subtitles.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        video = self.root / "demo video.v2.mp4"
        model = self.root / "model.bin"
        video.touch()
        model.touch()
        self.args = [str(video), "--model-path", str(model)]
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("shutil.which", return_value="/mock"))
        stack.enter_context(redirect_stdout(io.StringIO()))

    @patch("capcut_subtitles.whisper.subprocess.run")
    def test_transcript_preserves_dots_and_spaces(self, run):
        def simulate(command, *, check):
            self.assertTrue(check)
            if command[0] == "whisper-cli":
                self.assertIn("-otxt", command)
                Path(command[-1] + ".txt").write_text("Hello")

        run.side_effect = simulate
        main([*self.args, "--transcript"])
        self.assertEqual((self.root / "demo video.v2.txt").read_text(), "Hello")
        self.assertEqual(run.call_args_list[0].args[0][0], "ffmpeg")
        self.assertFalse(Path(run.call_args_list[0].args[0][-1]).exists())

    @patch("capcut_subtitles.whisper.subprocess.run")
    def test_no_backup_preserves_previous_source(self, run):
        original = self.root / "demo video.v2.whisper.srt"
        original.write_text("previous run")

        def simulate(command, *, check):
            if "-osrt" in command:
                Path(command[-1] + ".srt").write_text("1\n00:00:00,000 --> 00:00:02,000\none two\n")

        run.side_effect = simulate
        main([*self.args, "--no-backup", "--max-words", "1"])
        self.assertEqual(original.read_text(), "previous run")
        self.assertIn("\n2\n", (self.root / "demo video.v2.generator.srt").read_text())

    @patch("capcut_subtitles.whisper.subprocess.run")
    def test_missing_whisper_output_fails_even_if_previous_file_exists(self, run):
        output = self.root / "demo video.v2.txt"
        output.write_text("previous run")
        with patch("sys.stderr", new_callable=io.StringIO) as errors, self.assertRaises(SystemExit):
            main([*self.args, "--transcript"])
        self.assertIn("did not create", errors.getvalue())
        self.assertEqual(output.read_text(), "previous run")

    def test_invalid_width(self):
        for width in ("-1", "nan", "inf"):
            with self.subTest(width=width), self.assertRaisesRegex(SystemExit, "Invalid settings"):
                main([*self.args, "--max-visual-width", width])

    def test_invalid_config(self):
        config = self.root / "bad.toml"
        config.write_text("max_words = [")
        with self.assertRaisesRegex(SystemExit, "Invalid TOML"):
            main([*self.args, "--config", str(config)])
