import AppKit
import SwiftUI

@main
enum SubtitleGeneratorLauncher {
    static func main() {
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        app.run()
    }
}

private final class AppDelegate: NSObject, NSApplicationDelegate {
    private var window: NSWindow?

    func applicationDidFinishLaunching(_ notification: Notification) {
        if let iconURL = Bundle.main.url(forResource: "subtitle-generator-icon", withExtension: "png"),
           let icon = NSImage(contentsOf: iconURL) {
            NSApplication.shared.applicationIconImage = icon
        }

        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 760, height: 710),
            styleMask: [.titled, .closable, .miniaturizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Subtitle Generator"
        window.contentView = NSHostingView(rootView: ContentView().frame(width: 760, height: 710))
        window.isReleasedWhenClosed = false
        window.center()
        window.makeKeyAndOrderFront(nil)
        window.orderFrontRegardless()
        self.window = window
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }
}

private enum OutputKind: String, CaseIterable, Identifiable {
    case subtitles = "Субтитры SRT"
    case transcript = "Полный текст TXT"
    var id: String { rawValue }
}

struct ContentView: View {
    @State private var videoURL: URL?
    @State private var outputURL: URL?
    @State private var modelURL = defaultModelURL()
    @State private var outputKind: OutputKind = .subtitles
    @State private var language = "auto"
    @State private var wordLimit = "4"
    @State private var visualWidth = "18"
    @State private var maxLines = 1
    @State private var isProcessing = false
    @State private var progress: RecognitionProgress?
    @State private var status = "Выберите видео, папку для результата и модель Whisper."
    @State private var generatedFolderURL: URL?

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            VStack(alignment: .leading, spacing: 5) {
                Text("Subtitle Generator")
                    .font(.system(size: 25, weight: .bold))
                Text("Создавайте SRT-субтитры или полный текст из локального видео.")
                    .foregroundStyle(.secondary)
            }

            GroupBox {
                VStack(alignment: .leading, spacing: 12) {
                    FileRow(
                        title: "Видео",
                        placeholder: "Видео ещё не выбрано",
                        path: videoURL?.path,
                        buttonTitle: videoURL == nil ? "Выбрать видео…" : "Выбрать другое…",
                        action: chooseVideo
                    )
                    .disabled(isProcessing)
                    Divider()
                    FileRow(
                        title: "Куда сохранить",
                        placeholder: "Папка ещё не выбрана",
                        path: outputURL?.path,
                        buttonTitle: "Выбрать папку…",
                        action: chooseOutputFolder
                    )
                    .disabled(isProcessing || generatedFolderURL != nil)
                    Divider()
                    FileRow(
                        title: "Модель Whisper",
                        placeholder: "Модель не выбрана",
                        path: modelURL?.path,
                        buttonTitle: "Выбрать модель…",
                        action: chooseModel
                    )
                    .disabled(isProcessing || generatedFolderURL != nil)
                }
                .padding(4)
            }

            GroupBox {
                VStack(alignment: .leading, spacing: 12) {
                    Picker("Создать", selection: $outputKind) {
                        ForEach(OutputKind.allCases) { kind in Text(kind.rawValue).tag(kind) }
                    }
                    .pickerStyle(.segmented)

                    Picker("Язык речи", selection: $language) {
                        Text("Определить автоматически").tag("auto")
                        Text("Русский").tag("ru")
                        Text("Английский").tag("en")
                        Text("Французский").tag("fr")
                    }

                    if outputKind == .subtitles {
                        HStack(spacing: 12) {
                            LimitField(title: "Максимально слов в субтитре", placeholder: "без лимита", value: $wordLimit)
                            LimitField(title: "Максимальная визуальная ширина", placeholder: "без лимита", value: $visualWidth)
                        }
                        Text("Оставьте поле пустым, чтобы не ограничивать этот параметр.")
                            .font(.body)
                            .foregroundStyle(.primary)
                        if wordLimit.trimmingCharacters(in: .whitespacesAndNewlines) == "1" {
                            Text("При одном слове короткие слова («в», «не», «я») будут показаны вместе с соседним обычным словом.")
                                .font(.body)
                                .foregroundStyle(.primary)
                        }
                        HStack {
                            Text("Строк в одном субтитре")
                            Picker("", selection: $maxLines) {
                                ForEach(1...3, id: \.self) { lineCount in
                                    Text("\(lineCount)").tag(lineCount)
                                }
                            }
                            .pickerStyle(.segmented)
                            .labelsHidden()
                            .frame(width: 150)
                        }
                    }
                }
                .padding(4)
            }
            .disabled(isProcessing || generatedFolderURL != nil)

