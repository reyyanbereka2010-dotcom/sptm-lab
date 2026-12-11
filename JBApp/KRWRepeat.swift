/**
 * [INPUT]: depends on DecmpfsSweep.repeatSweep/stepZeroGate for the decmpfs
 *          read-back backend, Foundation for file IO and JSON text, and Darwin
 *          for sysctlbyname/getuid identity reads.
 * [OUTPUT]: exports KRWRepeat.dispatch(args:), the `krw` built-in command:
 *          status | backends | repeat <n> <gap_ms> | ledger [n] | reset |
 *          read64 <hex> | write64 <hex> <hex> | selftest.
 * [POS]: repeatability layer for the kern-rw module. It owns the primitive
 *        contract (capability gate), the within-run and cross-run stability
 *        statistics, and the persisted run ledger. It never dereferences a
 *        caller-supplied address: a read/write request without an
 *        address-select backend returns E_NOSYS by design.
 *        SSHServer dispatches `krw` here; DecmpfsSweep supplies the samples.
 */

import Foundation
import Darwin

enum KRWRepeat {

    // =====================================================================
    // 1. Pinned configuration — every build-specific value lives here.
    // =====================================================================

    /// Build the measured behaviour is valid for. `status` refuses to grade
    /// samples on any other build instead of guessing.
    static let pinBuild = "24A446"
    static let pinDevice = "iPhone14,6"

    /// Kernel-shaped threshold used by every earlier receipt in this repo
    /// (`krwprep leak`, `g14_*`). Kept identical so the numbers here are
    /// directly comparable with the historical ledger.
    static let kernelShapedMin: UInt64 = 0xffff_0000_0000_0000

    enum Capability: String {
        case boundedDisclosure = "bounded_disclosure"
        case addressSelect     = "address_select"
    }

    struct Backend {
        let id: String
        let capability: Capability
        let available: Bool
        let note: String
    }

    /// One localized-but-unexploited candidate from the CVE hunt. It is data, not
    /// capability: `state` records how far the evidence goes.
    struct Candidate {
        let id: String
        let site: String
        let state: String
        let note: String
    }

    static let pinPath = "krw_pin.json"

