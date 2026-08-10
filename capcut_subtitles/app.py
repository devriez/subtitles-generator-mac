"""A small desktop interface for local video transcription and subtitles."""

from __future__ import annotations

import queue
import shutil
import threading
from pathlib import Path
from tkinter import END, StringVar, Text, Tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from capcut_subtitles.formatter import FormatOptions, format_srt
from capcut_subtitles.whisper import generate_srt, generate_transcript


class SubtitleApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("CapCut Subtitle Formatter")
        self.root.resizable(False, False)
        self.messages: queue.Queue[str] = queue.Queue()

        self.video = StringVar()
        self.destination = StringVar()
        self.result_type = StringVar(value="subtitles")
        self.style = StringVar(value="balanced")
        self.language = StringVar(value="ru")
        self.model = StringVar(value=str(Path.home() / "whisper-models" / "ggml-small.bin"))
        self.status = StringVar(value="Choose a video to begin.")

        frame = ttk.Frame(root, padding=16)
        frame.grid()
        self._path_field(frame, 0, "Video", self.video, self.choose_video, "Choose video file")
        self._path_field(frame, 1, "Save to", self.destination, self.choose_destination, "Same folder as video")
        self._path_field(frame, 2, "Whisper model", self.model, self.choose_model, "ggml-small.bin")

        ttk.Label(frame, text="Create").grid(row=3, column=0, sticky="w", pady=(12, 3))
        type_frame = ttk.Frame(frame)
        type_frame.grid(row=3, column=1, columnspan=2, sticky="w", pady=(12, 3))
        ttk.Radiobutton(type_frame, text="CapCut subtitles (SRT)", variable=self.result_type, value="subtitles", command=self.update_style_state).grid(row=0, column=0, padx=(0, 12))
        ttk.Radiobutton(type_frame, text="Full transcript (TXT)", variable=self.result_type, value="transcript", command=self.update_style_state).grid(row=0, column=1)

        ttk.Label(frame, text="Subtitle style").grid(row=4, column=0, sticky="w", pady=3)
        self.style_box = ttk.Combobox(frame, textvariable=self.style, state="readonly", width=44)
        self.style_box["values"] = (
            "Balanced — up to 4 words / visual width 18",
            "Short phrases — up to 2 words / visual width 12",
            "Word focus — one regular word with short words",
        )
        self.style_box.current(0)
        self.style_box.grid(row=4, column=1, columnspan=2, sticky="ew", pady=3)

        ttk.Label(frame, text="Language").grid(row=5, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self.language, width=10).grid(row=5, column=1, sticky="w", pady=3)
        self.start_button = ttk.Button(frame, text="Create", command=self.start)
        self.start_button.grid(row=5, column=2, sticky="e", pady=3)

        ttk.Label(frame, textvariable=self.status, wraplength=520).grid(row=6, column=0, columnspan=3, sticky="w", pady=(12, 4))
        self.log = Text(frame, height=8, width=72, state="disabled", wrap="word")
        self.log.grid(row=7, column=0, columnspan=3, sticky="ew")
        self.root.after(100, self.show_messages)

    def _path_field(self, frame: ttk.Frame, row: int, label: str, variable: StringVar, command, hint: str) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=variable, width=54).grid(row=row, column=1, sticky="ew", pady=3)
        ttk.Button(frame, text="Browse…", command=command).grid(row=row, column=2, padx=(8, 0), pady=3)

    def choose_video(self) -> None:
        path = filedialog.askopenfilename(title="Choose a video", filetypes=[("Video files", "*.mp4 *.mov *.mkv *.avi *.m4v"), ("All files", "*")])
        if path:
            self.video.set(path)
            if not self.destination.get():
                self.destination.set(str(Path(path).parent))

    def choose_destination(self) -> None:
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.destination.set(path)

    def choose_model(self) -> None:
        path = filedialog.askopenfilename(title="Choose whisper.cpp model", filetypes=[("Whisper model", "*.bin"), ("All files", "*")])
        if path:
            self.model.set(path)

    def update_style_state(self) -> None:
        self.style_box.configure(state="readonly" if self.result_type.get() == "subtitles" else "disabled")

    def start(self) -> None:
        video = Path(self.video.get()).expanduser()
        destination = Path(self.destination.get()).expanduser() if self.destination.get() else video.parent
        model = Path(self.model.get()).expanduser()
        if not video.is_file():
            messagebox.showerror("Video not found", "Choose an existing local video file.")
            return
        if not destination.is_dir():
            messagebox.showerror("Folder not found", "Choose an existing output folder.")
            return
        if not model.is_file():
            messagebox.showerror("Model not found", "Choose an existing whisper.cpp .bin model.")
            return
        ffmpeg = find_executable("ffmpeg")
        whisper = find_executable("whisper-cli")
        if not ffmpeg or not whisper:
            messagebox.showerror("Missing requirement", "Install ffmpeg and whisper.cpp (whisper-cli) first.")
            return
        self.start_button.configure(state="disabled")
        self.status.set("Processing {}…".format(video.name))
        threading.Thread(target=self.process, args=(video, destination, model, ffmpeg, whisper), daemon=True).start()

    def process(self, video: Path, destination: Path, model: Path, ffmpeg: str, whisper: str) -> None:
        try:
            output_base = destination / video.stem
            if self.result_type.get() == "transcript":
                result = generate_transcript(video, output_base, self.language.get(), model, ffmpeg, whisper)
                self.messages.put("Done: {}".format(result))
            else:
                srt = generate_srt(video, output_base, self.language.get(), model, ffmpeg, whisper)
                styles = {
                    "Balanced — up to 4 words / visual width 18": FormatOptions(max_words=4, max_visual_width=18),
                    "Short phrases — up to 2 words / visual width 12": FormatOptions(max_words=2, max_visual_width=12),
                    "Word focus — one regular word with short words": FormatOptions(word_focus=True),
                }
                before, after, backup = format_srt(srt, styles[self.style.get()])
                detail = "{} cues → {}".format(before, after)
                if backup:
                    detail += "; backup: {}".format(backup.name)
                self.messages.put("Done: {} ({})".format(srt, detail))
        except Exception as error:
            self.messages.put("Error: {}".format(error))
        finally:
            self.messages.put("__finished__")

    def show_messages(self) -> None:
        while not self.messages.empty():
            message = self.messages.get()
            if message == "__finished__":
                self.start_button.configure(state="normal")
                if not self.status.get().startswith("Done:"):
                    self.status.set("Ready.")
                continue
            self.status.set(message)
            self.log.configure(state="normal")
            self.log.insert(END, message + "\n")
            self.log.see(END)
            self.log.configure(state="disabled")
        self.root.after(100, self.show_messages)


def main() -> None:
    root = Tk()
    try:
        ttk.Style().theme_use("aqua")
    except Exception:
        pass
    SubtitleApp(root)
    root.mainloop()


def find_executable(name: str) -> Optional[str]:
    """Find Homebrew binaries even when the app is launched from Finder."""
    found = shutil.which(name)
    if found:
        return found
    for directory in (Path("/opt/homebrew/bin"), Path("/usr/local/bin")):
        candidate = directory / name
        if candidate.is_file() and candidate.stat().st_mode & 0o111:
            return str(candidate)
    return None


if __name__ == "__main__":
    main()
