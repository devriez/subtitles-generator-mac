"""Minimal, dependency-free SRT parsing helpers."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

TIMESTAMP = r"\d+:[0-5]\d:[0-5]\d[,.]\d{3}"
TIMING_LINE = re.compile(rf"\s*({TIMESTAMP})\s*-->\s*({TIMESTAMP})\s*")


@dataclass(frozen=True)
class Subtitle:
    start_ms: int
    end_ms: int
    text: str


def timestamp_to_ms(timestamp: str) -> int:
    timestamp = timestamp.strip()
    if not re.fullmatch(TIMESTAMP, timestamp):
        raise ValueError(f"Invalid timestamp: {timestamp}")
    hours, minutes, seconds, milliseconds = map(int, re.split(r"[:,.]", timestamp))
    return hours * 3_600_000 + minutes * 60_000 + seconds * 1_000 + milliseconds


def ms_to_timestamp(milliseconds: int) -> str:
    milliseconds = max(0, milliseconds)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, milliseconds = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def parse_srt(content: str) -> list[Subtitle]:
    """Parse conventional SRT while retaining only valid subtitle blocks."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    subtitles = []
    for block in re.split(r"\n\s*\n", normalized):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        timing = TIMING_LINE.fullmatch(lines[1])
        if not timing:
            continue
        text = " ".join(line.strip() for line in lines[2:] if line.strip())
        start, end = map(timestamp_to_ms, timing.groups())
        if text and end > start:
            subtitles.append(Subtitle(start, end, text))
    return subtitles


def render_srt(subtitles: Iterable[Subtitle]) -> str:
    blocks = []
    for number, subtitle in enumerate(subtitles, start=1):
        blocks.append(
            f"{number}\n{ms_to_timestamp(subtitle.start_ms)} --> {ms_to_timestamp(subtitle.end_ms)}\n{subtitle.text}"
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def read_srt(path: Path) -> list[Subtitle]:
    return parse_srt(path.read_text(encoding="utf-8-sig"))


def write_srt(path: Path, subtitles: Iterable[Subtitle]) -> None:
    path.write_text(render_srt(subtitles), encoding="utf-8")