    static var pinURL: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent(pinPath)
    }

    static var builtinCandidates: [Candidate] {
        [Candidate(id: "cve-2026-112606", site: "core-kernel delta, unlocalized",
                   state: "unlocalized",
                   note: "type confusion; no app-reachable site pinned in 24A446"),
         Candidate(id: "cve-2026-112665", site: "core-kernel delta, unlocalized",
                   state: "unlocalized",
                   note: "layout disclosure; no fix signature found in kext delta")]
    }

    /// Loads candidates declared in the pushed pin file, if any. Malformed or
    /// absent input falls back to the builtin table and says so.
    static func loadPinCandidates() -> (source: String, candidates: [Candidate]) {
        guard let data = try? Data(contentsOf: pinURL),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let rows = obj["candidates"] as? [[String: Any]] else {
            return ("builtin", builtinCandidates)
        }
        var out: [Candidate] = []
        for r in rows {
            guard let id = r["id"] as? String else { continue }
            out.append(Candidate(id: id,
                                 site: r["site"] as? String ?? "-",
                                 state: r["state"] as? String ?? "unknown",
                                 note: r["note"] as? String ?? ""))
        }
        return ("Documents/\(pinPath)", out)
    }

    /// The full backend inventory. `available: false` is not a placeholder for
    /// a guess: it is the measured state of this campaign.
    static var backends: [Backend] {
        [
            Backend(id: "decmpfs",
                    capability: .boundedDisclosure,
                    available: true,
                    note: "file read-back of a decompressed chunk (DecmpfsSweep)"),
            Backend(id: "csops",
                    capability: .boundedDisclosure,
                    available: false,
                    note: "fixed 0x14/0x42 stack copyout shapes; no reusable call path in this build"),
            Backend(id: "address_select",
                    capability: .addressSelect,
                    available: false,
                    note: "ABSENT — no reviewed primitive accepts a caller kernel address")
        ]
    }

    static var hasAddressBackend: Bool {
        // Declared in the pin file AND implemented in this binary. A config edit
        // alone can never open the gate.
        implementedAddressBackends.contains { id in
            backends.contains { $0.id == id && $0.capability == .addressSelect && $0.available }
        }
    }

    /// Backends with a real, reviewed implementation in this build. Empty by
    /// construction: no code path here dereferences a caller address.
    static let implementedAddressBackends: [String] = []

    // =====================================================================
    // 2. Statistics core — pure, reused by `repeat` and by `selftest`.
    // =====================================================================

    struct Sample {
        let name: String
        let words: [UInt64]
    }

    struct Pair: Hashable {
        let offset: Int
        let value: UInt64
    }

    struct Stability {
        let samples: Int
        let wordsPerSample: Int
        let kernelWords: Int
        let sentinelWords: Int
        let pointerLike: Int
        let highFill: Int
        let uniqueKernelOffsets: Int
        let stablePairs: [Pair]
        let adjacentJaccardMin: Double
        let adjacentJaccardAvg: Double
    }

    static func isKernelShaped(_ v: UInt64) -> Bool { v >= kernelShapedMin }

    /// `0xffffffffffffffff` is a fill sentinel, not a pointer. Counting it as a
    /// kernel word (as the older threshold must) inflates every stability row,
    /// so it is reported separately.
    static func isSentinel(_ v: UInt64) -> Bool { v == 0xffff_ffff_ffff_ffff }

    /// Canonical arm64e kernel addresses start with 0xfffffff0 (kernel text and
    /// kexts) or 0xffffffe0 (kernel heap). Values whose top word is 0xffffffff
    /// are sign-extended data, not addresses — the 2026-11-27 samples are full
    /// of them, so the two shapes are counted apart.
    static func isPointerLike(_ v: UInt64) -> Bool {
        let top = UInt32(truncatingIfNeeded: v >> 32)
        return top == 0xffff_fff0 || top == 0xffff_ffe0
    }

    static func isHighFill(_ v: UInt64) -> Bool {
        UInt32(truncatingIfNeeded: v >> 32) == 0xffff_ffff
    }

    /// Set of kernel-shaped (offset, value) pairs of one sample.
    static func kernelPairs(_ s: Sample) -> Set<Pair> {
        var out = Set<Pair>()
        for (i, v) in s.words.enumerated() where isKernelShaped(v) {
            out.insert(Pair(offset: i * 8, value: v))
        }
        return out
    }

    /// Jaccard similarity of two pair sets; 1.0 when both are empty.
    static func jaccard(_ a: Set<Pair>, _ b: Set<Pair>) -> Double {
        if a.isEmpty && b.isEmpty { return 1.0 }
        let inter = a.intersection(b).count
        let uni = a.union(b).count
        return uni == 0 ? 1.0 : Double(inter) / Double(uni)
    }

    /// Stable pairs = same offset, same kernel-shaped value, in every sample.
    static func analyze(_ samples: [Sample]) -> Stability {
        guard let first = samples.first else {
            return Stability(samples: 0, wordsPerSample: 0, kernelWords: 0,
                             sentinelWords: 0, pointerLike: 0, highFill: 0,
                             uniqueKernelOffsets: 0, stablePairs: [],
                             adjacentJaccardMin: 0, adjacentJaccardAvg: 0)
        }
        let n = samples.count
        var kernelWords = 0
        var sentinelWords = 0
        var pointerLike = 0
        var highFill = 0
        var byOffset: [Int: [UInt64]] = [:]
        for s in samples {
            for (i, v) in s.words.enumerated() where isKernelShaped(v) {
                kernelWords += 1
                if isSentinel(v) { sentinelWords += 1 }
                if isPointerLike(v) { pointerLike += 1 }
                if isHighFill(v) { highFill += 1 }
                byOffset[i * 8, default: []].append(v)
            }
        }
        var stable: [Pair] = []
        for (off, vals) in byOffset.sorted(by: { $0.key < $1.key }) {
            guard vals.count == n, let v0 = vals.first,
                  vals.allSatisfy({ $0 == v0 }) else { continue }
            stable.append(Pair(offset: off, value: v0))
        }
        let sets = samples.map(kernelPairs)
        var sims: [Double] = []
        if sets.count > 1 {
            for i in 1..<sets.count { sims.append(jaccard(sets[i - 1], sets[i])) }
        }
        let minSim = sims.min() ?? (sets.isEmpty ? 0 : 1.0)
        let avgSim = sims.isEmpty ? minSim
                                  : sims.reduce(0, +) / Double(sims.count)
        return Stability(samples: n,
                         wordsPerSample: first.words.count,
                         kernelWords: kernelWords,
                         sentinelWords: sentinelWords,
                         pointerLike: pointerLike,
                         highFill: highFill,
                         uniqueKernelOffsets: byOffset.count,
                         stablePairs: stable,
                         adjacentJaccardMin: minSim,
                         adjacentJaccardAvg: avgSim)
    }

    // =====================================================================
    // 3. Persistence — the run ledger is append-only.
    // =====================================================================

    static var krwDir: URL {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let d = docs.appendingPathComponent("krw")
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }

    static var ledgerURL: URL { krwDir.appendingPathComponent("repeat_ledger.jsonl") }

    struct LedgerRecord {
        let ts: Double
        let build: String
        let samples: Int
        let kernelWords: Int
        let stable: [Pair]
        let jaccardMin: Double
        let verdict: String
    }

    static func appendLedger(_ r: LedgerRecord) {
        var obj: [String] = []
        obj.append("\"ts\":\(String(format: "%.3f", r.ts))")
        obj.append("\"build\":\"\(jsonEscape(r.build))\"")
        obj.append("\"samples\":\(r.samples)")
        obj.append("\"kernel_words\":\(r.kernelWords)")
        obj.append("\"jaccard_min\":\(String(format: "%.4f", r.jaccardMin))")
        obj.append("\"stable\":[\(r.stable.map { "{\"off\":\($0.offset),\"val\":\"0x\(String($0.value, radix: 16))\"" }.joined(separator: ","))]")
        obj.append("\"verdict\":\"\(jsonEscape(r.verdict))\"")
        let line = "{" + obj.joined(separator: ",") + "}\n"
        let url = ledgerURL
        if let fh = FileHandle(forWritingAtPath: url.path) {
            defer { try? fh.close() }
            fh.seekToEndOfFile()
            fh.write(Data(line.utf8))
            fh.synchronizeFile()
        } else {
            try? line.write(to: url, atomically: true, encoding: .utf8)
        }
    }

    static func readLedger() -> [[String: Any]] {
        guard let text = try? String(contentsOf: ledgerURL, encoding: .utf8) else { return [] }
        var out: [[String: Any]] = []
        for line in text.split(separator: "\n") {
            guard let data = line.data(using: .utf8),
                  let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
                continue
            }
            out.append(obj)
        }
        return out
    }

    static func jsonEscape(_ s: String) -> String {
        s.replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "\"", with: "\\\"")
    }

    // =====================================================================
    // 4. Identity and gate
    // =====================================================================

    static func buildVersion() -> String {
        var size = 0
        sysctlbyname("kern.osversion", nil, &size, nil, 0)
        guard size > 0 else { return "unknown" }
        var buf = [CChar](repeating: 0, count: size)
        guard sysctlbyname("kern.osversion", &buf, &size, nil, 0) == 0 else { return "unknown" }
        return String(cString: buf)
    }

    /// Fail closed: every measuring command requires the pinned build.
    static func buildGate() -> (ok: Bool, line: String) {
        let b = buildVersion()
        let ok = (b == pinBuild)
        let line = "krw gate: build=\(b) pinned=\(pinBuild) " +
                   (ok ? "MATCH" : "MISMATCH — measurements refused")
        return (ok, line)
    }

    // =====================================================================
    // 5. Commands
    // =====================================================================

    static func dispatch(args: [String]) -> String {
        let cmd = (args.first ?? "status").lowercased()
        switch cmd {
        case "status":   return cmdStatus()
        case "backends": return cmdBackends()
        case "repeat":   return cmdRepeat(args: Array(args.dropFirst()))
        case "ledger":   return cmdLedger(args: Array(args.dropFirst()))
        case "reset":    return cmdReset()
        case "read64":   return cmdRead(args: Array(args.dropFirst()))
        case "write64":  return cmdWrite(args: Array(args.dropFirst()))
        case "selftest": return cmdSelftest()
        default:
            return usage
        }
    }

    static let usage = """
        krw — repeatable kernel read/write harness (measurement only)
          krw status              identity, build gate, backend inventory, ledger size
          krw backends            capability table (address_select gates read64/write64)
          krw repeat <n> <gap_ms> [groom]
                                  run n samples, grade within-run and
                                  cross-run stability; "groom" sprays
                                  known-fill holes before each read
          krw ledger [n]          last n ledger records (default 5)
          krw reset               delete the run ledger (not the samples)
          krw read64 <hex>        REFUSED unless an address_select backend exists
          krw write64 <hex> <hex> REFUSED unless an address_select backend exists
          krw selftest            validate the statistics core on synthetic samples
        """

    static func cmdStatus() -> String {
        var l: [String] = []
        l.append("krw status — repeatable kernel r/w harness")
        l.append("device: \(pinDevice) uid=\(getuid()) euid=\(geteuid()) gid=\(getgid())")
        let gate = buildGate()
        l.append(gate.line)
        l.append("kread backend: " + (hasAddressBackend ? "PRESENT" : "NONE"))
        l.append("kwrite backend: " + (hasAddressBackend ? "PRESENT" : "NONE"))
        let led = readLedger()
        l.append("ledger: \(led.count) record(s) at Documents/krw/repeat_ledger.jsonl")
        if let last = led.last {
            let verdict = last["verdict"] as? String ?? "?"
            let samples = last["samples"] as? Int ?? 0
            l.append("ledger last: samples=\(samples) verdict=\(verdict)")
        }
        l.append("capability: " + backends.map {
            "\($0.id)[\($0.capability.rawValue)]=\($0.available ? "available" : "absent")"
        }.joined(separator: " "))
        let pin = loadPinCandidates()
        l.append("candidates: \(pin.candidates.count) from \(pin.source)")
        for c in pin.candidates {
            l.append("  \(c.id) [\(c.state)] \(c.site)")
        }
        return l.joined(separator: "\n") + "\n"
    }

    static func cmdBackends() -> String {
        var l: [String] = ["id                 capability           state      note"]
        for b in backends {
            let id = b.id.padding(toLength: 18, withPad: " ", startingAt: 0)
            let cap = b.capability.rawValue.padding(toLength: 20, withPad: " ", startingAt: 0)
            let st = (b.available ? "available" : "absent").padding(toLength: 10, withPad: " ", startingAt: 0)
            l.append("\(id) \(cap) \(st) \(b.note)")
        }
        l.append("address_select gate: " + (hasAddressBackend ? "OPEN" : "CLOSED (read64/write64 return E_NOSYS)"))
        return l.joined(separator: "\n") + "\n"
    }

    // ---------------------------------------------------------------- repeat

    /// Groom mode: spray known-fill kalloc holes, then read the same vector.
    /// Grades whether attacker fill returns (controlled content) and whether any
    /// offset repeats. It never dereferences an address.
    static func groomRepeat(runs: Int, log: [String]) -> String {
        var l = log
        // Clear only this mode's captures so a short run cannot inherit stale files.
        let reads = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("decmpfs_reads")
        for name in ((try? FileManager.default.contentsOfDirectory(atPath: reads.path)) ?? [])
            where name.hasPrefix("groom_r") && name.hasSuffix(".bin") {
            try? FileManager.default.removeItem(at: reads.appendingPathComponent(name))
        }
        let part = DecmpfsSweep.groomSweep(times: runs)
        for s in part.filter({ $0.hasPrefix("g r") }) { l.append("  " + s) }
        let (samples, notes) = loadSamples(runs, prefix: "groom_r")
        for n in notes { l.append("  " + n) }
        guard samples.count >= 2 else {
            return l.joined(separator: "\n") +
                   "\nkrw repeat: refused — \(samples.count) groom sample(s)\n"
        }
        var hits: [Int] = []
        for (i, s) in samples.enumerated() {
            hits.append(patternHits(s, fill: UInt8(0x40 + ((i + 1) % 15))))
        }
        let st = analyze(samples)
        l.append("groom pattern-hits per sample: \(hits.map(String.init).joined(separator: ","))")
        l.append("samples=\(st.samples) kernel-shaped=\(st.kernelWords) " +
                 "(sentinel=\(st.sentinelWords) pointer-like=\(st.pointerLike)) " +
                 "unique-kernel-offsets=\(st.uniqueKernelOffsets)")
        l.append("within-run stable-same-offset=\(st.stablePairs.count) " +
                 "jaccard min=\(String(format: "%.3f", st.adjacentJaccardMin))")
        let anyHits = hits.reduce(0, +) > 0
        let verdict = anyHits ? "CONTROLLED_FILL_PRESENT" : "NO_CONTROLLED_FILL"
        l.append("verdict: \(verdict)")
        l.append("kread promotion: REFUSED — controlled fill is not an address selector")
        appendLedger(LedgerRecord(ts: Date().timeIntervalSince1970,
                                  build: buildVersion(),
                                  samples: st.samples,
                                  kernelWords: st.kernelWords,
                                  stable: st.stablePairs,
                                  jaccardMin: st.adjacentJaccardMin,
                                  verdict: verdict))
        l.append("KRW_JSON {\"schema\":1,\"build\":\"\(buildVersion())\"," +
                 "\"mode\":\"groom\",\"samples\":\(st.samples)," +
                 "\"kernel_words\":\(st.kernelWords)," +
                 "\"sentinel_words\":\(st.sentinelWords)," +
                 "\"pointer_like\":\(st.pointerLike)," +
                 "\"high_fill\":\(st.highFill)," +
                 "\"unique_kernel_offsets\":\(st.uniqueKernelOffsets)," +
                 "\"stable_count\":\(st.stablePairs.count)," +
                 "\"pattern_hits\":[\(hits.map(String.init).joined(separator: ","))]," +
                 "\"sample_files\":[\(samples.map { "\"\(jsonEscape($0.name))\"" }.joined(separator: ","))]," +
                 "\"verdict\":\"\(verdict)\"}")
        return l.joined(separator: "\n") + "\n"
    }

    static func patternHits(_ s: Sample, fill: UInt8) -> Int {
        let pattern = UInt64(truncatingIfNeeded: 0x0101_0101_0101_0101) &* UInt64(fill)
        return s.words.reduce(0) { $0 + ($1 == pattern ? 1 : 0) }
    }

    /// Most frequent pointer-shaped values, for leak characterisation.
    static func topPointerValues(_ samples: [Sample], limit: Int = 8) -> [(UInt64, Int)] {
        var counts: [UInt64: Int] = [:]
        for s in samples {
            for v in s.words where isPointerLike(v) { counts[v, default: 0] += 1 }
        }
        return counts.sorted { $0.value > $1.value }
            .prefix(limit)
            .map { ($0.key, $0.value) }
    }

    static func loadSamples(_ n: Int, prefix: String = "chunked-produce0-one_s") -> ([Sample], [String]) {
        var samples: [Sample] = []
        var notes: [String] = []
        let reads = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("decmpfs_reads")
        let names = ((try? FileManager.default.contentsOfDirectory(atPath: reads.path)) ?? [])
            .filter { $0.hasPrefix(prefix) && $0.hasSuffix(".bin") }
            .sorted()
        for name in names {
            guard let data = try? Data(contentsOf: reads.appendingPathComponent(name)) else {
                notes.append("sample \(name): unreadable")
                continue
            }
            var words: [UInt64] = []
            words.reserveCapacity(data.count / 8)
            for off in stride(from: 0, to: data.count - 7, by: 8) {
                words.append(data.withUnsafeBytes {
                    $0.loadUnaligned(fromByteOffset: off, as: UInt64.self)
                })
            }
            samples.append(Sample(name: name, words: words))
        }
        if samples.count > n { samples = Array(samples.suffix(n)) }
        return (samples, notes)
    }

    static func cmdRepeat(args: [String]) -> String {
        let runs = min(max(Int(args.first ?? "3") ?? 3, 2), 8)
        let gapMs = min(max(Int(args.count > 1 ? args[1] : "250") ?? 250, 0), 5000)
        let groom = args.count > 2 && args[2].lowercased() == "groom"

        let gate = buildGate()
        guard gate.ok else {
            return "krw repeat: refused — \(gate.line)\n"
        }

        // Vector availability is a precondition; refuse instead of grading
        // an empty sample set as "stable".
        let gateLog = DecmpfsSweep.Log()
        let usable = DecmpfsSweep.stepZeroGate(gateLog)
        guard usable else {
            return "krw repeat: refused — decmpfs sandbox gate failed\n"
        }

        var l: [String] = []
        l.append("krw repeat — samples=\(runs) gap=\(gapMs)ms " +
                 "mode=\(groom ? "groom" : "plain") vector=chunked-produce0-one")

        if groom {
            return groomRepeat(runs: runs, log: l)
        }

        // Remove only this vector's captures so the grade uses fresh samples.
        let reads = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("decmpfs_reads")
        let prefix = "chunked-produce0-one_s"
        let old = ((try? FileManager.default.contentsOfDirectory(atPath: reads.path)) ?? [])
            .filter { $0.hasPrefix(prefix) && $0.hasSuffix(".bin") }
        for name in old { try? FileManager.default.removeItem(at: reads.appendingPathComponent(name)) }

        var sweepLines: [String] = []
        var sampleFiles: [String] = []
        for run in 1...runs {
            let part = DecmpfsSweep.repeatSweep(times: 1, only: ["chunked-produce0-one"])
            // repeatSweep always numbers a single repetition r1; renumber it so
            // every iteration keeps its own file and the samples stay separable.
            let produced = reads.appendingPathComponent("chunked-produce0-one_r1.bin")
            // repeatSweep always numbers a single repetition r1, so each
            // iteration must take its capture out of that name before the next
            // iteration overwrites it. _s<run> keeps the run identity.
            let target = reads.appendingPathComponent("chunked-produce0-one_s\(run).bin")
            if FileManager.default.fileExists(atPath: produced.path) {
                try? FileManager.default.removeItem(at: target)
                try? FileManager.default.moveItem(at: produced, to: target)
            }
            if FileManager.default.fileExists(atPath: target.path) {
                let size = (try? Data(contentsOf: target))?.count ?? -1
                sweepLines.append("run \(run): read=\(size)B")
                sampleFiles.append(target.lastPathComponent)
            } else if let anyRead = part.last(where: { $0.contains("read=") }) {
                sweepLines.append("run \(run): " + anyRead)
            } else {
                sweepLines.append("run \(run): no capture")
            }
            if gapMs > 0 && run < runs { usleep(useconds_t(gapMs * 1000)) }
        }
        for s in sweepLines { l.append("  " + s) }

        let (samples, notes) = loadSamples(runs)
        guard samples.count >= 2 else {
            return l.joined(separator: "\n") +
                   "\nkrw repeat: refused — only \(samples.count) usable sample(s); " +
                   "vectors missing in Documents\n"
        }
        for n in notes { l.append("  " + n) }

        let st = analyze(samples)
        let top = topPointerValues(samples)
        l.append("pointer values (top \(top.count)): " + (top.isEmpty ? "none" :
            top.map { String(format: "0x%016llx x%d", $0.0, $0.1) }.joined(separator: " ")))
        l.append("samples=\(st.samples) words/sample=\(st.wordsPerSample) " +
                 "kernel-shaped=\(st.kernelWords) (sentinel=\(st.sentinelWords) " +
                 "pointer-like=\(st.pointerLike) high-fill=\(st.highFill)) " +
                 "unique-kernel-offsets=\(st.uniqueKernelOffsets)")
        l.append("within-run stable-same-offset=\(st.stablePairs.count) " +
                 "jaccard min=\(String(format: "%.3f", st.adjacentJaccardMin)) " +
                 "avg=\(String(format: "%.3f", st.adjacentJaccardAvg))")

        // Cross-run: overlap with the immediately previous ledger record.
        let previous = readLedger().last
        var crossMatches = 0
        if let prev = previous, let prevStable = prev["stable"] as? [[String: Any]] {
            for p in st.stablePairs {
                for q in prevStable {
                    let off = q["off"] as? Int ?? -1
                    let valStr = (q["val"] as? String ?? "").replacingOccurrences(of: "0x", with: "")
                    let val = UInt64(valStr, radix: 16) ?? 0
                    if off == p.offset && val == p.value { crossMatches += 1 }
                }
            }
        }
        l.append("cross-run (vs previous ledger record) matching pairs=\(crossMatches) " +
                 (previous == nil ? "(no previous record)" : ""))

        // Verdict. Bounded disclosure can only ever be REPEATABLE_BOUNDED_READ.
        var verdict = "UNSTABLE_BOUNDED_READ"
        if !st.stablePairs.isEmpty && crossMatches > 0 {
            verdict = "REPEATABLE_BOUNDED_READ"
        } else if st.stablePairs.isEmpty {
            verdict = "NO_STABLE_OFFSET"
        }
        l.append("verdict: \(verdict)")
        l.append("kread promotion: REFUSED — bounded disclosure has no address selector")

        appendLedger(LedgerRecord(ts: Date().timeIntervalSince1970,
                                  build: buildVersion(),
                                  samples: st.samples,
                                  kernelWords: st.kernelWords,
                                  stable: st.stablePairs,
                                  jaccardMin: st.adjacentJaccardMin,
                                  verdict: verdict))

        // Machine-readable line for the host driver.
        let stableJSON = st.stablePairs.map {
            "{\"off\":\($0.offset),\"val\":\"0x\(String($0.value, radix: 16))\"" }
            .joined(separator: ",")
        let json = "KRW_JSON {\"schema\":1,\"build\":\"\(buildVersion())\"," +
                   "\"device\":\"\(pinDevice)\",\"vector\":\"chunked-produce0-one\"," +
                   "\"samples\":\(st.samples),\"words_per_sample\":\(st.wordsPerSample)," +
                   "\"kernel_words\":\(st.kernelWords)," +
                   "\"sentinel_words\":\(st.sentinelWords)," +
                   "\"pointer_like\":\(st.pointerLike)," +
                   "\"high_fill\":\(st.highFill)," +
                   "\"unique_kernel_offsets\":\(st.uniqueKernelOffsets)," +
                   "\"stable_count\":\(st.stablePairs.count)," +
                   "\"stable\":[\(stableJSON)]," +
                   "\"sample_files\":[\(sampleFiles.map { "\"\(jsonEscape($0))\"" }.joined(separator: ","))]," +
                   "\"pointer_values\":[\(topPointerValues(samples).map { "{\"val\":\"0x\(String($0.0, radix: 16))\",\"n\":\($0.1)}" }.joined(separator: ","))]," +
                   "\"jaccard_min\":\(String(format: "%.4f", st.adjacentJaccardMin))," +
                   "\"jaccard_avg\":\(String(format: "%.4f", st.adjacentJaccardAvg))," +
                   "\"cross_run_matches\":\(crossMatches)," +
                   "\"verdict\":\"\(verdict)\"}"
        l.append(json)
        return l.joined(separator: "\n") + "\n"
    }

    static func cmdLedger(args: [String]) -> String {
        let n = min(max(Int(args.first ?? "5") ?? 5, 1), 50)
        let rows = readLedger()
        guard !rows.isEmpty else { return "krw ledger: empty\n" }
        var l: [String] = ["krw ledger — \(rows.count) record(s), last \(min(n, rows.count))"]
        for (i, r) in rows.suffix(n).enumerated() {
            let idx = rows.count - min(n, rows.count) + i
            let ts = r["ts"] as? Double ?? 0
            let build = r["build"] as? String ?? "?"
            let samples = r["samples"] as? Int ?? 0
            let stable = (r["stable"] as? [[String: Any]])?.count ?? 0
            let verdict = r["verdict"] as? String ?? "?"
            l.append(String(format: "  #%d %.0f build=%@ samples=%d stable=%d %@",
                            idx, ts, build, samples, stable, verdict))
        }
        return l.joined(separator: "\n") + "\n"
    }

    static func cmdReset() -> String {
        let had = (try? FileManager.default.attributesOfItem(atPath: ledgerURL.path)) != nil
        try? FileManager.default.removeItem(at: ledgerURL)
        return "krw reset: ledger \(had ? "deleted" : "was already absent")\n"
    }

    // ------------------------------------------------------- read/write gate

    static func parseHex(_ s: String) -> UInt64? {
        var t = s.lowercased()
        if t.hasPrefix("0x") { t = String(t.dropFirst(2)) }
        return UInt64(t, radix: 16)
    }

    static func cmdRead(args: [String]) -> String {
        let addrText = args.first ?? ""
        let addr = parseHex(addrText)
        let gate = hasAddressBackend
        if !gate {
            let shown = addr.map { String(format: "0x%016llx", $0) } ?? "<unparsed:\(addrText)>"
            return """
            krw read64 \(shown): REFUSED (E_NOSYS)
              reason: no address_select backend exists in this build
              measured: decmpfs=bounded_disclosure only, csops=absent
              effect: the address was not dereferenced and no memory was read
              next: a backend must pass the capability gate in `krw backends`
            """ + "\n"
        }
        return "krw read64: backend present but unimplemented in this build\n"
    }

    static func cmdWrite(args: [String]) -> String {
        let addrText = args.first ?? ""
        let valText = args.count > 1 ? args[1] : ""
        if !hasAddressBackend {
            let a = parseHex(addrText).map { String(format: "0x%016llx", $0) } ?? "<unparsed:\(addrText)>"
            let v = parseHex(valText).map { String(format: "0x%016llx", $0) } ?? "<unparsed:\(valText)>"
            return """
            krw write64 \(a) \(v): REFUSED (E_NOSYS)
              reason: no address_select backend exists in this build
              effect: no store was issued; kernel memory is unchanged
              next: a backend must pass the capability gate in `krw backends`
            """ + "\n"
        }
        return "krw write64: backend present but unimplemented in this build\n"
    }

    // ------------------------------------------------------------- selftest

    static func cmdSelftest() -> String {
        var l: [String] = ["krw selftest — statistics core on synthetic samples"]
        var failures = 0

        func check(_ name: String, _ cond: Bool, _ detail: String) {
            l.append("  \(cond ? "PASS" : "FAIL") \(name) — \(detail)")
            if !cond { failures += 1 }
        }

        // A: identical samples, one kernel-shaped word at offset 0x100.
        var a: [Sample] = []
        for i in 0..<3 {
            var w = [UInt64](repeating: 0, count: 128)
            w[0x100 / 8] = 0xffff_fff0_1234_5678
            a.append(Sample(name: "a\(i)", words: w))
        }
        let sa = analyze(a)
        check("stable-pair-detected", sa.stablePairs.count == 1,
              "stable=\(sa.stablePairs.count) expected=1")
        check("stable-pair-identity",
              sa.stablePairs.first == Pair(offset: 0x100, value: 0xffff_fff0_1234_5678),
              "pair=\(String(describing: sa.stablePairs.first))")
        check("identical-jaccard", abs(sa.adjacentJaccardMin - 1.0) < 1e-9,
              "min=\(sa.adjacentJaccardMin)")

        // B: differing kernel values at the same offset -> no stable pair.
        var b: [Sample] = []
        for i in 0..<3 {
            var w = [UInt64](repeating: 0, count: 128)
            w[0x100 / 8] = 0xffff_fff0_0000_0000 &+ UInt64(i + 1)
            b.append(Sample(name: "b\(i)", words: w))
        }
        let sb = analyze(b)
        check("drift-not-stable", sb.stablePairs.isEmpty,
              "stable=\(sb.stablePairs.count) expected=0")

        // C: kernel word moves offsets -> no stable pair, low jaccard.
        var c: [Sample] = []
        for i in 0..<3 {
            var w = [UInt64](repeating: 0, count: 128)
            w[(0x40 * (i + 1)) / 8] = 0xffff_ffe0_dead_beef
            c.append(Sample(name: "c\(i)", words: w))
        }
        let sc = analyze(c)
        check("moving-offset-not-stable", sc.stablePairs.isEmpty,
              "stable=\(sc.stablePairs.count) expected=0")
        check("moving-offset-low-jaccard", sc.adjacentJaccardMin < 0.5,
              "min=\(String(format: "%.3f", sc.adjacentJaccardMin))")

        // D: no kernel-shaped words at all.
        let d = analyze([Sample(name: "d", words: [0, 1, 2])])
        check("no-kernel-words", d.kernelWords == 0 && d.stablePairs.isEmpty,
              "kernel=\(d.kernelWords) stable=\(d.stablePairs.count)")

        // E: the address gate is closed, and read64 must say so.
        check("address-gate-closed", hasAddressBackend == false,
              "hasAddressBackend=\(hasAddressBackend)")
        let refusal = cmdRead(args: ["0xfffffff007004000"])
        check("read64-refuses", refusal.contains("REFUSED") && refusal.contains("E_NOSYS"),
              "reply=\(refusal.split(separator: "\n").first ?? "")")

        l.append(failures == 0 ? "selftest: PASS (0 failures)"
                               : "selftest: FAIL (\(failures) failure(s))")
        return l.joined(separator: "\n") + "\n"
    }
}


