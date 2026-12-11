/**
 * [INPUT]: depends on IOKit (IOServiceMatching, IOServiceGetMatchingService,
 *          IOServiceOpen/Close, IOObjectGetClass, IOConnectCallMethod) via
 *          dlopen; depends on SwiftUI/UIKit only to hold a scene and keep the
 *          idle timer off so a long sweep is not suspended.
 * [OUTPUT]: the AuditMatrix app. It prints one parseable line per accepting
 *           (class, type, selector, shape) probe on stdout, which
 *           `devicectl device process launch --console` streams to the Mac.
 *           No SSH and no per-call journaling: SPBYHelper's selsweep fsyncs
 *           every PRE line (~150 ms/call); this path is ~2 ms/call per lane.
 * [POS]: lab/auditmatrix is a measurement instrument, not part of SPBYHelper.
 *        It exists because the shipped helper has no per-type selector and its
 *        generic matrix (40 shapes) is not the shape grid the re-audit needs.
 *        Lanes share no connection: each worker opens its own user client, so
 *        a lane that dies cannot take the others with it.
 */

import UIKit
import SwiftUI

// MARK: - IOKit bindings

private typealias MatchFn = @convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?
private typealias GetServiceFn = @convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32
private typealias OpenFn = @convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32
private typealias CloseFn = @convention(c) (UInt32) -> Int32
private typealias GetClassFn = @convention(c) (UInt32, UnsafeMutablePointer<CChar>?) -> Int32
private typealias CallFn = @convention(c) (UInt32, UInt32, UnsafePointer<UInt64>?, UInt32,
                                           UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                           UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                           UnsafeMutablePointer<Int>?) -> Int32

private struct IO {
    let match: MatchFn
    let getService: GetServiceFn
    let open: OpenFn
    let close: CloseFn
    let getClass: GetClassFn
    let call: CallFn
    let task: UInt32

    static func load() -> IO? {
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY),
              let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fClass = dlsym(kit, "IOObjectGetClass"),
              let fTask = dlsym(kit, "mach_task_self_"),
              let fCall = dlsym(kit, "IOConnectCallMethod")
        else { return nil }
        return IO(
            match: unsafeBitCast(fMatch, to: MatchFn.self),
            getService: unsafeBitCast(fGet, to: GetServiceFn.self),
            open: unsafeBitCast(fOpen, to: OpenFn.self),
            close: unsafeBitCast(fClose, to: CloseFn.self),
            getClass: unsafeBitCast(fClass, to: GetClassFn.self),
            call: unsafeBitCast(fCall, to: CallFn.self),
            task: fTask.assumingMemoryBound(to: UInt32.self).pointee
        )
    }
}

// MARK: - Output

private let outLock = NSLock()

private func emit(_ s: String) {
    outLock.lock()
    FileHandle.standardOutput.write(Data((s + "\n").utf8))
    outLock.unlock()
}

private func hex8(_ v: Int32) -> String { String(format: "0x%08x", UInt32(bitPattern: v)) }

// MARK: - Shape grid

// The shape grid is the re-audit's contract with the caller: scalarInputCount
// 0..4, scalarOutputCount 0..2, and these structure sizes in and out. 8 and
// 0x10 fold into 8 and 16 (same numbers); 0x1000 output is kept because the
// copy-out path is where an oversized caller buffer is consumed.
private let siSet = [0, 1, 2, 3, 4]
private let soSet = [0, 1, 2]
private let sisSet = [0, 8, 16, 0x18, 0x20, 0x40, 0x100, 0x400, 0x1000]
private let sosSet = [0, 8, 16, 0x18, 0x40, 0x100, 0x1000]

private let badArgument: Int32 = Int32(bitPattern: 0xe00002c2)
private let unsupported: Int32 = Int32(bitPattern: 0xe00002c7)
private let notAttached: Int32 = Int32(bitPattern: 0xe00002c1)

// The dispatcher rejects a tuple that does not match the declaration, and that
// rejection is the only signal we throw away. Everything else means the call
// reached code that looked at the arguments.
private func isResponse(_ kr: Int32) -> Bool {
    return kr != badArgument && kr != unsupported && kr != notAttached
}

// MARK: - Sweep

private struct Stats {
    var calls = 0
    var responders: [Int] = []
    var codes: [String: Int] = [:]
    var zeroReturn = 0
    var truncated = 0
}

