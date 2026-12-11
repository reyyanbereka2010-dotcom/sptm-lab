import Darwin
import Foundation

// The Darwin overlay marks sys_icache_invalidate private; the imported C symbol
// is still present, so bind it by name. Without it the written instructions may
// sit in a stale instruction cache and the call in section D tests nothing.
@_silgen_name("sys_icache_invalidate")
private func jitFlushICache(_ start: UnsafeMutableRawPointer?, _ len: Int)

/// [INPUT]: depends on Darwin (mmap, mprotect, sysctlbyname, getpid/getuid) and on
///          libdyld symbols resolved through dlsym on the rtld handle
///          (_dyld_image_count, _dyld_get_image_name, _dyld_get_image_header,
///          _dyld_get_image_vmaddr_slide), matching the dlsym convention already
///          used by SSHServer's dyld command; depends on libsystem_pthread's
///          pthread_jit_write_protect_* resolved weakly; depends on
///          spby_catch_fault/spby_last_fault_* from JBApp/FaultTrap.c to survive
///          a refused execution, and on sys_icache_invalidate bound by name.
/// [OUTPUT]: exports `enum JitProbe` with `run(includeExecution:) -> String` and
///          `emit(includeExecution:_:)` for line-at-a-time delivery. Sections A
///          to D: loaded JavaScriptCore identity by LC_UUID, executable-memory
///          right matrix, pointer-authentication facts, and whether the process
///          can execute a page it wrote.
/// [POS]: the on-device JIT baseline of the jsc27 lane. It answers two questions
///        the fix-diff cannot: which JavaScriptCore binary this process actually
///        maps, and what executable-memory rights an unentitled app process
///        holds on this boot. Section D is destructive by design — the platform
///        answers a refused execution with SIGKILL, which no in-process handler
///        can catch, so `emit` streams and callers that must survive pass
///        includeExecution: false. It does not touch WebKit and makes no claim
///        about the WebContent process, which runs under Apple's own JIT
///        entitlement. It does not attack anything.
enum JitProbe {

    // The LC_UUID of the JavaScriptCore image extracted from the 24A446
    // dyld shared cache and analysed by jsc27/diff_jsc.py. A match proves the
    // device runs the same binary that the diff and the refs scan describe.
    static let pinnedJSCUUID = "491B0C39-BD9E-38D5-8E0B-99717AC3531B"
    static let pinnedWebKit = "625.1.29.10.33"

    // =================================================================================
    // Section A: loaded JavaScriptCore identity
    // =================================================================================
    private static func uuidText(_ bytes: UnsafeRawPointer) -> String {
        let b = bytes.assumingMemoryBound(to: UInt8.self)
        func hex(_ i: Int) -> String { String(format: "%02X", b[i]) }
        var s = ""
        for i in 0..<4 { s += hex(i) }
        s += "-"
        for i in 4..<6 { s += hex(i) }
        s += "-"
        for i in 6..<8 { s += hex(i) }
        s += "-"
        for i in 8..<10 { s += hex(i) }
        s += "-"
        for i in 10..<16 { s += hex(i) }
        return s
    }

    /// (uuid, vmaddr, entryoff) from a fat/thin Mach-O header, or nil.
    private static func machInfo(_ header: UnsafeRawPointer) -> (String, UInt64)? {
        let magic = header.load(as: UInt32.self)
        guard magic == 0xFEEDFACF else { return nil }
        let ncmds = header.load(fromByteOffset: 16, as: UInt32.self)
        var p = 32
        var uuid: String?
        var textAddr: UInt64 = 0
        for _ in 0..<ncmds {
            let cmd = header.load(fromByteOffset: p, as: UInt32.self)
            let size = header.load(fromByteOffset: p + 4, as: UInt32.self)
            if cmd == 0x1B { // LC_UUID
                uuid = uuidText(header + p + 8)
            } else if cmd == 0x19 { // LC_SEGMENT_64
                let name = String(cString: (header + p + 8).assumingMemoryBound(to: CChar.self))
                if name == "__TEXT" {
                    textAddr = header.load(fromByteOffset: p + 24, as: UInt64.self)
                }
            }
            if size == 0 { break }
            p += Int(size)
        }
        guard let u = uuid else { return nil }
        return (u, textAddr)
    }

