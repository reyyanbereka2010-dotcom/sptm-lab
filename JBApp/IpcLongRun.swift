import Foundation
import UIKit

/// Long-running Site-2 notify campaign (async). Survives SSH disconnect; log under Documents.
enum IpcLongRun {
    private static let queue = DispatchQueue(label: "com.sptm-lab.ipclong", qos: .userInitiated)
    static var isRunning: Bool { running }
    private static var running = false
    private static var endsAt: Date?
    private static var startedAt: Date?
    private static var round = 0
    private static var lastOK = 0
    private static var lastTotal = 0
    private static var opsPerRound = 40_000
    private static var threads = 6

    static var logURL: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("ipclong.log")
    }

    static func statusLines() -> [String] {
        var out = ["ipclong status running=\(running)"]
        if let s = startedAt { out.append("  started=\(s.timeIntervalSince1970)") }
        if let e = endsAt { out.append("  ends=\(e.timeIntervalSince1970) remaining_s=\(Int(max(0, e.timeIntervalSinceNow)))") }
        out.append("  round=\(round) last_kr=\(lastOK)/\(lastTotal)")
        out.append("  keepalive=\(BackgroundKeepAlive.isActive)")
        out.append("  log=\(logURL.path)")
        return out
    }

    static func appendLog(_ text: String) {
        let line = "\(ISO8601DateFormatter().string(from: Date())) \(text)\n"
        let path = logURL.path
        if !FileManager.default.fileExists(atPath: path) {
            FileManager.default.createFile(atPath: path, contents: nil)
        }
        guard let h = FileHandle(forWritingAtPath: path) else { return }
        defer { try? h.close() }
        h.seekToEndOfFile()
        if let d = line.data(using: .utf8) {
            h.write(d)
            try? h.synchronize()
        }
    }

    static func start(minutes: Int, ops: Int, threads th: Int) -> [String] {
        if running {
            return statusLines() + ["  (already running — ipclong stop to cancel)"]
        }
        let mins = max(1, min(minutes, 24 * 60))
        opsPerRound = max(1000, min(ops, 100_000))
        threads = max(1, min(th, 6))
        running = true
        round = 0
        startedAt = Date()
        endsAt = startedAt!.addingTimeInterval(Double(mins) * 60)
        appendLog("START minutes=\(mins) ops=\(opsPerRound) threads=\(threads)")
        BackgroundKeepAlive.start(reason: "ipclong")
        queue.async { runLoop() }
        return [
            "ipclong — async Site-2 campaign (lock screen: enable Background Audio)",
            "  duration_min=\(mins) ops_per_round=\(opsPerRound) threads=\(threads)",
            "  log=\(logURL.path)",
            "  SSH can disconnect; tail log via: ipclong tail",
            "  stop: ipclong stop",
            "  started=yes",
        ]
    }

    static func stop() -> [String] {
        let was = running
        running = false
        BackgroundKeepAlive.stop()
        appendLog("STOP requested was_running=\(was)")
        return ["ipclong stop ok (was_running=\(was))"] + statusLines()
    }

    static func tail(lines n: Int) -> [String] {
        let path = logURL.path
        guard let data = try? String(contentsOfFile: path, encoding: .utf8) else {
            return ["ipclong tail: no log yet at \(path)"]
        }
        let rows = data.split(separator: "\n", omittingEmptySubsequences: false)
        let slice = rows.suffix(max(1, min(n, 200)))
        return ["--- ipclong.log (last \(slice.count) lines) ---"] + slice.map(String.init)
    }

    private static func runLoop() {
        defer {
            running = false
            BackgroundKeepAlive.stop()
            appendLog("END rounds=\(round)")
        }
        while running, let end = endsAt, Date() < end {
            round += 1
            DispatchQueue.main.async {
                BackgroundKeepAlive.renewBackgroundTask(reason: "ipclong-r\(round)")
            }
            let lines = IpcPortProbe.run(ops: opsPerRound, threads: threads)
            for line in lines {
                if line.contains("KERN_SUCCESS=") {
                    let parts = line.split(separator: "=")
                    if parts.count >= 2 {
                        let ratio = parts[1].split(separator: "/")
                        if ratio.count == 2 {
                            lastOK = Int(ratio[0]) ?? lastOK
                            lastTotal = Int(ratio[1]) ?? lastTotal
                        }
                    }
                }
            }
            appendLog("round=\(round) success=\(lastOK)/\(lastTotal) survived=yes")
            if round % 4 == 0 {
                AppLog.emit("ipclong", "round \(round) kr \(lastOK)/\(lastTotal)")
            }
            Thread.sleep(forTimeInterval: 0.25)
        }
    }
}
