// swift_core_harness.swift — macOS-only test harness for JBApp/ExploitCore.swift.
//
// Compiled and run by lab/test_swift_core_parity.py. It executes the same
// fixed test vectors as test_sptm_core.py (so the Swift port can be shown
// to behave identically to sptm_core.py), then prints one JSON object on
// stdout:
//
//   { "vectors_ok": true, "report": { ... schema-v2 stub campaign ... } }
//
// A Swift build that can't compile, or any vector mismatch, is a parity
// failure; the harness exits non-zero with a message instead of printing.

import Foundation

// Harness main

var failures = 0

func check(_ name: String, _ ok: Bool) {
    if ok {
        print("ok: \(name)")
    } else {
        failures += 1
        print("FAIL: \(name)")
    }
}

// 1. constants shared with sptm_core.py / the sim
check("schema_version == 2", Core.schemaVersion == 2)
check("verdicts", Core.verdictCanary == "canary" && Core.verdictPte == "pte"
        && Core.verdictFault == "fault"
        && Core.allVerdicts == ["canary", "pte", "fault"])
check("retype page types", Core.retypePageTypes == [11, 17, 35, 37])
check("experiment name", Core.experiment == "hardware-sptm-dart-retype-race")

// 2. per-trial canary tags (§4D): shape, deterministic per rng
do {
    var r1 = Core.Rng(seed: 1)
    var r2 = Core.Rng(seed: 1)
    let t1 = Core.makeTag(&r1)
    let t2 = Core.makeTag(&r2)
    check("tag deterministic per rng", t1 == t2)
    check("tag shape (12-byte prefix + 4 random bytes)",
          t1.count == 16 && Data(t1.prefix(12)) == Core.canaryPrefix)
}

// 3. conservative arm64 16K PTE structural check [I]
do {
    let pte = UInt64(0x4000 * 1234) | 0b11
    check("valid pte", Core.isKernPte(pte))
    check("no valid bit", !Core.isKernPte(0))
    check("bits[1:0] != 0b11", !Core.isKernPte(0x4000))
    check("above vm limit", !Core.isKernPte((Core.vmLimit + 0x4000) | 0b11))
    check("bit 48 disqualifies", !Core.isKernPte(pte | (1 << 48)))
    check("bit 63 disqualifies", !Core.isKernPte(pte | (1 << 63)))
    check("attribute bits below pa field ok", Core.isKernPte(pte | 0x3FFC))
}

// 4. §4B/§4D PT-content detector
do {
    var ptPage = Data()
    for i in 0..<(4096 / 8) {
        var w = UInt64(0x4000 * (7 + i)) | 0b11
        withUnsafeBytes(of: &w) { ptPage.append(contentsOf: $0) }
    }
    var rr = Core.Rng(seed: 42)
    let tag = Core.makeTag(&rr)
    var canaryPage = Data()
    while canaryPage.count < 4096 { canaryPage.append(tag) }
    canaryPage = Data(canaryPage.prefix(4096))
    check("pt page detected", Core.scanForPtes(ptPage))
    check("canary page not detected", !Core.scanForPtes(canaryPage))
    check("zero page not detected", !Core.scanForPtes(Data(count: 4096)))
    check("empty is not a HIT", !Core.scanForPtes(Data()))
}

// 5. §4D verdict attribution
do {
    var r = Core.Rng(seed: 0)
    let tag = Core.makeTag(&r)
    let (v, s) = Core.classifyReadback(tag + tag, tag: tag)
    check("canary verdict", v == Core.verdictCanary && !s)
    let (v2, s2) = Core.classifyReadback(Data(count: 16), tag: tag)
    check("non-canary verdict", v2 == Core.verdictPte && !s2)
    // a PTE-structured readback IS pte_structured
    var pt = Data()
    for _ in 0..<256 {
        var w = UInt64(0x4000 * 7) | 0b11
        withUnsafeBytes(of: &w) { pt.append(contentsOf: $0) }
    }
    let (v3, s3) = Core.classifyReadback(pt, tag: tag)
    check("pte-structured readback", v3 == Core.verdictPte && s3)
}

