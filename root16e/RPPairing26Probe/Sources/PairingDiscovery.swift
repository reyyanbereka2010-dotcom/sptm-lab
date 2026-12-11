/**
 * [INPUT]: observes Bonjour services, the active network path, and local utun interfaces.
 * [OUTPUT]: publishes resolved targets, an automatic target recommendation, and network state.
 * [POS]: is the configuration boundary for local and companion endpoints. It does not
 *        perform pairing and it does not create a VPN or tunnel.
 */
import Combine
import Darwin
import Foundation
import Network

struct PairingTarget: Identifiable, Equatable {
    static let localFallbackID = "local-dev-vpn-fallback"

    static let localFallback = PairingTarget(
        id: localFallbackID,
        name: "This iPhone",
        host: "10.7.0.1",
        port: 49152,
        serviceType: "local-dev-vpn"
    )

    let id: String
    let name: String
    let host: String
    let port: Int
    let serviceType: String

    var endpoint: String {
        host.contains(":") && !host.hasPrefix("[")
            ? "[\(host)]:\(port)"
            : "\(host):\(port)"
    }

    var serviceLabel: String {
        if id == Self.localFallbackID {
            return "LocalDevVPN fallback"
        }
        return serviceType.contains("manual-pairing") ? "Manual pairing" : "Remote Pairing"
    }

    var isLocalFallback: Bool {
        id == Self.localFallbackID
    }
}

final class PairingDiscovery: NSObject, ObservableObject {
    @Published private(set) var targets: [PairingTarget] = []
    @Published private(set) var recommendedTarget = PairingTarget.localFallback
    @Published private(set) var status = "Automatic setup has not started."
    @Published private(set) var automaticStatus = "Ready to discover a pairing endpoint."
    @Published private(set) var networkStatus = "Network state is unknown."
    @Published private(set) var localDevVPNActive = false
    @Published private(set) var isSearching = false

    private let remoteBrowser = NetServiceBrowser()
    private let manualBrowser = NetServiceBrowser()
    private let pathQueue = DispatchQueue(label: "dev.sptmlab.rppairing26.network")
    private var services: [String: NetService] = [:]
    private var resolvedTargets: [String: PairingTarget] = [:]
    private var pathMonitor: NWPathMonitor?
    private var localServiceBrowser: NWBrowser?
    private var localServiceConnections: [String: NWConnection] = [:]

    override init() {
        super.init()
        remoteBrowser.delegate = self
        remoteBrowser.includesPeerToPeer = true
        manualBrowser.delegate = self
        manualBrowser.includesPeerToPeer = true
    }

    func start() {
        remoteBrowser.stop()
        manualBrowser.stop()
        services.values.forEach { $0.stop() }
        services.removeAll()
        resolvedTargets.removeAll()
        targets = []
        recommendedTarget = .localFallback
        isSearching = true
        refreshLocalNetworkState()
        startPathMonitor()
        startLocalEndpointBrowser()
        status = "Searching for Remote Pairing services…"
        automaticStatus = "Using the LocalDevVPN fallback while searching for a live endpoint."
        remoteBrowser.searchForServices(ofType: "_remotepairing._tcp.", inDomain: "local.")
        manualBrowser.searchForServices(ofType: "_remotepairing-manual-pairing._tcp.", inDomain: "local.")
    }

    func stop() {
        remoteBrowser.stop()
        manualBrowser.stop()
        pathMonitor?.cancel()
        pathMonitor = nil
        stopLocalEndpointBrowser()
        services.values.forEach { $0.stop() }
        services.removeAll()
        isSearching = false
        status = targets.isEmpty ? "Wi-Fi discovery stopped." : "Showing the last discovered targets."
    }

    private func key(for service: NetService) -> String {
        "\(service.name)|\(service.type)|\(service.domain)"
    }

    private func publishTargets() {
        targets = resolvedTargets.values.sorted {
            if $0.name == $1.name {
                return $0.endpoint < $1.endpoint
            }
            return $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending
        }
        refreshRecommendation()
        if targets.isEmpty {
            status = "No live companion endpoint has resolved. The local fallback remains ready."
        } else {
            status = "Found \(targets.count) live pairing target\(targets.count == 1 ? "" : "s")."
        }
    }

