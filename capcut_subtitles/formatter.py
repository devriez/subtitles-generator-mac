"""Split SRT cues into short, CapCut-friendly subtitle fragments."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .srt import Subtitle, parse_srt, write_srt

NARROW_CHARS = set("ilI1|!.,:;'`йіїтгГТ")
WIDE_CHARS = set("MWШЩЖЮФЫМДЦЪmw")


@dataclass(frozen=True)
class FormatOptions:
    max_words: int | None = 4
    max_visual_width: float | None = 18.0
    backup: bool = True
    word_focus: bool = False
    short_word_length: int = 2
    allow_line_breaks: bool = False
    max_lines: int = 1


def char_width(char: str) -> float:
    if char.isspace() or char in NARROW_CHARS:
        return 0.55
    if char in WIDE_CHARS:
        return 1.35
    if char.isupper():
        return 1.1
    return 1.0


def visual_width(text: str) -> float:
    return sum(char_width(char) for char in text)


def split_text(text: str, options: FormatOptions) -> list[str]:
    """Split only at word boundaries; a single long word is preserved whole."""
    if options.word_focus:
        return split_word_focused_text(text, options.short_word_length)

    chunks: list[str] = []
    current: list[str] = []
    for word in text.split():
        candidate = " ".join(current + [word])
        exceeds_limits = (
            options.max_visual_width is not None
            and visual_width(candidate) > options.max_visual_width
        ) or (options.max_words is not None and len(current) + 1 > options.max_words)
        if current and exceeds_limits:
            chunks.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        chunks.append(" ".join(current))
    return chunks


def split_word_focused_text(text: str, short_word_length: int = 2) -> list[str]:
    """Keep one regular word with adjacent short words where possible.

    This makes word-by-word captions readable: Russian particles and short
    prepositions such as "в", "не", or "я" are shown with a neighbouring
    regular word instead of flashing on screen alone.
    """
    chunks: list[str] = []
    pending_short_words: list[str] = []

    for word in text.split():
        is_short = len(word.strip(".,!?;:\"'()[]{}«»—-")) <= short_word_length
        if is_short:
            pending_short_words.append(word)
            continue

        chunks.append(" ".join(pending_short_words + [word]))
        pending_short_words = []

    if pending_short_words:
        if chunks:
            chunks[-1] = "{} {}".format(chunks[-1], " ".join(pending_short_words))
        else:
            chunks.append(" ".join(pending_short_words))

    return chunks


def split_timing(start_ms: int, end_ms: int, chunks: list[str]) -> list[tuple[int, int]]:
    """Allocate cue duration proportionally to each fragment's visual width."""
    if not chunks:
        return []
    if len(chunks) == 1:
        return [(start_ms, end_ms)]
    duration = max(1, end_ms - start_ms)
    weights = [max(1.0, visual_width(chunk)) for chunk in chunks]
    total_weight = sum(weights)
    timings = []
    current_start = start_ms
    accumulated = 0.0
    for index, weight in enumerate(weights):
        accumulated += weight
        current_end = (
            end_ms
            if index == len(weights) - 1
            else start_ms + round(duration * accumulated / total_weight)
        )
        current_end = min(end_ms, max(current_start + 1, current_end))
        timings.append((current_start, current_end))
        current_start = current_end
    return timings


def format_subtitles(subtitles: list[Subtitle], options: FormatOptions) -> list[Subtitle]:
    result = []
    for subtitle in subtitles:
        chunks = split_text(subtitle.text, options)
        split_cues = [
            Subtitle(start_ms, end_ms, chunk)
            for chunk, (start_ms, end_ms) in zip(
                chunks, split_timing(subtitle.start_ms, subtitle.end_ms, chunks)
            )
        ]
        result.extend(combine_lines(split_cues, options))
    return result


def combine_lines(subtitles: list[Subtitle], options: FormatOptions) -> list[Subtitle]:
    """Combine adjacent fragments into multiline SRT cues when requested."""
    if not options.allow_line_breaks or options.max_lines <= 1:
        return subtitles

    result = []
    for index in range(0, len(subtitles), options.max_lines):
        group = subtitles[index : index + options.max_lines]
        result.append(
            Subtitle(
                group[0].start_ms,
                group[-1].end_ms,
                "\n".join(item.text for item in group),
            )
        )
    return result


def format_srt(
    path: Path, options: FormatOptions, output_path: Path | None = None
) -> tuple[int, int, Path | None]:
    """Format an SRT, optionally writing the result to a separate file."""
    original_content = path.read_text(encoding="utf-8-sig")
    subtitles = parse_srt(original_content)
    formatted = format_subtitles(subtitles, options)
    backup_path = None
    if output_path is None and options.backup:
        backup_path = path.with_name(f"{path.stem}.original{path.suffix}")
        if not backup_path.exists():
            backup_path.write_text(original_content, encoding="utf-8")
    write_srt(output_path or path, formatted)
    return len(subtitles), len(formatted), backup_path
