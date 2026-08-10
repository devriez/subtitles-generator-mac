import AppKit
import SwiftUI

@main
struct CapCutSubtitleFormatterApp: App {
    var body: some Scene {
        WindowGroup("CapCut Subtitle Formatter") {
            ContentView()
                .frame(minWidth: 720, idealWidth: 760, minHeight: 560, idealHeight: 590)
        }
        .windowResizability(.contentSize)
    }
}

private enum OutputKind: String, CaseIterable, Identifiable {
    case subtitles = "Субтитры SRT"
    case transcript = "Полный текст TXT"
    var id: String { rawValue }
}

private enum CaptionStyle: String, CaseIterable, Identifiable {
    case balanced = "Обычный · до 4 слов"
    case short = "Короткие фразы · до 2 слов"
    case wordFocus = "По словам · короткие слова вместе"
    var id: String { rawValue }

    var arguments: [String] {
        switch self {
        case .balanced: return ["--max-words", "4", "--max-visual-width", "18"]
        case .short: return ["--max-words", "2", "--max-visual-width", "12"]
        case .wordFocus: return ["--one-word"]
        }
    }
}

struct ContentView: View {
    @State private var videoURL: URL?
    @State private var outputURL: URL?
    @State private var modelURL = defaultModelURL()
    @State private var outputKind: OutputKind = .subtitles
    @State private var captionStyle: CaptionStyle = .balanced
    @State private var isProcessing = false
    @State private var status = "Выберите видео, папку для результата и модель Whisper."

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            VStack(alignment: .leading, spacing: 5) {
                Text("CapCut Subtitle Formatter")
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
                    Divider()
                    FileRow(
                        title: "Куда сохранить",
                        placeholder: "Папка ещё не выбрана",
                        path: outputURL?.path,
                        buttonTitle: "Выбрать папку…",
                        action: chooseOutputFolder
                    )
                    Divider()
                    FileRow(
                        title: "Модель Whisper",
                        placeholder: "Модель не выбрана",
                        path: modelURL?.path,
                        buttonTitle: "Выбрать модель…",
                        action: chooseModel
                    )
                }
                .padding(4)
            }

            GroupBox("Результат") {
                VStack(alignment: .leading, spacing: 12) {
                    Picker("Создать", selection: $outputKind) {
                        ForEach(OutputKind.allCases) { kind in Text(kind.rawValue).tag(kind) }
                    }
                    .pickerStyle(.segmented)

                    if outputKind == .subtitles {
                        Picker("Стиль", selection: $captionStyle) {
                            ForEach(CaptionStyle.allCases) { style in Text(style.rawValue).tag(style) }
                        }
                    }
                }
                .padding(4)
            }

            VStack(alignment: .leading, spacing: 8) {
                if isProcessing { ProgressView() }
                Text(status)
                    .font(.callout)
                    .foregroundStyle(isProcessing ? .secondary : .primary)
                    .lineLimit(2)
                Button(action: createFile) {
                    Text(isProcessing ? "Обработка…" : "Создать файл")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .disabled(videoURL == nil || outputURL == nil || modelURL == nil || isProcessing)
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
        guard let videoURL, let outputURL, let modelURL else { return }
        isProcessing = true
        status = "Обрабатываю \(videoURL.lastPathComponent)…"
        let kind = outputKind
        let style = captionStyle
        DispatchQueue.global(qos: .userInitiated).async {
            let result = runBackend(video: videoURL, output: outputURL, model: modelURL, kind: kind, style: style)
            DispatchQueue.main.async {
                isProcessing = false
                status = result
            }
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

private func runBackend(video: URL, output: URL, model: URL, kind: OutputKind, style: CaptionStyle) -> String {
    let candidates = [
        FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Python/3.9/bin/subtitles").path,
        "/usr/local/bin/subtitles",
        "/opt/homebrew/bin/subtitles",
    ]
    guard let executable = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) }) else {
        return "Не найдена команда subtitles. Установите пакет согласно README."
    }
    let process = Process()
    let outputPipe = Pipe()
    let errorPipe = Pipe()
    process.executableURL = URL(fileURLWithPath: executable)
    var arguments = [video.path, "--output-dir", output.path, "--model-path", model.path, "--language", "ru"]
    if kind == .transcript { arguments.append("--transcript") } else { arguments += style.arguments }
    process.arguments = arguments
    process.standardOutput = outputPipe
    process.standardError = errorPipe
    do {
        try process.run()
        process.waitUntilExit()
        let data = process.terminationStatus == 0 ? outputPipe.fileHandleForReading.readDataToEndOfFile() : errorPipe.fileHandleForReading.readDataToEndOfFile()
        let message = String(data: data, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        return process.terminationStatus == 0 ? "Готово. \(message)" : "Ошибка: \(message)"
    } catch {
        return "Не удалось запустить обработку: \(error.localizedDescription)"
    }
}