    private func refreshRecommendation() {
        let candidate = resolvedTargets.values.sorted { lhs, rhs in
            recommendationRank(lhs) < recommendationRank(rhs)
        }.first

        if let candidate {
            recommendedTarget = candidate
            automaticStatus = "Auto-selected \(candidate.name) at \(candidate.endpoint)."
        } else if localDevVPNActive {
            recommendedTarget = .localFallback
            automaticStatus = "LocalDevVPN detected. Using \(PairingTarget.localFallback.endpoint)."
        } else {
            recommendedTarget = .localFallback
            automaticStatus = "No live service found. Ready to try \(PairingTarget.localFallback.endpoint)."
        }
    }

    private func recommendationRank(_ target: PairingTarget) -> Int {
        if target.host == PairingTarget.localFallback.host {
            return 0
        }
        if target.serviceType.contains("_remotepairing._tcp") {
            return 1
        }
        return 2
    }

    private func startPathMonitor() {
        pathMonitor?.cancel()
        let monitor = NWPathMonitor()
        pathMonitor = monitor
        monitor.pathUpdateHandler = { [weak self] path in
            let vpnActive = Self.hasActiveTunnelInterface()
            let summary: String
            if path.status != .satisfied {
                summary = "No active network path."
            } else if vpnActive {
                summary = "LocalDevVPN is active."
            } else if path.usesInterfaceType(.wifi) {
                summary = "Wi-Fi is active."
            } else if path.usesInterfaceType(.cellular) {
                summary = "Cellular is active."
            } else {
                summary = "A network path is active."
            }

            DispatchQueue.main.async {
                guard let self else { return }
                self.localDevVPNActive = vpnActive
                self.networkStatus = summary
                self.refreshRecommendation()
            }
        }
        monitor.start(queue: pathQueue)
    }

    private func startLocalEndpointBrowser() {
        stopLocalEndpointBrowser()

        let parameters = NWParameters.tcp
        parameters.includePeerToPeer = true
        let browser = NWBrowser(
            for: .bonjour(type: "_remotepairing._tcp", domain: "local."),
            using: parameters
        )
        pathQueue.sync {
            localServiceBrowser = browser
        }
        browser.browseResultsChangedHandler = { [weak self] results, _ in
            guard let self else { return }
            self.reconcileLocalEndpointConnections(results, parameters: parameters)
        }
        browser.stateUpdateHandler = { [weak self] state in
            guard case .failed(let error) = state else { return }
            DispatchQueue.main.async {
                self?.automaticStatus = "Bonjour endpoint discovery is unavailable; using the configured fallback."
                self?.status = "Bonjour discovery failed: \(error.localizedDescription)."
            }
        }
        browser.start(queue: pathQueue)
    }

    private func reconcileLocalEndpointConnections(
        _ results: Set<NWBrowser.Result>,
        parameters: NWParameters
    ) {
        let activeKeys = Set(results.map { String(describing: $0.endpoint) })
        for result in results {
            let key = String(describing: result.endpoint)
            guard localServiceConnections[key] == nil else { continue }

            let connection = NWConnection(to: result.endpoint, using: parameters)
            localServiceConnections[key] = connection
            let targetID = "local-service-\(key)"
            let isLoopbackService = result.interfaces.contains { $0.name.hasPrefix("lo") }
            let serviceName: String
            if case let .service(name, _, _, _) = result.endpoint {
                serviceName = name
            } else {
                serviceName = "Remote Pairing"
            }

            func recordResolvedPort() {
                guard case .hostPort(let remoteHost, let port) = connection.currentPath?.remoteEndpoint,
                      port.rawValue != 0 else { return }
                let host = isLoopbackService
                    ? PairingTarget.localFallback.host
                    : remoteHost.debugDescription
                DispatchQueue.main.async { [weak self] in
                    guard let self else { return }
                    self.resolvedTargets[targetID] = PairingTarget(
                        id: targetID,
                        name: isLoopbackService ? "This iPhone" : serviceName,
                        host: host,
                        port: Int(port.rawValue),
                        serviceType: "_remotepairing._tcp"
                    )
                    self.publishTargets()
                }
            }

            connection.pathUpdateHandler = { _ in
                recordResolvedPort()
            }
            connection.stateUpdateHandler = { [weak self, weak connection] state in
                switch state {
                case .ready, .waiting:
                    recordResolvedPort()
                case .failed:
                    guard let self, let connection else { return }
                    self.localServiceConnections[key] = nil
                    connection.cancel()
                    DispatchQueue.main.async {
                        self.resolvedTargets[targetID] = nil
                        self.publishTargets()
                    }
                default:
                    break
                }
            }
            connection.start(queue: pathQueue)
        }

        for key in Array(localServiceConnections.keys) where !activeKeys.contains(key) {
            localServiceConnections[key]?.cancel()
            localServiceConnections[key] = nil
        }
    }

