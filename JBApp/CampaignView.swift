import SwiftUI
import UIKit

/// Stage flow + race campaigns. Everything here was already in the app; what
/// changed is that state lives in labelled instruments instead of one long
/// scroll, and the race is configurable rather than a single fixed button.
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
            VStack(spacing: 14) {
                hero
                if !agent.log.isEmpty { logCard(agent.log) }
                actionCard
                raceCard
                aveCard
                sshCard
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 28)
        }
        .background(Theme.bg)
        .navigationTitle("Campaign")
        .navigationBarTitleDisplayMode(.inline)
    }

    private var hero: some View {
        Card {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 10) {
                    ZStack {
                        Circle().fill(Theme.accentGradient)
                            .frame(width: 38, height: 38)
                            .shadow(color: Theme.accent.opacity(0.35), radius: 10, y: 3)
                        Circle().fill(Color.white.opacity(0.92))
                            .frame(width: 11, height: 11)
                    }
                    VStack(alignment: .leading, spacing: 1) {
                        Text("SPBY")
                            .font(.system(size: 20, weight: .bold, design: .rounded))
                            .foregroundColor(Theme.text)
                        Text(agent.status)
                            .font(.system(size: 11))
                            .foregroundColor(Theme.muted)
                            .lineLimit(1)
                    }
                    Spacer()
                    Text("27.0.1")
                        .font(Theme.mono(10, weight: .medium))
                        .foregroundColor(Theme.accent.opacity(0.9))
                        .padding(.horizontal, 7)
                        .padding(.vertical, 3)
                        .background(Theme.accent.opacity(0.12))
                        .clipShape(Capsule())
                }
                Divider().overlay(Theme.border)
                HStack(spacing: 18) {
                    StatusDot(active: agent.hitCount > 0, label: "hit",
                              detail: agent.hitCount > 0 ? "x\(agent.hitCount)" : nil)
                    StatusDot(active: agent.rootElevated, color: Theme.warn, label: "uid0")
                    StatusDot(active: agent.aveBoundaryConfirmed,
                              color: Theme.warn, label: "ave")
                }
            }
        }
    }

    private func logCard(_ log: String) -> some View {
        Card(title: "Run log") {
            ScrollView {
                Text(log)
                    .font(Theme.mono(10))
                    .foregroundColor(Color(white: 0.74))
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(maxHeight: 170)
        }
    }
}

// MARK: - Cards

extension CampaignView {

    private var actionCard: some View {
        Card(title: "Stage sequence") {
            VStack(spacing: 10) {
                PillButton(title: agent.isRunning ? "Running…" : "Jailbreak",
                           systemImage: "bolt.fill",
                           kind: .primary,
                           enabled: !agent.isRunning) {
                    agent.jailbreak()
                }
                HStack(spacing: 8) {
                    PillButton(title: "Self-test",
                               systemImage: "checkmark.seal") {
                        shell.run("selftest")
                    }
                    PillButton(title: "Probe IOKit",
                               systemImage: "magnifyingglass") {
                        shell.run("probe")
                    }
                }
            }
        }
    }

    private var raceCard: some View {
        Card(title: "§4B / §4C race",
             subtitle: "stale DART mapping vs page retype") {
            VStack(spacing: 10) {
                Picker("Fire path", selection: $raceMode) {
                    ForEach(modes, id: \.self) { m in Text(m).tag(m) }
                }
                .pickerStyle(.segmented)

                HStack(spacing: 14) {
                    counter("trials", binding: $iterations)
                    counter("rounds", binding: $rounds)
                }

                PillButton(title: agent.isRacing ? "Racing…" : "Run race",
                           systemImage: "arrow.triangle.2.circlepath",
                           kind: agent.isRacing ? .secondary : .warn,
                           enabled: !agent.isRacing) {
                    agent.runSPTMRace(mode: raceMode,
                                      iterations: iterations,
                                      rounds: rounds)
                }

                Text("noCopy releases the frame with munmap and fires through the "
                     + "surviving AGX mapping — the arm that completes on this "
                     + "build. metal and classic are controls.")
                    .font(.system(size: 10))
                    .foregroundColor(Theme.muted.opacity(0.85))
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private func counter(_ label: String, binding: Binding<Int>) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label.uppercased())
                .font(.system(size: 9, weight: .semibold))
                .foregroundColor(Theme.muted)
            HStack(spacing: 2) {
                Text("\(binding.wrappedValue)")
                    .font(Theme.mono(15, weight: .semibold))
                    .foregroundColor(Theme.text)
                Spacer()
                Stepper("", value: binding, in: 1...64)
                    .labelsHidden()
                    .scaleEffect(0.85)
            }
        }
        .padding(8)
        .background(Theme.surfaceHi)
        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
    }

    private var aveCard: some View {
        Card(title: "AVE boundary",
             subtitle: agent.aveBoundaryConfirmed ? "N=16463 confirmed clean" : "not probed") {
            VStack(spacing: 10) {
                PillButton(title: "Probe N=16463",
                           systemImage: "waveform.path.ecg") {
                    agent.aveNScan(n: 16463)
                }
                DisclosureGroup(isExpanded: $showAVE) {
                    VStack(spacing: 8) {
                        Text("Tap lowest → highest until the device reboots. "
                             + "Each tap fires once and is not reversible.")
                            .font(.system(size: 10))
                            .foregroundColor(Theme.muted)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        ForEach([[4096, 6144, 8192, 10240],
                                 [12288, 14336, 16464, 32768],
                                 [65536, 131072, 262144, 524288]], id: \.self) { row in
                            HStack(spacing: 6) {
                                ForEach(row, id: \.self) { n in
                                    PillButton(title: "\(n)", kind: .danger) {
                                        agent.aveNScan(n: Int64(n))
                                    }
                                }
                            }
                        }
                        PillButton(title: "Spray x32 N=16464", kind: .danger) {
                            agent.aveSprayFire(sprayCount: 32, n: 16464)
                        }
                    }
                    .padding(.top, 8)
                } label: {
                    Text("Destructive N scan")
                        .font(.system(size: 11, weight: .medium))
                        .foregroundColor(Theme.bad.opacity(0.9))
                }
            }
        }
    }

    private var sshCard: some View {
        Card(title: "Service") {
            VStack(spacing: 10) {
                HStack(spacing: 8) {
                    StatusDot(active: agent.sshRunning,
                              label: agent.sshRunning ? "SSH :2223" : "SSH down")
                    Spacer()
                    Toggle("", isOn: $agent.wantTweaks)
                        .labelsHidden()
                        .tint(Theme.accent)
                        .scaleEffect(0.85)
                    Text("tweaks \(agent.tweakCount)")
                        .font(Theme.mono(10))
                        .foregroundColor(Theme.muted)
                }
                Text("iproxy 2223 2223 · ssh -p 2223 tester@localhost")
                    .font(Theme.mono(9))
                    .foregroundColor(Theme.muted.opacity(0.7))
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }
}

