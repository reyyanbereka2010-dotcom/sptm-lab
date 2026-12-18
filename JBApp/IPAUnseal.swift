/**
 * [INPUT]: SandboxMCM.installedApps / withBundleAccess / ZipLite (class-7
 *          Bundle-container extension + stored-method IPA writer);
 *          Darwin open/mmap/pread/pwrite/munmap; the libSystem `syscall`
 *          symbol. SYS_mremap_encrypted = 489 (sys/syscall.h, iPhoneOS 27.2).
 * [OUTPUT]: IPAUnseal.run(args:) — the `unseal` builtin.
 *           `unseal scan`           every installed app: cryptid of the main
 *                                   executable plus the mremap_encrypted errno.
 *           `unseal probe <bundle>` one app, main executable only.
 *           `unseal dump <bundle>`  decrypt every FairPlay-encrypted Mach-O in
 *                                   the bundle and pack a cleartext IPA into
 *                                   Documents/unsealed-<name>.ipa.
 * [POS]: IPA-decryption lane. Mirrors what dyld does at load: map the encrypted
 *        Mach-O, call `mremap_encrypted` over the __TEXT range, read the pager-
 *        decrypted bytes back. The kernel gate (kern_mman.c) resolves the vnode
 *        path and calls text_crypter_create("com.apple.unfree"), so the errno
 *        is the FairPlay authorization verdict: EPERM = kIOReturnNotPrivileged.
 */
import Darwin
import Foundation

private typealias Syscall5Fn = @convention(c) (Int32, Int, Int, Int, Int, Int) -> Int32

enum IPAUnseal {

    /// SYS_mremap_encrypted — int mremap_encrypted(addr, len, cryptid, cputype, cpusubtype)
    static let syscallNumber = 489

    private static let syscall5: Syscall5Fn? = {
        guard let h = dlopen("/usr/lib/libSystem.B.dylib", RTLD_LAZY),
              let p = dlsym(h, "syscall") else { return nil }
        return unsafeBitCast(p, to: Syscall5Fn.self)
    }()

    // MARK: - Mach-O

    struct MachO {
        var magic: UInt32 = 0
        var cputype: UInt32 = 0
        var cpusubtype: UInt32 = 0
        var fat = false
        var hasCrypt = false
        var cryptID: UInt32 = 0
        var cryptOff: UInt32 = 0
        var cryptSize: UInt32 = 0
        var cryptCmdOff: Int = -1
        var textFileOff: UInt64 = 0
        var textVMSize: UInt64 = 0
    }

    static func le32(_ p: UnsafeRawBufferPointer, _ o: Int) -> UInt32 {
        guard o >= 0, o + 4 <= p.count else { return 0 }
        return UInt32(p[o]) | UInt32(p[o + 1]) << 8
            | UInt32(p[o + 2]) << 16 | UInt32(p[o + 3]) << 24
    }

    static func le64(_ p: UnsafeRawBufferPointer, _ o: Int) -> UInt64 {
        UInt64(le32(p, o)) | (UInt64(le32(p, o + 4)) << 32)
    }

    /// Parse the thin 64-bit Mach-O header through the load commands:
    /// LC_ENCRYPTION_INFO_64 (0x2C) and the __TEXT segment (0x19).
    static func parseMachO(_ head: Data) -> MachO {
        var m = MachO()
        head.withUnsafeBytes { raw in
            m.magic = le32(raw, 0)
            if m.magic == 0xBEBAFECA || m.magic == 0xBFBAFECA { m.fat = true; return }
            guard m.magic == 0xFEEDFACF else { return }
            m.cputype = le32(raw, 4)
            m.cpusubtype = le32(raw, 8)
            let ncmds = Int(le32(raw, 16))
            var off = 32
            var seen = 0
            while seen < ncmds && off + 8 <= raw.count {
                let cmd = le32(raw, off)
                let cmdsize = Int(le32(raw, off + 4))
                if cmdsize < 8 || off + cmdsize > raw.count { break }
                if cmd == 0x2C, cmdsize >= 24 {
                    m.hasCrypt = true
                    m.cryptOff = le32(raw, off + 8)
                    m.cryptSize = le32(raw, off + 12)
                    m.cryptID = le32(raw, off + 16)
                    m.cryptCmdOff = off
                } else if cmd == 0x19, cmdsize >= 72 {
                    let name = Array(raw[off + 8 ..< off + 24])
                    if name.starts(with: Array("__TEXT".utf8)) {
                        m.textVMSize = le64(raw, off + 32)
                        m.textFileOff = le64(raw, off + 40)
                    }
                }
                off += cmdsize
                seen += 1
            }
        }
        return m
    }

    // MARK: - decrypt one Mach-O

    struct Decrypted {
        var ok = false
        var errnoValue: Int32 = 0
        var stage = ""
        var detail = ""
        var plain: Data? = nil   // crypt range as decrypted by the pager
        var file: Data? = nil    // whole file with plaintext range + cryptid 0
    }

