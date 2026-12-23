"""Command line interface for capcut-subtitles."""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .formatter import FormatOptions, format_srt
from .whisper import generate_srt, generate_transcript


def _load_config(path: Path) -> dict[str, Any]:
    try:
        try:
            import tomllib  # type: ignore
        except ModuleNotFoundError:
            import tomli as tomllib  # type: ignore
        with path.open("rb") as config_file:
            return tomllib.load(config_file)
    except OSError as error:
        raise ValueError(f"Cannot read config {path}: {error}") from error
    except ValueError as error:
        raise ValueError(f"Invalid TOML config {path}: {error}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate CapCut-friendly SRT subtitles with whisper.cpp."
    )
    parser.add_argument("videos", nargs="+", type=Path, help="Video file(s) to transcribe")
    parser.add_argument("--config", type=Path, help="Path to a TOML config file")
    parser.add_argument("--language", help="Spoken language code (default: ru)")
    parser.add_argument("--model", help="Model name under --models-dir (default: small)")
    parser.add_argument(
        "--models-dir", type=Path, help="Directory containing ggml-<model>.bin files"
    )
    parser.add_argument("--model-path", type=Path, help="Exact path to a whisper.cpp model")
    parser.add_argument(
        "--output-dir", type=Path, help="Folder for generated files (default: next to each video)"
    )
    parser.add_argument(
        "--transcript",
        action="store_true",
        help="Create a full plain-text transcript instead of subtitles",
    )
    parser.add_argument("--ffmpeg-bin", help="ffmpeg executable (default: ffmpeg)")
    parser.add_argument("--whisper-bin", help="whisper.cpp executable (default: whisper-cli)")
    parser.add_argument("--max-words", type=int, help="Words per line (default: 4, 0 disables)")
    parser.add_argument(
        "--max-visual-width",
        type=float,
        help="Approximate maximum visual width per line (default: 18, 0 disables)",
    )
    parser.add_argument(
        "--one-word", action="store_true", help="Show one regular word with adjacent short words"
    )
    parser.add_argument(
        "--line-breaks", action="store_true", help="Combine fragments into multiline SRT cues"
    )
    parser.add_argument(
        "--max-lines", type=int, help="Maximum lines in a multiline cue (default: 1)"
    )
    parser.add_argument(
        "--no-backup", action="store_true", help="Do not retain <video>.whisper.srt"
    )
    return parser


def _format_options(args: argparse.Namespace, config: dict[str, Any]) -> FormatOptions:
    max_words = args.max_words if args.max_words is not None else int(config.get("max_words", 4))
    max_visual_width = (
        args.max_visual_width
        if args.max_visual_width is not None
        else float(config.get("max_visual_width", 18))
    )
    options = FormatOptions(
        max_words=None if max_words == 0 else max_words,
        max_visual_width=None if max_visual_width == 0 else max_visual_width,
        backup=not args.no_backup and bool(config.get("backup", True)),
        word_focus=args.one_word or bool(config.get("word_focus", False)),
        short_word_length=int(config.get("short_word_length", 2)),
        allow_line_breaks=args.line_breaks or bool(config.get("line_breaks", False)),
        max_lines=args.max_lines if args.max_lines is not None else int(config.get("max_lines", 1)),
    )
    if (
        (options.max_words is not None and options.max_words < 1)
        or (
            options.max_visual_width is not None
            and (not math.isfinite(options.max_visual_width) or options.max_visual_width <= 0)
        )
        or options.max_lines < 1
    ):
        raise ValueError(
            "Use 0 to disable --max-words or --max-visual-width; --max-lines must be at least 1"
        )
    return options


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        config = _load_config(args.config) if args.config else {}
        options = _format_options(args, config)
    except (ValueError, TypeError, OverflowError) as error:
        raise SystemExit(f"Invalid settings: {error}") from error
    models_dir = Path(args.models_dir or config.get("models_dir", Path.home() / "whisper-models"))
    model = args.model or config.get("model", "small")
    model_path = Path(
        args.model_path or config.get("model_path", models_dir / f"ggml-{model}.bin")
    ).expanduser()
    language = args.language or config.get("language", "ru")
    ffmpeg_bin = args.ffmpeg_bin or config.get("ffmpeg_bin", "ffmpeg")
    whisper_bin = args.whisper_bin or config.get("whisper_bin", "whisper-cli")
    if not model_path.is_file():
        raise SystemExit(f"Whisper model not found: {model_path}")
    if args.output_dir and not args.output_dir.expanduser().is_dir():
        raise SystemExit(f"Output folder not found: {args.output_dir}")
    for executable in (ffmpeg_bin, whisper_bin):
        if not shutil.which(executable):
            raise SystemExit(f"Executable not found in PATH: {executable}")
    failures = 0
    for video in args.videos:
        video = video.expanduser().resolve()
        if not video.is_file():
            print(f"Skipping missing file: {video}", file=sys.stderr)
            failures += 1
            continue
        try:
            print(f"Transcribing {video.name}…")
            output_dir = args.output_dir.expanduser().resolve() if args.output_dir else video.parent
            output_base = output_dir / video.stem
            if args.transcript:
                transcript_path = generate_transcript(
                    video, output_base, language, model_path, ffmpeg_bin, whisper_bin
                )
                print(f"Done: {transcript_path.name}")
                continue
            generator_path = output_dir / f"{video.stem}.generator.srt"
            with TemporaryDirectory(dir=output_dir) as work_dir:
                whisper_base = Path(work_dir) / f"{video.stem}.whisper"
                whisper_path = generate_srt(
                    video, whisper_base, language, model_path, ffmpeg_bin, whisper_bin
                )
                staged = Path(work_dir) / generator_path.name
                before, after, _ = format_srt(whisper_path, options, output_path=staged)
                if options.backup:
                    whisper_path.replace(output_dir / whisper_path.name)
                    print(f"Whisper source: {whisper_path.name}")
                staged.replace(generator_path)
            print(f"Done: {generator_path.name} ({before} cues → {after})")
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
            print(f"Failed for {video.name}: {error}", file=sys.stderr)
            failures += 1
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
