import Foundation
import ImageIO
/// In-process ImageIO ASTC/DDS/IAKC decode probe (ABrake27 / 27.2-hardening class).
/// Measures parse/decode return status only — does not claim kernel access.
enum AstcProbe {
    static func run(subdir: String = "astc_vectors", limit: Int = 40) -> [String] {
        var lines = ["astcfuzz — ImageIO decode probe (in-process; zero-click class is daemon-side)"]
        let base = docDir + "/" + subdir
        var isDir: ObjCBool = false
        guard FileManager.default.fileExists(atPath: base, isDirectory: &isDir), isDir.boolValue else {
            lines.append("  missing dir: \(base)")
            lines.append("  host: python3 /tmp/ABrake27/tools/gen_astc_corpus.py lab/astc_vectors && push to Documents/astc_vectors")
            return lines
        }
        guard let names = try? FileManager.default.contentsOfDirectory(atPath: base) else {
            lines.append("  listdir failed")
            return lines
        }
        let files = names.sorted().filter { !$0.hasPrefix(".") }
        lines.append("  dir=\(base) files=\(files.count) limit=\(limit)")
        var ok = 0, fail = 0, errTypes: [String: Int] = [:]
        let before = ProcessInfo.processInfo.systemUptime
        for name in files.prefix(max(limit, 0)) {
            let path = base + "/" + name
            let url = URL(fileURLWithPath: path)
            guard let src = CGImageSourceCreateWithURL(url as CFURL, nil) else {
                fail += 1
                bump(&errTypes, "CreateWithURL_nil")
                continue
            }
            let n = CGImageSourceGetCount(src)
            if n <= 0 {
                fail += 1
                bump(&errTypes, "count_0")
                continue
            }
            let status = CGImageSourceGetStatusAtIndex(src, 0)
            bump(&errTypes, "status_\(status.rawValue)")
            if let img = CGImageSourceCreateImageAtIndex(src, 0, nil) {
                ok += 1
                _ = img.width
            } else {
                fail += 1
                bump(&errTypes, "CreateImage_nil")
            }
        }
        let elapsed = ProcessInfo.processInfo.systemUptime - before
        lines.append(String(format: "  decoded_images=%d failures=%d elapsed=%.2fs", ok, fail, elapsed))
        if !errTypes.isEmpty {
            lines.append("  status_histogram: " + errTypes.sorted { $0.key < $1.key }
                .map { "\($0.key)=\($0.value)" }.joined(separator: ", "))
        }
        lines.append("  dyld_check: run `dyld` before/after — in-process ImageIO ≠ mediaanalysisd chain")
        return lines
    }

    private static var docDir: String {
        NSSearchPathForDirectoriesInDomains(.documentDirectory, .userDomainMask, true).first ?? "/tmp"
    }

    private static func bump(_ m: inout [String: Int], _ k: String) {
        m[k, default: 0] += 1
    }
}