    private static func zeroCount(_ d: Data) -> Int {
        d.reduce(0) { $0 + ($1 == 0 ? 1 : 0) }
    }

    private static func slot(_ dat: inout Data, _ off: Int, _ value: UInt32) {
        guard off >= 0, off + 4 <= dat.count else { return }
        dat.replaceSubrange(off..<(off + 4), with: [UInt8(value & 0xFF),
                                                  UInt8((value >> 8) & 0xFF),
                                                  UInt8((value >> 16) & 0xFF),
                                                  UInt8((value >> 24) & 0xFF)])
    }

    /// Map the file the way dyld does and call mremap_encrypted over the crypt
    /// range. On success the crypt range is read back from the pager, and with
    /// `dump` the whole file is reassembled with cryptid 0.
    static func decryptFile(_ path: String, dump: Bool) -> Decrypted {
        var out = Decrypted()
        let fd = open(path, O_RDONLY)
        guard fd >= 0 else { out.stage = "open"; out.errnoValue = errno; return out }
        defer { close(fd) }
        var st = stat()
        guard fstat(fd, &st) == 0 else { out.stage = "fstat"; out.errnoValue = errno; return out }
        let fsize = UInt64(st.st_size)
        guard fsize > 64 else { out.stage = "size"; return out }
        guard let raw = mmap(nil, Int(fsize), PROT_READ | PROT_EXEC, MAP_PRIVATE, fd, 0),
              raw != MAP_FAILED else {
            out.stage = "mmap"; out.errnoValue = errno; return out
        }
        defer { munmap(raw, Int(fsize)) }

        let head = Data(bytes: raw, count: min(Int(fsize), 0x10000))
        let m = parseMachO(head)
        out.detail = "magic=0x\(String(m.magic, radix: 16)) cryptid=\(m.cryptID) cryptoff=0x\(String(m.cryptOff, radix: 16)) cryptsize=0x\(String(m.cryptSize, radix: 16))"
        if m.fat { out.stage = "fat (unsupported here)"; return out }
        guard m.hasCrypt, m.cryptID != 0 else { out.stage = "cleartext"; out.ok = true; return out }
        let cryptEnd = UInt64(m.cryptOff) + UInt64(m.cryptSize)
        guard m.cryptSize > 0, cryptEnd <= fsize else { out.stage = "range"; return out }

        let page = UInt64(getpagesize())
        let mapEnd = (fsize + page - 1) & ~(page - 1)
        var len = (cryptEnd + page - 1) & ~(page - 1)
        if len > mapEnd { len = mapEnd }

        var before = Data(count: Int(m.cryptSize))
        before.withUnsafeMutableBytes { buf in
            _ = pread(fd, buf.baseAddress, Int(m.cryptSize), off_t(m.cryptOff))
        }

        guard let sys = syscall5 else { out.stage = "no-syscall-symbol"; return out }
        errno = 0
        let r = sys(Int32(syscallNumber), Int(bitPattern: raw), Int(len),
                    Int(m.cryptID), Int(m.cputype), Int(m.cpusubtype))
        if r != 0 {
            out.stage = "mremap_encrypted"
            out.errnoValue = errno
            return out
        }

        // Fault the crypt range in: every page in it is now served by the
        // apple-protected pager, which decrypts on page-in.
        let after = Data(bytes: raw.advanced(by: Int(m.cryptOff)), count: Int(m.cryptSize))
        out.ok = true
        out.stage = "decrypted"
        out.plain = after
        out.detail += " len=0x\(String(len, radix: 16)) zeros=\(zeroCount(before))->\(zeroCount(after)) changed=\(before != after)"

        if dump, var full = try? Data(contentsOf: URL(fileURLWithPath: path)),
           full.count == Int(fsize) {
            full.replaceSubrange(Int(m.cryptOff)..<(Int(m.cryptOff) + Int(m.cryptSize)), with: after)
            slot(&full, m.cryptCmdOff + 16, 0)
            out.file = full
        }
        return out
    }

    static func describe(_ d: Decrypted) -> String {
        var s = d.detail
        if d.stage == "decrypted" { s = "DECRYPTED " + s }
        else if d.stage == "cleartext" { s = "cleartext " + s }
        else { s += " stage=\(d.stage) errno=\(d.errnoValue) (\(String(cString: strerror(d.errnoValue))))" }
        return s
    }

    // MARK: - bundle resolution

    static func resolveBundle(_ query: String) -> String? {
        if query.hasPrefix("/") { return query }
        return SandboxMCM.installedApps().first(where: { $0.id == query })?.url
    }

    static func executableName(via: String) -> String? {
        if let data = try? Data(contentsOf: URL(fileURLWithPath: via + "/Info.plist")),
           let plist = try? PropertyListSerialization.propertyList(from: data, options: [], format: nil) as? [String: Any],
           let exe = plist["CFBundleExecutable"] as? String, !exe.isEmpty {
            return exe
        }
        return Bundle(path: via)?.executableURL?.lastPathComponent
    }

