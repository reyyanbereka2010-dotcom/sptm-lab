import SwiftUI

@main
struct JBAppApp: App {
    init() {
        // jsc27 lane: `xcrun devicectl device process launch --console
        // --terminate-existing <udid> com.sptm-lab.SPBYHelper2 JitProbe`
        // prints the JIT baseline once, then the normal UI boots unchanged.
        // The bare word is deliberate: devicectl parses a leading `-` as one of
        // its own options even after `--`, and the flag silently never arrives.
        let argv = CommandLine.arguments
        if argv.contains("-JitProbe") || argv.contains("JitProbe") {
            let stamp = ISO8601DateFormatter().string(from: Date())
            NSLog("%@", "[\(stamp)] [jit27] args seen: \(argv.dropFirst().joined(separator: " "))")
            JitProbe.emit { AppLog.emit("jit27", $0) }
        }
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}
