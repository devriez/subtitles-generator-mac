# Subtitle Generator for macOS

Create **SRT subtitles for CapCut** or transcribe the audio from a video into a **plain-text file (TXT)** without timestamps or subtitles. The SwiftUI app runs FFmpeg and whisper.cpp on your Mac. Once the model is downloaded, transcription works offline.

[Build the app](#build-the-app) · [Use the CLI](#use-the-cli) · [How it works](#how-it-works) · [Development](#development)

<p align="center">
  <img src="assets/preview.png" width="600" alt="Russian-language macOS interface with video and model pickers, language detection, and caption layout controls">
</p>

## Caption layout

Choose a word limit, an approximate visual width, or both. Each limit applies to a single line. Leave a field blank to disable it. The app groups up to three lines into each caption and keeps long words intact.

For example, Whisper returned one segment lasting 3.2 seconds with the text “This is a short test of the subtitle generator.” With four words per line, width 18 and two lines per caption, the result was

```srt
1
00:00:00,000 --> 00:00:02,439
This is a short
test of the subtitle

2
00:00:02,439 --> 00:00:03,200
generator.
```

With a word limit of **1**, the app switches to word focus. Short words stay with their neighbours, so “Я был в Москве” becomes “Я был” and “в Москве”. This mode takes priority over the width limit.

## Build the app

Requires macOS 13+, Xcode Command Line Tools, Python 3.9+ and [Homebrew](https://brew.sh/). Run `xcode-select --install` first if the command line tools are missing.

```bash
git clone https://github.com/devriez/subtitles-generator-mac.git
cd subtitles-generator-mac
brew install python ffmpeg whisper-cpp

mkdir -p ~/whisper-models
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin \
  -o ~/whisper-models/ggml-small.bin

zsh scripts/build_macos_app.sh
open "dist/Subtitle Generator.app"
```

The build copies the Python backend into the app and signs the bundle locally. Python, FFmpeg and whisper-cli remain external tools. If you already have a compatible multilingual model, skip the download and select your model in the app.

### Create a file

The interface is in Russian. Choose a video (**Выбрать видео…**) and optionally change the destination (**Выбрать папку…**). The default is the video's folder. Leave language detection on or select Russian, English or French.

Choose **Субтитры SRT** or **Полный текст TXT**, then click **Создать файл**. Progress follows the latest recognized segment. When processing finishes, use **Открыть папку с готовыми файлами** to see the result.

| Mode | Output for `interview.mp4` |
| --- | --- |
| Subtitles | Import `interview.generator.srt` into your editor. The original segments stay in `interview.whisper.srt`. |
| Transcript | `interview.txt` contains the text without timestamps. |

Running the same job again replaces files with matching output names. Use separate folders for videos with the same base name.

## Use the CLI

For batch processing, install the package from the repository root in a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .

subtitles interview.mp4 --language auto --max-words 4 --line-breaks --max-lines 2
subtitles part1.mov part2.mov --language en --transcript
subtitles --config examples/config.toml interview.mp4
```

The CLI defaults to Russian and the small model. Set a limit to `0` to disable it, or use `--one-word` for word focus. See [the example configuration](examples/config.toml) and `subtitles --help` for more options.

## How it works

1. [SwiftUI](macos/ContentView.swift) collects the settings. [Backend.swift](macos/Backend.swift) launches the bundled Python module and reads process output while transcription runs.
2. [The Python backend](capcut_subtitles/whisper.py) extracts 16 kHz mono audio with [FFmpeg](https://ffmpeg.org/) and runs [whisper.cpp](https://github.com/ggml-org/whisper.cpp). Temporary audio is removed when the job exits normally or raises an exception.
3. [The formatter](capcut_subtitles/formatter.py) estimates line width from character weights and divides each Whisper segment proportionally between fragments. The timings are estimates within each segment. They can drift from individual spoken words, especially around pauses.

## Development

With the virtual environment active, run the following from the repository root. The automated tests use simulated external commands and require no model or video.

```bash
python -m pip install -e ".[dev]"
ruff check capcut_subtitles tests
ruff format --check capcut_subtitles tests
python -m unittest discover -s tests -v
python -m build

# macOS
zsh scripts/build_macos_app.sh
swiftc macos/RecognitionProgress.swift tests/ProgressTests.swift -o build-swift/progress-tests
build-swift/progress-tests
```

Rebuild after editing Swift or Python to refresh the app bundle. [GitHub Actions](.github/workflows/ci.yml) runs the Python checks on Linux and builds the app on macOS.

## License

[MIT](LICENSE)
