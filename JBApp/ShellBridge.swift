import Foundation
import SwiftUI

/// Bridges the SSH built-in command surface into the app UI.
///
/// The same `BuiltinShell` instance type that services an SSH channel is used
/// here with a capture sink instead of a socket, so every diagnostic the app
/// supports — `probe`, `race`, `jrace`, `madvprobe`, `reuseprobe`, `tracetail`,
/// `jpeg`, `selftest`, … — is reachable by tapping. One implementation, two
/// front ends: a command cannot drift between what the button runs and what the
/// shell runs.
///
/// Safety: commands run one at a time on a private serial queue, and the output
/// is published back on the main queue. Nothing here widens what the app can do
/// — the interpreter is unchanged and still bounded by the app's sandbox.
final class ShellBridge: ObservableObject {

    struct Line: Identifiable {
        enum Kind { case command, output, good, warn, bad }
        let id = UUID()
        let text: String
        let kind: Kind
    }

    @Published private(set) var lines: [Line] = []
    @Published private(set) var isBusy = false
    @Published private(set) var history: [String] = []
    @Published private(set) var lastExitWasClean = true

    private let shell = BuiltinShell()
    private let queue = DispatchQueue(label: "spby.console.bridge", qos: .userInitiated)
    private var historyCursor: Int = -1

    var banner: String {
        "SPBY console · uid \(getuid()) · journal \(AppLog.journalPath)"
    }

    func run(_ raw: String) {
        let cmd = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cmd.isEmpty, !isBusy else { return }
        append(Line(text: cmd, kind: .command))
        history.append(cmd)
        historyCursor = history.count
        isBusy = true
        AppLog.emit("console", "exec begin: \(cmd)")
        let t0 = CFAbsoluteTimeGetCurrent()
        queue.async { [weak self] in
            guard let self else { return }
            let output = self.shell.consoleOutput(cmd)
            let ms = (CFAbsoluteTimeGetCurrent() - t0) * 1000
            let lineCount = output.isEmpty ? 0 : output.split(separator: "\n", omittingEmptySubsequences: false).count
            AppLog.emit("console", String(format: "exec end: %.0fms · %d bytes · %d lines",
                                          ms, output.utf8.count, lineCount))
            AppLog.emit("console", "exec cmd: \(cmd)")
            if !output.isEmpty {
                AppLog.emitBlock("console.out", output)
            }
            DispatchQueue.main.async {
                self.emitCaptured(output)
                self.isBusy = false
            }
        }
    }

    func clear() {
        lines.removeAll()
    }

    /// Walk backwards through submitted commands (the console's ↑ equivalent).
    func previousCommand() -> String? {
        guard !history.isEmpty else { return nil }
        historyCursor = max(0, min(historyCursor, history.count) - 1)
        return history[historyCursor]
    }

    private func append(_ line: Line) {
        lines.append(line)
        // Keep the buffer bounded; the trace file is the durable record.
        if lines.count > 4000 { lines.removeFirst(lines.count - 4000) }
    }

    private func emitCaptured(_ text: String) {
        guard !text.isEmpty else { return }
        for raw in text.split(separator: "\n", omittingEmptySubsequences: false) {
            let s = String(raw)
            append(Line(text: s, kind: Self.classify(s)))
        }
        lastExitWasClean = !text.contains("failed") && !text.contains("Traceback")
    }

    /// Cheap semantic colouring. Deliberately string-based and conservative:
    /// it only paints what the command output already says about itself, so a
    /// green line is never a claim the code did not make.
    static func classify(_ s: String) -> Line.Kind {
        let l = s.lowercased()
        if l.contains("error") || l.contains("fail") || l.contains("fault")
            || l.contains("rejected") || l.contains("panic") || l.contains("not permitted") {
            return .bad
        }
        if l.contains("hit") || l.contains("ok") || l.contains("pass")
            || l.contains("success") || l.contains("formed") || l.contains("✔") {
            return .good
        }
        if l.contains("expected") || l.contains("inconclusive") || l.contains("clamped")
            || l.contains("⚠") || l.contains("no-op") || l.contains("inconclusive") {
            return .warn
        }
        return .output
    }

    /// Ink pressure, not hue. Commands and successes strike in fresh ink,
    /// ordinary output in body ink, warnings in worn ink, and failures in the
    /// red ribbon. `ConsoleView.row` adds the one non-colour cue (a red rule in
    /// the gutter) for the failing case so it still reads at a glance.
    static func color(for kind: Line.Kind) -> Color {
        switch kind {
        case .command: return Ink.strong          // fresh ribbon
        case .output:  return Ink.body            // body ink
        case .good:    return Ink.strong          // fresh ribbon
        case .warn:    return Ink.soft            // worn ribbon
        case .bad:     return Ink.ribbon          // red ribbon
        }
    }
}
