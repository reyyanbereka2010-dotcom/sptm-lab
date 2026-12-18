/**
 * [INPUT]: the vendored hotd0g shim (`Hotd0gShim.h`) via Bridging-Header.h:
 *          hd_connect/hd_identity, the LocalStorage `fid=` grant (inode sweep +
 *          provider scope consume), hd_list, hd_read. Darwin open/mmap/munmap
 *          and the libSystem `syscall` symbol (SYS_mremap_encrypted = 489).
 * [OUTPUT]: HeadlessView — phase-4 headless harness. It unlocks the Bundle
 *           containers through the LocalStorage `fid=` route, reads every
 *           installed app's Info.plist and main executable header, reports the
 *           FairPlay cryptid per app, and for any cryptid != 0 maps the binary
 *           and calls mremap_encrypted the way dyld does, recording the exact
 *           errno (EPERM = kIOReturnNotPrivileged from text_crypter_create).
 *           Writes Documents/phase4/progress.log line by line and
 *           Documents/phase4/result.json; nothing blocks the main thread.
 * [POS]: headless harness of the hotd0g proof app (phase 1 = fid tokens,
 *        phase 2 = container traversal). The vendored tree is untouched; only
 *        this file changes. Drives the unseal gate measurement end to end.
 */
import SwiftUI
import Foundation

private typealias Syscall5Fn = @convention(c) (Int32, Int, Int, Int, Int, Int) -> Int32

struct HeadlessView: View {
    @State private var summary = "phase4 starting"

    var body: some View {
        Text(summary).font(.system(.footnote, design: .monospaced))
            .task { start() }
    }

