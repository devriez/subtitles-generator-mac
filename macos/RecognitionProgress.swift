import Foundation

struct RecognitionProgress {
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
            let end = line[arrow.upperBound...].firstIndex(of: "]")
        else { return nil }
        let parts = line[arrow.upperBound..<end].split(separator: ":")
        guard parts.count == 3, let hours = Int(parts[0]), let minutes = Int(parts[1]),
            let seconds = Double(parts[2]), (0...99999).contains(hours),
            (0..<60).contains(minutes), (0..<60).contains(seconds)
        else { return nil }
        return Double(hours * 3600 + minutes * 60) + seconds
    }
}
