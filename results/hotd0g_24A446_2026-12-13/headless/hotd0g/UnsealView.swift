/**
 * [INPUT]: the C variadic shim `hd_mremap_encrypted` from Bridging-Header.h;
 *          FairPlay-encrypted Mach-O payloads copied into this app bundle
 *          (`MiniMotorwaysIntro`, `UnityFramework`) beside the SINF/supplemental
 *          files in `SC_Info/`; CryptoKit for output hashes.
 * [OUTPUT]: UnsealView — phase-5 FairPlay unsealer. For each staged encrypted
 *           Mach-O in the app bundle it maps the file PROT_READ, registers the
 *           decrypting pager with mremap_encrypted(cryptid=2, the model tuning
 *           that skips vm_map_apple_protected's EXEC requirement), reads the
 *           whole file back through the pager into Documents/phase5/<name>.decrypted,
 *           zeroes LC_ENCRYPTION_INFO_64.cryptid, and records receipts plus
 *           per-file SHA-256 in Documents/phase5/{progress.log,result.json}.
 * [POS]: headless unseal carrier of the hotd0g proof app. FairPlay succeeds
 *        only when the SINF is inside this signed bundle (fairplayd is denied
 *        on another app's Documents); this view turns the measured gate into
 *        full plaintext binaries.
 */
import SwiftUI
import Foundation
import CryptoKit

struct UnsealView: View {
    @State private var summary = "phase5 starting"

    var body: some View {
        Text(summary).font(.system(.footnote, design: .monospaced))
            .task { start() }
    }

    private func le32(_ p: Data, _ o: Int) -> UInt32 {
        guard o >= 0, o + 4 <= p.count else { return 0 }
        return p.withUnsafeBytes { raw in
            let b = raw.bindMemory(to: UInt8.self)
            return UInt32(b[o]) | UInt32(b[o + 1]) << 8
                | UInt32(b[o + 2]) << 16 | UInt32(b[o + 3]) << 24
        }
    }

    private struct CryptFields {
        var magic: UInt32 = 0
        var cputype: UInt32 = 0
        var cpusubtype: UInt32 = 0
        var hasCrypt = false
        var cryptoff: UInt32 = 0
        var cryptsize: UInt32 = 0
        var cryptid: UInt32 = 0
        var cryptidOffset: Int = 0
    }

    private func parseCrypt(_ head: Data) -> CryptFields {
        var out = CryptFields()
        out.magic = le32(head, 0)
        guard out.magic == 0xFEEDFACF else { return out }
        out.cputype = le32(head, 4)
        out.cpusubtype = le32(head, 8)
        let ncmds = Int(le32(head, 16))
        var off = 32
        var seen = 0
        while seen < ncmds && off + 8 <= head.count {
            let cmd = le32(head, off)
            let cmdsize = Int(le32(head, off + 4))
            if cmdsize < 8 || off + cmdsize > head.count { break }
            if cmd == 0x2C, cmdsize >= 24 {
                out.hasCrypt = true
                out.cryptoff = le32(head, off + 8)
                out.cryptsize = le32(head, off + 12)
                out.cryptid = le32(head, off + 16)
                out.cryptidOffset = off + 16
            }
            off += cmdsize
            seen += 1
        }
        return out
    }

    private func hex(_ data: Data) -> String {
        data.prefix(32).map { String(format: "%02x", $0) }.joined()
    }

