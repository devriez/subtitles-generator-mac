import SwiftUI
import UniformTypeIdentifiers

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
                            LimitField(
                                title: "Максимум слов в строке", placeholder: "без лимита", value: $wordLimit)
                            LimitField(
                                title: "Максимальная визуальная ширина", placeholder: "без лимита",
                                value: $visualWidth)
                        }
                        Text("Оставьте поле пустым, чтобы не ограничивать этот параметр.")
                            .font(.body)
                            .foregroundStyle(.primary)
                        if wordLimit.trimmingCharacters(in: .whitespacesAndNewlines) == "1" {
                            Text(
                                "При одном слове короткие слова («в», «не», «я») будут показаны вместе с соседним обычным словом."
                            )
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
        panel.allowedContentTypes = [UTType(filenameExtension: "bin") ?? .data]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url {
            modelURL = url
            status = "Модель выбрана: \(url.lastPathComponent)"
        }
    }

    private func createFile() {
        guard !isProcessing, generatedFolderURL == nil, let videoURL, let outputURL, let modelURL else {
            return
        }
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
            let result = runBackend(
                video: videoURL, output: outputURL, model: modelURL, kind: kind, settings: settings
            ) { update in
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
