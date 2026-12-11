import SwiftUI
import UIKit

// MARK: - Lab console design system
//
// Dark, structured, and explicit — built for operators and remote agents.
// Every surface uses predictable labels, monospace data, and copyable strings.
// Red is reserved for destructive / failed states only.

enum Lab {
    static let bg       = Color(red: 0.07, green: 0.08, blue: 0.10)
    static let surface  = Color(red: 0.11, green: 0.12, blue: 0.15)
    static let raised   = Color(red: 0.15, green: 0.16, blue: 0.20)
    static let border   = Color(red: 0.24, green: 0.26, blue: 0.32)
    static let text     = Color(red: 0.92, green: 0.93, blue: 0.95)
    static let muted    = Color(red: 0.58, green: 0.62, blue: 0.68)
    static let faint    = Color(red: 0.40, green: 0.44, blue: 0.50)
    static let accent   = Color(red: 0.35, green: 0.78, blue: 0.98)
    static let ok       = Color(red: 0.45, green: 0.85, blue: 0.55)
    static let warn     = Color(red: 0.98, green: 0.76, blue: 0.32)
    static let danger   = Color(red: 0.95, green: 0.38, blue: 0.38)
    static let codeBg   = Color(red: 0.05, green: 0.06, blue: 0.08)
}

// Legacy aliases — same components, new palette
enum Paper {
    static let base  = Lab.bg
    static let sheet = Lab.surface
    static let deep  = Lab.raised
    static let edge  = Lab.border
}

enum Ink {
    static let strong = Lab.text
    static let body   = Color(red: 0.78, green: 0.80, blue: 0.84)
    static let soft   = Lab.muted
    static let faint  = Lab.faint
    static let rule   = Lab.border
    static let ribbon = Lab.danger
    static let ribbonWash = Lab.danger.opacity(0.15)
    static let platen = Lab.raised
}

extension Font {
    static func type(_ size: CGFloat) -> Font {
        .system(size: size, design: .monospaced)
    }
    static func typeB(_ size: CGFloat) -> Font {
        .system(size: size, weight: .semibold, design: .monospaced)
    }
    static func ui(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        .system(size: size, weight: weight, design: .rounded)
    }
}

enum Haptics {
    static func clack() {
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
    }
    static func success() {
        UINotificationFeedbackGenerator().notificationOccurred(.success)
    }
}

struct HLine: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: r.minX, y: r.midY))
        p.addLine(to: CGPoint(x: r.maxX, y: r.midY))
        return p
    }
}

struct RuledPaper: View {
    var body: some View {
        Lab.bg
    }
}

// MARK: - Cards & controls

struct Sheet<Content: View>: View {
    var title: String? = nil
    var caption: String? = nil
    var trailing: AnyView? = nil
    @ViewBuilder var content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if title != nil || trailing != nil {
                VStack(alignment: .leading, spacing: 4) {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        if let title {
                            Text(title)
                                .font(.ui(15, weight: .semibold))
                                .foregroundColor(Lab.text)
                        }
                        Spacer(minLength: 8)
                        if let tr = trailing { tr }
                    }
                    if let c = caption {
                        Text(c)
                            .font(.type(11))
                            .foregroundColor(Lab.muted)
                    }
                }
            }
            content()
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Lab.surface)
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 12, style: .continuous)
                .stroke(Lab.border, lineWidth: 1)
        )
    }
}

struct KeyStyle: ButtonStyle {
    var face: Color
    var enabled: Bool

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(face.opacity(configuration.isPressed ? 0.85 : 1))
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            .opacity(enabled ? 1 : 0.45)
    }
}

struct Key: View {
    enum Tone { case plain, ink, red }

    let title: String
    var glyph: String? = nil
    var tone: Tone = .plain
    var wide: Bool = false
    var enabled: Bool = true
    let action: () -> Void

    private var foreground: Color {
        switch tone {
        case .plain: return Lab.text
        case .ink:   return Lab.bg
        case .red:   return .white
        }
    }
    private var face: Color {
        switch tone {
        case .plain: return Lab.raised
        case .ink:   return Lab.accent
        case .red:   return Lab.danger
        }
    }

    var body: some View {
        Button {
            Haptics.clack()
            action()
        } label: {
            HStack(spacing: 6) {
                if let glyph {
                    Image(systemName: glyph)
                        .font(.system(size: 13, weight: .semibold))
                }
                Text(title)
                    .font(.ui(13, weight: .semibold))
                    .lineLimit(1)
                    .minimumScaleFactor(0.75)
            }
            .foregroundColor(foreground)
            .padding(.horizontal, 14)
            .frame(maxWidth: wide ? .infinity : nil)
            .frame(height: 44)
        }
        .buttonStyle(KeyStyle(face: face, enabled: enabled))
        .disabled(!enabled)
    }
}

