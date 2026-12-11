import SwiftUI
import UIKit

/// Stage flow + race campaigns, typed onto sheets.
///
/// Everything here was already in the app; what changed is the treatment. State
/// lives on labelled sheets, the race is configurable with keycaps instead of a
/// segmented control, and anything destructive is printed in red ribbon — the
/// only colour the two-colour ribbon can add, so red always means "this bites".
struct CampaignView: View {
    @ObservedObject var agent: Agent
    @EnvironmentObject private var shell: ShellBridge
    @State private var raceMode = "noCopy"
    @State private var iterations = 6
    @State private var rounds = 2
    @State private var showAVE = false

    private let modes = ["noCopy", "metal", "classic"]

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                logSheet(agent.log)
                hero
                actionSheet
                probeSheet
                raceSheet
                aveSheet
                serviceSheet
            }
            .padding(.horizontal, 14)
            .padding(.top, 14)
            .padding(.bottom, 24)
        }
    }

    private var hero: some View {
        Sheet(title: "Workstation", caption: agent.status) {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 10) {
                    Stamp(text: agent.rootElevated ? "uid 0" : "uid 501",
                          color: agent.rootElevated ? Ink.ribbon : Ink.strong)
                    Spacer()
                    Text("iOS 27.0.1")
                        .font(.typeB(11)).tracking(1)
                        .foregroundColor(Ink.strong)
                        .padding(.horizontal, 8).padding(.vertical, 3)
                        .overlay(Rectangle().stroke(Ink.strong, lineWidth: 1))
                }
                VStack(spacing: 6) {
                    SpecRow(label: "device", value: UIDevice.current.name)
                    SpecRow(label: "model",  value: "iPhone14,6")
                    SpecRow(label: "host",   value: UIDevice.current.systemVersion)
                }
                Rectangle().fill(Ink.rule).frame(height: 1)
                HStack(spacing: 18) {
                    MarkBadge(on: agent.hitCount > 0, label: "hit",
                              detail: agent.hitCount > 0 ? "x\(agent.hitCount)" : nil)
                    MarkBadge(on: agent.rootElevated, label: "uid0")
                    MarkBadge(on: agent.aveBoundaryConfirmed, label: "ave")
                }
            }
        }
    }

    private func logSheet(_ log: String) -> some View {
        let lines = log.isEmpty ? 0 : log.split(separator: "\n", omittingEmptySubsequences: false).count
        return Sheet(
            title: "Journal",
            caption: log.isEmpty
                ? "Waiting for events · also written to Documents/spby_journal.log"
                : "\(lines) lines · selectable · mirrored from agent, SSH, and console",
            trailing: AnyView(copyLogButton(log))
        ) {
            ScrollView {
                Text(log.isEmpty ? "(no log lines yet)" : log)
                    .font(.type(10))
                    .foregroundColor(log.isEmpty ? Lab.faint : Lab.muted)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(minHeight: 120, maxHeight: 280)
        }
    }

    private func copyLogButton(_ log: String) -> some View {
        CopyLogControl(text: log)
    }

    private var actionSheet: some View {
        Sheet(title: "Stage sequence", caption: "the release → race → fire chain") {
            VStack(spacing: 9) {
                Key(title: agent.isRunning ? "Running…" : "Jailbreak",
                    glyph: "bolt.fill", tone: .ink, wide: true,
                    enabled: !agent.isRunning) {
                    agent.jailbreak()
                }
                HStack(spacing: 9) {
                    Key(title: "Self-test", glyph: "checkmark.seal", wide: true) {
                        shell.run("selftest")
                    }
                    Key(title: "Probe IOKit", glyph: "magnifyingglass", wide: true) {
                        shell.run("probe")
                    }
                }
            }
        }
    }

    // MARK: - Standalone probe suite (run without Mac)
    //
    // These run the same BuiltinShell commands that SSH drives, but from a tap.
    // Output appears on the Console tab.  New leads from 2026-11-05:
    //   iosleak6 — IOSurface sel 6 surface creation (confirmed reachable, no ptr leak)
    //   sel13    — IOSurface info getter (kr=0 with zero input)
    //   chain    — decmpfs → lpheic CVE chain (CVE-2026-113910 + 112621)
    //   ipcfuzz  — IPC notify table stress (112507 Site-2)
    private var probeSheet: some View {
        Sheet(title: "Probes (no Mac)", caption: "output → Console tab") {
            VStack(spacing: 9) {
                HStack(spacing: 9) {
                    Key(title: "IOSurface", glyph: "square.3.layers.3d", wide: true) {
                        shell.run("iospin 0 15 5")
                    }
                    Key(title: "IOKit full", glyph: "magnifyingglass", wide: true) {
                        shell.run("probe")
                    }
                }
                HStack(spacing: 9) {
                    Key(title: "decmpfs chain", glyph: "link.circle", wide: true) {
                        shell.run("chain quick-noheic")
                    }
                    Key(title: "IPC race", glyph: "cpu", wide: true) {
                        shell.run("ipcfuzz 10000 4")
                    }
                }
                HStack(spacing: 9) {
                    Key(title: "NECP probe", glyph: "network", wide: true) {
                        shell.run("necpfuzz")
                    }
                    Key(title: "Five-track", glyph: "arrow.right.circle", wide: true) {
                        shell.run("fivetrack")
                    }
                }
                Key(title: "IPC long (8 min)", glyph: "timer", wide: true) {
                    shell.run("ipclong 8 40000 6")
                }
            }
        }
    }

    private var raceSheet: some View {
        Sheet(title: "§4B / §4C race", caption: "stale DART mapping vs page retype") {
            VStack(spacing: 12) {
                // Ribbon-lever for the fire path: three keycaps, the chosen one struck.
                HStack(spacing: 6) {
                    ForEach(modes, id: \.self) { m in
                        Button {
                            Haptics.clack()
                            raceMode = m
                        } label: {
                            Text(m.uppercased())
                                .font(.typeB(11))
                                .foregroundColor(raceMode == m ? Paper.sheet : Ink.body)
                                .frame(maxWidth: .infinity)
                                .frame(height: 30)
                        }
                        .buttonStyle(KeyStyle(face: raceMode == m ? Ink.strong : Paper.deep,
                                              enabled: true))
                    }
                }

                HStack(spacing: 12) {
                    counter("trials", binding: $iterations)
                    counter("rounds", binding: $rounds)
                }

                Key(title: agent.isRacing ? "Racing…" : "Run race",
                    glyph: "arrow.triangle.2.circlepath",
                    tone: agent.isRacing ? .plain : .ink, wide: true,
                    enabled: !agent.isRacing) {
                    agent.runSPTMRace(mode: raceMode,
                                      iterations: iterations,
                                      rounds: rounds)
                }

                Text("noCopy releases the frame with munmap and fires through the "
                     + "surviving AGX mapping — the arm that completes on this "
                     + "build. metal and classic are controls.")
                    .font(.type(10)).foregroundColor(Ink.soft)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private func counter(_ label: String, binding: Binding<Int>) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label.uppercased())
                .font(.typeB(10)).tracking(1).foregroundColor(Ink.soft)
            HStack(spacing: 6) {
                miniKey("−") { binding.wrappedValue = max(1, binding.wrappedValue - 1) }
                Text("\(binding.wrappedValue)")
                    .font(.typeB(16)).foregroundColor(Ink.strong)
                    .frame(maxWidth: .infinity)
                miniKey("+") { binding.wrappedValue = min(64, binding.wrappedValue + 1) }
            }
        }
        .padding(7)
        .background(Paper.deep)
        .overlay(Rectangle().stroke(Ink.rule, lineWidth: 1))
    }

    private func miniKey(_ s: String, _ action: @escaping () -> Void) -> some View {
        Button {
            Haptics.clack()
            action()
        } label: {
            Text(s).font(.typeB(15)).foregroundColor(Ink.body)
                .frame(width: 30, height: 28)
        }
        .buttonStyle(KeyStyle(face: Paper.sheet, enabled: true))
    }

    private var aveSheet: some View {
        Sheet(title: "AVE boundary",
              caption: agent.aveBoundaryConfirmed ? "N=16463 confirmed clean" : "not probed") {
            VStack(alignment: .leading, spacing: 10) {
                Key(title: "Probe N=16463", glyph: "waveform.path.ecg", wide: true) {
                    agent.aveNScan(n: 16463)
                }

                Button {
                    Haptics.clack()
                    showAVE.toggle()
                } label: {
                    HStack(spacing: 7) {
                        Text(showAVE ? "[−]" : "[+]")
                            .font(.typeB(11)).foregroundColor(Ink.ribbon)
                        Text("DESTRUCTIVE N SCAN")
                            .font(.typeB(11)).tracking(1).foregroundColor(Ink.ribbon)
                        Spacer()
                    }
                }
                .buttonStyle(.plain)

                if showAVE {
                    VStack(alignment: .leading, spacing: 10) {
                        Text("Tap lowest → highest until the device reboots. "
                             + "Each tap fires once and is not reversible.")
                            .font(.type(10)).foregroundColor(Ink.soft)
                            .fixedSize(horizontal: false, vertical: true)
                        ForEach([[4096, 6144, 8192, 10240],
                                 [12288, 14336, 16464, 32768],
                                 [65536, 131072, 262144, 524288]], id: \.self) { row in
                            HStack(spacing: 6) {
                                ForEach(row, id: \.self) { n in
                                    Key(title: "\(n)", tone: .red, wide: true) {
                                        agent.aveNScan(n: Int64(n))
                                    }
                                }
                            }
                        }
                        Key(title: "Spray x32 N=16464", tone: .red, wide: true) {
                            agent.aveSprayFire(sprayCount: 32, n: 16464)
                        }
                    }
                }
            }
        }
    }

    private var serviceSheet: some View {
        let ip = Agent.wifiAddress() ?? "<phone-ip>"
        return Sheet(title: "Service", caption: "the socket the lab drives") {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 10) {
                    MarkBadge(on: agent.sshRunning, label: "SSH",
                              detail: agent.sshRunning ? ":\(Agent.sshPort)" : "down")
                    MarkBadge(on: agent.isServing, label: "SPTM",
                              detail: agent.isServing ? ":\(Agent.defaultPort)" : "down")
                    Spacer()
                    Text("x\(agent.tweakCount)")
                        .font(.type(11)).foregroundColor(Ink.soft)
                }
                SpecRow(label: "phone ip", value: ip)
                SpecRow(label: "proxy",    value: "iproxy \(Agent.sshPort) \(Agent.sshPort)")
                SpecRow(label: "shell",    value: "ssh -p \(Agent.sshPort) spby@\(ip)")
                SpecRow(label: "remote",   value: "python3 lab/spby_remote.py --host \(ip) run id")
            }
        }
    }
}
