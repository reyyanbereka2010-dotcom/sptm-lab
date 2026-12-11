/**
 * [INPUT]: receives an automatically selected or manually entered target and host label.
 * [OUTPUT]: publishes configuration, progress, the last error, and a protected pairing-file URL.
 * [POS]: is the single owner of pairing configuration, the background call, and the Application
 *        Support file. It does not discover services or configure a VPN.
 */
import Combine
import Foundation
import UIKit

@MainActor
final class PairingEngine: ObservableObject {
    private enum DefaultsKey {
        static let host = "RPPairing26Probe.lastHost"
        static let port = "RPPairing26Probe.lastPort"
        static let hostname = "RPPairing26Probe.hostLabel"
    }

    @Published var host: String
    @Published var port: String
    @Published var hostname: String
    @Published var pin = ""
    @Published private(set) var configurationSource: String
    @Published private(set) var status = "Ready. Automatic setup will select an endpoint."
    @Published private(set) var outputURL: URL?
    @Published private(set) var isRunning = false

    private let outputName = "remote-pairing.plist"

    init() {
        let defaults = UserDefaults.standard
        host = defaults.string(forKey: DefaultsKey.host) ?? PairingTarget.localFallback.host
        port = defaults.string(forKey: DefaultsKey.port) ?? String(PairingTarget.localFallback.port)
        hostname = defaults.string(forKey: DefaultsKey.hostname) ?? Self.defaultHostname
        configurationSource = defaults.string(forKey: "RPPairing26Probe.configurationSource") ?? "LocalDevVPN fallback"
        outputURL = existingOutputURL()
    }

    var endpointDescription: String {
        guard !host.isEmpty, !port.isEmpty else { return "Not configured" }
        return "\(host):\(port)"
    }

    var isUsingLocalFallback: Bool {
        host == PairingTarget.localFallback.host &&
        port == String(PairingTarget.localFallback.port)
    }

    func configure(target: PairingTarget, source: String? = nil) {
        guard !isRunning else { return }
        host = target.host
        port = String(target.port)
        configurationSource = source ?? target.serviceLabel
        persistConfiguration()
        status = "Configured automatically for \(target.endpoint)."
    }

    func configureLocalFallback() {
        configure(target: .localFallback, source: "LocalDevVPN fallback")
    }

    func statusForManualOverride() {
        guard !isRunning else { return }
        configurationSource = "Manual override"
        persistConfiguration()
        status = "Manual endpoint override ready."
    }

    private static var defaultHostname: String {
        let raw = UIDevice.current.name.trimmingCharacters(in: .whitespacesAndNewlines)
        let base = raw.isEmpty ? "This-iPhone" : raw
        let sanitized = base.map { character -> String in
            character.isLetter || character.isNumber ? String(character) : "-"
        }.joined()
        let compact = sanitized.replacingOccurrences(of: "--+", with: "-", options: .regularExpression)
        return String((compact.isEmpty ? "This-iPhone" : compact).prefix(80)) + "-Pairing"
    }

    func start() {
        guard !isRunning else { return }
        persistConfiguration()
        guard let portValue = UInt16(port), portValue != 0 else {
            status = "Enter a TCP port from 1 through 65535."
            return
        }
        guard !host.isEmpty, host.utf8.count < 253 else {
            status = "Enter a target host name or address."
            return
        }
        guard !hostname.isEmpty, hostname.utf8.count < 240 else {
            status = "Enter a short non-empty host label."
            return
        }

        let output = outputFileURL()
        try? FileManager.default.removeItem(at: output)
        outputURL = nil
        isRunning = true
        status = "Connecting to \(host):\(portValue) (\(configurationSource)). No file is saved until the peer identity is complete."

        let host = self.host
        let hostname = self.hostname
        let pin = self.pin
        let outputPath = output.path
        let probe = Task.detached(priority: .userInitiated) { () -> (Int32, String) in
            var errorBuffer = [CChar](repeating: 0, count: 1024)
            let success = errorBuffer.withUnsafeMutableBufferPointer { buffer in
                host.withCString { hostCString in
                    hostname.withCString { hostnameCString in
                        pin.withCString { pinCString in
                            outputPath.withCString { outputCString in
                                pp26_pair_network_host_with_pin(hostCString,
                                                                portValue,
                                                                hostnameCString,
                                                                pinCString,
                                                                outputCString,
                                                                buffer.baseAddress,
                                                                buffer.count)
                            }
                        }
                    }
                }
            }
            return (success, String(cString: errorBuffer))
        }
        Task { @MainActor [weak self] in
            let (success, message) = await probe.value
            guard let self else { return }
            self.isRunning = false
            if success == 1 {
                try? FileManager.default.setAttributes(
                    [.protectionKey: FileProtectionType.complete],
                    ofItemAtPath: output.path
                )
                self.outputURL = output
                self.status = "Pairing completed and the file was saved. Verify it with the consumer before replacing an existing file."
            } else {
                try? FileManager.default.removeItem(at: output)
                self.outputURL = nil
                self.status = self.userFacingError(message)
            }
        }
    }

    func reset() {
        let output = outputFileURL()
        try? FileManager.default.removeItem(at: output)
        outputURL = nil
        status = "Saved file deleted. No pairing credentials remain in this app container."
    }

    private func existingOutputURL() -> URL? {
        let output = outputFileURL()
        return FileManager.default.fileExists(atPath: output.path) ? output : nil
    }

    private func outputFileURL() -> URL {
        let directory = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("RPPairing26Probe", isDirectory: true)
        try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try? FileManager.default.setAttributes(
            [.protectionKey: FileProtectionType.complete],
            ofItemAtPath: directory.path
        )
        return directory.appendingPathComponent(outputName)
    }

    private func persistConfiguration() {
        let defaults = UserDefaults.standard
        defaults.set(host, forKey: DefaultsKey.host)
        defaults.set(port, forKey: DefaultsKey.port)
        defaults.set(hostname, forKey: DefaultsKey.hostname)
        defaults.set(configurationSource, forKey: "RPPairing26Probe.configurationSource")
    }

    private func userFacingError(_ message: String) -> String {
        guard !message.isEmpty else {
            return "Pairing failed before the iOS endpoint completed the exchange."
        }
        if message.localizedCaseInsensitiveContains("connection reset") {
            return "The endpoint closed the iOS Remote Pairing session. Keep the target unlocked, confirm LocalDevVPN or the shared Wi-Fi path, accept pairing consent, and try again. Details: \(message)"
        }
        if message.localizedCaseInsensitiveContains("connection refused") {
            return "The selected Remote Pairing endpoint refused the connection. Refresh automatic setup and confirm the target service is active. Details: \(message)"
        }
        return message
    }
}
