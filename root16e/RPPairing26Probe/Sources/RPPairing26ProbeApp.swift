/**
 * [INPUT]: receives discovery state, automatic endpoint recommendations, identity fields, and pairing actions.
 * [OUTPUT]: provides the RPPairing26Probe application entry point and an automatic-first root view.
 * [POS]: owns app composition and user controls; PairingDiscovery discovers endpoints and PairingEngine
 *        owns pairing state and file lifecycle.
 */
import SwiftUI

@main
struct RPPairing26ProbeApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

private enum TargetMode: String, CaseIterable, Identifiable {
    case automatic = "Automatic"
    case local = "This iPhone"
    case wifi = "Nearby device"
    case manual = "Manual endpoint"

    var id: String { rawValue }
}

private struct ContentView: View {
    @StateObject private var engine = PairingEngine()
    @StateObject private var discovery = PairingDiscovery()
    @State private var mode: TargetMode = .automatic
    @State private var selectedTargetID = PairingTarget.localFallbackID
    @State private var advancedExpanded = false
    @State private var didStartAutomaticSetup = false
    @State private var showingPairingConfirmation = false

    var body: some View {
        NavigationStack {
            Form {
                automaticSetupSection

                Section("Pairing identity") {
                    TextField("Device label", text: $engine.hostname)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Text("The label is generated from this iPhone's name and can be changed if needed.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    TextField("Trust PIN (optional)", text: $engine.pin)
                        .keyboardType(.numberPad)
                        .textContentType(.oneTimeCode)
                }

                Section {
                    Button {
                        showingPairingConfirmation = true
                    } label: {
                        Label(engine.isRunning ? "Pairing…" : "Generate pairing file",
                              systemImage: engine.isRunning ? "hourglass" : "antenna.radiowaves.left.and.right")
                    }
                    .disabled(engine.isRunning || (mode == .wifi && selectedTargetID.isEmpty))

                    if let outputURL = engine.outputURL {
                        ShareLink(item: outputURL) {
                            Label("Export pairing file", systemImage: "square.and.arrow.up")
                        }
                        Button(role: .destructive) {
                            engine.reset()
                        } label: {
                            Label("Delete saved file", systemImage: "trash")
                        }
                    }
                }

                Section("Result") {
                    Text(engine.status)
                        .textSelection(.enabled)
                    if let outputURL = engine.outputURL {
                        Text(outputURL.lastPathComponent)
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                }

                Section("Advanced") {
                    DisclosureGroup("Connection overrides", isExpanded: $advancedExpanded) {
                        Picker("Target source", selection: $mode) {
                            ForEach(TargetMode.allCases) { mode in
                                Text(mode.rawValue).tag(mode)
                            }
                        }

                        if mode == .wifi {
                            wifiTargets
                        }

                        if mode == .local || mode == .manual {
                            endpointFields
                        }

                        if mode == .automatic {
                            Text("Automatic mode owns the endpoint. Open this section only to choose a different source.")
                                .font(.footnote)
                                .foregroundStyle(.secondary)
                        }
                    }
                }

                Section("How this works") {
                    Text("On launch, the app searches for Remote Pairing services, selects a resolved endpoint, and remembers the last endpoint it configured. If no service is visible, it prepares the LocalDevVPN endpoint automatically.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    Text("The self-connection route still requires LocalDevVPN to be enabled by the user. An ordinary app cannot silently create or approve a VPN profile. A companion iPhone or iPad can be selected automatically when it advertises Remote Pairing on the same network.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    Text("A generated key file without a completed authenticated exchange is rejected and is never saved.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("RPPairing File Generator")
            .onAppear {
                guard !didStartAutomaticSetup else { return }
                didStartAutomaticSetup = true
                discovery.start()
            }
            .onReceive(discovery.$recommendedTarget) { target in
                guard mode == .automatic else { return }
                applyAutomaticTarget(target)
            }
            .onChange(of: mode) { _, newMode in
                applyMode(newMode)
            }
            .onDisappear {
                discovery.stop()
            }
            .alert("Start Remote Pairing?", isPresented: $showingPairingConfirmation) {
                Button("Cancel", role: .cancel) { }
                Button("Start Pairing") {
                    engine.start()
                }
            } message: {
                Text("The app will present itself as \(engine.hostname) and connect to \(engine.endpointDescription). Keep the target unlocked and approve its real pairing request. No file is saved unless the authenticated exchange succeeds.")
            }
        }
    }

    private var automaticSetupSection: some View {
        Section("Automatic setup") {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: discovery.localDevVPNActive
                      ? "checkmark.shield.fill"
                      : "wand.and.stars")
                    .foregroundStyle(discovery.localDevVPNActive ? .green : Color.accentColor)
                VStack(alignment: .leading, spacing: 4) {
                    Text(discovery.automaticStatus)
                    Text("Selected endpoint: \(engine.endpointDescription)")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    Text(discovery.networkStatus)
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }

            Button {
                discovery.start()
            } label: {
                Label(discovery.isSearching ? "Restart automatic discovery" : "Refresh automatic setup",
                      systemImage: "arrow.clockwise")
            }

            Text(discovery.status)
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
    }

    private var wifiTargets: some View {
        Group {
            if discovery.targets.isEmpty {
                Text("No nearby endpoint has resolved yet. Keep the companion device unlocked on the same Wi-Fi network and refresh discovery.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            } else {
                ForEach(discovery.targets) { target in
                    Button {
                        selectedTargetID = target.id
                        engine.configure(target: target, source: "Selected \(target.serviceLabel)")
                    } label: {
                        HStack {
                            Image(systemName: selectedTargetID == target.id
                                  ? "checkmark.circle.fill"
                                  : "circle")
                            VStack(alignment: .leading) {
                                Text(target.name)
                                Text(target.serviceLabel)
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                                Text(target.endpoint)
                                    .font(.footnote)
                                    .foregroundStyle(.secondary)
                            }
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    @ViewBuilder
    private var endpointFields: some View {
        TextField("Host name or IPv4 address", text: $engine.host)
            .keyboardType(.URL)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
        TextField("Remote Pairing port", text: $engine.port)
            .keyboardType(.numberPad)
    }

    private func applyAutomaticTarget(_ target: PairingTarget) {
        selectedTargetID = target.id
        if target.isLocalFallback && !engine.isUsingLocalFallback {
            return
        }
        engine.configure(target: target, source: target.serviceLabel)
    }

    private func applyMode(_ newMode: TargetMode) {
        switch newMode {
        case .automatic:
            applyAutomaticTarget(discovery.recommendedTarget)
        case .local:
            engine.configureLocalFallback()
        case .wifi:
            discovery.start()
            if let target = discovery.targets.first {
                selectedTargetID = target.id
                engine.configure(target: target, source: "Nearby device")
            }
        case .manual:
            engine.statusForManualOverride()
        }
    }
}