// MARK: - ipcrace: port-request-table race stimulus
//
// Stimulus for the free path documented in
// results/ipc_request_table_write_localized_2026-11-28.md: register
// send-possible / dead-name / no-senders notification requests on a fresh port,
// send to it from helper threads, then destroy the receive right so the request
// teardown runs concurrently with the send path.
enum KRWIpcRace {
    static func sendEmpty(_ port: mach_port_t) -> Bool {
        var msg = mach_msg_header_t()
        msg.msgh_bits = mach_msg_bits_t(UInt32(MACH_MSG_TYPE_COPY_SEND))
        msg.msgh_size = mach_msg_size_t(MemoryLayout<mach_msg_header_t>.size)
        msg.msgh_remote_port = port
        msg.msgh_local_port = 0
        msg.msgh_id = 0
        // 100 ms timeout: a full queue must not block the sender thread forever
        return mach_msg(&msg, MACH_SEND_MSG, msg.msgh_size, 0, 0, 100, 0) == KERN_SUCCESS
    }

    static func run(args: [String]) -> String {
        let iters    = max(1, min(1_000_000, args.first.flatMap { Int($0) } ?? 20000))
        let mode     = args.count > 1 ? args[1] : "mix"
        let nsenders = max(1, min(4, args.count > 2 ? (Int(args[2]) ?? 1) : 1))
        let task = mach_task_self_

        // ---- growth-shaped variant -------------------------------------------
        // Long-lived ports, many distinct notification msgids each (the request
        // table has a small initial capacity, so slot exhaustion forces
        // ipc_port_request_grow), senders hammering the same ports, and only at
        // the end are the ports torn down.
        if mode == "grow" || mode == "growmix" {
            let ports   = max(1, min(4096, Int(args.count > 3 ? (Int(args[3]) ?? 64) : 64)))
            let slots   = max(2, min(1024, Int(args.count > 4 ? (Int(args[4]) ?? 64) : 64)))
            var live: [mach_port_t] = []
            var armed = 0, maxSlots = 0, rejected = 0
            var notify2: mach_port_t = 0
            guard mach_port_allocate(task, MACH_PORT_RIGHT_RECEIVE, &notify2) == KERN_SUCCESS else {
                return "ipcrace grow: notify port alloc failed\n"
            }
            _ = mach_port_insert_right(task, notify2, notify2, mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND))
            for _ in 0..<ports {
                var p: mach_port_t = 0
                guard mach_port_allocate(task, MACH_PORT_RIGHT_RECEIVE, &p) == KERN_SUCCESS else { continue }
                _ = mach_port_insert_right(task, p, p, mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND))
                live.append(p)
                var got = 0
                for m in 0..<slots {
                    var prev: mach_port_t = 0
                    let kr = mach_port_request_notification(task, p, mach_msg_id_t(64 + m), 0, notify2,
                                                            mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND_ONCE), &prev)
                    if kr == KERN_SUCCESS { got += 1; armed += 1 } else { rejected += 1 }
                }
                if got > maxSlots { maxSlots = got }
            }
            // senders hammer the armed ports while the tables are live
            var stop2 = false
            let lock2 = NSLock()
            var hammer: [Thread] = []
            for _ in 0..<nsenders {
                let th = Thread {
                    while true {
                        lock2.lock(); let s = stop2; lock2.unlock()
                        if s { break }
                        for p in live { _ = sendEmpty(p) }
                    }
                }
                th.stackSize = 512 * 1024
                th.start(); hammer.append(th)
            }
            Thread.sleep(forTimeInterval: min(2.0, 0.05 * Double(max(1, iters / 1000))))
            lock2.lock(); stop2 = true; lock2.unlock()
            for th in hammer { _ = th }
            var torn = 0
            for p in live where mach_port_destroy(task, p) == KERN_SUCCESS { torn += 1 }
            return String(format: "ipcrace %@: ports=%d slots/port=%d armed=%d rejected=%d maxSlotsOnOnePort=%d tornDown=%d\n",
                          mode, live.count, slots, armed, rejected, maxSlots, torn)
        }

        var notify: mach_port_t = 0
        guard mach_port_allocate(task, MACH_PORT_RIGHT_RECEIVE, &notify) == KERN_SUCCESS else {
            return "ipcrace: notify port alloc failed\n"
        }
        _ = mach_port_insert_right(task, notify, notify, mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND))
        let NOTIFY_NO_SENDERS: mach_msg_id_t    = 67
        let NOTIFY_DEAD_NAME: mach_msg_id_t     = 69
        let NOTIFY_SEND_POSSIBLE: mach_msg_id_t = 70

        var created = 0, reqs = 0, sent = 0, destroyed = 0, errs = 0, done = 0
        var sharedPort: mach_port_t = 0
        var stopFlag = false
        let lock = NSLock()
        let t0 = Date()

        var senders: [Thread] = []
        for _ in 0..<nsenders {
            let th = Thread {
                while true {
                    lock.lock(); let p = sharedPort; let s = stopFlag; lock.unlock()
                    if s { break }
                    if p != 0 { _ = sendEmpty(p) }
                }
            }
            th.stackSize = 512 * 1024
            th.start()
            senders.append(th)
        }

        for _ in 0..<iters {
            done += 1
            var p: mach_port_t = 0
            guard mach_port_allocate(task, MACH_PORT_RIGHT_RECEIVE, &p) == KERN_SUCCESS else {
                errs += 1; continue
            }
            created += 1
            _ = mach_port_insert_right(task, p, p, mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND))
            lock.lock(); sharedPort = p; lock.unlock()

            var prev: mach_port_t = 0
            if mode != "dead" {
                _ = mach_port_request_notification(task, p, NOTIFY_SEND_POSSIBLE, 0, notify,
                                                   mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND_ONCE), &prev)
                reqs += 1
            }
            if mode != "sp" {
                _ = mach_port_request_notification(task, p, NOTIFY_DEAD_NAME, 0, notify,
                                                   mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND_ONCE), &prev)
                reqs += 1
                _ = mach_port_request_notification(task, p, NOTIFY_NO_SENDERS, 0, notify,
                                                   mach_msg_type_name_t(MACH_MSG_TYPE_MAKE_SEND_ONCE), &prev)
                reqs += 1
            }
            for _ in 0..<2 where sendEmpty(p) { sent += 1 }
            if mach_port_destroy(task, p) == KERN_SUCCESS { destroyed += 1 }
            lock.lock(); sharedPort = 0; lock.unlock()
        }
        lock.lock(); stopFlag = true; lock.unlock()
        for th in senders { _ = th }

        let dt = Date().timeIntervalSince(t0)
        return String(format: "ipcrace %@: iters=%d created=%d requests=%d sent=%d destroyed=%d errs=%d wall=%.2fs rate=%.0f/s\n",
                      mode, done, created, reqs, sent, destroyed, errs, dt, Double(done) / max(dt, 0.001))
    }
}
