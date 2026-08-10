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

        frame = tk.Frame(root, padx=28, pady=24, bg="#F3F6FA")
        frame.pack(fill="both", expand=True)
        self.intro = tk.Text(frame, height=3, borderwidth=0, highlightthickness=0, bg="#F3F6FA", fg="#101828", font=("Helvetica", 18, "bold"), wrap="word")
        self.intro.insert("1.0", "Создайте субтитры или полный текст из видео\n")
        self.intro.insert("end", "Видео остаётся на вашем компьютере. Ссылки из интернета не используются.", ("subtle",))
        self.intro.tag_configure("subtle", font=("Helvetica", 11), foreground="#667085")
        self.intro.configure(state="disabled")
        self.intro.pack(fill="x", pady=(0, 12))

        self.video_box = tk.Text(frame, height=7, bg="#FFFFFF", fg="#1D2939", font=("Helvetica", 13), wrap="word", relief="flat", highlightbackground="#98AAB9", highlightcolor="#2563EB", highlightthickness=2, padx=14, pady=12)
        self._set_video_box()
        self.video_box.configure(state="disabled")
        self.video_box.pack(fill="x")

        file_buttons = tk.Frame(frame, bg="#F3F6FA")
        file_buttons.pack(fill="x", pady=(10, 12))
        tk.Button(file_buttons, text="Выбрать видео…", command=self.choose_video, bg="#FFFFFF", activebackground="#E9EFF8", fg="#1D2939", font=("Helvetica", 12, "bold"), padx=14, pady=7).pack(side="left")
        tk.Button(file_buttons, text="Очистить", command=self.clear_video, bg="#F3F6FA", activebackground="#E9EFF8", fg="#667085", font=("Helvetica", 11), relief="flat", padx=12, pady=7).pack(side="left", padx=(8, 0))

        folder_row = tk.Frame(frame, bg="#F3F6FA")
        folder_row.pack(fill="x", pady=(0, 8))
        tk.Button(folder_row, text="Куда сохранить…", command=self.choose_destination, bg="#FFFFFF", activebackground="#E9EFF8", fg="#1D2939", font=("Helvetica", 11, "bold"), padx=12, pady=6).pack(side="left")
        self.destination_field = tk.Entry(folder_row, textvariable=self.destination_summary, state="readonly", readonlybackground="#FFFFFF", fg="#1D4ED8", font=("Helvetica", 11), relief="solid", borderwidth=1)
        self.destination_field.pack(side="left", fill="x", expand=True, padx=(12, 0), ipady=6)

        model_row = tk.Frame(frame, bg="#F3F6FA")
        model_row.pack(fill="x", pady=(0, 14))
        tk.Button(model_row, text="Модель Whisper…", command=self.choose_model, bg="#FFFFFF", activebackground="#E9EFF8", fg="#1D2939", font=("Helvetica", 11, "bold"), padx=12, pady=6).pack(side="left")
        self.model_field = tk.Entry(model_row, textvariable=self.model_summary, state="readonly", readonlybackground="#FFFFFF", fg="#1D4ED8", font=("Helvetica", 11), relief="solid", borderwidth=1)
        self.model_field.pack(side="left", fill="x", expand=True, padx=(12, 0), ipady=6)

        options = tk.Frame(frame, bg="#FFFFFF", relief="solid", borderwidth=1, padx=14, pady=10)
        options.pack(fill="x")
        type_frame = tk.Frame(options, bg="#FFFFFF")
        type_frame.pack(anchor="w")
        tk.Radiobutton(type_frame, text="Субтитры для CapCut (SRT)", variable=self.result_type, value="subtitles", command=self.update_style_state, bg="#FFFFFF", activebackground="#FFFFFF", fg="#172033", font=("Helvetica", 12)).pack(side="left", padx=(0, 20))
        tk.Radiobutton(type_frame, text="Полный текст (TXT)", variable=self.result_type, value="transcript", command=self.update_style_state, bg="#FFFFFF", activebackground="#FFFFFF", fg="#172033", font=("Helvetica", 12)).pack(side="left")
        self.style_box = tk.OptionMenu(options, self.style, *STYLE_OPTIONS)
        self.style_box.configure(width=50, anchor="w", bg="#E9EFF8", activebackground="#D9E7FB", highlightthickness=0)
        self.style_box.pack(anchor="w", pady=(8, 0))

        self.status_field = tk.Entry(frame, textvariable=self.status, state="readonly", readonlybackground="#F3F6FA", fg="#475467", font=("Helvetica", 11), relief="flat")
        self.status_field.pack(fill="x", pady=(12, 5), ipady=4)
        self.start_button = tk.Button(frame, text="Создать файл", command=self.start, bg="#2563EB", activebackground="#1D4ED8", fg="#FFFFFF", activeforeground="#FFFFFF", font=("Helvetica", 13, "bold"), padx=18, pady=9, relief="flat")
        self.start_button.pack(fill="x")

        self.log = tk.Text(frame, height=3, width=80, state="disabled", wrap="word", bg="#FFFFFF", fg="#334155", relief="solid", borderwidth=1)
        self.log.pack(fill="x", pady=(10, 0))
        self.root.after(100, self.show_messages)

    def choose_video(self) -> None:
        path = filedialog.askopenfilename(title="Choose a video", filetypes=[("Video files", "*.mp4 *.mov *.mkv *.avi *.m4v"), ("All files", "*")])
        if path:
            self.video.set(path)
            self.video_summary.set(self._short_path(Path(path)))
            self._set_video_box()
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

    def clear_video(self) -> None:
        self.video.set("")
        self.video_summary.set("Видео ещё не выбрано")
        self._set_video_box()

    def _set_video_box(self) -> None:
        self.video_box.configure(state="normal")
        self.video_box.delete("1.0", tk.END)
        if self.video.get():
            self.video_box.insert("1.0", "Выбрано видео\n\n{}\n\nНажмите «Создать файл», когда всё настроено.".format(self.video_summary.get()))
        else:
            self.video_box.insert("1.0", "Шаг 1 — выберите видео\n\nПеретащите видео сюда или нажмите кнопку «Выбрать видео…» ниже.\nПоддерживаются MP4, MOV, MKV, AVI и M4V.")
        self.video_box.configure(state="disabled")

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
