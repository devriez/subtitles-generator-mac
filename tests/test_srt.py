import unittest

from capcut_subtitles.srt import Subtitle, ms_to_timestamp, parse_srt, render_srt, timestamp_to_ms


class SrtTests(unittest.TestCase):
    def test_round_trip(self):
        cues = [Subtitle(10, 1234, "Привет!"), Subtitle(1234, 5600, "Bonjour !")]
        self.assertEqual(parse_srt(render_srt(cues)), cues)

    def test_normalizes_windows_line_endings_and_dot_timestamps(self):
        content = "7\r\n00:00:01.100 --> 00:00:02.500\r\nHello\r\nworld\r\n"
        self.assertEqual(parse_srt(content), [Subtitle(1100, 2500, "Hello world")])

    def test_skips_invalid_intervals_without_losing_valid_cues(self):
        content = (
            "1\n00:62:00,000 --> 00:63:00,000\nInvalid\n\n"
            "2\n00:00:03,000 --> 00:00:02,000\nReversed\n\n"
            "3\n00:00:04,000 --> 00:00:06,000\nValid\n"
        )
        self.assertEqual(parse_srt(content), [Subtitle(4000, 6000, "Valid")])

    def test_long_recording(self):
        time = 360_123_456
        self.assertEqual(timestamp_to_ms(ms_to_timestamp(time)), time)