// 6. RaceTrigger timing model + fault classification
do {
    final class FaultClient: DmaClient {
        let name = "fault-stub"
        let isHardware = false
        func capture(tag: Data) throws -> CoreHandle { CoreHandle(tag: tag, snapshot: tag) }
        func freeGroom(_ handle: CoreHandle) throws {}
        func fireRead(_ handle: CoreHandle) throws -> Data {
            throw Fault(reason: "mapping drained / DAPF-blocked")
        }
        func flush() {}
    }
    var rng = Core.Rng(seed: 7)
    var clockVal = 100.0
    let client = FaultClient()
    let trigger = RaceTrigger(client: client,
                              clock: { clockVal += 1.0; return clockVal },
                              sleeper: { _ in clockVal += 10.0 } as (Double) -> Void)
    let outcome = try trigger.fire(&rng, delta: 0.05)
    check("fault verdict", outcome.verdict == Core.verdictFault)
    check("fault note", outcome.note == "mapping drained / DAPF-blocked")
    check("fault timing delta realized",
          outcome.sleepDelay > 0.0)
    check("fault timing duration",
          outcome.trialDuration >= outcome.sleepDelay)
    check("fault not structured", !outcome.pteStructured)
    check("fault content class empty", outcome.contentClass.isEmpty && outcome.contentLen == 0)
}

// 7. campaign: disabled client (isHardware false) is a wiring check
check("stub client honesty", StubDmaClient().isHardware == false)
check("app client honesty", AppDmaClient().isHardware == false)

// 8. runCampaign validation errors mirror sptm_core.py exactly
do {
    var threw = false
    do {
        _ = try coreRunCampaign(iterations: 0, rounds: 4, seed: 1,
                                 deltas: [0.0], client: StubDmaClient())
    } catch let e as CoreError {
        threw = true
        check("iterations must be positive",
              e.message == "iterations must be positive")
    }
    check("iterations <= 0 throws", threw)
    threw = false
    do {
        _ = try coreRunCampaign(iterations: 4, rounds: 3, seed: 1,
                                 deltas: [0.0], client: StubDmaClient())
    } catch let e as CoreError {
        threw = true
        check("iterations divisible by rounds",
              e.message == "iterations must be divisible by rounds")
    }
    check("non-divisible iterations throws", threw)
    threw = false
    do {
        _ = try coreRunCampaign(iterations: 4, rounds: 4, seed: 1,
                                 deltas: [0.0], client: StubDmaClient(),
                                 variant: "X")
    } catch let e as CoreError {
        threw = true
        check("unknown variant message",
              e.message == "unknown variant 'X'")
    }
    check("bad variant throws", threw)
}

// 9. stub campaign: same shape as sptm_core.run_campaign(StubDmaClient)
let report = try coreRunCampaign(iterations: 40, rounds: 4, seed: 0x20261022,
                                  deltas: [0.0, 0.05, 0.1],
                                  client: StubDmaClient())
check("report top-level keys", Set(report.keys) == [
    "schema_version", "experiment", "synthetic", "hardware_measurement",
    "trigger", "security_property", "separate_primitive_required",
    "configuration", "results", "trials"])
check("report schema_version", report["schema_version"] as? Int == 2)
check("report not synthetic", report["synthetic"] as? Bool == false)
check("report trigger is stub", report["trigger"] as? String == "stub")
check("report hardware_measurement false",
      report["hardware_measurement"] as? Bool == false)

var exitCode = 0
if failures > 0 {
    print("FAILURES: \(failures)")
    exitCode = 1
}

let json = try JSONSerialization.data(withJSONObject: ["vectors_ok": exitCode == 0,
                                                      "report": report],
                                     options: [.sortedKeys])
// one single-line JSON object on stdout, after the "ok:"/"FAIL:" lines
if let line = String(data: json, encoding: .utf8) {
    print(line)
}

exit(Int32(exitCode))