    private func sha256File(_ path: String) -> String? {
        let fd = open(path, O_RDONLY)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        var hasher = SHA256()
        var buf = [UInt8](repeating: 0, count: 1 << 20)
        while true {
            let n = read(fd, &buf, buf.count)
            if n <= 0 { break }
            hasher.update(data: Data(buf[0..<n]))
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }

    /// Decrypt one staged Mach-O from the app bundle. The binary must be
    /// byte-identical to the original App Store binary so its SINF matches.
    private func decryptOne(_ name: String, outDir: URL, progress: (String) -> Void) -> [String: Any] {
        var out: [String: Any] = ["name": name]
        let inPath = Bundle.main.bundleURL.appendingPathComponent(name).path
        out["input"] = inPath
        let fd = open(inPath, O_RDONLY)
        guard fd >= 0 else {
            out["stage"] = "open"; out["errno"] = Int(errno)
            return out
        }
        defer { close(fd) }
        var st = stat()
        guard fstat(fd, &st) == 0 else {
            out["stage"] = "fstat"; out["errno"] = Int(errno)
            return out
        }
        let fsize = UInt64(st.st_size)
        out["size"] = fsize
        guard fsize > 0x4000 else { out["stage"] = "too-small"; return out }

        let page = UInt64(getpagesize())
        let mapLen = Int((fsize + page - 1) & ~(page - 1))
        errno = 0
        let base = mmap(nil, mapLen, PROT_READ, MAP_PRIVATE, fd, 0)
        guard base != MAP_FAILED, let raw = base else {
            out["stage"] = "mmap"; out["errno"] = Int(errno)
            return out
        }
        defer { munmap(raw, mapLen) }

        let head = Data(bytes: raw, count: 0x4000)
        let info = parseCrypt(head)
        out["magic"] = String(format: "0x%08x", info.magic)
        out["cputype"] = info.cputype
        out["cpusubtype"] = info.cpusubtype
        out["cryptidOriginal"] = info.cryptid
        out["cryptoff"] = String(format: "0x%x", info.cryptoff)
        out["cryptsize"] = String(format: "0x%x", info.cryptsize)
        guard info.magic == 0xFEEDFACF, info.hasCrypt, info.cryptid != 0 else {
            out["stage"] = "not-encrypted"
            return out
        }
        let cryptEnd = UInt64(info.cryptoff) + UInt64(info.cryptsize)
        guard info.cryptsize > 0, cryptEnd <= fsize,
              UInt64(info.cryptoff) % page == 0,
              UInt64(info.cryptsize) % page == 0 else {
            out["stage"] = "unaligned-or-range"
            return out
        }

        let sampleLen = min(4096, Int(info.cryptsize))
        var before = Data(count: sampleLen)
        before.withUnsafeMutableBytes { buf in
            _ = pread(fd, buf.baseAddress, sampleLen, off_t(info.cryptoff))
        }
        out["cipherHead"] = hex(before)

        // CRYPTID_MODEL_ENCRYPTION (2): text_crypter_create still resolves
        // com.apple.unfree, but vm_map_apple_protected skips the EXEC check, so
        // a PROT_READ mapping is accepted and the pager decrypts on fault.
        errno = 0
        let addr = UInt64(UInt(bitPattern: raw)) + UInt64(info.cryptoff)
        let r = hd_mremap_encrypted(addr, UInt64(info.cryptsize), 2,
                                    info.cputype, info.cpusubtype)
        out["syscallRet"] = Int(r)
        out["syscallErrno"] = Int(errno)
        if r != 0 {
            out["stage"] = "mremap_encrypted"
            out["errnoText"] = String(cString: strerror(errno))
            return out
        }

        let after = Data(bytes: raw.advanced(by: Int(info.cryptoff)), count: sampleLen)
        out["cipherChanged"] = before != after
        out["plainHead"] = hex(after)

        let outURL = outDir.appendingPathComponent("\(name).decrypted")
        let outPath = outURL.path
        unlink(outPath)
        let ofd = open(outPath, O_WRONLY | O_CREAT | O_TRUNC, 0o644)
        guard ofd >= 0 else {
            out["stage"] = "create-output"; out["errno"] = Int(errno)
            return out
        }
        var written: UInt64 = 0
        var writeErr = 0
        while written < fsize {
            let n = min(UInt64(1 << 20), fsize - written)
            let p = raw.advanced(by: Int(written))
            let res = write(ofd, p, Int(n))
            if res <= 0 {
                writeErr = Int(errno)
                break
            }
            written += UInt64(res)
        }
        var zeroCryptid: UInt32 = 0
        let patchRes = pwrite(ofd, &zeroCryptid, 4, off_t(info.cryptidOffset))
        let patchErr = Int(errno)
        fsync(ofd)
        close(ofd)
        out["written"] = written
        if writeErr != 0 || written != fsize {
            out["stage"] = "write-output"; out["errno"] = writeErr
            return out
        }
        out["cryptidPatchRet"] = Int(patchRes)
        out["cryptidPatchErrno"] = patchErr
        guard patchRes == 4 else {
            out["stage"] = "patch-cryptid"
            return out
        }
        out["output"] = outPath
        out["outputSha256"] = sha256File(outPath) ?? "?"
        out["stage"] = "decrypted"
        progress("\(name): OK size=\(fsize) sha256=\(out["outputSha256"] ?? "?") head=\(out["plainHead"] ?? "?")")
        return out
    }

    private func start() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let dir = docs.appendingPathComponent("phase5", isDirectory: true)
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
            NSLog("hotd0g-p5: %@", s)
        }

        DispatchQueue.global(qos: .userInitiated).async {
            var receipt: [String: Any] = [
                "started": ISO8601DateFormatter().string(from: Date()),
                "bundle": Bundle.main.bundleIdentifier ?? "?",
                "bundlePath": Bundle.main.bundleURL.path,
            ]
            let scInfo = Bundle.main.bundleURL.appendingPathComponent("SC_Info").path
            receipt["scInfoFiles"] = (try? FileManager.default.contentsOfDirectory(atPath: scInfo))?.sorted() ?? []
            progress("start bundle=\(Bundle.main.bundleURL.path)")
            var files: [String: Any] = [:]
            for name in ["MiniMotorwaysIntro", "UnityFramework"] {
                let inPath = Bundle.main.bundleURL.appendingPathComponent(name).path
                files[name] = FileManager.default.fileExists(atPath: inPath)
            }
            receipt["stagedFiles"] = files
            progress("staged files=\(files) scInfo=\(receipt["scInfoFiles"] ?? [])")

            var targets: [String: Any] = [:]
            for name in ["MiniMotorwaysIntro", "UnityFramework"] {
                progress("\(name): begin")
                let r = self.decryptOne(name, outDir: dir, progress: progress)
                targets[name] = r
                if (r["stage"] as? String) != "decrypted" {
                    progress("\(name): FAIL stage=\(r["stage"] ?? "?") errno=\(r["errno"] ?? r["syscallErrno"] ?? "-")")
                }
                receipt["targets"] = targets
                if let data = try? JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]) {
                    try? data.write(to: resURL)
                }
            }
            receipt["finished"] = ISO8601DateFormatter().string(from: Date())
            if let data = try? JSONSerialization.data(withJSONObject: receipt, options: [.prettyPrinted, .sortedKeys]) {
                try? data.write(to: resURL)
                progress("wrote result.json \(data.count) B")
            }
            DispatchQueue.main.async { summary = "phase5 done" }
        }
        summary = "phase5 running"
    }
}
