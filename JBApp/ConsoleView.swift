import SwiftUI

/// In-app terminal — same interpreter as SSH (`BuiltinShell`).
struct ConsoleView: View {
    @EnvironmentObject private var shell: ShellBridge
    @State private var input = ""
    @FocusState private var focused: Bool

    private struct Quick { let label: String; let cmd: String }

    private let quick: [Quick] = [
        Quick(label: "selftest",  cmd: "selftest"),
        Quick(label: "id",        cmd: "id"),
        Quick(label: "uname",     cmd: "uname -a"),
        Quick(label: "ent",       cmd: "ent"),
        Quick(label: "probe",     cmd: "probe"),
        Quick(label: "race",      cmd: "race 6 2 noCopy"),
        Quick(label: "jpeg",      cmd: "jpeg"),
        Quick(label: "madvprobe", cmd: "madvprobe 64"),
        Quick(label: "tracetail", cmd: "tracetail 20"),
    ]

    var body: some View {
        VStack(spacing: 0) {
            transcript
            quickRail
            inputBar
        }
    }
}

extension ConsoleView {

    private var transcript: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 3) {
                    Text(shell.banner)
                        .font(.type(10))
                        .foregroundColor(Lab.faint)
                        .padding(.bottom, 8)
                    ForEach(shell.lines) { line in
                        row(line).id(line.id)
                    }
                    if shell.isBusy {
                        HStack(spacing: 8) {
                            Caret()
                            Text("running…")
                                .font(.type(11))
                                .foregroundColor(Lab.muted)
                        }
                        .padding(.top, 6)
                    }
                    Color.clear.frame(height: 1).id("bottom")
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 12)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollDismissesKeyboard(.interactively)
            .background(Lab.codeBg)
            .onChange(of: shell.lines.count) { _, _ in
                withAnimation(.easeOut(duration: 0.15)) {
                    proxy.scrollTo("bottom", anchor: .bottom)
                }
            }
        }
    }

    @ViewBuilder
    private func row(_ line: ShellBridge.Line) -> some View {
        switch line.kind {
        case .command:
            HStack(alignment: .top, spacing: 8) {
                Text("$")
                    .font(.typeB(12))
                    .foregroundColor(Lab.accent)
                Text(line.text)
                    .font(.typeB(12))
                    .foregroundColor(Lab.text)
                    .textSelection(.enabled)
            }
            .padding(.top, 8)
        default:
            HStack(alignment: .top, spacing: 8) {
                RoundedRectangle(cornerRadius: 1)
                    .fill(line.kind == .bad ? Lab.danger : Color.clear)
                    .frame(width: 3)
                Text(line.text.isEmpty ? " " : line.text)
                    .font(.type(11))
                    .foregroundColor(ShellBridge.color(for: line.kind))
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var quickRail: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                QuickKey(title: "clear") { shell.clear() }
                ForEach(quick, id: \.cmd) { q in
                    QuickKey(title: q.label) { shell.run(q.cmd) }
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
        }
        .background(Lab.surface)
        .overlay(alignment: .top) {
            Rectangle().fill(Lab.border).frame(height: 1)
        }
    }

    private var inputBar: some View {
        VStack(spacing: 8) {
            HStack(spacing: 8) {
                Text("$")
                    .font(.typeB(14))
                    .foregroundColor(Lab.accent)
                TextField("command", text: $input)
                    .font(.type(13))
                    .foregroundColor(Lab.text)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .submitLabel(.go)
                    .focused($focused)
                    .onSubmit(submit)
                if input.isEmpty && !focused {
                    Caret(color: Lab.muted)
                }
            }
            .padding(.horizontal, 12)
            .frame(height: 44)
            .background(Lab.raised)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))

            HStack(spacing: 8) {
                QuickKey(title: "history ↑") {
                    if let prev = shell.previousCommand() { input = prev }
                }
                Key(title: "Run", glyph: "return", tone: .ink, wide: true,
                    enabled: !(shell.isBusy || input.isEmpty)) {
                    submit()
                }
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .background(Lab.bg)
    }

    private func submit() {
        let cmd = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cmd.isEmpty else { return }
        input = ""
        shell.run(cmd)
    }
}
