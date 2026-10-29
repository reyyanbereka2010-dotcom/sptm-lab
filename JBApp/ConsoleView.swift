import SwiftUI

/// The app's console: the SSH command surface, minus the socket.
///
/// Anything you can type over `ssh -p 2223` you can run here, because it is the
/// same interpreter behind the same entry point (`BuiltinShell.consoleOutput`).
/// That equivalence is the point — the UI cannot offer a command that behaves
/// differently from the one the lab scripts drive.
struct ConsoleView: View {
    @EnvironmentObject private var shell: ShellBridge
    @State private var input = ""
    @FocusState private var focused: Bool

    private struct Quick { let label: String; let cmd: String; let tint: Color }

    private let quick: [Quick] = [
        Quick(label: "selftest",  cmd: "selftest",     tint: Theme.accent),
        Quick(label: "id",        cmd: "id",           tint: Theme.muted),
        Quick(label: "uname",     cmd: "uname -a",     tint: Theme.muted),
        Quick(label: "ent",       cmd: "ent",          tint: Theme.muted),
        Quick(label: "probe",     cmd: "probe",        tint: Theme.info),
        Quick(label: "jpeg",      cmd: "jpeg",         tint: Theme.info),
        Quick(label: "madvprobe", cmd: "madvprobe 64", tint: Theme.warn),
        Quick(label: "tracetail", cmd: "tracetail 20", tint: Theme.muted),
    ]

    var body: some View {
        VStack(spacing: 0) {
            transcript
            quickBar
            inputBar
        }
        .background(Theme.bg)
        .navigationTitle("Console")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { shell.clear() } label: { Image(systemName: "trash") }
                    .tint(Theme.muted)
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button { shell.run("selftest") } label: {
                    Image(systemName: "checkmark.seal")
                }
                .tint(Theme.accent)
                .disabled(shell.isBusy)
            }
        }
    }
}

// MARK: - Body pieces

extension ConsoleView {

    private var transcript: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 1) {
                    Text(shell.banner)
                        .font(Theme.mono(10))
                        .foregroundColor(Theme.muted.opacity(0.75))
                        .padding(.bottom, 8)
                    ForEach(shell.lines) { line in
                        row(line).id(line.id)
                    }
                    if shell.isBusy {
                        HStack(spacing: 6) {
                            ProgressView().controlSize(.mini).tint(Theme.accent)
                            Text("running…")
                                .font(Theme.mono(10))
                                .foregroundColor(Theme.muted)
                        }
                        .padding(.top, 4)
                    }
                    Color.clear.frame(height: 1).id("bottom")
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 10)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollDismissesKeyboard(.interactively)
            .onChange(of: shell.lines.count) { _, _ in
                withAnimation(.easeOut(duration: 0.15)) {
                    proxy.scrollTo("bottom", anchor: .bottom)
                }
            }
        }
    }

    @ViewBuilder
    private func row(_ line: ShellBridge.Line) -> some View {
        if line.kind == .command {
            HStack(spacing: 5) {
                Text("❯")
                    .font(Theme.mono(11, weight: .bold))
                    .foregroundColor(Theme.accent)
                Text(line.text)
                    .font(Theme.mono(12, weight: .semibold))
                    .foregroundColor(Theme.accent)
                    .textSelection(.enabled)
            }
            .padding(.top, 8)
        } else {
            Text(line.text.isEmpty ? " " : line.text)
                .font(Theme.mono(11))
                .foregroundColor(ShellBridge.color(for: line.kind))
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var quickBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(quick, id: \.cmd) { q in
                    Chip(title: q.label, tint: q.tint) { shell.run(q.cmd) }
                }
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
        }
        .background(Theme.surface.opacity(0.6))
        .overlay(alignment: .top) { Divider().overlay(Theme.border) }
    }

    private var inputBar: some View {
        HStack(spacing: 8) {
            Text("❯")
                .font(Theme.mono(13, weight: .bold))
                .foregroundColor(Theme.accent)
            TextField("command", text: $input)
                .font(Theme.mono(13))
                .foregroundColor(Theme.text)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.go)
                .focused($focused)
                .onSubmit(submit)
            Button {
                if let prev = shell.previousCommand() { input = prev }
            } label: {
                Image(systemName: "arrow.up.to.line")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundColor(Theme.muted)
            }
            .buttonStyle(.plain)
            Button(action: submit) {
                Image(systemName: "arrow.up.circle.fill")
                    .font(.system(size: 26))
                    .foregroundColor(shell.isBusy || input.isEmpty
                                     ? Theme.muted.opacity(0.4) : Theme.accent)
            }
            .buttonStyle(.plain)
            .disabled(shell.isBusy || input.isEmpty)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .background(Theme.surfaceHi)
        .overlay(alignment: .top) { Divider().overlay(Theme.border) }
    }

    private func submit() {
        let cmd = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cmd.isEmpty else { return }
        input = ""
        shell.run(cmd)
    }
}