/// One selector across the whole grid. Returns the shapes that answered; the
/// caller decides what to print. `lines` is capped by `lineCap` because a
/// variable-size selector can accept hundreds of cells and the console stream
/// is the only transport.
private func sweepSelector(_ io: IO, conn: UInt32, cls: String, type: UInt32,
                           sel: Int, lineCap: Int, emitLines: Bool,
                           stats: inout Stats) -> [String] {
    var shapes: [String] = []
    var printed = 0
    for si in siSet {
        for so in soSet {
            for sis in sisSet {
                for sos in sosSet {
                    var sOut = [UInt64](repeating: 0, count: max(so, 1))
                    var sOutCnt = UInt32(so)
                    var sIn = [UInt8](repeating: 0, count: max(sis, 1))
                    var outStruct = [UInt8](repeating: 0xAA, count: max(sos, 1) + 64)
                    var outStructSize = sos
                    let kr = sIn.withUnsafeBytes { inBuf in
                        outStruct.withUnsafeMutableBytes { outBuf in
                            io.call(conn, UInt32(sel), nil, 0,
                                    sis == 0 ? nil : inBuf.baseAddress, sis,
                                    &sOut, &sOutCnt,
                                    sos == 0 ? nil : outBuf.baseAddress, &outStructSize)
                        }
                    }
                    stats.calls += 1
                    guard isResponse(kr) else { continue }
                    let key = "\(si)/\(sis)/\(so)/\(sos)"
                    shapes.append(key)
                    stats.codes[hex8(kr), default: 0] += 1
                    if kr == 0 { stats.zeroReturn += 1 }
                    if emitLines {
                        if printed < lineCap {
                            emit("SEL class=\(cls) type=\(type) sel=\(sel) shape=\(key) "
                                 + "kr=\(hex8(kr)) outsz=\(outStructSize)")
                            printed += 1
                        } else {
                            stats.truncated += 1
                        }
                    }
                }
            }
        }
    }
    return shapes
}

/// Splits the selector range across `lanes` workers on separate connections.
/// Each worker owns a stride, so a lost lane leaves a known hole rather than a
/// corrupted sequence.
private func runPair(_ io: IO, cls: String, type: UInt32, startSel: Int,
                     budget: TimeInterval, lanes: Int, lineCap: Int,
                     skip: Set<Int>) -> Stats {
    let deadline = Date().addingTimeInterval(budget)
    var total = Stats()
    let lock = NSLock()
    let group = DispatchGroup()

    for lane in 0..<lanes {
        group.enter()
        DispatchQueue.global(qos: .userInitiated).async {
            defer { group.leave() }
            var conn: UInt32 = 0
            let svc = io.getService(0, io.match(cls))
            guard svc != 0, io.open(svc, io.task, type, &conn) == 0, conn != 0 else {
                emit("LANE-OPEN-FAIL class=\(cls) type=\(type) lane=\(lane)")
                return
            }
            defer { _ = io.close(conn) }

            var local = Stats()
            var sel = startSel + lane
            while sel < 256 {
                // Hard-skip list: these selectors are already measured to reach
                // the DCP map_memory_dart panic (see the 2026-12-09 panics in
                // results/app_surface_16e_2026-12-09). Re-firing buys nothing.
                if skip.contains(sel) {
                    emit("SKIP class=\(cls) type=\(type) sel=\(sel) reason=hard-skip-list")
                    sel += lanes
                    continue
                }
                if Date() > deadline {
                    emit("RESUME class=\(cls) type=\(type) lane=\(lane) sel=\(sel)")
                    break
                }
                var one = Stats()
                let shapes = sweepSelector(io, conn: conn, cls: cls, type: type, sel: sel, lineCap: lineCap,
                                           emitLines: true, stats: &one)
                local.calls += one.calls
                local.truncated += one.truncated
                for (k, v) in one.codes { local.codes[k, default: 0] += v }
                local.zeroReturn += one.zeroReturn
                if !shapes.isEmpty {
                    local.responders.append(sel)
                    emit("SEL-DONE class=\(cls) type=\(type) sel=\(sel) "
                         + "shapes=\(shapes.count > 24 ? shapes.prefix(24).joined(separator: ";") + ";+\(shapes.count - 24)" : shapes.joined(separator: ";"))")
                }
                sel += lanes
            }
            lock.lock()
            total.calls += local.calls
            total.truncated += local.truncated
            total.zeroReturn += local.zeroReturn
            total.responders += local.responders
            for (k, v) in local.codes { total.codes[k, default: 0] += v }
            lock.unlock()
        }
    }
    group.wait()
    total.responders.sort()
    return total
}

// MARK: - Audit driver

