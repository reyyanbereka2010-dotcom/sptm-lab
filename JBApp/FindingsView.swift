import SwiftUI

/// What this build has actually established, and what it has not.
///
/// Every card states the claim in the strength it was earned at, and every card
/// that can be re-checked on this device has a button that re-runs the check.
/// Nothing here is presented as a bypass — the boundary card at the bottom is
/// part of the screen on purpose, not a footnote.
struct FindingsView: View {
    @EnvironmentObject private var shell: ShellBridge

    private struct Finding: Identifiable {
        let id = UUID()
        let title: String
        let claim: String
        let detail: String
        let verify: String?
        let tint: Color
    }

    private var findings: [Finding] {
        [
            Finding(
                title: "§4B release primitive",
                claim: "madvise does not return frames on this build; munmap does.",
                detail: "MADV_DONTNEED, FREE, FREE_REUSABLE (+REUSE) and PAGEOUT all leave "
                      + "the contents intact on the owner's VA — no release. MADV_ZERO wipes "
                      + "in place. munmap is the only releasing primitive. This invalidated "
                      + "three earlier code paths that were built on DONTNEED.",
                verify: "madvprobe 64",
                tint: Theme.accent),

            Finding(
                title: "§4B mapping outlives the release",
                claim: "The device read frames after the CPU released them.",
                detail: "In the noCopy arm the GPU blit completes after munmap and returns "
                      + "the canary from frames we no longer own — the first half of the "
                      + "stale-mapping condition. The second half (the frame being recycled "
                      + "into a retyped page before the fire) is NOT established.",
                verify: "tracetail 20",
                tint: Theme.info),

            Finding(
                title: "IOSurface 27.2 state gate",
                claim: "27.2 adds a not-ready flag and refuses with kIOReturnNotReady.",
                detail: "Teardown sets a byte at object+0xf1; a lookup-or-insert path checks "
                      + "it and bails with 0xe00002d8. 27.0.1 has no such gate and clears the "
                      + "neighbouring flag +0xf0 instead. Both changed methods sit on "
                      + "IOSurfaceRootUserClient's vtable — the app-reachable surface.",
                verify: "jpeg",
                tint: Theme.warn),

            Finding(
                title: "IOStorageFamily OOB read",
                claim: "27.2 tightened a loop bound from 72 to 36 entries.",
                detail: "A halfword loop over the array at this+0x38 ran to 0x48 in 27.0.1 "
                      + "and 0x24 in 27.2, so the older build reads 72 bytes past the buffer "
                      + "— an out-of-bounds kernel read in the shape of CVE-2026-112554.",
                verify: nil,
                tint: Theme.bad),
        ]
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 14) {
                ForEach(findings) { f in card(f) }
                boundaryCard
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 28)
        }
        .background(Theme.bg)
        .navigationTitle("Findings")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func card(_ f: Finding) -> some View {
        Card {
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 7) {
                    Circle().fill(f.tint).frame(width: 6, height: 6)
                    Text(f.title)
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundColor(Theme.text)
                    Spacer()
                    Text("OBSERVED")
                        .font(Theme.mono(8, weight: .semibold))
                        .foregroundColor(f.tint)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(f.tint.opacity(0.12))
                        .clipShape(Capsule())
                }
                Text(f.claim)
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor(Theme.text.opacity(0.95))
                    .fixedSize(horizontal: false, vertical: true)
                Text(f.detail)
                    .font(.system(size: 11))
                    .foregroundColor(Theme.muted)
                    .fixedSize(horizontal: false, vertical: true)
                if let v = f.verify {
                    Chip(title: "re-check · \(v)", tint: f.tint) { shell.run(v) }
                        .padding(.top, 2)
                }
            }
        }
    }

    private var boundaryCard: some View {
        Card(title: "Claim boundary") {
            VStack(alignment: .leading, spacing: 6) {
                Text("No hit. No bypass. No kernel read/write primitive. No uid change.")
                    .font(.system(size: 12, weight: .semibold))
                    .foregroundColor(Theme.bad)
                Text("Everything above is a static or on-device observation about what "
                     + "changed in 27.2 and what this device does. None of it demonstrates "
                     + "a privilege escalation, and the device is still uid 501.")
                    .font(.system(size: 11))
                    .foregroundColor(Theme.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}