    private func documents() -> URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }

    private func flatten(_ d: [AnyHashable: Any]?) -> [String: Any] {
        guard let d else { return ["nil": true] }
        var out: [String: Any] = [:]
        for (k, v) in d {
            let key = String(describing: k)
            if let data = v as? Data {
                out["\(key).bytes"] = data.count
                out["\(key).hex"] = data.prefix(32).map { String(format: "%02x", $0) }.joined()
            } else if let nested = v as? [AnyHashable: Any] {
                out[key] = flatten(nested)
            } else if let arr = v as? [Any] {
                out[key] = ["arrayCount": arr.count]
            } else if v is String || v is NSNumber || v is NSNull {
                out[key] = v
            } else {
                out[key] = String(describing: v)
            }
        }
        return out
    }

    private func entries(_ d: [AnyHashable: Any]?) -> [[String: Any]] {
        guard let list = d?["entries"] as? [Any] else { return [] }
        return list.compactMap { ($0 as? [AnyHashable: Any]).map { flatten($0) } }
    }

    private static func le32(_ p: UnsafeRawBufferPointer, _ o: Int) -> UInt32 {
        guard o >= 0, o + 4 <= p.count else { return 0 }
        return UInt32(p[o]) | UInt32(p[o + 1]) << 8
            | UInt32(p[o + 2]) << 16 | UInt32(p[o + 3]) << 24
    }

    private static func le64(_ p: UnsafeRawBufferPointer, _ o: Int) -> UInt64 {
        UInt64(le32(p, o)) | (UInt64(le32(p, o + 4)) << 32)
    }

    /// Thin 64-bit Mach-O header: cryptid/cryptoff/cryptsize from
    /// LC_ENCRYPTION_INFO_64 (0x2C), cputype/cpusubtype.
    private func parseCrypt(_ head: Data) -> [String: Any] {
        var out: [String: Any] = ["magic": "?"]
        head.withUnsafeBytes { raw in
            let magic = Self.le32(raw, 0)
            out["magic"] = String(format: "0x%08x", magic)
            if magic == 0xBEBAFECA || magic == 0xBFBAFECA { out["fat"] = true; return }
            guard magic == 0xFEEDFACF else { return }
            out["cputype"] = Self.le32(raw, 4)
            out["cpusubtype"] = Self.le32(raw, 8)
            let ncmds = Int(Self.le32(raw, 16))
            var off = 32
            var seen = 0
            while seen < ncmds && off + 8 <= raw.count {
                let cmd = Self.le32(raw, off)
                let cmdsize = Int(Self.le32(raw, off + 4))
                if cmdsize < 8 || off + cmdsize > raw.count { break }
                if cmd == 0x2C, cmdsize >= 24 {
                    out["hasCrypt"] = true
                    out["cryptoff"] = Self.le32(raw, off + 8)
                    out["cryptsize"] = Self.le32(raw, off + 12)
                    out["cryptid"] = Self.le32(raw, off + 16)
                }
                off += cmdsize
                seen += 1
            }
        }
        return out
    }

    private func zeroCount(_ d: Data) -> Int { d.reduce(0) { $0 + ($1 == 0 ? 1 : 0) } }

    /// Map the target binary in one of several protection modes and call
    /// mremap_encrypted through a real variadic C wrapper (libSystem's
    /// syscall() reads its variable arguments from the stack on arm64, so a
    /// fixed-arity function pointer gives it garbage). Modes:
    ///   rr       PROT_READ, addr=base+cryptoff, len=cryptsize
    ///   rr-pre   same, fault crypt page before the syscall (control)
    ///   protect  PROT_READ, then mprotect(PROT_READ|PROT_EXEC)
    ///   exec     PROT_READ|PROT_EXEC directly
    ///   jit      PROT_READ|PROT_EXEC|MAP_JIT
    ///   rr-base  PROT_READ, addr=base, len=roundup(cryptoff+cryptsize)
    private func probeMremap(_ path: String, mode: String, crypOverride: UInt32? = nil) -> [String: Any] {
        var out: [String: Any] = ["path": path, "mode": mode]
        let fd = open(path, O_RDONLY)
        guard fd >= 0 else { out["stage"] = "open"; out["errno"] = Int(errno); return out }
        defer { close(fd) }
        var st = stat()
        guard fstat(fd, &st) == 0 else { out["stage"] = "fstat"; out["errno"] = Int(errno); return out }
        let fsize = UInt64(st.st_size)
        out["size"] = fsize
        guard fsize > 64 else { out["stage"] = "size"; return out }

        let page = UInt64(getpagesize())
        let mapLen = Int((fsize + page - 1) & ~(page - 1))
        var prot: Int32 = PROT_READ
        var flags: Int32 = MAP_PRIVATE
        if mode == "exec" { prot = PROT_READ | PROT_EXEC }
        if mode == "jit" { prot = PROT_READ | PROT_EXEC; flags |= 0x800 }
        errno = 0
        var base = mmap(nil, mapLen, prot, flags, fd, 0)
        if base == MAP_FAILED {
            out["mapErrno"] = Int(errno)
            if prot != PROT_READ {
                prot = PROT_READ
                flags = MAP_PRIVATE
                errno = 0
                base = mmap(nil, mapLen, prot, flags, fd, 0)
            }
        }
        guard let raw = base, raw != MAP_FAILED else {
            out["stage"] = "mmap"; out["errno"] = Int(errno); return out
        }
        defer { munmap(raw, mapLen) }
        out["prot"] = Int(prot)

        if mode == "protect" {
            errno = 0
            let pr = mprotect(raw, mapLen, PROT_READ | PROT_EXEC)
            out["mprotectRet"] = Int(pr)
            out["mprotectErrno"] = Int(errno)
        }

        // Read only the header page (load commands end at 0x880 here).
        let head = Data(bytes: raw, count: min(Int(fsize), 0x1000))
        let info = parseCrypt(head)
        out["mach"] = info
        guard let magic = info["magic"] as? String, magic == "0xfeedfacf" else {
            out["stage"] = "not-macho"; return out
        }
        guard let cryptid = info["cryptid"] as? UInt32, cryptid != 0,
              let cryptoff = info["cryptoff"] as? UInt32,
              let cryptsize = info["cryptsize"] as? UInt32,
              let cputype = info["cputype"] as? UInt32,
              let cpusubtype = info["cpusubtype"] as? UInt32 else {
            out["stage"] = "cleartext"; return out
        }
        let cryptEnd = UInt64(cryptoff) + UInt64(cryptsize)
        guard cryptsize > 0, cryptEnd <= fsize else { out["stage"] = "range"; return out }
        guard UInt64(cryptoff) % page == 0, UInt64(cryptsize) % page == 0 else {
            out["stage"] = "unaligned"; return out
        }
        out["cryptoff"] = String(format: "0x%x", cryptoff)
        out["cryptsize"] = String(format: "0x%x", cryptsize)

        // Ciphertext baseline via pread (does not fault the mapping).
        var before = Data(count: Int(cryptsize))
        before.withUnsafeMutableBytes { buf in
            _ = pread(fd, buf.baseAddress, Int(cryptsize), off_t(cryptoff))
        }
        out["cipherZero"] = zeroCount(before)

        if mode == "rr-pre" {
            let c0 = raw.advanced(by: Int(cryptoff)).assumingMemoryBound(to: UInt8.self).pointee
            out["prefaultByte"] = Int(c0)
        }

        let addr: UInt64
        let len: UInt64
        if mode == "rr-base" {
            addr = UInt64(UInt(bitPattern: raw))
            len = (cryptEnd + page - 1) & ~(page - 1)
        } else {
            addr = UInt64(UInt(bitPattern: raw)) + UInt64(cryptoff)
            len = UInt64(cryptsize)
        }
        let callCryptid = crypOverride ?? cryptid
        out["addrOffset"] = mode == "rr-base" ? 0 : Int(cryptoff)
        out["len"] = len
        out["callCryptid"] = callCryptid
        errno = 0
        let r = hd_mremap_encrypted(addr, len, callCryptid, cputype, cpusubtype)
        out["syscallRet"] = Int(r)
        out["syscallErrno"] = Int(errno)
        if r != 0 {
            out["stage"] = "mremap_encrypted"
            out["errnoText"] = String(cString: strerror(errno))
            return out
        }

        let after = Data(bytes: raw.advanced(by: Int(cryptoff)), count: Int(cryptsize))
        out["stage"] = "decrypted"
        out["zerosAfter"] = zeroCount(after)
        out["changed"] = before != after
        out["headBefore"] = before.prefix(16).map { String(format: "%02x", $0) }.joined()
        out["headAfter"] = after.prefix(16).map { String(format: "%02x", $0) }.joined()
        if let plain = String(data: after.prefix(4096), encoding: .isoLatin1) {
            out["asciiSamples"] = plain.components(separatedBy: .newlines)
                .filter { $0.count >= 4 }.prefix(4).map { String($0.prefix(48)) }
        }
        return out
    }

    private func probeExecMap(_ path: String) -> [String: Any] {
        var out: [String: Any] = ["path": path]
        let fd = open(path, O_RDONLY)
        guard fd >= 0 else { out["openErrno"] = Int(errno); return out }
        defer { close(fd) }
        var st = stat()
        guard fstat(fd, &st) == 0 else { out["fstatErrno"] = Int(errno); return out }
        let page = UInt64(getpagesize())
        let len = Int((UInt64(st.st_size) + page - 1) & ~(page - 1))
        errno = 0
        let p = mmap(nil, len, PROT_READ | PROT_EXEC, MAP_PRIVATE, fd, 0)
        out["ret"] = p == MAP_FAILED ? -1 : 0
        out["errno"] = Int(errno)
        if p != MAP_FAILED { munmap(p, len) }
        return out
    }

    /// Raw mremap_encrypted probe: map `path` with READ or READ|EXEC, call the
    /// syscall on [offset, offset+len), and read back the range. Unlike
    /// probeMremap this does not require the Mach-O header to be encrypted, so
    /// it can run controls (cryptid 0x10 on our own EXEC-mapped binary).
    private func rawCall(_ path: String, execMap: Bool, offset: UInt64, len: UInt64,
                         cryptid: UInt32, cputype: UInt32, cpusubtype: UInt32) -> [String: Any] {
        var out: [String: Any] = ["path": path, "execMap": execMap, "cryptid": cryptid,
                                  "offset": Int(offset), "len": len]
        let fd = open(path, O_RDONLY)
        guard fd >= 0 else { out["stage"] = "open"; out["errno"] = Int(errno); return out }
        defer { close(fd) }
        var st = stat()
        guard fstat(fd, &st) == 0 else { out["stage"] = "fstat"; out["errno"] = Int(errno); return out }
        let fsize = UInt64(st.st_size)
        out["size"] = fsize
        let page = UInt64(getpagesize())
        let mapLen = Int((fsize + page - 1) & ~(page - 1))
        let prot: Int32 = execMap ? (PROT_READ | PROT_EXEC) : PROT_READ
        errno = 0
        let base = mmap(nil, mapLen, prot, MAP_PRIVATE, fd, 0)
        guard base != MAP_FAILED, let raw = base else {
            out["stage"] = "mmap"; out["errno"] = Int(errno); return out
        }
        defer { munmap(raw, mapLen) }
        out["prot"] = Int(prot)

        guard offset + len <= fsize else { out["stage"] = "range"; return out }
        var before = Data(count: Int(len))
        before.withUnsafeMutableBytes { buf in
            _ = pread(fd, buf.baseAddress, Int(len), off_t(offset))
        }
        let addr = UInt64(UInt(bitPattern: raw)) + offset
        errno = 0
        let r = hd_mremap_encrypted(addr, len, cryptid, cputype, cpusubtype)
        out["ret"] = Int(r)
        out["syscallErrno"] = Int(errno)
        out["errnoText"] = String(cString: strerror(errno))
        if r != 0 { out["stage"] = "mremap-err"; return out }
        out["stage"] = "mremap-ok"
        let after = Data(bytes: raw.advanced(by: Int(offset)), count: Int(len))
        out["changed"] = before != after
        out["zerosBefore"] = before.reduce(0) { $0 + ($1 == 0 ? 1 : 0) }
        out["zerosAfter"] = after.reduce(0) { $0 + ($1 == 0 ? 1 : 0) }
        out["headBefore"] = before.prefix(16).map { String(format: "%02x", $0) }.joined()
        out["headAfter"] = after.prefix(16).map { String(format: "%02x", $0) }.joined()
        if let plain = String(data: after.prefix(4096), encoding: .isoLatin1) {
            out["asciiSamples"] = plain.components(separatedBy: .newlines)
                .filter { $0.count >= 4 }.prefix(4).map { String($0.prefix(48)) }
        }
        return out
    }

    private func start() {
        let docs = documents()
        let dir = docs.appendingPathComponent("phase4", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let logURL = dir.appendingPathComponent("progress.log")
        let resURL = dir.appendingPathComponent("result.json")
        try? FileManager.default.removeItem(at: logURL)
        try? FileManager.default.removeItem(at: resURL)

        func progress(_ s: String) {
            let line = ISO8601DateFormatter().string(from: Date()) + " " + s + "\n"
            if let h = try? FileHandle(forWritingTo: logURL) {
                h.seekToEndOfFile()
                h.write(line.data(using: .utf8)!)
                try? h.close()
            } else {
                try? line.write(to: logURL, atomically: true, encoding: .utf8)
            }
            NSLog("hotd0g-p4: %@", s)
        }

        DispatchQueue.global(qos: .userInitiated).async {
            var receipt: [String: Any] = [
                "started": ISO8601DateFormatter().string(from: Date()),
                "bundle": Bundle.main.bundleIdentifier ?? "?",
            ]
            receipt["identity"] = flatten(hd_identity())
            let conn = flatten(hd_connect())
            receipt["connect"] = conn
            progress("connect ok=\(conn["ok"] ?? "?")")

            // A) Bundle-container route: the fid= namespace over known bundles.
            let root = "/private/var/containers/Bundle/Application"
            let known: [(String, String, String)] = [
                ("local.ipalab.app", "E176028C-16F4-4A45-9091-92B66C157CA0", "IPADecrypt.app"),
                ("ai.capy.app", "9F4CA962-91F2-4FAF-AA8D-2326E93F0EA3", "Capy.app"),
                ("com.GLESign.HollowKnight", "144FFFB1-4105-4FC6-BD6C-9140C2BC5991", "HollowKnight.app"),
                ("com.superartwork.keycaps.beta", "3FCDF768-93F8-4A4E-B596-D3EF678ED52D", "Keycaps.app"),
                ("dev.serafim.fast.iphone", "6ADCA9E6-09F3-4D81-83BB-67258AE929B5", "Yab.app"),
            ]
            var grants: [[String: Any]] = []
            for (bid, u, app) in known {
                let dir = root + "/" + u
                let appPath = dir + "/" + app
                var row: [String: Any] = ["bundleID": bid, "appPath": appPath]
                let gd = flatten(hd_fid_grant(dir))
                let ga = flatten(hd_fid_grant(appPath))
                let la = flatten(hd_list(appPath))
                row["grantDir"] = gd
                row["grantApp"] = ga
                row["listAfter"] = la
                grants.append(row)
                progress("fid \(bid): dir=\(gd["stage"] ?? "?") app=\(ga["stage"] ?? "?") listErrno=\(la["errnoValue"] ?? "?")")
            }
            receipt["bundleFidGrants"] = grants

            // B) FairPlay cryptid=1 binary inside our own Documents (pushed from
            //    the host; the same bytes as the App Store IPA's main executable).
            let docs = self.documents()
            let probePath = docs.appendingPathComponent("probe.bin").path
            let st = flatten(hd_status(probePath))
            receipt["probeFileStatus"] = st
            progress("probe.bin exists=\(st["exists"] ?? "?") size=\(st["size"] ?? "?")")
            receipt["execMapSelf"] = self.probeExecMap(Bundle.main.executableURL?.path ?? "")
            receipt["execMapProbe"] = self.probeExecMap(probePath)
            let selfCopy = docs.appendingPathComponent("selfcopy.bin").path
            try? FileManager.default.removeItem(atPath: selfCopy)
            if let exe = Bundle.main.executableURL {
                try? FileManager.default.copyItem(at: exe, to: URL(fileURLWithPath: selfCopy))
            }
            receipt["execMapSelfCopy"] = self.probeExecMap(selfCopy)
            let bundleProbe = Bundle.main.path(forResource: "probe", ofType: "bin") ?? ""
            receipt["bundleProbePath"] = bundleProbe
            receipt["execMapBundleProbe"] = bundleProbe.isEmpty ? [:] : self.probeExecMap(bundleProbe)
            progress("execMap self=\(receipt["execMapSelf"] ?? "?") copy=\(receipt["execMapSelfCopy"] ?? "?") probe=\(receipt["execMapProbe"] ?? "?") bundleProbe=\(receipt["execMapBundleProbe"] ?? "?") path=\(bundleProbe)")
            var variants: [String: Any] = [:]
            for mode in ["rr", "rr-pre", "protect", "exec", "jit", "rr-base", "model", "model-pre"] {
                let override: UInt32? = mode.hasPrefix("model") ? 2 : nil
                let r = self.probeMremap(probePath, mode: mode, crypOverride: override)
                variants[mode] = r
                progress("probe.bin[\(mode)]: stage=\(r["stage"] ?? "?") prot=\(r["prot"] ?? "?") mprot=\(r["mprotectRet"] ?? "-") cryp=\(r["callCryptid"] ?? "?") ret=\(r["syscallRet"] ?? "?") errno=\(r["syscallErrno"] ?? "?") changed=\(r["changed"] ?? "-") head=\(r["headAfter"] ?? "")")
            }
            if !bundleProbe.isEmpty {
                for mode in ["rr", "exec", "model"] {
                    let override: UInt32? = mode.hasPrefix("model") ? 2 : nil
                    let r = self.probeMremap(bundleProbe, mode: mode, crypOverride: override)
                    variants["bundle-\(mode)"] = r
                    progress("bundleProbe[\(mode)]: stage=\(r["stage"] ?? "?") prot=\(r["prot"] ?? "?") mapErr=\(r["mapErrno"] ?? "-") cryp=\(r["callCryptid"] ?? "?") ret=\(r["syscallRet"] ?? "?") errno=\(r["syscallErrno"] ?? "?") changed=\(r["changed"] ?? "-") zeros=\(r["zerosAfter"] ?? "-") head=\(r["headAfter"] ?? "")")
                }
            }
            receipt["variants"] = variants

            // C) Controls and SC_Info-staged binary:
            //    * own executable mapped RX: cryptid 0x10 (null crypter) must succeed;
            //      cryptid 1 must fail without SC_Info.
            //    * probe READ mapping with cryptid 0x10 tests the vm_map EXEC check.
            //    * staged app layout (Documents/mmiapp with SC_Info) READ mapping:
            //      cryptid 2 bypasses the EXEC check, so a 0 return proves
            //      text_crypter_create("com.apple.unfree") opened the SINF.
            let selfExe = Bundle.main.executableURL?.path ?? ""
            var controls: [String: Any] = [:]
            controls["selfExecNull"] = self.rawCall(selfExe, execMap: true, offset: 0, len: 0x4000,
                                                    cryptid: 0x10, cputype: 0x0100000c, cpusubtype: 0)
            progress("ctl selfExecNull ret=\(controls["selfExecNull"].map { ($0 as? [String: Any])?["ret"] ?? "?" } ?? "?")")
            controls["selfExecUnfree"] = self.rawCall(selfExe, execMap: true, offset: 0, len: 0x4000,
                                                      cryptid: 1, cputype: 0x0100000c, cpusubtype: 0)
            progress("ctl selfExecUnfree ret=\(controls["selfExecUnfree"].map { ($0 as? [String: Any])?["ret"] ?? "?" } ?? "?")")
            controls["probeReadNull"] = self.rawCall(probePath, execMap: false, offset: 0x4000, len: 0x4000,
                                                     cryptid: 0x10, cputype: 0x0100000c, cpusubtype: 0)
            progress("ctl probeReadNull ret=\(controls["probeReadNull"].map { ($0 as? [String: Any])?["ret"] ?? "?" } ?? "?") err=\(controls["probeReadNull"].map { ($0 as? [String: Any])?["syscallErrno"] ?? "?" } ?? "?")")
            for (tag, rel) in [("small", "mmiapp/MiniMotorwaysIntro"), ("full", "mmifull/MiniMotorwaysIntro")] {
                let staged = docs.appendingPathComponent(rel).path
                let stagedExists = FileManager.default.fileExists(atPath: staged)
                receipt["staged_\(tag)_path"] = staged
                receipt["staged_\(tag)_exists"] = stagedExists
                progress("staged[\(tag)] exists=\(stagedExists) path=\(staged)")
                if stagedExists {
                    receipt["execMapStaged_\(tag)"] = self.probeExecMap(staged)
                    for (name, cid) in [("readNull", UInt32(0x10)), ("readUnfree", UInt32(1)), ("readModel", UInt32(2))] {
                        let r = self.rawCall(staged, execMap: false, offset: 0x4000, len: 0x4000,
                                             cryptid: cid, cputype: 0x0100000c, cpusubtype: 0)
                        controls["\(tag)_\(name)"] = r
                        progress("staged[\(tag)/\(name)] stage=\(r["stage"] ?? "?") ret=\(r["ret"] ?? "?") err=\(r["syscallErrno"] ?? "?") changed=\(r["changed"] ?? "-") zeros=\(r["zerosBefore"] ?? "-")->\(r["zerosAfter"] ?? "-") head=\(r["headAfter"] ?? "")")
                    }
                }
            }
            receipt["controls"] = controls
            receipt["finished"] = ISO8601DateFormatter().string(from: Date())
            if let data = try? JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: resURL)
                progress("wrote result.json \(data.count) B")
            } else {
                progress("json encode failed")
            }
            DispatchQueue.main.async { summary = "phase4 done" }
        }
        summary = "phase4 running"
    }
}