    // MARK: - commands

    static let usage = """
        unseal: usage:
          unseal scan              every installed app: cryptid + mremap errno
          unseal probe <bundle>    one app, main executable
          unseal dump <bundle>     decrypt the bundle, pack Documents/unsealed-<name>.ipa

        """

    static func run(args: [String]) -> String {
        guard let mode = args.first else { return usage }
        switch mode {
        case "scan": return scan()
        case "probe", "dump":
            guard args.count > 1 else { return usage }
            return one(query: args[1], dump: mode == "dump")
        default: return usage
        }
    }

    static func one(query: String, dump: Bool) -> String {
        guard let bundle = resolveBundle(query) else {
            return "unseal: no installed app '\(query)' (run `apps`)\n"
        }
        var out = "unseal \(dump ? "dump" : "probe"): uid=\(getuid()) bundle=\(bundle)\n"
        let (res, err) = SandboxMCM.withBundleAccess(bundle) { via -> String in
            if dump { return dumpBundle(via: via, bundle: bundle, docs: documents()) }
            guard let exe = executableName(via: via) else {
                return "  executable=(Info.plist unreadable with token)\n"
            }
            let d = decryptFile(via + "/" + exe, dump: false)
            return "  exe=\(exe)\n  " + describe(d) + "\n"
        }
        out += res ?? "  \(err)\n"
        return out
    }

    static func documents() -> URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }

    static func scan() -> String {
        let apps = SandboxMCM.installedApps().sorted(by: { $0.id < $1.id })
        var out = "unseal scan: uid=\(getuid()) apps=\(apps.count)\n"
        for a in apps {
            let (res, err) = SandboxMCM.withBundleAccess(a.url) { via -> String in
                guard let exe = executableName(via: via) else { return "exe=?" }
                let d = decryptFile(via + "/" + exe, dump: false)
                return "exe=\(exe) " + describe(d)
            }
            out += "  \(a.id): " + (res ?? "NO-TOKEN (\(err))") + "\n"
        }
        return out
    }

    static func dumpBundle(via: String, bundle: String, docs: URL) -> String {
        let fm = FileManager.default
        let appDir = (bundle as NSString).lastPathComponent
        let rootURL = URL(fileURLWithPath: via)
        let prefix = rootURL.path + "/"
        var files: [String] = []
        if let en = fm.enumerator(at: rootURL, includingPropertiesForKeys: [.isDirectoryKey],
                                  options: [], errorHandler: nil) {
            for case let u as URL in en {
                let p = u.path
                guard p.hasPrefix(prefix) else { continue }
                var isDir: ObjCBool = false
                if fm.fileExists(atPath: p, isDirectory: &isDir), !isDir.boolValue {
                    files.append(String(p.dropFirst(prefix.count)))
                }
            }
        }
        files.sort()
        var out = "  files=\(files.count)\n"
        let ipaURL = docs.appendingPathComponent("unsealed-\(appDir.replacingOccurrences(of: ".app", with: "")).ipa")
        try? fm.removeItem(at: ipaURL)
        do {
            let zw = try SandboxMCM.ZipLite(url: ipaURL)
            var total = 0, skipped = 0, encrypted = 0, decrypted = 0, failed = 0
            for rel in files {
                let p = via + "/" + rel
                var data: Data? = nil
                if let fh = FileHandle(forReadingAtPath: p) {
                    let head = fh.readData(ofLength: 64)
                    fh.closeFile()
                    let m = parseMachO(head)
                    if m.magic == 0xFEEDFACF {
                        if m.hasCrypt, m.cryptID != 0 {
                            encrypted += 1
                            let d = decryptFile(p, dump: true)
                            if d.ok, let full = d.file {
                                decrypted += 1
                                data = full
                                out += "  DECRYPT \(rel)  \(describe(d))\n"
                            } else {
                                failed += 1
                                out += "  FAIL \(rel)  \(describe(d))\n"
                                data = try? Data(contentsOf: URL(fileURLWithPath: p))
                            }
                        } else {
                            out += "  clean \(rel) cryptid=\(m.cryptID)\n"
                        }
                    }
                }
                if data == nil { data = try? Data(contentsOf: URL(fileURLWithPath: p)) }
                guard let payload = data else { skipped += 1; continue }
                try zw.add(name: "Payload/\(appDir)/\(rel)", data: payload)
                total += payload.count
            }
            try zw.finish()
            let sz = (try? fm.attributesOfItem(atPath: ipaURL.path))?[.size] as? Int ?? 0
            return out + "  encrypted=\(encrypted) decrypted=\(decrypted) failed=\(failed) skipped=\(skipped)\n"
                + "  WROTE \(ipaURL.path)  file=\(sz) B  payload=\(total) B\n"
        } catch {
            return out + "  zip failed: \(error)\n"
        }
    }
}