    private static func sectionA() -> [String] {
        var out = ["[A] loaded JavaScriptCore identity"]
        let rtld = UnsafeMutableRawPointer(bitPattern: -2) // RTLD_DEFAULT
        guard let countSym = dlsym(rtld, "_dyld_image_count"),
              let nameSym = dlsym(rtld, "_dyld_get_image_name"),
              let headerSym = dlsym(rtld, "_dyld_get_image_header"),
              let slideSym = dlsym(rtld, "_dyld_get_image_vmaddr_slide")
        else {
            out.append("  dyld accessors unavailable")
            return out
        }
        let fCount = unsafeBitCast(countSym, to: (@convention(c) () -> UInt32).self)
        let fName = unsafeBitCast(nameSym, to: (@convention(c) (UInt32) -> UnsafePointer<CChar>?).self)
        let fHeader = unsafeBitCast(headerSym, to: (@convention(c) (UInt32) -> UnsafeMutableRawPointer?).self)
        let fSlide = unsafeBitCast(slideSym, to: (@convention(c) (UInt32) -> Int).self)

        var found = false
        let n = fCount()
        for i in 0..<n {
            guard let cname = fName(i) else { continue }
            let path = String(cString: cname)
            guard path.contains("JavaScriptCore") else { continue }
            found = true
            if let hdr = fHeader(i), let info = machInfo(hdr) {
                let slide = fSlide(i)
                let match = info.0 == pinnedJSCUUID
                out.append("  path   : \(path)")
                out.append("  uuid   : \(info.0)")
                out.append("  pinned : \(pinnedJSCUUID)  match=\(match ? "YES" : "NO")")
                out.append("  slide  : 0x\(String(slide, radix: 16))")
                out.append("  text   : 0x\(String(info.1, radix: 16)) -> 0x\(String(UInt64(bitPattern: Int64(info.1) &+ Int64(slide)), radix: 16))")
            } else {
                out.append("  path   : \(path)  (header unreadable)")
            }
        }
        if !found {
            out.append("  JavaScriptCore not mapped in this process")
            out.append("  expected on 24A446 : \(pinnedJSCUUID)  (WebKit \(pinnedWebKit))")
            out.append("  note   : JSC is normally private to WebContent, not the app")
        }
        return out
    }

    // =================================================================================
    // Section B: executable-memory right matrix
    // =================================================================================
    private static func errnoName() -> String {
        String(cString: strerror(errno))
    }

    private static func attempt(_ label: String,
                                _ prot: Int32,
                                _ flags: Int32,
                                repatch: Int32?) -> String {
        let size = 16384
        let p = mmap(nil, size, prot, flags, -1, 0)
        guard p != MAP_FAILED, let base = p else {
            return "  \(label) : FAILED  errno \(errno) (\(errnoName()))"
        }
        var tail = "ok base=\(base)"
        if let newProt = repatch {
            let rc = mprotect(base, size, newProt)
            if rc != 0 {
                tail += "  then mprotect(0x\(String(newProt, radix: 16))) FAILED errno \(errno) (\(errnoName()))"
            } else {
                tail += "  then mprotect(0x\(String(newProt, radix: 16))) ok"
            }
        }
        munmap(base, size)
        return "  \(label) : \(tail)"
    }

