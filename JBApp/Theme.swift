import SwiftUI

// MARK: - Design tokens
//
// A research console, not a store app: near-black ground, one accent, hairline
// borders, monospaced type for anything that came out of the kernel. The only
// saturated colours in the whole UI are semantic (good / warn / bad), so a red
// line on screen always means something went wrong rather than decoration.

enum Theme {
    static let bg        = Color(red: 0.039, green: 0.047, blue: 0.067)  // #0A0C11
    static let surface   = Color(red: 0.071, green: 0.082, blue: 0.114)  // #12151D
    static let surfaceHi = Color(red: 0.098, green: 0.110, blue: 0.149)  // #191C26
    static let border    = Color(red: 0.137, green: 0.153, blue: 0.200)  // #232733
    static let text      = Color(red: 0.898, green: 0.914, blue: 0.941)  // #E5E9F0
    static let muted     = Color(red: 0.541, green: 0.573, blue: 0.635)  // #8A92A2

    static let accent    = Color(red: 0.180, green: 0.827, blue: 0.718)  // #2ED3B7
    static let warn      = Color(red: 1.000, green: 0.690, blue: 0.125)  // #FFB020
    static let bad       = Color(red: 1.000, green: 0.353, blue: 0.373)  // #FF5A5F
    static let info      = Color(red: 0.361, green: 0.635, blue: 1.000)  // #5CA2FF

    static let accentGradient = LinearGradient(
        colors: [accent, Color(red: 0.180, green: 0.545, blue: 0.980)],
        startPoint: .topLeading, endPoint: .bottomTrailing)

    static func mono(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        .system(size: size, weight: weight, design: .monospaced)
    }
}

// MARK: - Card

/// A titled surface block. Everything on screen lives in one of these, so the
/// layout reads as a stack of instruments rather than a scatter of controls.
struct Card<Content: View>: View {
    var title: String? = nil
    var subtitle: String? = nil
    var trailing: AnyView? = nil
    @ViewBuilder var content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if title != nil || trailing != nil {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    VStack(alignment: .leading, spacing: 2) {
                        if let t = title {
                            Text(t.uppercased())
                                .font(.system(size: 11, weight: .semibold))
                                .tracking(0.8)
                                .foregroundColor(Theme.muted)
                        }
                        if let s = subtitle {
                            Text(s)
                                .font(.system(size: 11))
                                .foregroundColor(Theme.muted.opacity(0.7))
                        }
                    }
                    Spacer(minLength: 8)
                    if let tr = trailing { tr }
                }
            }
            content()
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Theme.surface)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Theme.border, lineWidth: 1)
        )
    }
}

// MARK: - Status dot

struct StatusDot: View {
    let active: Bool
    var color: Color = Theme.accent
    var label: String
    var detail: String? = nil

    var body: some View {
        HStack(spacing: 7) {
            ZStack {
                Circle()
                    .fill(active ? color.opacity(0.18) : Theme.muted.opacity(0.10))
                    .frame(width: 16, height: 16)
                Circle()
                    .fill(active ? color : Theme.muted.opacity(0.45))
                    .frame(width: 7, height: 7)
            }
            VStack(alignment: .leading, spacing: 0) {
                Text(label)
                    .font(Theme.mono(10, weight: .medium))
                    .foregroundColor(active ? color : Theme.muted)
                if let d = detail {
                    Text(d)
                        .font(.system(size: 9))
                        .foregroundColor(Theme.muted.opacity(0.65))
                }
            }
        }
    }
}


// MARK: - Buttons

struct PillButton: View {
    enum Kind { case primary, secondary, warn, danger }

    let title: String
    var systemImage: String? = nil
    var kind: Kind = .secondary
    var enabled: Bool = true
    let action: () -> Void

    private var fg: Color {
        switch kind {
        case .primary:   return Color(red: 0.02, green: 0.07, blue: 0.06)
        case .secondary: return Theme.text
        case .warn:      return Color(red: 0.10, green: 0.07, blue: 0.0)
        case .danger:    return .white
        }
    }

    @ViewBuilder private var background: some View {
        switch kind {
        case .primary:   Theme.accentGradient
        case .secondary: Theme.surfaceHi
        case .warn:      Theme.warn
        case .danger:    Theme.bad.opacity(0.9)
        }
    }

    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                if let s = systemImage {
                    Image(systemName: s).font(.system(size: 12, weight: .semibold))
                }
                Text(title).font(.system(size: 14, weight: .semibold))
            }
            .foregroundColor(fg)
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            .frame(maxWidth: .infinity)
            .background(background)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 10, style: .continuous)
                    .stroke(kind == .secondary ? Theme.border : Color.clear, lineWidth: 1)
            )
        }
        .buttonStyle(.plain)
        .disabled(!enabled)
        .opacity(enabled ? 1 : 0.45)
    }
}

/// Compact command chip used above the console input.
struct Chip: View {
    let title: String
    var tint: Color = Theme.muted
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .font(Theme.mono(11, weight: .medium))
                .foregroundColor(tint)
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Theme.surfaceHi)
                .clipShape(Capsule())
                .overlay(Capsule().stroke(Theme.border, lineWidth: 1))
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Key/value row

struct KVRow: View {
    let key: String
    let value: String
    var mono: Bool = false

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Text(key)
                .font(.system(size: 12))
                .foregroundColor(Theme.muted)
                .frame(width: 92, alignment: .leading)
            Text(value)
                .font(mono ? Theme.mono(11) : .system(size: 12, weight: .medium))
                .foregroundColor(Theme.text)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}