            VStack(alignment: .leading, spacing: 8) {
                if isProcessing {
                    ProgressView(value: progress?.fraction)
                        .progressViewStyle(.linear)
                }
                Text(progress?.label ?? status)
                    .font(.callout)
                    .foregroundStyle(isProcessing ? .secondary : .primary)
                    .lineLimit(2)
                Group {
                    if let generatedFolderURL {
                        Button {
                            NSWorkspace.shared.open(generatedFolderURL)
                        } label: {
                            Text("Открыть папку с готовыми файлами")
                                .frame(maxWidth: .infinity)
                        }
                    } else {
                        Button(action: createFile) {
                            Text(isProcessing ? "Обработка…" : "Создать файл")
                                .frame(maxWidth: .infinity)
                        }
                        .disabled(videoURL == nil || outputURL == nil || modelURL == nil || isProcessing)
                    }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
            }
        }
        .padding(24)
    }

    private func chooseVideo() {
        let panel = NSOpenPanel()
        panel.title = "Выберите видео"
        panel.allowedContentTypes = [.movie]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            generatedFolderURL = nil
            videoURL = url
            if outputURL == nil { outputURL = url.deletingLastPathComponent() }
            status = "Видео выбрано: \(url.lastPathComponent)"
        }
    }

    private func chooseOutputFolder() {
        let panel = NSOpenPanel()
        panel.title = "Куда сохранить результат"
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            outputURL = url
            status = "Папка выбрана: \(url.lastPathComponent)"
        }
    }

    private func chooseModel() {
        let panel = NSOpenPanel()
        panel.title = "Выберите модель Whisper"
        panel.allowedFileTypes = ["bin"]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            modelURL = url
            status = "Модель выбрана: \(url.lastPathComponent)"
        }
    }

    private func createFile() {
        guard !isProcessing, generatedFolderURL == nil, let videoURL, let outputURL, let modelURL else { return }
        isProcessing = true
        status = "Обрабатываю \(videoURL.lastPathComponent)…"
        let kind = outputKind
        let settings = CaptionSettings(
            language: language,
            wordLimit: wordLimit.trimmingCharacters(in: .whitespacesAndNewlines),
            visualWidth: visualWidth.trimmingCharacters(in: .whitespacesAndNewlines),
            maxLines: maxLines
        )
        DispatchQueue.global(qos: .userInitiated).async {
            let result = runBackend(video: videoURL, output: outputURL, model: modelURL, kind: kind, settings: settings) { update in
                DispatchQueue.main.async {
                    progress = update
                }
            }
            DispatchQueue.main.async {
                progress = nil
                isProcessing = false
                status = result.message
                if result.success { generatedFolderURL = outputURL }
            }
        }
    }
}

private struct LimitField: View {
    let title: String
    let placeholder: String
    @Binding var value: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            TextField(placeholder, text: $value)
                .textFieldStyle(.roundedBorder)
        }
    }
}

private struct FileRow: View {
    let title: String
    let placeholder: String
    let path: String?
    let buttonTitle: String
    let action: () -> Void

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            Text(title)
                .fontWeight(.semibold)
                .frame(width: 145, alignment: .leading)
            Text(path ?? placeholder)
                .foregroundStyle(path == nil ? .secondary : .primary)
                .lineLimit(1)
                .truncationMode(.middle)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button(buttonTitle, action: action)
                .frame(width: 150)
        }
    }
}

