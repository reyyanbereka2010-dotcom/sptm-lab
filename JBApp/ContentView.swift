import SwiftUI
import UIKit

// MARK: - Root
//
// Four instruments instead of one scroll. The app is a kernel-research console,
// so the tabs mirror what you actually do: drive a campaign, type at the shell,
// read what has been established, inspect the device.

struct ContentView: View {
    @StateObject private var agent = Agent()
    @StateObject private var shell = ShellBridge()

    /// Tab selection is overridable at launch (`SPBY_TAB=0…3`) so each screen
    /// can be rendered and screenshotted from the host without tapping, which
    /// is how the UI gets tested rather than assumed. Defaults to Campaign.
    @State private var tab: Int = {
        guard let raw = ProcessInfo.processInfo.environment["SPBY_TAB"],
              let v = Int(raw), (0...3).contains(v) else { return 0 }
        return v
    }()

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { CampaignView(agent: agent) }
                .tabItem { Label("Campaign", systemImage: "bolt.horizontal.circle") }
                .tag(0)

            NavigationStack { ConsoleView() }
                .tabItem { Label("Console", systemImage: "terminal") }
                .tag(1)

            NavigationStack { FindingsView() }
                .tabItem { Label("Findings", systemImage: "doc.text.magnifyingglass") }
                .tag(2)

            NavigationStack { DeviceView(agent: agent) }
                .tabItem { Label("Device", systemImage: "cpu") }
                .tag(3)
        }
        .environmentObject(shell)
        .tint(Theme.accent)
        .preferredColorScheme(.dark)
    }
}

// MARK: - Device

struct DeviceView: View {
    @ObservedObject var agent: Agent
    @EnvironmentObject private var shell: ShellBridge

    var body: some View {
        ScrollView {
            VStack(spacing: 14) {
                Card(title: "Identity") {
                    VStack(spacing: 9) {
                        KVRow(key: "device", value: UIDevice.current.name, mono: true)
                        KVRow(key: "model", value: Self.machineID, mono: true)
                        KVRow(key: "host", value: UIDevice.current.systemVersion, mono: true)
                        KVRow(key: "proc uid", value: "\(getuid()) · euid \(geteuid())", mono: true)
                        KVRow(key: "gid", value: "\(getgid())", mono: true)
                    }
                }

                Card(title: "Probes",
                     subtitle: "runs on-device, prints to the Console tab") {
                    VStack(spacing: 8) {
                        HStack(spacing: 8) {
                            PillButton(title: "id") { shell.run("id") }
                            PillButton(title: "uid0") { shell.run("uid0") }
                            PillButton(title: "ent") { shell.run("ent") }
                        }
                        HStack(spacing: 8) {
                            PillButton(title: "uname -a") { shell.run("uname -a") }
                            PillButton(title: "ps") { shell.run("ps") }
                        }
                        PillButton(title: "selftest", systemImage: "checkmark.seal",
                                   kind: .primary) {
                            shell.run("selftest")
                        }
                        Text("selftest exercises the whole in-app command bridge and "
                             + "reports PASS/FAIL per command.")
                            .font(.system(size: 10))
                            .foregroundColor(Theme.muted.opacity(0.85))
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }

                Card(title: "Service") {
                    VStack(spacing: 9) {
                        HStack {
                            StatusDot(active: agent.sshRunning,
                                      label: agent.sshRunning
                                        ? "SSH listening :2223" : "SSH not running")
                            Spacer()
                        }
                        KVRow(key: "connect", value: "iproxy 2223 2223", mono: true)
                        KVRow(key: "shell", value: "ssh -p 2223 tester@localhost", mono: true)
                    }
                }

                Text("Runs entirely on this device · no host tooling required")
                    .font(.system(size: 10))
                    .foregroundColor(Theme.muted.opacity(0.55))
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity)
                    .padding(.top, 4)
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 28)
        }
        .background(Theme.bg)
        .navigationTitle("Device")
        .navigationBarTitleDisplayMode(.inline)
    }

    static var machineID: String {
        var sys = utsname()
        uname(&sys)
        return withUnsafeBytes(of: &sys.machine) { raw in
            String(cString: raw.baseAddress!.assumingMemoryBound(to: CChar.self))
        }
    }
}