struct QuickKey: View {
    let title: String
    var red: Bool = false
    let action: () -> Void

    var body: some View {
        Button {
            Haptics.clack()
            action()
        } label: {
            Text(title)
                .font(.type(11))
                .foregroundColor(red ? .white : Lab.text)
                .padding(.horizontal, 10)
                .frame(height: 32)
        }
        .buttonStyle(KeyStyle(face: red ? Lab.danger : Lab.raised, enabled: true))
    }
}

struct Caret: View {
    var color: Color = Lab.accent
    @State private var visible = true

    var body: some View {
        RoundedRectangle(cornerRadius: 1)
            .fill(color)
            .frame(width: 7, height: 14)
            .opacity(visible ? 1 : 0.2)
            .onAppear {
                withAnimation(.easeInOut(duration: 0.6).repeatForever(autoreverses: true)) {
                    visible = false
                }
            }
    }
}

struct Stamp: View {
    let text: String
    var color: Color = Lab.accent

    var body: some View {
        Text(text.uppercased())
            .font(.typeB(10))
            .foregroundColor(color)
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(color.opacity(0.12))
            .clipShape(Capsule())
    }
}

struct MarkBadge: View {
    let on: Bool
    let label: String
    var detail: String? = nil

    var body: some View {
        HStack(spacing: 8) {
            Circle()
                .fill(on ? Lab.ok : Lab.faint.opacity(0.5))
                .frame(width: 8, height: 8)
            VStack(alignment: .leading, spacing: 1) {
                Text(label)
                    .font(.type(11))
                    .foregroundColor(on ? Lab.text : Lab.faint)
                if let detail {
                    Text(detail)
                        .font(.type(10))
                        .foregroundColor(Lab.muted)
                }
            }
        }
    }
}

struct SpecRow: View {
    let label: String
    let value: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Text(label)
                .font(.type(11))
                .foregroundColor(Lab.muted)
                .frame(width: 72, alignment: .leading)
            Text(value)
                .font(.type(12))
                .foregroundColor(Lab.text)
                .frame(maxWidth: .infinity, alignment: .leading)
                .textSelection(.enabled)
        }
    }
}

/// One-line connection string with copy — for agents and operators.
struct CopyRow: View {
    let label: String
    let value: String
    @State private var copied = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label)
                .font(.type(10))
                .foregroundColor(Lab.muted)
            HStack(spacing: 8) {
                Text(value)
                    .font(.type(11))
                    .foregroundColor(Lab.accent)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                Button {
                    UIPasteboard.general.string = value
                    Haptics.success()
                    copied = true
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { copied = false }
                } label: {
                    Image(systemName: copied ? "checkmark" : "doc.on.doc")
                        .font(.system(size: 14, weight: .medium))
                        .foregroundColor(copied ? Lab.ok : Lab.muted)
                        .frame(width: 36, height: 32)
                }
                .buttonStyle(.plain)
            }
            .padding(10)
            .background(Lab.codeBg)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        }
    }
}

struct StatusPill: View {
    let label: String
    let value: String
    var tone: Color = Lab.muted

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label)
                .font(.type(9))
                .foregroundColor(Lab.faint)
            Text(value)
                .font(.typeB(11))
                .foregroundColor(tone)
                .lineLimit(1)
                .minimumScaleFactor(0.7)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(Lab.raised)
        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
    }
}

struct CopyLogControl: View {
    let text: String
    @State private var copied = false

    var body: some View {
        Button(copied ? "Copied" : "Copy") {
            UIPasteboard.general.string = text
            Haptics.success()
            copied = true
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { copied = false }
        }
        .font(.type(11))
        .foregroundColor(Lab.accent)
        .disabled(text.isEmpty)
    }
}

struct JSONBlock: View {
    let title: String
    let json: String
    @State private var copied = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(title)
                    .font(.ui(13, weight: .semibold))
                    .foregroundColor(Lab.text)
                Spacer()
                Button(copied ? "Copied" : "Copy JSON") {
                    UIPasteboard.general.string = json
                    Haptics.success()
                    copied = true
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { copied = false }
                }
                .font(.type(11))
                .foregroundColor(Lab.accent)
            }
            ScrollView(.horizontal, showsIndicators: false) {
                Text(json)
                    .font(.type(10))
                    .foregroundColor(Lab.muted)
                    .textSelection(.enabled)
            }
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Lab.codeBg)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
        }
    }
}
