import SwiftUI
import UIKit

// MARK: - Root shell
//
// Four tabs, selectable at launch via SPBY_TAB=0…3 for screenshots and automation.
// Header shows live service state; Device tab exposes copyable JSON for agents.

struct ContentView: View {
    @StateObject private var agent = Agent()
    @StateObject private var shell = ShellBridge()

    private struct Page: Identifiable {
        let id: Int
        let title: String
        let icon: String
    }

    private static let pages: [Page] = [
        Page(id: 0, title: "Campaign", icon: "bolt.circle.fill"),
        Page(id: 1, title: "Console", icon: "terminal.fill"),
        Page(id: 2, title: "Findings", icon: "doc.text.magnifyingglass"),
        Page(id: 3, title: "Device", icon: "cpu.fill"),
    ]

    @State private var tab: Int = {
        guard let raw = ProcessInfo.processInfo.environment["SPBY_TAB"],
              let v = Int(raw), (0...3).contains(v) else { return 0 }
        return v
    }()

    var body: some View {
        VStack(spacing: 0) {
            header
            Group {
                switch tab {
                case 0: CampaignView(agent: agent)
                case 1: ConsoleView()
                case 2: FindingsView()
                default: DeviceView(agent: agent)
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            tabBar
        }
        .background(Lab.bg.ignoresSafeArea())
        .environmentObject(shell)
        .preferredColorScheme(.dark)
        .onAppear {
            if ProcessInfo.processInfo.arguments.contains("-startHelper")
                || ProcessInfo.processInfo.arguments.contains("-starthelper") {
                agent.start()
            }
            if ProcessInfo.processInfo.arguments.contains("-decmpfs") {
                DispatchQueue.global(qos: .userInitiated).async {
                    _ = DecmpfsSweep.sweep()
                }
            }
        }
    }

    private var header: some View {
        HStack(alignment: .center, spacing: 10) {
            Text("SPBY")
                .font(.ui(15, weight: .bold))
                .foregroundColor(Lab.text)
            if let ip = Agent.wifiAddress() {
                Text(ip)
                    .font(.type(11))
                    .foregroundColor(Lab.muted)
            }
            Spacer()
            HStack(spacing: 5) {
                StatusPill(label: "SSH", value: agent.sshRunning ? ":\(Agent.sshPort)" : "off",
                           tone: agent.sshRunning ? Lab.ok : Lab.faint)
                StatusPill(label: "UID", value: "\(getuid())",
                           tone: agent.rootElevated ? Lab.ok : Lab.muted)
                if agent.hitCount > 0 {
                    StatusPill(label: "HIT", value: "×\(agent.hitCount)", tone: Lab.warn)
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
        .background(Lab.raised)
        .overlay(alignment: .bottom) {
            Rectangle().fill(Lab.border).frame(height: 1)
        }
    }

    private var tabBar: some View {
        HStack(spacing: 4) {
            ForEach(Self.pages) { page in
                Button {
                    Haptics.clack()
                    tab = page.id
                } label: {
                    VStack(spacing: 4) {
                        Image(systemName: page.icon)
                            .font(.system(size: 18, weight: tab == page.id ? .semibold : .regular))
                        Text(page.title)
                            .font(.ui(10, weight: tab == page.id ? .semibold : .regular))
                    }
                    .foregroundColor(tab == page.id ? Lab.accent : Lab.muted)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 8)
                    .background(tab == page.id ? Lab.surface : Color.clear)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.horizontal, 8)
        .padding(.top, 6)
        .padding(.bottom, 10)
        .background(Lab.raised)
        .overlay(alignment: .top) {
            Rectangle().fill(Lab.border).frame(height: 1)
        }
    }
}

// MARK: - Device

struct DeviceView: View {
    @ObservedObject var agent: Agent
    @EnvironmentObject private var shell: ShellBridge

    var body: some View {
        ScrollView {
            VStack(spacing: 14) {
                Sheet(title: "Agent snapshot", caption: "Copy for scripts, logs, or AI context") {
                    JSONBlock(title: "spby.agent.v1", json: AgentSnapshot.json(agent: agent))
                }

                Sheet(title: "Identity") {
                    VStack(spacing: 8) {
                        SpecRow(label: "device", value: UIDevice.current.name)
                        SpecRow(label: "machine", value: Self.machineID)
                        SpecRow(label: "ios", value: UIDevice.current.systemVersion)
                        SpecRow(label: "uid", value: "\(getuid()) · euid \(geteuid())")
                        SpecRow(label: "gid", value: "\(getgid())")
                    }
                }

                Sheet(title: "Remote access", caption: "Same surface as lab/spby_remote.py") {
                    VStack(spacing: 12) {
                        CopyRow(label: "SSH (Wi‑Fi)", value: "ssh -p \(Agent.sshPort) spby@<PHONE_IP>")
                        CopyRow(label: "USB tunnel", value: "iproxy \(Agent.sshPort) \(Agent.sshPort) -u <UDID>")
                        CopyRow(label: "SPTM host", value: "python3 sptm_jb.py --app-host <PHONE_IP>")
                        CopyRow(label: "UI tab", value: "SPBY_TAB=0  # campaign · 1 console · 2 findings · 3 device")
                    }
                }

                Sheet(title: "Quick probes", caption: "Output appears on Console tab") {
                    VStack(spacing: 8) {
                        HStack(spacing: 8) {
                            Key(title: "id", wide: true) { shell.run("id") }
                            Key(title: "ent", wide: true) { shell.run("ent") }
                            Key(title: "probe", wide: true) { shell.run("probe") }
                        }
                        Key(title: "Run selftest", glyph: "checkmark.seal", tone: .ink, wide: true) {
                            shell.run("selftest")
                        }
                    }
                }
            }
            .padding(.horizontal, 14)
            .padding(.top, 12)
            .padding(.bottom, 24)
        }
    }

    static var machineID: String {
        var sys = utsname()
        uname(&sys)
        return withUnsafeBytes(of: &sys.machine) { raw in
            String(cString: raw.baseAddress!.assumingMemoryBound(to: CChar.self))
        }
    }
}
