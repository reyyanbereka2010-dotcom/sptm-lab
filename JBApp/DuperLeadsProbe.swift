import Foundation
import AVFoundation

/// Device reachability for duper-cves crosswalk leads (non-graphics).
enum DuperLeadsProbe {
    static func run() -> [String] {
        var lines = ["dupertest — Ping-2o crosswalk device probes (112515/112688/112507)"]
        lines += iohidReach()
        lines += doviRpuReach()
        lines += necRecap()
        lines.append("  ipc_port Site-2: host-only → lab/kc/ipc_port_request_table_scan.py")
        return lines
    }

    private static func iohidReach() -> [String] {
        var out = ["", "=== IOHID 112515 reach (IOServiceOpen) ==="]
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            out.append("  dlopen IOKit failed")
            return out
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_") else {
            out.append("  IOKit symbols missing")
            return out
        }
        let ioMatch = unsafeBitCast(fMatch, to: (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet = unsafeBitCast(fGet, to: (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen = unsafeBitCast(fOpen, to: (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        func kern(_ k: Int32) -> String {
            String(format: "0x%08x", UInt32(bitPattern: k))
        }
        for name in ["IOHIDEventService", "IOHIDEventDriver", "AppleHIDKeyboard"] {
            guard let m = ioMatch(name) else { continue }
            defer { /* matching ref */ }
            let svc = ioGet(0, m)
            if svc == 0 {
                out.append("  \(name): no service")
                continue
            }
            for t: UInt32 in 0...3 {
                var conn: UInt32 = 0
                let kr = ioOpen(svc, t, task, &conn)
                if kr == 0 { ioClose(conn) }
                out.append("  \(name) type=\(t) open=\(kern(kr))")
            }
        }
        out.append("  note: 112515 trigger needs kernel-side \"hid \" preparsed blob [I]; fast-path UC is inert per STATUS §123")
        return out
    }

    private static func doviRpuReach() -> [String] {
        var out = ["", "=== CoreMedia 112688 (CMGetDMVersionLevelFromRPU) ==="]
        guard let cm = dlopen("/System/Library/Frameworks/CoreMedia.framework/CoreMedia", RTLD_LAZY) else {
            out.append("  dlopen CoreMedia failed")
            return out
        }
        defer { dlclose(cm) }
        guard let sym = dlsym(cm, "CMGetDMVersionLevelFromRPU") else {
            out.append("  CMGetDMVersionLevelFromRPU not exported (private?)")
            return out
        }
        typealias Fn = @convention(c) (UnsafeRawPointer?, Int) -> Int32
        let fn = unsafeBitCast(sym, to: Fn.self)
        // Minimal RBSP stub — may fault; trap so SSH shell survives (112688 oracle).
        var stub = Data(repeating: 0, count: 512)
        stub[0] = 0x19
        stub[1] = 0x08
        final class Ctx {
            var fn: Fn?
            var stub: Data
            var rc: Int32 = -999
            init(fn: Fn?, stub: Data) { self.fn = fn; self.stub = stub }
        }
        let ctx = Ctx(fn: fn, stub: stub)
        let caught = spby_catch_fault({ raw in
            guard let raw = raw else { return }
            let c = Unmanaged<Ctx>.fromOpaque(raw).takeUnretainedValue()
            guard let fn = c.fn else { return }
            c.stub.withUnsafeBytes { buf in
                c.rc = fn(buf.baseAddress, c.stub.count)
            }
        }, Unmanaged.passUnretained(ctx).toOpaque())
        if caught != 0, let fi = spby_last_fault_info() {
            let st = fi.pointee
            out.append(String(format: "  CMGetDMVersionLevelFromRPU(stub512) FAULT sig=%d pc=%#llx addr=%#llx",
                              st.signal, st.pc, st.addr))
        } else {
            out.append(String(format: "  CMGetDMVersionLevelFromRPU(stub512) -> %d (0x%x)",
                              ctx.rc, UInt32(bitPattern: ctx.rc)))
        }
        out.append("  full ≥5 ext block-id-1 recipe: duper-cves 05_coremedia_112688 FINDINGS.md (WIP seed)")
        // AVAsset path if we have any video in Documents
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
        let movies = (try? FileManager.default.contentsOfDirectory(at: docs, includingPropertiesForKeys: nil))?
            .filter { ["mov", "mp4", "m4v"].contains($0.pathExtension.lowercased()) } ?? []
        if let first = movies.first {
            let asset = AVURLAsset(url: first)
            let dur = CMTimeGetSeconds(asset.duration)
            out.append(String(format: "  avasset %@ duration=%.2fs (parse reach smoke)", first.lastPathComponent, dur))
        } else {
            out.append("  avasset: no mp4/mov in Documents — push DOVI sample to test file path")
        }
        return out
    }

    private static func necRecap() -> [String] {
        ["", "=== NECP 112507 (setsockopt smoke) ===",
         "  run: necpfuzz (separate command; TLV parser may differ from ipc_port Site-2 [I])"]
    }
}
