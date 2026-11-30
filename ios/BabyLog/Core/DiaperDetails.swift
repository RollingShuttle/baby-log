import SwiftUI

/// One choice in the diaper sheet: the journal's own value, its string-table key, and for a
/// colour the swatch the PC shows beside it.
struct DiaperOption: Identifiable {
    let value: String
    let key: String
    let swatch: Color?
    var id: String { value }
}

/// What a diaper can say beyond wet and dirty, as the PC has always recorded it: the stool's
/// colour, texture and amount, a rash, a blowout. The values are the journal's enums (SPEC §3.2),
/// so an entry made on either device reads the same on the other.
struct DiaperDetails {
    var color: String?
    var texture: String?
    var size: String?
    var rash: Bool
    var blowout: Bool

    init(color: String? = nil, texture: String? = nil, size: String? = nil,
         rash: Bool = false, blowout: Bool = false) {
        self.color = color
        self.texture = texture
        self.size = size
        self.rash = rash
        self.blowout = blowout
    }

    init(record rec: Record) {
        let d = rec.data
        color = d["color"] as? String
        texture = d["texture"] as? String
        size = d["size"] as? String
        rash = (d["rash"] as? Bool) ?? false
        blowout = (d["blowout"] as? Bool) ?? false
    }

    // The PC's STOOL colours (static/app.js), so the two screens show the same swatch.
    static let colors: [DiaperOption] = [
        DiaperOption(value: "yellow", key: "colour.yellow", swatch: Color(red: 0.816, green: 0.627, blue: 0.165)),
        DiaperOption(value: "green", key: "colour.green", swatch: Color(red: 0.310, green: 0.541, blue: 0.227)),
        DiaperOption(value: "dark_green", key: "colour.darkGreen", swatch: Color(red: 0.184, green: 0.353, blue: 0.212)),
        DiaperOption(value: "brown", key: "colour.brown", swatch: Color(red: 0.522, green: 0.333, blue: 0.165)),
        DiaperOption(value: "black", key: "colour.black", swatch: Color(red: 0.165, green: 0.165, blue: 0.165)),
        DiaperOption(value: "other", key: "colour.other", swatch: Color(red: 0.541, green: 0.541, blue: 0.541)),
    ]
    static let textures: [DiaperOption] = [
        DiaperOption(value: "seedy", key: "texture.seedy", swatch: nil),
        DiaperOption(value: "soft", key: "texture.soft", swatch: nil),
        DiaperOption(value: "sticky", key: "texture.sticky", swatch: nil),
        DiaperOption(value: "solid", key: "texture.solid", swatch: nil),
        DiaperOption(value: "watery", key: "texture.watery", swatch: nil),
    ]
    static let sizes: [DiaperOption] = [
        DiaperOption(value: "small", key: "size.small", swatch: nil),
        DiaperOption(value: "medium", key: "size.medium", swatch: nil),
        DiaperOption(value: "large", key: "size.large", swatch: nil),
    ]

    /// The details as words for a list line: 黄色、颗粒状、大量、尿布疹.
    var words: [String] {
        var out: [String] = []
        if let c = color, let o = DiaperDetails.colors.first(where: { $0.value == c }) { out.append(S(o.key)) }
        if let t = texture, let o = DiaperDetails.textures.first(where: { $0.value == t }) { out.append(S(o.key)) }
        if let s = size, let o = DiaperDetails.sizes.first(where: { $0.value == s }) { out.append(S(o.key)) }
        if rash { out.append(S("describe.rash")) }
        if blowout { out.append(S("describe.blowout")) }
        return out
    }

    /// 、 between Chinese words, a comma in English.
    static var separator: String { L10n.locale == "zh-Hans" ? "、" : ", " }
}

/// One of a few options, or none: tapping the chosen one again clears it, as on the PC.
struct OptionChips: View {
    let options: [DiaperOption]
    @Binding var selected: String?

    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 76))], spacing: 8) {
            ForEach(options) { o in
                Button {
                    selected = selected == o.value ? nil : o.value
                } label: {
                    HStack(spacing: 6) {
                        if let c = o.swatch {
                            Circle().fill(c).frame(width: 12, height: 12)
                        }
                        Text(S(o.key)).font(.body.weight(.semibold))
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 10)
                }
                .buttonStyle(.borderless)
                .background(o.value == selected ? Color.accentColor.opacity(0.25) : Color.secondary.opacity(0.12),
                            in: RoundedRectangle(cornerRadius: 10))
            }
        }
        .padding(.vertical, 4)
    }
}
