# Subtitle Generator for macOS

A native macOS app for creating CapCut-ready subtitles or a full transcript from a local video. Choose a video, output folder, and Whisper model in a regular macOS window—no terminal commands are needed for day-to-day use.

## What it does

- Creates an SRT file for CapCut or a plain-text transcript (`.txt`).
- Uses local `ffmpeg` and `whisper.cpp`; videos are never uploaded anywhere.
- Lets you choose the destination folder directly in the app.
- Splits captions without ever breaking a word.
- Supports independent limits for words per line and approximate visual width.
- Supports one, two, or three lines in one subtitle.
- When the word limit is `1`, short Russian words such as `в`, `не`, and `я` stay with a neighbouring regular word instead of flashing alone.
- Keeps the raw Whisper result as `video.whisper.srt` and writes the CapCut-ready result as `video.generator.srt`.
- Opens the output folder when processing is complete.

## Requirements

- macOS 13 or later.
- Xcode Command Line Tools (only to build the app from source).
- Python 3.9 or later.
- [ffmpeg](https://ffmpeg.org/) and [whisper.cpp](https://github.com/ggerganov/whisper.cpp), available as `ffmpeg` and `whisper-cli`.
- A whisper.cpp model, such as `ggml-small.bin`.

Example for macOS with Homebrew:

```bash
brew install ffmpeg whisper-cpp
mkdir -p ~/whisper-models
# Download a whisper.cpp model to ~/whisper-models/ggml-small.bin
```

## Install and build

Install the processing backend from this repository:

```bash
python3 -m pip install git+https://github.com/devriez/subtitles-generator-mac.git
```

Build and open the app:

```bash
git clone git@github.com:devriez/subtitles-generator-mac.git
cd subtitles-generator-mac
zsh scripts/build_macos_app.sh
open "dist/Subtitle Generator.app"
```

## Use the app

1. Click **Choose video** and select a local video.
2. Click **Choose output folder**.
3. Choose the Whisper model, if the default model is not correct.
4. Choose **SRT subtitles** or **Full TXT transcript**. The app detects the spoken language by default. You can also select Russian, English, or French manually.
5. For subtitles, set either or both of these limits:
   - **Words per subtitle**: leave blank to disable the word limit.
   - **Visual width**: leave blank to disable the visual-width limit.
6. Select one, two, or three lines per subtitle.
7. Click **Create file**. The status shows the end time of the latest recognized segment and the total video duration when available from ffprobe.
8. Once the file is saved, **Open folder with finished files** replaces **Create file**. Select another video to start a new transcription.

Each line respects the selected word and visual-width limits. If you select two or three lines, that many adjacent lines are combined into one multiline SRT cue.

## Development

```bash
python3 -m unittest discover -s tests
zsh scripts/build_macos_app.sh
```

## License

[MIT](LICENSE)