    private static func sectionB() -> [String] {
        var out = ["[B] executable-memory rights in this process"]
        let RW = Int32(PROT_READ | PROT_WRITE)
        let RX = Int32(PROT_READ | PROT_EXEC)
        let RWX = Int32(PROT_READ | PROT_WRITE | PROT_EXEC)
        let ANON = Int32(MAP_PRIVATE | MAP_ANON)
        let ANON_JIT = Int32(MAP_PRIVATE | MAP_ANON | MAP_JIT)

        out.append("  pid=\(getpid()) uid=\(getuid()) euid=\(geteuid())")
        out.append(attempt("mmap RWX + MAP_JIT", RWX, ANON_JIT, repatch: nil))
        out.append(attempt("mmap RW  + MAP_JIT", RW, ANON_JIT, repatch: RWX))
        out.append(attempt("mmap RWX, no MAP_JIT", RWX, ANON, repatch: nil))
        out.append(attempt("mmap RW  -> mprotect RX", RW, ANON, repatch: RX))
        out.append(attempt("mmap RW  -> mprotect RWX", RW, ANON, repatch: RWX))

        if let sym = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "pthread_jit_write_protect_supported_np") {
            let f = unsafeBitCast(sym, to: (@convention(c) () -> Int32).self)
            out.append("  pthread_jit_write_protect_supported_np() = \(f())")
        } else {
            out.append("  pthread_jit_write_protect_supported_np: absent")
        }
        return out
    }

    // =================================================================================
    // Section C: hardware pointer-authentication facts
    // =================================================================================
    private static func sysctlInt(_ name: String) -> String {
        var v: Int32 = 0
        var size = MemoryLayout<Int32>.size
        guard sysctlbyname(name, &v, &size, nil, 0) == 0 else { return "?" }
        return "\(v)"
    }

    private static func sysctlString(_ name: String) -> String {
        var size = 0
        guard sysctlbyname(name, nil, &size, nil, 0) == 0, size > 0 else { return "?" }
        var buf = [UInt8](repeating: 0, count: size)
        guard sysctlbyname(name, &buf, &size, nil, 0) == 0 else { return "?" }
        return String(decoding: buf.prefix(size).filter { $0 != 0 }, as: UTF8.self)
    }

    private static func sectionC() -> [String] {
        var out = ["[C] pointer authentication and hardware facts"]
        for key in ["hw.optional.arm.FEAT_PAuth",
                    "hw.optional.arm.FEAT_PAuth2",
                    "hw.optional.arm.FEAT_FPAC",
                    "hw.optional.arm.FEAT_FlagM",
                    "hw.optional.arm.FEAT_LSE",
                    "hw.optional.armv8_1_atomics"] {
            out.append("  \(key) = \(sysctlInt(key))")
        }
        out.append("  hw.cpusubtype = \(sysctlInt("hw.cpusubtype"))")
        out.append("  hw.cputype = \(sysctlInt("hw.cputype"))")
        out.append("  hw.machine = \(sysctlString("hw.machine"))")
        out.append("  kern.osversion = \(sysctlString("kern.osversion"))")
        return out
    }

    // =================================================================================
    // Section D: can this process execute memory it wrote
    // =================================================================================
    // Section B only proves the mapping calls return. On iOS a page can be mapped
    // and still fault on instruction fetch, so execution is the decisive test and
    // it is the stage the operator's screenshot calls "[7] execute". The call runs
    // inside spby_catch_fault (JBApp/FaultTrap.c), which traps SIGSEGV/SIGBUS/
    // SIGILL and longjmps back with the fault-time register state, so a refusal is
    // recorded instead of crashing the app.
    private static func sectionD(_ sink: (String) -> Void) {
        sink("[D] execution of self-written memory")
        var out: [String] = []
        let slot = UnsafeMutablePointer<Int32>.allocate(capacity: 2)
        slot[0] = -1 // value returned by the generated function
        slot[1] = 0  // last stage reached
        sink("  calling generated code now (a SIGKILL here is the platform refusing)")
        let caught = spby_catch_fault({ arg in
            guard let raw = arg else { return }
            let slot = raw.assumingMemoryBound(to: Int32.self)
            let size = 4096
            guard let page = mmap(nil, size, PROT_READ | PROT_WRITE,
                                  MAP_PRIVATE | MAP_ANON, -1, 0),
                  page != MAP_FAILED else { return }
            slot[1] = 1
            // mov w0, #42 ; ret
            page.storeBytes(of: UInt32(0x52800540), as: UInt32.self)
            page.storeBytes(of: UInt32(0xD65F03C0), toByteOffset: 4, as: UInt32.self)
            jitFlushICache(page, 8)
            slot[1] = 2
            guard mprotect(page, size, PROT_READ | PROT_EXEC) == 0 else { return }
            slot[1] = 3
            let fn = unsafeBitCast(page, to: (@convention(c) () -> Int32).self)
            slot[0] = fn()
            slot[1] = 4
            munmap(page, size)
        }, slot)

        let stages = [0: "nothing ran", 1: "page mapped RW",
                      2: "instructions written", 3: "mprotect RX ok",
                      4: "call returned"]
        out.append("  stage  : \(slot[1]) (\(stages[Int(slot[1])] ?? "?"))")
        if caught == 0 {
            out.append("  result : returned \(slot[0]) \(slot[0] == 42 ? "(expected 42)" : "(UNEXPECTED)")")
            out.append("  verdict: this process executed memory it wrote")
        } else {
            out.append("  result : trapped signal \(caught) (\(signalName(caught)))")
            out.append("  fault  : addr=0x\(String(spby_last_fault_addr(), radix: 16))")
            out.append("  pc     : 0x\(String(spby_last_fault_info().pointee.pc, radix: 16))")
            out.append("  verdict: execution REFUSED at stage \(slot[1])")
        }
        slot.deallocate()
        out.forEach(sink)
    }

    private static func signalName(_ s: Int32) -> String {
        switch s {
        case SIGSEGV: return "SIGSEGV"
        case SIGBUS: return "SIGBUS"
        case SIGILL: return "SIGILL"
        default: return "signal \(s)"
        }
    }

    // =================================================================================
    // Entry
    // =================================================================================
    /// The full report, one line per fact. Safe to call from any thread.
    ///
    /// `includeExecution` defaults to true because a caller that wants the
    /// answer wants all of it. Set it false in any context that must survive:
    /// Section D kills the process when the platform refuses execution, and the
    /// kill cannot be caught.
    static func run(includeExecution: Bool = true) -> String {
        var lines: [String] = []
        emit(includeExecution: includeExecution) { lines.append($0) }
        return lines.joined(separator: "\n")
    }

    /// Same content as `run()`, delivered one line at a time. Use this when the
    /// caller must survive: a section that is refused by the platform can kill
    /// the process, and only a streaming caller records how far it got.
    static func emit(includeExecution: Bool = true, _ sink: (String) -> Void) {
        sink("jsc27 JIT baseline — \(pinnedWebKit) pin")
        sectionA().forEach(sink)
        sectionB().forEach(sink)
        sectionC().forEach(sink)
        if includeExecution {
            sectionD(sink)
        } else {
            sink("[D] skipped (pass `exec` to include; it kills the process on refusal)")
        }
    }
}
