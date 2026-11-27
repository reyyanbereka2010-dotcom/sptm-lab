//
// MissingRaces.swift — placeholders for two race harnesses the SSH command set
// references (dnnotify, ptmxrace) but which are absent from this checkout.
// They satisfy the call sites so the app builds; each reports that it is a stub
// rather than pretending to have run.
//

import Foundation

enum DnnotifyRace {
    static func run(seconds: Int, threads: Int, mode: String) -> [String] {
        ["dnnotify: not implemented in this checkout (requested \(seconds)s/\(threads)t/\(mode))"]
    }
}

enum PtmxKqueueRace {
    static func run(seconds: Int, threads: Int, mode: String) -> [String] {
        ["ptmxrace: not implemented in this checkout (requested \(seconds)s/\(threads)t/\(mode))"]
    }
}

enum IokMapperProbe {
    static func run(seconds: Int, threads: Int) -> [String] {
        ["iokmapper: not implemented in this checkout (requested \(seconds)s/\(threads)t)"]
    }
}

extension AVEKernelWriter {
    /// Called by the `dbp` command family; these were not carried into this
    /// checkout, so each reports the gap instead of failing to build.
    private func avemMissing(_ name: String) -> [String] {
        ["\(name): not implemented in this checkout"]
    }

    func dpbPropertyMatrix() -> [String] { avemMissing("dpbPropertyMatrix") }
    func externalPropertySurface() -> [String] { avemMissing("externalPropertySurface") }
    func dpbEncoderUsageSweep() -> [String] { avemMissing("dpbEncoderUsageSweep") }
    func dpbPublicMatrix() -> [String] { avemMissing("dpbPublicMatrix") }
    func ntlSafeLadder() -> [String] { avemMissing("ntlSafeLadder") }
    func ntlExactSetterReadback() -> [String] { avemMissing("ntlExactSetterReadback") }
    func hevcStructureProperties() -> [String] { avemMissing("hevcStructureProperties") }
    func avcEncoderSurface() -> [String] { avemMissing("avcEncoderSurface") }
    func fireSetterOnly(n: Int64, encode: Bool) -> [String] {
        avemMissing("fireSetterOnly n=\(n) encode=\(encode)")
    }
}

/// Referenced by the `hevc` command; absent from this checkout.
struct AVEHEVCProbe {
    let log: (String) -> Void
    func run() -> [String] { ["AVEHEVCProbe: not implemented in this checkout"] }
}