    private func stopLocalEndpointBrowser() {
        pathQueue.sync {
            localServiceBrowser?.cancel()
            localServiceBrowser = nil
            localServiceConnections.values.forEach { $0.cancel() }
            localServiceConnections.removeAll()
        }
    }

    private func refreshLocalNetworkState() {
        localDevVPNActive = Self.hasActiveTunnelInterface()
        networkStatus = localDevVPNActive ? "LocalDevVPN is active." : "No LocalDevVPN interface detected yet."
        refreshRecommendation()
    }

    private static func hasActiveTunnelInterface() -> Bool {
        var first: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&first) == 0 else { return false }
        defer { freeifaddrs(first) }

        var current = first
        while let interface = current {
            let flags = interface.pointee.ifa_flags
            let name = String(cString: interface.pointee.ifa_name)
            if name.hasPrefix("utun") && flags & UInt32(IFF_UP) != 0 {
                return true
            }
            current = interface.pointee.ifa_next
        }
        return false
    }
}

extension PairingDiscovery: NetServiceBrowserDelegate {
    func netServiceBrowser(_ browser: NetServiceBrowser,
                           didFind service: NetService,
                           moreComing: Bool) {
        let serviceKey = key(for: service)
        services[serviceKey] = service
        service.includesPeerToPeer = true
        service.delegate = self
        service.resolve(withTimeout: 6)
    }

    func netServiceBrowser(_ browser: NetServiceBrowser,
                           didRemove service: NetService,
                           moreComing: Bool) {
        let serviceKey = key(for: service)
        services.removeValue(forKey: serviceKey)
        resolvedTargets.removeValue(forKey: serviceKey)
        publishTargets()
    }

    func netServiceBrowserDidStopSearch(_ browser: NetServiceBrowser) {
        isSearching = false
        publishTargets()
    }

    func netServiceBrowser(_ browser: NetServiceBrowser,
                           didNotSearch errorDict: [String: NSNumber]) {
        isSearching = false
        status = "Wi-Fi discovery failed: \(errorDict)."
        refreshRecommendation()
    }
}

extension PairingDiscovery: NetServiceDelegate {
    func netServiceDidResolveAddress(_ sender: NetService) {
        guard let rawHost = sender.hostName,
              !rawHost.isEmpty,
              sender.port > 0 else {
            return
        }

        let host = rawHost.trimmingCharacters(in: CharacterSet(charactersIn: "."))
        let serviceKey = key(for: sender)
        resolvedTargets[serviceKey] = PairingTarget(
            id: serviceKey,
            name: sender.name,
            host: host,
            port: sender.port,
            serviceType: sender.type
        )
        publishTargets()
    }

    func netService(_ sender: NetService,
                    didNotResolve errorDict: [String: NSNumber]) {
        let serviceKey = key(for: sender)
        services.removeValue(forKey: serviceKey)
        resolvedTargets.removeValue(forKey: serviceKey)
        refreshRecommendation()
        status = "A Remote Pairing service could not be resolved: \(errorDict)."
    }
}
