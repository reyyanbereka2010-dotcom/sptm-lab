import AVFoundation
import UIKit

/// Keeps the helper process runnable while the screen is locked (audio background mode + renewed UIKit task).
enum BackgroundKeepAlive {
    private static var engine: AVAudioEngine?
    private static var bgTask: UIBackgroundTaskIdentifier = .invalid
    private static var holdCount = 0
    private static var renewTimer: DispatchSourceTimer?

    static var isActive: Bool { holdCount > 0 }

    static func start(reason: String = "spby-keepalive") {
        holdCount += 1
        guard holdCount == 1 else { return }
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default, options: [.mixWithOthers])
            try session.setActive(true)
        } catch {
            AppLog.emit("keepalive", "audio session: \(error.localizedDescription)")
        }
        let eng = AVAudioEngine()
        let format = AVAudioFormat(standardFormatWithSampleRate: 8000, channels: 1)!
        let src = AVAudioSourceNode(format: format) { _, _, frameCount, audioBufferList -> OSStatus in
            let abl = UnsafeMutableAudioBufferListPointer(audioBufferList)
            for buf in abl {
                if let p = buf.mData { memset(p, 0, Int(buf.mDataByteSize)) }
            }
            return noErr
        }
        eng.attach(src)
        eng.connect(src, to: eng.mainMixerNode, format: format)
        do {
            try eng.start()
            engine = eng
            AppLog.emit("keepalive", "silent audio engine started (\(reason))")
        } catch {
            AppLog.emit("keepalive", "engine start failed: \(error.localizedDescription)")
        }
        DispatchQueue.main.async {
            UIApplication.shared.isIdleTimerDisabled = true
            renewBackgroundTask(reason: reason)
            let t = DispatchSource.makeTimerSource(queue: .main)
            t.schedule(deadline: .now() + 20, repeating: 20)
            t.setEventHandler { renewBackgroundTask(reason: reason) }
            t.resume()
            renewTimer = t
        }
    }

    static func stop() {
        guard holdCount > 0 else { return }
        holdCount -= 1
        guard holdCount == 0 else { return }
        engine?.stop()
        engine = nil
        renewTimer?.cancel()
        renewTimer = nil
        DispatchQueue.main.async {
            UIApplication.shared.isIdleTimerDisabled = false
            if bgTask != .invalid {
                UIApplication.shared.endBackgroundTask(bgTask)
                bgTask = .invalid
            }
        }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        AppLog.emit("keepalive", "stopped")
    }

    static func renewBackgroundTask(reason: String) {
        if bgTask != .invalid {
            UIApplication.shared.endBackgroundTask(bgTask)
        }
        bgTask = UIApplication.shared.beginBackgroundTask(withName: reason) {
            renewBackgroundTask(reason: reason)
        }
    }
}