// The openable set measured by `svcscan all` on this device (17 classes,
// results/app_surface_16e_2026-12-09/svcscan_all.txt). The instrument
// re-derives the per-type set with open/close before it sweeps.
private let classes = [
    "AGXAcceleratorG17P", "AHSTemperatureReporter", "AOPTouchHIDDriver",
    "AppleARMPMUPowerSensor", "AppleARMPMUTempSensor", "AppleCLCD2",
    "AppleEmbeddedNVMeTemperatureSensor", "AppleJPEGDriver", "AppleKeyStore",
    "AppleM2ScalerCSCDriver", "AppleM68Buttons", "AppleProxHIDEventDriver",
    "AppleSPUHIDDriver", "AppleSPUVD6287", "H1xANELoadBalancer",
    "IOHIDEventDriver", "IOSurfaceRoot",
]

private func runAudit() {
    let args = CommandLine.arguments
    func arg(_ k: String) -> String? {
        for a in args where a.hasPrefix(k + "=") { return String(a.dropFirst(k.count + 1)) }
        return nil
    }
    let onlyClass = arg("class")
    let onlyType = arg("type").flatMap { UInt32($0) }
    let startSel = arg("startsel").flatMap { Int($0) } ?? 0
    let budget = arg("budget").flatMap { Double($0) } ?? 300
    let lanes = max(1, min(12, arg("lanes").flatMap { Int($0) } ?? 6))
    let lineCap = arg("linecap").flatMap { Int($0) } ?? 24
    var skip = Set<Int>()
    if let s = arg("skipsel") {
        for t in s.split(separator: ",") { if let v = Int(t) { skip.insert(v) } }
    }

    guard let io = IO.load() else {
        emit("AUDIT-FAIL reason=iokit-dlopen")
        return
    }
    emit("AUDIT-BEGIN uid=\(getuid()) class=\(onlyClass ?? "all") "
         + "type=\(onlyType.map { "\($0)" } ?? "all") startsel=\(startSel) "
         + "budget=\(Int(budget))s lanes=\(lanes) linecap=\(lineCap)")

    for cls in classes {
        if let oc = onlyClass, oc != cls { continue }
        var openable: [UInt32] = []
        for t: UInt32 in 0...7 {
            if let ot = onlyType, ot != t { continue }
            guard let dict = io.match(cls) else { break }
            let svc = io.getService(0, dict)
            guard svc != 0 else { break }
            var c: UInt32 = 0
            if io.open(svc, io.task, t, &c) == 0, c != 0 {
                _ = io.close(c)
                openable.append(t)
            }
        }
        if openable.isEmpty {
            emit("PAIR-NONE class=\(cls)")
            continue
        }
        // Pinned: AppleCLCD2 sel 27 reaches map_memory_dart and panics the
        // device on every observed call sequence (panics 16:31:35 and 16:34:16,
        // 2026-12-09, build 24A446). The DoS is already reported; do not refire.
        if cls == "AppleCLCD2" { skip.insert(27) }
        emit("PAIR-SET class=\(cls) types=\(openable.map(String.init).joined(separator: ",")) "
             + "skip=\(skip.sorted().map(String.init).joined(separator: ","))")
        for t in openable {
            emit("PAIR-BEGIN class=\(cls) type=\(t) cells=\(siSet.count * soSet.count * sisSet.count * sosSet.count) lanes=\(lanes)")
            let st = runPair(io, cls: cls, type: t, startSel: startSel,
                             budget: budget, lanes: lanes, lineCap: lineCap, skip: skip)
            let codes = st.codes.sorted { $0.key < $1.key }
                .map { "\($0.key)x\($0.value)" }.joined(separator: ",")
            emit("PAIR-DONE class=\(cls) type=\(t) calls=\(st.calls) "
                 + "responders=\(st.responders.count) truncated=\(st.truncated) "
                 + "zeros=\(st.zeroReturn) sels=\(st.responders.map(String.init).joined(separator: ",")) "
                 + "codes=\(codes)")
        }
    }
    emit("AUDIT-END")
}

// MARK: - App

/// iOS 27 traps any app that does not adopt the scene lifecycle
/// (___UIApplicationEvaluateRuntimeIssueForNoSceneLifecycleAdoption), so the
/// instrument is a SwiftUI App. The window is black on purpose: the sweep runs
/// off the main thread and the app must stay foreground while it does.
@main
struct AuditEntry: App {
    var body: some Scene {
        WindowGroup {
            Color.black.ignoresSafeArea()
                .onAppear {
                    UIApplication.shared.isIdleTimerDisabled = true
                    DispatchQueue.global(qos: .userInitiated).async {
                        runAudit()
                        // The console launch ends when the process ends.
                        exit(0)
                    }
                }
        }
    }
}
