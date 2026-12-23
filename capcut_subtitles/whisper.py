"""External ffmpeg and whisper.cpp process integration."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


def generate_srt(
    video: Path,
    output_base: Path,
    language: str,
    model_path: Path,
    ffmpeg_bin: str,
    whisper_bin: str,
) -> Path:
    """Extract mono 16 kHz audio and transcribe it through whisper-cli."""
    return _transcribe(video, output_base, language, model_path, ffmpeg_bin, whisper_bin, "srt")


def generate_transcript(
    video: Path,
    output_base: Path,
    language: str,
    model_path: Path,
    ffmpeg_bin: str,
    whisper_bin: str,
) -> Path:
    """Extract audio and save a plain-text whisper.cpp transcript."""
    return _transcribe(video, output_base, language, model_path, ffmpeg_bin, whisper_bin, "txt")


def _transcribe(
    video: Path,
    output_base: Path,
    language: str,
    model_path: Path,
    ffmpeg_bin: str,
    whisper_bin: str,
    extension: str,
) -> Path:
    # Publish only a newly generated file. A previous run may have the same name.
    result = Path(f"{output_base}.{extension}")
    with tempfile.TemporaryDirectory(prefix=".subtitles-", dir=output_base.parent) as temp_dir:
        temporary_base = Path(temp_dir) / "output"
        audio_path = Path(temp_dir) / "audio.wav"
        subprocess.run(
            [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(video),
                "-vn",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(audio_path),
            ],
            check=True,
        )
        subprocess.run(
            [
                whisper_bin,
                "-m",
                str(model_path),
                "-f",
                str(audio_path),
                "-l",
                language,
                f"-o{extension}",
                "-of",
                str(temporary_base),
            ],
            check=True,
        )
        generated = temporary_base.with_suffix(f".{extension}")
        if not generated.is_file():
            raise RuntimeError(f"whisper-cli completed but did not create {result.name}")
        generated.replace(result)
    return result
