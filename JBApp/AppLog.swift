import Foundation

/// Unified, timestamped log stream for UI, NSLog, and a durable journal file.
enum AppLog {
    /// Called on the main queue for each formatted line (Agent binds this to `@Published log`).
    static var sink: ((String) -> Void)?

    private static let queue = DispatchQueue(label: "spby.applog", qos: .utility)
    private static let formatter: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()

    static var journalPath: String {
        let doc = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
        return doc.appendingPathComponent("spby_journal.log").path
    }

    static func emit(_ category: String, _ message: String) {
        let stamp = formatter.string(from: Date())
        let line = "[\(stamp)] [\(category)] \(message)"
        NSLog("%@", line)
        queue.async {
            appendFile(line + "\n")
        }
        if let sink {
            if Thread.isMainThread {
                sink(line)
            } else {
                DispatchQueue.main.async { sink(line) }
            }
        }
    }

    static func emitBlock(_ category: String, _ text: String) {
        for raw in text.split(separator: "\n", omittingEmptySubsequences: false) {
            let s = String(raw)
            if s.isEmpty { emit(category, ""); continue }
            emit(category, s)
        }
    }

    private static func appendFile(_ chunk: String) {
        let path = journalPath
        if FileManager.default.fileExists(atPath: path),
           let fh = FileHandle(forWritingAtPath: path) {
            defer { try? fh.close() }
            fh.seekToEndOfFile()
            if let data = chunk.data(using: .utf8) {
                fh.write(data)
                fh.synchronizeFile()
            }
            return
        }
        try? chunk.write(toFile: path, atomically: true, encoding: .utf8)
    }
}
