import Foundation

enum OutputKind: String, CaseIterable, Identifiable {
    case subtitles = "Субтитры SRT"
    case transcript = "Полный текст TXT"
    var id: String { rawValue }
}

struct CaptionSettings {
    let language: String
    let wordLimit: String
    let visualWidth: String
    let maxLines: Int
}

struct BackendResult {
    let success: Bool
    let message: String
}

private func mediaDuration(_ video: URL, environment: [String: String]) -> Double? {
    let probe = Process()
    probe.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    probe.environment = environment
    probe.arguments = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", video.path,
    ]
    let pipe = Pipe()
    probe.standardOutput = pipe
    probe.standardError = FileHandle.nullDevice
    do { try probe.run() } catch { return nil }
    let data = pipe.fileHandleForReading.readDataToEndOfFile()
    probe.waitUntilExit()
    guard probe.terminationStatus == 0,
        let duration = Double(
            String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)),
        duration.isFinite, duration > 0
    else { return nil }
    return duration
}

func runBackend(
    video: URL, output: URL, model: URL, kind: OutputKind, settings: CaptionSettings,
    onProgress: (RecognitionProgress) -> Void
) -> BackendResult {
    guard let resources = Bundle.main.resourceURL else {
        return BackendResult(success: false, message: "Не найдены ресурсы приложения.")
    }
    let process = Process()
    let outputPipe = Pipe()
    process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    process.currentDirectoryURL = resources
    var arguments = [
        "python3", "-E", "-s", "-B", "-u", "-m", "capcut_subtitles.cli",
        video.path, "--output-dir", output.path, "--model-path", model.path,
        "--language", settings.language,
    ]
    if kind == .transcript {
        arguments.append("--transcript")
    } else {
        arguments += ["--max-words", settings.wordLimit.isEmpty ? "0" : settings.wordLimit]
        arguments += ["--max-visual-width", settings.visualWidth.isEmpty ? "0" : settings.visualWidth]
        if settings.wordLimit == "1" { arguments.append("--one-word") }
        if settings.maxLines > 1 {
            arguments += ["--line-breaks", "--max-lines", String(settings.maxLines)]
        }
    }
    process.arguments = arguments
    // Apps launched from Finder do not inherit the PATH configured in ~/.zshrc.
    // Include the standard Homebrew locations so the installed ffmpeg and
    // whisper-cli are available just as they are in Terminal.
    var environment = ProcessInfo.processInfo.environment
    let standardPaths = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    let inheritedPath = environment["PATH"].map { $0.split(separator: ":").map(String.init) } ?? []
    environment["PATH"] = (standardPaths + inheritedPath).joined(separator: ":")
    process.environment = environment
    process.standardOutput = outputPipe
    process.standardError = outputPipe
    do {
        let duration = mediaDuration(video, environment: environment)
        if let duration { onProgress(RecognitionProgress(elapsed: 0, total: duration)) }
        try process.run()
        // Drain both streams while Whisper runs. Waiting first can fill the pipe
        // and block the child indefinitely on long recordings.
        var pending = Data()
        var message = ""
        func handleLine(_ bytes: Data) {
            let line = String(decoding: bytes, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            guard !line.isEmpty else { return }
            message = line
            // whisper-cli prints [HH:MM:SS.mmm --> HH:MM:SS.mmm] for each segment.
            if let elapsed = RecognitionProgress.segmentEnd(line) {
                onProgress(RecognitionProgress(elapsed: elapsed, total: duration))
            }
        }
        while true {
            let chunk = outputPipe.fileHandleForReading.availableData
            if chunk.isEmpty { break }
            pending.append(chunk)
            while let newline = pending.firstIndex(of: 10) {
                handleLine(pending[..<newline])
                pending.removeSubrange(...newline)
            }
        }
        handleLine(pending)
        process.waitUntilExit()
        return BackendResult(
            success: process.terminationStatus == 0,
            message: process.terminationStatus == 0 ? "Готово. Файл сохранён." : "Ошибка: \(message)")
    } catch {
        return BackendResult(
            success: false, message: "Не удалось запустить обработку: \(error.localizedDescription)")
    }
}