private func defaultModelURL() -> URL? {
    let url = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("whisper-models/ggml-small.bin")
    return FileManager.default.fileExists(atPath: url.path) ? url : nil
}

private struct CaptionSettings {
    let language: String
    let wordLimit: String
    let visualWidth: String
    let maxLines: Int
}

private struct BackendResult {
    let success: Bool
    let message: String
}

private struct RecognitionProgress {
    let elapsed: Double
    let total: Double?

    var fraction: Double? { total.map { min(elapsed / $0, 1) } }

    var label: String {
        guard let total else { return "Распознано до \(clock(elapsed))" }
        return "Распознано \(clock(min(elapsed, total))) из \(clock(total))"
    }

    private func clock(_ seconds: Double) -> String {
        let value = Int(seconds.rounded(.down))
        return String(format: "%02d:%02d:%02d", value / 3600, value / 60 % 60, value % 60)
    }

    static func segmentEnd(_ line: String) -> Double? {
        guard line.hasPrefix("["), let arrow = line.range(of: " --> "),
              let end = line[arrow.upperBound...].firstIndex(of: "]") else { return nil }
        let parts = line[arrow.upperBound..<end].split(separator: ":")
        guard parts.count == 3, let hours = Int(parts[0]), let minutes = Int(parts[1]),
              let seconds = Double(parts[2]), (0...99999).contains(hours),
              (0..<60).contains(minutes), (0..<60).contains(seconds) else { return nil }
        return Double(hours * 3600 + minutes * 60) + seconds
    }
}

private func mediaDuration(_ video: URL, environment: [String: String]) -> Double? {
    let probe = Process()
    probe.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    probe.environment = environment
    probe.arguments = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                       "-of", "default=noprint_wrappers=1:nokey=1", video.path]
    let pipe = Pipe()
    probe.standardOutput = pipe
    probe.standardError = FileHandle.nullDevice
    do { try probe.run() } catch { return nil }
    let data = pipe.fileHandleForReading.readDataToEndOfFile()
    probe.waitUntilExit()
    guard probe.terminationStatus == 0,
          let duration = Double(String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)),
          duration.isFinite, duration > 0 else { return nil }
    return duration
}

private func runBackend(video: URL, output: URL, model: URL, kind: OutputKind, settings: CaptionSettings, onProgress: (RecognitionProgress) -> Void) -> BackendResult {
    let fileManager = FileManager.default
    let userPythonDirectory = fileManager.homeDirectoryForCurrentUser.appendingPathComponent("Library/Python")
    let userPythonCandidates = (try? fileManager.contentsOfDirectory(at: userPythonDirectory, includingPropertiesForKeys: nil))?
        .map { $0.appendingPathComponent("bin/subtitles").path } ?? []
    let candidates = userPythonCandidates + [
        "/usr/local/bin/subtitles",
        "/opt/homebrew/bin/subtitles",
    ]
    guard let executable = candidates.first(where: { fileManager.isExecutableFile(atPath: $0) }) else {
        return BackendResult(success: false, message: "Не найдена команда subtitles. Установите пакет согласно README.")
    }
    let process = Process()
    let outputPipe = Pipe()
    process.executableURL = URL(fileURLWithPath: executable)
    var arguments = [video.path, "--output-dir", output.path, "--model-path", model.path, "--language", settings.language]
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
    environment["PATH"] = Array(Set(standardPaths + inheritedPath)).joined(separator: ":")
    environment["PYTHONUNBUFFERED"] = "1"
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
        return BackendResult(success: process.terminationStatus == 0, message: process.terminationStatus == 0 ? "Готово. Файл сохранён." : "Ошибка: \(message)")
    } catch {
        return BackendResult(success: false, message: "Не удалось запустить обработку: \(error.localizedDescription)")
    }
}
