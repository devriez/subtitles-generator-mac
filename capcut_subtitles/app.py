"""A small desktop interface for local video transcription and subtitles."""

from __future__ import annotations

import queue
import shutil
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional

from capcut_subtitles.formatter import FormatOptions, format_srt
from capcut_subtitles.whisper import generate_srt, generate_transcript


STYLE_OPTIONS = (
    "Обычный — до 4 слов, ширина 18",
    "Короткие фразы — до 2 слов, ширина 12",
    "По словам — одно обычное слово с короткими",
)


class SubtitleApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("CapCut Subtitle Formatter")
        self.root.resizable(False, False)
        self.root.geometry("760x625")
        self.root.configure(bg="#F3F6FA")
        self.messages: queue.Queue[str] = queue.Queue()

        self.video = tk.StringVar()
        self.destination = tk.StringVar()
        self.result_type = tk.StringVar(value="subtitles")
        self.style = tk.StringVar(value=STYLE_OPTIONS[0])
        self.language = tk.StringVar(value="ru")
        self.model = tk.StringVar(value=str(Path.home() / "whisper-models" / "ggml-small.bin"))
        self.video_summary = tk.StringVar(value="Видео ещё не выбрано")
        self.destination_summary = tk.StringVar(value="По умолчанию: рядом с выбранным видео")
        self.model_summary = tk.StringVar(value=self._short_path(Path(self.model.get())))
        self.status = tk.StringVar(value="Выберите видео и нажмите «Создать файл».")

        frame = tk.Frame(root, padx=24, pady=20, bg="#F3F6FA")
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="Субтитры и расшифровка из локального видео", font=("Helvetica", 19, "bold"), fg="#172033", bg="#F3F6FA").pack(anchor="w")
        tk.Label(frame, text="Видео остаётся на вашем компьютере. Ссылки из интернета не используются.", font=("Helvetica", 11), fg="#5C667A", bg="#F3F6FA").pack(anchor="w", pady=(4, 14))

        self._selection_card(frame, "1", "Выберите видео", "Файл MP4, MOV, MKV, AVI или M4V", "Выбрать видео…", self.video_summary, self.choose_video)
        self._selection_card(frame, "2", "Куда сохранить результат", "Там появится .srt или .txt файл", "Выбрать папку…", self.destination_summary, self.choose_destination)
        self._selection_card(frame, "3", "Модель распознавания", "Уже выбрана ваша модель Whisper", "Изменить модель…", self.model_summary, self.choose_model)

        options = tk.Frame(frame, bg="#FFFFFF", highlightbackground="#D9E0EA", highlightthickness=1, padx=16, pady=12)
        options.pack(fill="x", pady=(14, 0))
        tk.Label(options, text="Что создать", font=("Helvetica", 13, "bold"), fg="#172033", bg="#FFFFFF").grid(row=0, column=0, sticky="w")
        type_frame = tk.Frame(options, bg="#FFFFFF")
        type_frame.grid(row=1, column=0, sticky="w", pady=(7, 8))
        tk.Radiobutton(type_frame, text="Субтитры для CapCut (SRT)", variable=self.result_type, value="subtitles", command=self.update_style_state, bg="#FFFFFF", activebackground="#FFFFFF", fg="#172033", font=("Helvetica", 12)).grid(row=0, column=0, padx=(0, 18))
        tk.Radiobutton(type_frame, text="Полный текст (TXT)", variable=self.result_type, value="transcript", command=self.update_style_state, bg="#FFFFFF", activebackground="#FFFFFF", fg="#172033", font=("Helvetica", 12)).grid(row=0, column=1)
        tk.Label(options, text="Стиль субтитров", fg="#334155", bg="#FFFFFF", font=("Helvetica", 11, "bold")).grid(row=2, column=0, sticky="w")
        self.style_box = tk.OptionMenu(options, self.style, *STYLE_OPTIONS)
        self.style_box.configure(width=48, anchor="w", bg="#E9EFF8", activebackground="#D9E7FB", highlightthickness=0)
        self.style_box.grid(row=3, column=0, sticky="w", pady=(3, 0))

        bottom = tk.Frame(frame, bg="#F3F6FA")
        bottom.pack(fill="x", pady=(14, 0))
        self.start_button = tk.Button(bottom, text="Создать файл", command=self.start, bg="#2563EB", activebackground="#1D4ED8", fg="#FFFFFF", activeforeground="#FFFFFF", font=("Helvetica", 13, "bold"), padx=18, pady=8, relief="flat")
        self.start_button.pack(side="right")
        tk.Label(bottom, textvariable=self.status, wraplength=500, anchor="w", justify="left", fg="#455468", bg="#F3F6FA", font=("Helvetica", 11)).pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.log = tk.Text(frame, height=4, width=80, state="disabled", wrap="word", bg="#FFFFFF", fg="#334155", relief="solid", borderwidth=1)
        self.log.pack(fill="x", pady=(10, 0))
        self.root.after(100, self.show_messages)

    def _selection_card(self, parent: tk.Frame, number: str, title: str, description: str, button_text: str, summary: tk.StringVar, command) -> None:
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#D9E0EA", highlightthickness=1, padx=16, pady=12)
        card.pack(fill="x", pady=(0, 8))
        badge = tk.Label(card, text=number, bg="#DBEAFE", fg="#1D4ED8", font=("Helvetica", 12, "bold"), width=2, pady=3)
        badge.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 10))
        tk.Label(card, text=title, font=("Helvetica", 13, "bold"), fg="#172033", bg="#FFFFFF").grid(row=0, column=1, sticky="w")
        tk.Label(card, text=description, font=("Helvetica", 10), fg="#64748B", bg="#FFFFFF").grid(row=1, column=1, sticky="w", pady=(2, 0))
        tk.Button(card, text=button_text, command=command, bg="#E9EFF8", activebackground="#D9E7FB", fg="#1E3A8A", font=("Helvetica", 11, "bold"), relief="flat", padx=12, pady=6).grid(row=0, column=2, rowspan=2, sticky="e", padx=(12, 0))
        tk.Label(card, textvariable=summary, font=("Helvetica", 10), fg="#2563EB", bg="#FFFFFF", anchor="w", justify="left", wraplength=620).grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 0))
        card.columnconfigure(1, weight=1)

    def choose_video(self) -> None:
        path = filedialog.askopenfilename(title="Choose a video", filetypes=[("Video files", "*.mp4 *.mov *.mkv *.avi *.m4v"), ("All files", "*")])
        if path:
            self.video.set(path)
            self.video_summary.set(self._short_path(Path(path)))
            if not self.destination.get():
                self.destination.set(str(Path(path).parent))
                self.destination_summary.set(self._short_path(Path(path).parent))

    def choose_destination(self) -> None:
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.destination.set(path)
            self.destination_summary.set(self._short_path(Path(path)))

    def choose_model(self) -> None:
        path = filedialog.askopenfilename(title="Choose whisper.cpp model", filetypes=[("Whisper model", "*.bin"), ("All files", "*")])
        if path:
            self.model.set(path)
            self.model_summary.set(self._short_path(Path(path)))

    def update_style_state(self) -> None:
        self.style_box.configure(state="normal" if self.result_type.get() == "subtitles" else "disabled")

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
                    "Обычный — до 4 слов, ширина 18": FormatOptions(max_words=4, max_visual_width=18),
                    "Короткие фразы — до 2 слов, ширина 12": FormatOptions(max_words=2, max_visual_width=12),
                    "По словам — одно обычное слово с короткими": FormatOptions(word_focus=True),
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
            self.log.insert(tk.END, message + "\n")
            self.log.see(END)
            self.log.configure(state="disabled")
        self.root.after(100, self.show_messages)

    @staticmethod
    def _short_path(path: Path) -> str:
        home = Path.home()
        try:
            return "~ / {}".format(path.relative_to(home))
        except ValueError:
            return str(path)


def main() -> None:
    root = tk.Tk()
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
